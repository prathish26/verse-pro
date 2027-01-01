"""Strict checking on top of the Verse Pro reference finder.

The finder is helpful by nature: it reads "Mark 22:7" as Mark 2:2 and drops a verse that does not exist.
On a church wall that is wrong, so here the same words are also read by a finder that believes every number. What was really
said is then compared with the verse counts of the Bible. Nothing is ever replaced silently."""
import json, re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from versepro.books import NAMES
from versepro import parser as rules
from versepro.parser import Parser, tidy

COUNTS = {(b, c + 1): n for b, chapters in enumerate(json.loads((Path(__file__).parent / "versification.json").read_text())) for c, n in enumerate(chapters)}
PSALMS = 18

class Remembered:
    """Live words are checked many times a second while a sentence grows; each word is compared with the long name lists only once."""
    def __init__(self, real): self.real = real; self.lists = {}; self._all = lru_cache(50000)(self._all); self._one = lru_cache(50000)(self._one)
    def _all(self, q, key, limit, cut, how): return self.real.extract(q, self.lists[key], scorer=how, limit=limit, score_cutoff=cut)
    def _one(self, q, key, cut, how): return self.real.extractOne(q, self.lists[key], scorer=how, score_cutoff=cut)
    def extract(self, q, l, scorer, limit, score_cutoff): self.lists.setdefault(id(l), l); return self._all(q, id(l), limit, score_cutoff, scorer)
    def extractOne(self, q, l, scorer, score_cutoff): self.lists.setdefault(id(l), l); return self._one(q, id(l), score_cutoff, scorer)
rules.process = Remembered(rules.process)

class Loose(Parser):
    """Accepts numbers that are too high, so that they can be reported."""
    def ok(self, b, c, v=0):
        if self.chapters[b] == 1: return c == 1 and 0 <= v <= 999
        return 1 <= c <= (199 if b == PSALMS else 99) and 0 <= v <= 999

@dataclass
class Hit:
    kind: str                      # ref, next, prev
    book: int = 0
    chapter: int = 0
    verse: int = 0
    end_verse: int = 0
    state: str = "ok"              # ok, chapter (no verse named yet), invalid
    reason: str = ""
    match: float = 0.0             # how well the words fit a reference, 0 to 1
    said: str = ""
    start: int = 0
    end: int = 0
    correction: bool = False       # the preacher corrected something said just before
    maybe: tuple = ()              # what it may have meant; only ever a question to the operator
    @property
    def ref(self): return (self.book, self.chapter, self.verse, self.end_verse)
    @property
    def id(self): return (self.kind, *self.ref, self.state)

SORRY = re.compile(r"\b(?:sorry|correction|i mean|rather|excuse me|no|not)\b|மன்னிக்க|மன்னிச்சு|சாரி|ஸாரி|திருத்தம்|இல்லை?(?=[\s,.]|$)|அல்ல", re.I)
NOT_BEFORE = re.compile(r"\bnot\s*(?:in\s+|the\s+)?$", re.I)
NOT_AFTER = re.compile(r"^[\s,]*(?:இல்லை?|அல்ல)(?=[\s,.]|$)")
BARE = re.compile(r"(?<![\d:])(\d{1,3})\s?[:.]\s?(\d{1,3})(?![\d:])")
COUNTING = re.compile(r"^\d+\s+(?:verses|chapters)$|^\d+\s*(?:வசனங்கள்|அதிகாரங்கள்)", re.I)   # "we have 12 verses"

def label(ref, lang="en"):
    b, c, v, e = (*ref, 0, 0)[:4]
    name = "Psalm" if lang == "en" and b == PSALMS else NAMES[lang][b]
    return f"{name} {c}" + (f":{v}" if v else "") + (f"–{e}" if e > v else "")

def check(b, c, v):
    """Why this reference does not exist, or an empty text."""
    chapters = sum(1 for x in COUNTS if x[0] == b)
    name = label((b, 1)).rsplit(" ", 1)[0]
    if (b, c) not in COUNTS: return f"{name} has only {chapters} chapter{'s' if chapters > 1 else ''}"
    if v > COUNTS[(b, c)]: return f"{name} {c} has only {COUNTS[(b, c)]} verses"
    return ""

def step(ref, d):
    """The verse before or after, across chapters but inside the book."""
    b, c, v, e = (*ref, 0)[:4]
    v = (max(v, e) if d > 0 else v) + d
    if v < 1: return (b, c - 1, COUNTS[(b, c - 1)], 0) if c > 1 else None
    if v > COUNTS[(b, c)]: return (b, c + 1, 1, 0) if (b, c + 1) in COUNTS else None
    return b, c, v, 0

class Finder:
    def __init__(self): self.strict, self.loose = Parser(COUNTS), Loose(COUNTS)
    def find(self, text, context=None):
        """context: (book, chapter, verse) spoken of last, for "verse 8" and "next verse"."""
        text = tidy(text); ctx = tuple(context[:3]) if context else None
        if ctx and not ctx[2]: ctx = (*ctx[:2], 1)
        sure = [r for r in self.strict.parse(text, ctx) if r.kind == "ref"]; out = []
        for r in self.loose.parse(text, ctx):
            h = Hit(r.kind, r.book, r.chapter, r.verse, r.end_verse, match=r.confidence, said=r.text, start=r.start, end=r.end)
            if r.kind == "ref":
                if COUNTING.search(r.text): continue
                s = next((x for x in sure if x.start < r.end and r.start < x.end), None)
                split = str(r.chapter) not in re.findall(r"\d+", r.text) and re.search(r"\d{3,}", r.text)  # "John 316"
                why = check(r.book, r.chapter, r.verse)
                if (split or not why) and s and not check(s.book, s.chapter, s.verse):
                    if split or (s.book, s.chapter, s.verse) == (r.book, r.chapter, r.verse):
                        h.book, h.chapter, h.verse, h.end_verse, h.match, h.end, h.said = s.book, s.chapter, s.verse, s.end_verse, s.confidence, s.end, s.text
                    why = ""
                if why:
                    h.state, h.reason = "invalid", why
                    if s and s.verse and (s.chapter, s.verse) != (r.chapter, r.verse): h.maybe = (s.book, s.chapter, s.verse, 0)
                elif h.end_verse and check(h.book, h.chapter, h.end_verse): h.end_verse = 0
                if h.state == "ok" and not h.verse: h.state = "chapter"
            out.append(h)
        self._bare(text, out, ctx)
        out.sort(key=lambda h: h.start); keep = []; last = 0; taken_back = False
        for i, h in enumerate(out):
            h.correction = taken_back or bool(SORRY.search(text[last:h.start])); last = h.end; taken_back = False
            if NOT_BEFORE.search(text[:h.start]) or NOT_AFTER.search(text[h.end:]): taken_back = True; continue   # "not verse 16" is never shown
            keep.append(h)
        return keep
    def _bare(self, text, out, ctx):
        """ "John 3:16, sorry, 3:17": numbers without a book count only right after a correction. """
        for m in BARE.finditer(text):
            if any(h.start < m.end() and m.start() < h.end for h in out): continue
            before = [h for h in out if h.end <= m.start() and h.kind == "ref"]; prev = max(before, key=lambda h: h.end, default=None)
            b = prev.book if prev else ctx[0] if ctx else None
            if b is None or not SORRY.search(text[prev.end if prev else 0:m.start()]): continue
            c, v = int(m[1]), int(m[2]); why = check(b, c, v)
            out.append(Hit("ref", b, c, v, 0, "invalid" if why or not v else "ok", why, .9 if prev else .6, m[0], m.start(), m.end()))
    def typed(self, text, context=None):
        """A reference typed by the operator."""
        h = [x for x in self.find(text, context) if x.kind == "ref"]
        return h[0] if h else None
