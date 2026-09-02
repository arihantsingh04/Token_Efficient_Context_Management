"""Tiny BM25 index over code identifiers.

Dense embeddings capture meaning; this captures *names*. When a task says
"fix build_index" or "the FAISS search", an exact identifier match should win.
Identifiers are split on snake_case / camelCase so "buildIndex", "build_index"
and "build index" all match.
"""
import math
import re
from collections import Counter

_SPLIT = re.compile(r"[^A-Za-z0-9]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def tokenize(text):
    tokens = []
    for raw in _SPLIT.split(text):
        if not raw:
            continue
        for part in _CAMEL.split(raw):
            for sub in part.split("_"):
                sub = sub.lower()
                if len(sub) > 1:
                    tokens.append(sub)
    return tokens


class BM25Index:
    def __init__(self, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.reset()

    def reset(self):
        self.doc_ids = []
        self.doc_tfs = []
        self.doc_lens = []
        self.df = Counter()
        self.avg_len = 0.0

    def add(self, doc_id, text):
        toks = tokenize(text)
        tf = Counter(toks)
        self.doc_ids.append(doc_id)
        self.doc_tfs.append(tf)
        self.doc_lens.append(len(toks))
        for t in tf:
            self.df[t] += 1
        self.avg_len = sum(self.doc_lens) / len(self.doc_lens)

    def search(self, query, top_k=10):
        """Return [(doc_id, score)] with scores normalised to 0..1."""
        if not self.doc_ids:
            return []
        q = tokenize(query)
        n = len(self.doc_ids)
        scores = []
        for i, tf in enumerate(self.doc_tfs):
            s = 0.0
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                denom = tf[t] + self.k1 * (1 - self.b + self.b * self.doc_lens[i] / max(self.avg_len, 1))
                s += idf * tf[t] * (self.k1 + 1) / denom
            if s > 0:
                scores.append((self.doc_ids[i], s))
        scores.sort(key=lambda x: -x[1])
        top = scores[:top_k]
        if not top:
            return []
        mx = top[0][1]
        return [(d, s / mx) for d, s in top]

    def to_dict(self):
        return {"doc_ids": self.doc_ids, "doc_tfs": [dict(t) for t in self.doc_tfs],
                "doc_lens": self.doc_lens, "df": dict(self.df), "avg_len": self.avg_len}

    @classmethod
    def from_dict(cls, d):
        idx = cls()
        idx.doc_ids = d["doc_ids"]
        idx.doc_tfs = [Counter(t) for t in d["doc_tfs"]]
        idx.doc_lens = d["doc_lens"]
        idx.df = Counter(d["df"])
        idx.avg_len = d["avg_len"]
        return idx
