"""
Configurable LLM interface for reasoning. Replaces the hard-wired GPT-4 (LangChain +
OpenAI key) of the original. Local by default; external APIs are optional.

  local               transformers causal LM on CPU (default Qwen2.5-0.5B-Instruct, Apache-2.0)
  openai_compatible   any /v1/chat/completions server: llama.cpp server, Ollama, vLLM-CPU, LM Studio,
                      or (optional, needs a key) a hosted API
  none                no LLM: reasoning uses retrieval and scoring only

Every backend exposes chat(); the local one also gives option scoring (choose()), which
is what multiple-choice evaluation uses (one forward pass per question).
"""

import json
import urllib.request
from typing import Dict, List, Optional

import torch

from vista.understanding.configuration.config import Config


class LLM:
    name = "none"

    def chat(self, messages: List[Dict], max_new_tokens: int = 256, stop: Optional[List[str]] = None) -> str:
        raise NotImplementedError("no LLM backend configured (llm_backend='none')")

    def choose(self, prompt: str, letters: List[str]) -> Dict[str, float]:
        raise NotImplementedError


class LocalLLM(LLM):
    def __init__(self, model_name: str):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.name = model_name
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, dtype=torch.float32).eval()

    def _ids(self, messages):
        text = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        return self.tok(text, return_tensors="pt")

    @torch.no_grad()
    def chat(self, messages, max_new_tokens=256, stop=None):
        inp = self._ids(messages)
        out = self.model.generate(**inp, max_new_tokens=max_new_tokens, do_sample=False)
        text = self.tok.decode(out[0, inp["input_ids"].shape[1]:], skip_special_tokens=True)
        for s in stop or []:
            if s in text:
                text = text[:text.index(s)]
        return text.strip()

    @torch.no_grad()
    def choose(self, prompt: str, letters: List[str]) -> Dict[str, float]:
        """Probability of each answer letter as the first token of the reply."""
        inp = self._ids([{"role": "user", "content": prompt}])
        logits = self.model(**inp).logits[0, -1]
        ids = [self.tok.encode(l, add_special_tokens=False)[0] for l in letters]
        p = torch.softmax(logits[ids], 0).tolist()
        return dict(zip(letters, p))


class OpenAICompatible(LLM):
    def __init__(self, url: str, model: str, api_key: str = ""):
        self.url, self.name, self.key = url.rstrip("/"), model, api_key

    def chat(self, messages, max_new_tokens=256, stop=None):
        body = {"model": self.name, "messages": messages, "max_tokens": max_new_tokens, "temperature": 0}
        if stop:
            body["stop"] = stop
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + self.key} if self.key else {})})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)["choices"][0]["message"]["content"].strip()

    def choose(self, prompt, letters):
        reply = self.chat([{"role": "user", "content": prompt}], max_new_tokens=3)
        first = next((c for c in reply.strip() if c.isalpha()), "")
        return {l: (1.0 if l == first.upper() else 0.0) for l in letters}


_LLM_CACHE: Dict[str, LLM] = {}


def get_llm(cfg: Config) -> LLM:
    key = f"{cfg.llm_backend}|{cfg.models.llm}|{cfg.llm_url}"
    if key not in _LLM_CACHE:
        if cfg.llm_backend == "local":
            _LLM_CACHE[key] = LocalLLM(cfg.models.llm)
        elif cfg.llm_backend == "openai_compatible":
            if not cfg.llm_url:
                raise ValueError("llm_url is required for llm_backend='openai_compatible'")
            _LLM_CACHE[key] = OpenAICompatible(cfg.llm_url, cfg.models.llm, cfg.llm_api_key)
        else:
            _LLM_CACHE[key] = LLM()
    return _LLM_CACHE[key]
