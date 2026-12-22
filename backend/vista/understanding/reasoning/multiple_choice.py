"""
Multiple-choice answering from grounded evidence (captions, subtitles, VQA output).

choose_with_llm      one forward pass: probability of each answer letter (local LLM)
score_by_similarity  no-LLM fallback: sentence-embedding similarity of (question + option)
                     with the evidence
"""

from typing import Dict, List, Tuple

import numpy as np

from vista.understanding.configuration.config import Config
from vista.understanding.embeddings import models

LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H"]


def mc_prompt(context: str, question: str, choices: List[str]) -> str:
    opts = "\n".join(f"{LETTERS[i]}. {c}" for i, c in enumerate(choices))
    return (f"Here is evidence from a video (subtitles and/or scene descriptions):\n{context}\n\n"
            f"Question: {question}\n{opts}\n\nAnswer with the letter of the correct option only.")


def choose_with_llm(llm, context: str, question: str, choices: List[str]) -> Tuple[int, Dict[str, float]]:
    letters = LETTERS[:len(choices)]
    probs = llm.choose(mc_prompt(context, question, choices), letters)
    pick = max(letters, key=lambda l: probs[l])
    return letters.index(pick), {k: round(v, 4) for k, v in probs.items()}


def score_by_similarity(context: str, question: str, choices: List[str], cfg: Config) -> List[float]:
    chunks = [c for c in context.split("\n") if c.strip()] or [context]
    ctx = models.text_embed(chunks, cfg)
    opt = models.text_embed([question + " " + c for c in choices], cfg)
    return [round(float(np.max(ctx @ o)), 4) for o in opt]
