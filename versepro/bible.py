import math, sqlite3, re
from collections import defaultdict
from pathlib import Path
from .books import NAMES, CODES
from .phonetic import key
DB = Path(__file__).parents[1] / "data/bible.sqlite"
class Bible:
    def __init__(self, path=DB):
        db = sqlite3.connect(path)
        self.versions = [dict(zip(("id", "lang", "short", "title", "credit"), r)) for r in db.execute("select id,lang,short,title,credit from version")]
        self.by_id = {v["id"]: v for v in self.versions}
        self.v = defaultdict(dict)
        for ver, b, c, v, v2, t in db.execute("select ver,b,c,v,v2,t from verse"): self.v[ver][(b, c, v)] = (v2, t)
        self.counts = {}
        for b, c, v in self.v["eng-kjv2006"]: self.counts[(b, c)] = max(self.counts.get((b, c), 0), v)
    def verse(self, ver, b, c, v):
        """(first verse, last verse, text); some versions join verses, so look back for the joined one."""
        d = self.v[ver]
        for k in range(v, max(v - 6, 0), -1):
            r = d.get((b, c, k))
            if r: return (k, max(r[0], k), r[1]) if k == v or r[0] >= v else None
    def passage(self, ver, b, c, v, e=0):
        out, n, last = [], v, v
        while n <= max(e, v):
            r = self.verse(ver, b, c, n)
            if r: out.append(r[2]); last = max(last, r[1]); n = max(r[1], n)
            n += 1
        lang = self.by_id[ver]["lang"]
        return {"ref": self.label(lang, b, c, v, last), "text": " ".join(out), "lang": lang, "version": self.by_id[ver]["short"], "credit": self.by_id[ver]["credit"]}
    def label(self, lang, b, c, v, e=0):
        name = "Psalm" if lang == "en" and b == 18 else NAMES[lang][b]
        return f"{name} {c}:{v}" + (f"-{e}" if e > v else "")
    def step(self, b, c, v, d):
        v += d
        if v < 1:
            if c > 1: return b, c - 1, self.counts[(b, c - 1)]
            return b, c, 1
        if v > self.counts[(b, c)]: return (b, c + 1, 1) if (b, c + 1) in self.counts else (b, c, v - d)
        return b, c, v
STEM = 5
def stems(text):
    return [k[:STEM] for w in re.findall(r"[^\W\d_]+(?:[\u0900-\u0D7F]*)", text) if len(k := key(w)) >= 3]
class QuoteFinder:
    """Suggests the verse being quoted, from rare words shared with the last few seconds of speech."""
    def __init__(self, bible, versions):
        for _ in self.build(bible, versions): pass
    def build(self, bible, versions):
        """Yields now and then, so a page can do other work in between."""
        import numpy as np  # only here, so that the page opens without waiting for it
        self.index = {}
        for ver in versions:
            refs, post, size = [], defaultdict(list), []
            for i, (r, (_, t)) in enumerate(bible.v[ver].items()):
                u = set(stems(t)); refs.append(r); size.append(max(len(u), 6))
                for s in u: post[s].append(i)
                if i % 150 == 149: yield
            n = len(refs); self.index[ver] = (refs, {s: (np.array(p, np.int32), math.log(n / len(p))) for s, p in post.items() if len(p) < n / 12}, np.array(size, np.float32))
            yield
    def find(self, text, ver, need=4):
        import numpy as np
        refs, post, size = self.index[ver]
        words = list(dict.fromkeys(stems(text)[-30:]))
        score = np.zeros(len(refs), np.float32); hits = np.zeros(len(refs), np.int16); total = 0
        for w in words:
            if w in post: p, idf = post[w]; score[p] += idf; hits[p] += 1; total += idf
        if not total: return None
        rank = score * np.minimum(1, hits / (size * .45)) ** .5
        o = np.argsort(-rank)[:3]; a, b = o[0], o[1]
        if hits[a] < need or score[a] / total < .5 or score[a] < 17: return None
        conf = min(.99, score[a] / total * .7 + min(hits[a] / size[a], 1) * .4)
        same = [refs[x] for x in o if rank[x] > rank[a] * .93]  # identical wording elsewhere in the Bible
        return {"ref": refs[a], "confidence": round(float(conf), 2), "also": same[1:]}
