"""The two rapidfuzz functions the parser uses, in plain Python, for the web page. Same scores as rapidfuzz."""
import sys, types
from functools import lru_cache
def lcs(a, b):
    """Length of the longest common subsequence, with one bit per letter of a."""
    m = {}
    for i, c in enumerate(a): m[c] = m.get(c, 0) | 1 << i
    full = (1 << len(a)) - 1; s = full
    for c in b: u = s & m.get(c, 0); s = ((s + u) | (s - u)) & full
    return len(a) - s.bit_count()
def ratio(a, b, **k): n = len(a) + len(b); return 100.0 if not n else 200.0 * lcs(a, b) / n
@lru_cache(20000)
def _best(q, choices, cut):
    out = []
    for i, c in enumerate(choices):
        n = len(q) + len(c)
        if 200 * min(len(q), len(c)) >= cut * n and (r := 200.0 * lcs(q, c) / n) >= cut: out.append((c, r, i))
    return sorted(out, key=lambda x: (-x[1], x[2]))
_t = {}
def _tuple(l):  # the lists of names never change, so each is made a tuple once
    return _t.setdefault(id(l), (l, tuple(l)))[1]
def extract(q, choices, scorer=None, limit=5, score_cutoff=0): return _best(q, _tuple(choices), score_cutoff)[:limit]
def extractOne(q, choices, scorer=None, score_cutoff=0): return next(iter(_best(q, _tuple(choices), score_cutoff)), None)
def install():
    m = types.ModuleType("rapidfuzz"); m.fuzz = types.SimpleNamespace(ratio=ratio); m.process = types.SimpleNamespace(extract=extract, extractOne=extractOne); sys.modules["rapidfuzz"] = m
