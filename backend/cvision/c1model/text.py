"""C1-Text: CreatorOne's own text encoder, trained from scratch together with the denoiser.

Tokenizer: a word vocabulary built from our own training captions, plus hashed buckets so a word the model never
saw still gets a stable token (it just carries little meaning until it appears in training data).
"""
import json
import re
import zlib
from collections import Counter
from typing import Dict, Iterable, List, Tuple

import torch
import torch.nn as nn

WORD_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?|[^\sa-z0-9]")
PAD, BOS, UNK = 0, 1, 2
SPECIAL = ["<pad>", "<bos>", "<unk>"]
JUNK = {"img", "jpg", "jpeg", "png", "tif", "tiff", "dsc", "dscf", "dji", "file", "photo", "pic", "cropped", "edit",
        "cc", "by", "sa", "jpg's"}
KEEP_PUNCT = {'"', ":"}


def clean_words(words: List[str], max_words: int = 24) -> List[str]:
    """Caption clean-up (v0.3 fix): file-name and camera codes, long numbers, stray punctuation and repeated words
    out; the first words (the style label and the subject) kept; at most max_words words."""
    out, seen, quoted = [], set(), False
    for w in words:
        if not w.isascii() and not quoted:   # letters outside a-z come one at a time here: no meaning
            continue
        if not w[0].isalnum():
            if w in KEEP_PUNCT:
                out.append(w)
                quoted = (not quoted) if w == '"' else quoted
            continue
        if quoted:                      # words on a sign or a page are kept exactly, numbers included
            out.append(w)
            continue
        if w in JUNK or any(c.isdigit() for c in w):   # dates, file numbers, camera codes
            continue
        if len(w) > 3 and w in seen:
            continue
        seen.add(w)
        out.append(w)
        if sum(1 for x in out if x[0].isalnum()) >= max_words:
            break
    return out


class Tokenizer:
    def __init__(self, vocab: List[str], hash_buckets: int = 2048, max_len: int = 48, clean: bool = False):
        self.clean = clean
        self.vocab = vocab
        self.index = {w: i for i, w in enumerate(vocab)}
        self.hash_buckets = hash_buckets
        self.max_len = max_len

    @property
    def size(self) -> int:
        return len(self.vocab) + self.hash_buckets

    @staticmethod
    def words(text: str) -> List[str]:
        return WORD_RE.findall((text or "").lower())

    def toks(self, text: str) -> List[str]:
        w = self.words(text)
        return clean_words(w) if self.clean else w

    @classmethod
    def build(cls, captions: Iterable[str], max_vocab: int = 8000, min_count: int = 2, clean: bool = False,
              **kw) -> "Tokenizer":
        c = Counter()
        for t in captions:
            w = cls.words(t)
            c.update(clean_words(w) if clean else w)
        vocab = SPECIAL + [w for w, n in c.most_common(max_vocab) if n >= min_count]
        return cls(vocab, clean=clean, **kw)

    def encode(self, text: str) -> Tuple[List[int], List[int]]:
        ids = [BOS]
        for w in self.toks(text)[: self.max_len - 1]:
            i = self.index.get(w)
            if i is None:
                i = len(self.vocab) + zlib.crc32(w.encode()) % self.hash_buckets
            ids.append(i)
        mask = [1] * len(ids) + [0] * (self.max_len - len(ids))
        return ids + [PAD] * (self.max_len - len(ids)), mask

    def batch(self, texts: List[str]):
        enc = [self.encode(t) for t in texts]
        return (torch.tensor([e[0] for e in enc], dtype=torch.long),
                torch.tensor([e[1] for e in enc], dtype=torch.bool))

    def known_fraction(self, text: str) -> float:
        w = self.toks(text)
        return sum(1 for x in w if x in self.index) / max(1, len(w))

    def to_json(self) -> Dict:
        return {"vocab": self.vocab, "hash_buckets": self.hash_buckets, "max_len": self.max_len, "clean": self.clean}

    @classmethod
    def from_json(cls, d: Dict) -> "Tokenizer":
        return cls(d["vocab"], d["hash_buckets"], d["max_len"], d.get("clean", False))

    def save(self, path):
        json.dump(self.to_json(), open(path, "w"))

    @classmethod
    def load(cls, path):
        return cls.from_json(json.load(open(path)))


class TextEncoder(nn.Module):
    def __init__(self, vocab_size: int, dim: int = 256, layers: int = 4, heads: int = 4, max_len: int = 48):
        super().__init__()
        self.config = {"vocab_size": vocab_size, "dim": dim, "layers": layers, "heads": heads, "max_len": max_len}
        self.tok = nn.Embedding(vocab_size, dim)
        self.pos = nn.Parameter(torch.zeros(1, max_len, dim))
        nn.init.normal_(self.pos, std=0.02)
        layer = nn.TransformerEncoderLayer(dim, heads, 4 * dim, dropout=0.0, activation="gelu", batch_first=True,
                                           norm_first=True)
        self.tf = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.out = nn.LayerNorm(dim)

    def forward(self, ids, mask):
        x = self.tok(ids) + self.pos[:, : ids.shape[1]]
        x = self.tf(x, src_key_padding_mask=~mask)
        return self.out(x)
