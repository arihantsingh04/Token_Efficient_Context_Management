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
        self._total_len = 0
        self._postings = None  # term -> [doc index]; built lazily, dropped on add

    def add(self, doc_id, text):
        toks = tokenize(text)
        tf = Counter(toks)
        self.doc_ids.append(doc_id)
        self.doc_tfs.append(tf)
        self.doc_lens.append(len(toks))
        for t in tf:
            self.df[t] += 1
        # Running total keeps add() O(len(text)); re-summing every length made
        # indexing quadratic in the number of symbols.
        self._total_len += len(toks)
        self.avg_len = self._total_len / len(self.doc_lens)
        self._postings = None

    def _build_postings(self):
        self._postings = {}
        for i, tf in enumerate(self.doc_tfs):
            for t in tf:
                self._postings.setdefault(t, []).append(i)

    def search(self, query, top_k=10):
        """Return [(doc_id, score)] with scores normalised to 0..1.

        Scores only the documents that contain a query term (inverted index)
        instead of every document, so latency follows the posting lists, not
        the repository size."""
        if not self.doc_ids:
            return []
        if self._postings is None:
            self._build_postings()
        q = tokenize(query)
        n = len(self.doc_ids)
        acc = {}
        for t in q:
            postings = self._postings.get(t)
            if not postings:
                continue
            idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
            for i in postings:
                tf = self.doc_tfs[i][t]
                denom = tf + self.k1 * (1 - self.b + self.b * self.doc_lens[i] / max(self.avg_len, 1))
                acc[i] = acc.get(i, 0.0) + idf * tf * (self.k1 + 1) / denom
        scores = sorted(((s, i) for i, s in acc.items() if s > 0), key=lambda x: (-x[0], x[1]))
        top = [(self.doc_ids[i], s) for s, i in scores[:top_k]]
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
        idx._total_len = sum(idx.doc_lens)
        return idx
