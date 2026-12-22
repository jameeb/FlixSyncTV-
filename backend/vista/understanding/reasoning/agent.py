"""
Stage B: video reasoning over memory.

Two modes:
  react   the original VideoAgent ReAct loop, same prompts (prompts/*.txt), same four tools,
          same nested object-memory agent. Needs an LLM that follows the format well
          (a 7B+ local model via llama.cpp/Ollama, or an optional hosted API).
  guided  a fixed plan for small CPU models that cannot drive ReAct reliably:
          localize -> captions around the hits -> VQA on the best segment -> object memory
          for counting / presence questions -> one grounded answer. Every answer carries
          its evidence (segments, timestamps, tool outputs).
LangChain is not required: the loop below parses Thought/Action/Action Input/Final Answer itself.
"""

import ast
import json
import os
import re
from typing import Dict, List, Optional

from vista.understanding.configuration.config import Config
from vista.understanding.memory.store import Memory
from vista.understanding.reasoning.llm import get_llm
from vista.understanding.retrieval.tools import ToolKit

PROMPTS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")

TOOL_DOCS = {
    "caption_retrieval": "given an input tuple (start_segment_ID, end_segment_ID), this tool will retrieve all the captions between the two segments, 15 captions at most. end_segment_ID < start_segment_ID + 15.",
    "segment_localization": "Given a textual description, this tool will return the top-5 candidate segments that are most relevant to the description.",
    "visual_question_answering": "Given an input tuple (question, segment_ID), this tool will focus on the video segments starting from segment_ID-1 to segment_ID+1. It will return the description of the video segment and the answer to the question based on the segment.",
    "object_memory_querying": "Given a question about open-vocabulary objects such as 'how many people are there in the video?' or 'In which segments did the brown dog appear?', this tool will give the answer based on the object memory.",
}
DB_TOOL_DOCS = {
    "database_querying": "given a MySQL program, this tool will query the database and return the results.",
    "open_vocabulary_object_retrieval": "given an open-vocabulary description of an object or a person (frying pan, person in red clothes e.g.), this tool will return the possible candidate object IDs that satisfy the description.",
}
COUNT_Q = re.compile(r"\b(how many|number of|count|is there|are there|appear|which segments?)\b", re.I)
HOW_MANY = re.compile(r"\b(how many|number of|count)\b", re.I)
WHEN_Q = re.compile(r"\b(when|what time|at what point|which part|what moment|timestamp)\b", re.I)


def _template(name: str) -> str:
    with open(os.path.join(PROMPTS, name)) as f:
        return f.read()


def _react(template: str, question: str, tools: Dict, docs: Dict, llm, max_steps: int, log: List[str]) -> Optional[str]:
    prompt = template.replace("{tools}", "\n".join(f"{k}: {v}" for k, v in docs.items())) \
                     .replace("{tool_names}", ", ".join(docs)).replace("{input}", question)
    scratch = ""
    for _ in range(max_steps):
        reply = llm.chat([{"role": "user", "content": prompt.replace("{agent_scratchpad}", scratch)}],
                         max_new_tokens=256, stop=["\nObservation:"])
        log.append(reply)
        m = re.search(r"Final Answer:\s*(.*)", reply, re.S)
        if m:
            return m.group(1).strip()
        a = re.search(r"Action:\s*(.+?)\s*\nAction Input:\s*(.+)", reply, re.S)
        if not a:
            scratch += reply + "\nObservation: Invalid format. Use Action / Action Input, or give the Final Answer.\nThought:"
            continue
        name, arg = a.group(1).strip(), a.group(2).strip().split("\n")[0]
        if name not in tools:
            obs = f"Unknown tool {name}. Use one of {list(tools)}."
        else:
            try:
                obs = tools[name](arg)
            except Exception as e:  # tool input errors go back to the model, as in the original
                obs = f"Tool error: {e}"
        log.append(f"Observation: {obs}")
        scratch += f"{reply}\nObservation: {obs}\nThought:"
    return None


def _parse_tuple(arg: str):
    v = ast.literal_eval(arg.strip())
    if not isinstance(v, tuple) or len(v) != 2:
        raise ValueError("expected a tuple of two values")
    return v


class VideoAgent:
    def __init__(self, mem: Memory, cfg: Config):
        self.mem, self.cfg = mem, cfg
        self.kit = ToolKit(mem, cfg)

    # ---- object memory sub-agent (original: nested ReAct over SQL)
    def object_memory_querying(self, question: str, log: Optional[List[str]] = None) -> str:
        log = log if log is not None else []
        if self.cfg.llm_backend != "none":
            tools = {"database_querying": lambda a: str(self.kit.database_querying(a.strip().strip('"'))),
                     "open_vocabulary_object_retrieval": lambda a: str([o["object_id"] for o in self.kit.open_vocabulary_object_retrieval(a.strip().strip('"'))])}
            ans = _react(_template("database_query_prompt.txt"), question, tools, DB_TOOL_DOCS, get_llm(self.cfg), self.cfg.max_llm_steps, log)
            if ans:
                return ans
        return self._object_summary(question)

    def _object_summary(self, question: str) -> str:
        """Deterministic object-memory answer: categories with counts and where they appear."""
        rows = self.kit.database_querying("SELECT category, COUNT(*), MIN(first_sec), MAX(last_sec) FROM Objects GROUP BY category ORDER BY COUNT(*) DESC")
        hits = self.kit.open_vocabulary_object_retrieval(re.sub(r"(?i)how many|are there|is there|in the video|\?", "", question).strip() or question)
        out = {"objects_by_category": [{"category": r[0], "count": r[1], "first_sec": r[2], "last_sec": r[3]} for r in rows] if isinstance(rows, list) else rows}
        if hits:
            out["matching_objects"] = [{k: h[k] for k in ("object_id", "category", "score", "first_sec", "last_sec")} for h in hits[:10]]
        out["note"] = "Counts are re-identified objects; the same person can be split into several objects when re-ID is unsure (see confidence)."
        return json.dumps(out)

    def _count_answer(self, question: str) -> str:
        cats = [r[0] for r in self.kit.database_querying("SELECT DISTINCT category FROM Objects")] if self.kit.n else []
        q = question.lower()
        want = next((c for c in cats if re.search(r"\b" + re.escape(c) + r"s?\b", q)), None)
        if want is None and re.search(r"\b(people|persons?|men|women|characters?)\b", q) and "person" in cats:
            want = "person"
        if want is None:
            hits = self.kit.open_vocabulary_object_retrieval(re.sub(r"(?i)how many|are there|is there|in the video|\?", "", question).strip())
            if not hits:
                return "The object memory has no object matching that description."
            return (f"{len(hits)} tracked objects match (ids {[h['object_id'] for h in hits[:20]]}). "
                    "Estimate from re-identification; the same object can be split across cuts.")
        n, merged = self.kit.database_querying(f"SELECT COUNT(*), SUM(confidence IS NOT NULL) FROM Objects WHERE category = '{want}'")[0]
        return (f"{n} distinct '{want}' objects were tracked ({merged or 0} of them joined across separate appearances by re-ID). "
                "This is an upper estimate: one character can be split into several objects across cuts.")

    def tools(self) -> Dict:
        return {
            "caption_retrieval": lambda a: str(self.kit.caption_retrieval(*[int(x) for x in _parse_tuple(a)])),
            "segment_localization": lambda a: str([{k: s[k] for k in ("segment_id", "caption")} for s in self.kit.segment_localization(a.strip().strip('"'), 5)]),
            "visual_question_answering": lambda a: str((lambda q, s: self.kit.visual_question_answering(q, int(s)))(*_parse_tuple(a))),
            "object_memory_querying": lambda a: self.object_memory_querying(a.strip().strip('"')),
        }

    def ask(self, question: str, mode: str = "guided", choices: Optional[List[str]] = None) -> Dict:
        log: List[str] = []
        if mode == "react":
            q = question if not choices else question + "\n" + "\n".join(f"{i}. {c}" for i, c in enumerate(choices))
            tmpl = "multiple_choice_prompt.txt" if choices else "prompt.txt"
            ans = _react(_template(tmpl), q, self.tools(), TOOL_DOCS, get_llm(self.cfg), self.cfg.max_llm_steps, log)
            return {"answer": ans, "mode": "react", "log": log, "evidence": None}
        return self._guided(question, choices, log)

    def _guided(self, question: str, choices: Optional[List[str]], log: List[str]) -> Dict:
        hits = self.kit.segment_localization(question + (" " + " ".join(choices) if choices else ""), k=3)
        best = hits[0]["segment_id"] if hits else 0
        context = self.kit.caption_retrieval(max(0, best - 2), best + 2)
        vqa = self.kit.visual_question_answering(question, best) if self.kit.n else {}
        objects = self._object_summary(question) if COUNT_Q.search(question) else None
        evidence = {"localized_segments": hits, "captions_around_best": context, "vqa": vqa, "object_memory": objects}
        log.append(json.dumps(evidence, default=str)[:4000])
        lines = [f"Segment {h['segment_id']} ({h['start_sec']:.0f}-{h['end_sec']:.0f}s): {h['caption']}" for h in hits]
        lines += [f"Nearby segment {k}: {v}" for k, v in (context.items() if isinstance(context, dict) else [])]
        if vqa and "answer" in vqa:
            lines.append(f"Looking at {vqa['time'][0]}-{vqa['time'][1]}s: {vqa['description']}. Visual answer: {vqa['answer']} ({vqa['agreement']}).")
        if objects:
            lines.append(f"Object memory: {objects}")
        ctx = "\n".join(lines)
        result = {"mode": "guided", "evidence": evidence, "log": log}
        # Answers that memory gives exactly are not handed to a small LLM (it invents numbers and times).
        if not choices and HOW_MANY.search(question):
            result.update(answer=self._count_answer(question), answer_source="object_memory")
            return result
        if not choices and WHEN_Q.search(question) and hits:
            spans = "; ".join(f"{h['start_sec']:.0f}-{h['end_sec']:.0f}s ({h['caption']})" for h in hits)
            result.update(answer=f"Best matches, most likely first: {spans}", answer_source="segment_localization")
            return result
        result["answer_source"] = "llm" if self.cfg.llm_backend != "none" else "retrieval"
        if self.cfg.llm_backend == "none":
            if choices:
                from vista.understanding.reasoning.multiple_choice import score_by_similarity
                scores = score_by_similarity(ctx, question, choices, self.cfg)
                result.update(answer=int(max(range(len(choices)), key=lambda i: scores[i])), choice_scores=scores)
            else:
                result["answer"] = vqa.get("answer") if vqa else None
            return result
        llm = get_llm(self.cfg)
        if choices:
            from vista.understanding.reasoning.multiple_choice import choose_with_llm
            pick, probs = choose_with_llm(llm, ctx, question, choices)
            result.update(answer=pick, choice_scores=probs)
        else:
            result["answer"] = llm.chat([{"role": "system", "content": "Answer questions about a video using only the evidence given. If the evidence is not enough, say so."},
                                         {"role": "user", "content": f"Evidence from the video:\n{ctx}\n\nQuestion: {question}\nAnswer in one or two sentences."}], max_new_tokens=120)
        return result
