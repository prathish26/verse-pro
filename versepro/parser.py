"""Finds Bible references in live speech text."""
import re
from dataclasses import dataclass, field
from rapidfuzz import fuzz, process
from .books import CODES, NAMES, EXTRA, NUMBERED
from .numbers import build, RAW
from .phonetic import key
IDX = {c: i for i, c in enumerate(CODES)}
NUMS = build()
NUM_LONG = {s: [k for k in d if len(k) >= 7] for s, d in NUMS.items()}
def script(word):
    o = ord(word[0])
    return {0x0B80: "ta", 0x0D00: "ml", 0x0C00: "te", 0x0900: "hi"}.get(o & ~0x7F, "latin")
W = lambda s: {key(w) for w in s.split()}
CHAP = W("chapter chapters சாப்டர் சேப்டர் சாப்பிட்டர் சாப்ட்டர் சேப்ட்டர் அதிகாரம் அதிகாரத்தில் அதிகாரத்தின் அதிகாரத்திலே அதிகாரத்துல அதிகாரமும் adhigaram athikaram അധ്യായം അദ്ധ്യായം അധ്യായത്തിൽ അദ്ധ്യായത്തിൽ అధ్యాయం అధ్యాయము అధ్యాయంలో अध्याय ಅಧ್ಯಾಯ")
VERS = W("verse verses மசனம் மசனத்தை வசம் வசனமே வசனத்தைப் வசனத்தில வெர்ஸ் வெர்சஸ் வர்ஸ் வெர்ஸஸ் வேர்ஸ் வசனம் வசனத்தில் வசனத்தை வசனங்கள் வசனமும் வசனத்திலே வசனத்துல வசனங்களை vasanam vachanam വാക്യം വാക്യും വാക്യത്തിൽ വചനം വാക്യങ്ങൾ వచనం వచనము వచనంలో వాక్యం వచనాలు आयत वचन पद ವಚನ")
TO = W("to through till until டு முதல் வரை தொடங்கி வரைக்கும் மற்றும் and மற்றும் മുതൽ വരെ നുന്തി നుండి వరకు से तक")
FILL = W("the of in from is at book says say see read turn open let us gospel according epistle letter saint st number no psalm's "
         "புத்தகம் புத்தகத்தில் ஆம் ஆவது ம் ஆம் வது வாசிப்போம் பார்ப்போம் சுவிசேஷம் சுவிசேஷத்தில் நிருபம் நிருபத்தில் எழுதின எழுதிய பவுல் "
         "ആം ാം മത് പുസ്തകം സുവിശേഷം ലേഖനം వ గ్రంథం గ్రంథము సువార్త పత్రిక అధ్యాయం के की का में पुस्तक अपने அந்த இந்த நம்ம th st nd rd லே யில் ல்") - {""}
NEXT = W("next அடுத்த அடுத்து நெக்ஸ்ட் അടുത്ത తరువాత తర్వాత తదుపరి अगला अगली")
PREV = W("previous முந்தின முந்தைய முன் பிரீவியஸ் മുമ്പത്തെ മുൻപത്തെ മുൻ మునుపటి మునుపు ముందు पिछला पिछली")
AMBIG = {"JOB", "ACT", "MAR", "NUM", "JAM", "JUD", "KI", "AMO", "MIC", "JOH", "JO", "LUK", "PE", "TIT"}
ALIAS = {}  # key of joined words -> book code (or numbered stem)
def _add(text, code):
    k = key(re.sub(r"\s+", "", text))
    if len(k) < 3: return
    if k in ALIAS and ALIAS[k] != code and ALIAS[k] not in ("JOH",): return
    ALIAS.setdefault(k, code)
for _i, _c in enumerate(CODES):
    for _l in NAMES:
        n = NAMES[_l][_i]; m = re.match(r"([123]) (.*)", n)
        if m: _add(m[2], "JO" if _c.endswith("JO") else _c[1:])
        else: _add(n, _c)
for _c, _s in EXTRA.items():
    for _w in _s.split("|"): _add(_w, _c)
ALIAS_LONG = [k for k in ALIAS if len(k) >= 6]
TOK = re.compile(r"\d+|[^\W\d_]+(?:[\u0900-\u0D7F\u200c\u200d]*[^\W\d_]*)*|[:\-–]")

@dataclass
class Tok:
    text: str; key: str; start: int; end: int; num: int = 0; digits: bool = False
@dataclass
class Ref:
    book: int; chapter: int; verse: int = 0; end_verse: int = 0
    confidence: float = 0.0; start: int = 0; end: int = 0; text: str = ""; kind: str = "ref"; also: tuple = (); follow: str = ""  # follow: no book was named; "c" chapter and verse, "v" verse only
    @property
    def id(self): return (self.kind, self.book, self.chapter, self.verse, self.end_verse)

JOINED = re.compile(r"(?<=ா)\s?ம(?=திகார)")
JOINED_ML = re.compile(r"(?<=ാ)\s?മ(?=ധ്യായ|ദ്ധ്യായ)")
def tidy(text):
    """Opens up joined words: மூன்றாமதிகாரம் = மூன்றாம் அதிகாரம்."""
    return JOINED_ML.sub("ം അ", JOINED.sub("ம் அ", text))
def tokenize(text):
    return [Tok(m[0], m[0] if not m[0][0].isalnum() else key(m[0]), m.start(), m.end()) for m in TOK.finditer(text)]
def number_at(t, i):
    """(value, next index, sure) for a spoken or written number at token i."""
    if i >= len(t): return None
    if t[i].text.isdigit(): return int(t[i].text), i + 1, True
    if not t[i].key: return None
    sc = script(t[i].text); num = NUMS[sc]; best = None
    for n in (5, 4, 3, 2, 1):
        ws = t[i:i + n]
        if len(ws) < n or any(w.text.isdigit() or not w.key or not w.text[0].isalnum() for w in ws): continue
        j = key("".join(w.text for w in ws))
        raw = "".join(w.text for w in ws)
        if raw in RAW: best = RAW[raw], i + n, True; break
        if j in num: best = num[j], i + n, True; break
    for n in (3, 2, 1):  # misheard long number words
        ws = t[i:i + n]
        if best and n <= best[1] - i: break
        if len(ws) < n or any(w.text.isdigit() or not w.key for w in ws) or all(w.key in num for w in ws): continue
        if any(w.key in CHAP | VERS | FILL | TO for w in ws): continue
        j = key("".join(w.text for w in ws))
        if len(j) < 8: continue
        m = process.extract(j, NUM_LONG[sc], scorer=fuzz.ratio, limit=4, score_cutoff=90)
        if m and len({num[x[0]] for x in m if x[1] >= m[0][1] - 2}) == 1: return num[m[0][0]], i + n, False
    if best and OPEN.search(t[best[1] - 1].text): return best[0], best[1], None  # "forty-…": the rest was not understood
    return best
OPEN = re.compile(r"(பத்தி|பத்து|ற்றி|ற்று|த்தி|ത്തി|റ്റി)$")
def book_at(t, i):
    """(stem, next index, score) for a book name at token i."""
    for n in (4, 3, 2, 1):
        ws = t[i:i + n]
        if len(ws) < n or any(w.text.isdigit() or not w.text[0].isalnum() for w in ws): continue
        j = key("".join(w.text for w in ws))
        if n > 1 and ws[-1].key in NUMS[script(ws[-1].text)] and key("".join(w.text for w in ws[:-1])) in ALIAS: continue
        if j in ALIAS: return ALIAS[j], i + n, 1.0
        if len(j) >= 6 and j[-1] in "iue" and j[:-1] in ALIAS: return ALIAS[j[:-1]], i + n, .95
    for n in (2, 1):
        ws = t[i:i + n]
        if len(ws) < n or any(w.text.isdigit() or not w.text[0].isalnum() for w in ws): continue
        j = key("".join(w.text for w in ws))
        if len(j) < 6 or any(j in d for d in NUMS.values()) or (n == 2 and (ws[0].key in FILL or ws[1].key in FILL | CHAP | VERS or number_at(t, i + 1))): continue
        m = process.extractOne(j, ALIAS_LONG, scorer=fuzz.ratio, score_cutoff=84 if len(j) > 7 else 90)
        if m and abs(len(m[0]) - len(j)) <= 2: return ALIAS[m[0]], i + n, m[1] / 100
    return None

class Parser:
    def __init__(self, verse_count):
        """verse_count: {(book, chapter): number of verses}"""
        self.vc = verse_count
        self.chapters = {}
        for b, c in verse_count: self.chapters[b] = max(self.chapters.get(b, 0), c)
    def ok(self, b, c, v=0): return (b, c) in self.vc and 0 <= v <= self.vc[(b, c)]
    def parse(self, text, context=None):
        """context: (book, chapter, verse) now on screen, for 'verse 8' and 'next verse'."""
        text = tidy(text); t = tokenize(text); out = []; i = 0; ctx = context
        while i < len(t):
            r = self._ref(t, i) 
            if not r and ctx and (r := self._follow(t, i, ctx)): r[0].follow = "c" if r[0].confidence < .88 else "v"
            if r and r[0].kind == "lost":  # a book and a verse, but no chapter: only good when that book is already on the screen
                r = (Ref(ctx[0], ctx[1], r[0].verse, 0, .88, r[0].start, r[0].end, follow="v"), r[1]) if ctx and ctx[0] == r[0].book and self.ok(*ctx[:2], r[0].verse) else r
                if r[0].kind == "lost": i = r[1]; continue
            if r:
                ref, i = r; ref.text = text[ref.start:ref.end]; out.append(ref)
                if ref.kind == "ref": ctx = (ref.book, ref.chapter, ref.verse or 1)
            else: i += 1
        return out
    def _ref(self, t, i):
        num = None; j = i
        n = number_at(t, i)
        if n and 1 <= n[0] <= 3 and book_at(t, self._skip(t, n[1], 1)):  # "1 corinthians"
            k = self._skip(t, n[1], 1); b = book_at(t, k)
            if b[0] == "JOH": b = ("JO",)
            if b[0] in NUMBERED and n[0] <= NUMBERED[b[0]]: num, j = n[0], k
        b = book_at(t, j)
        if not b: return None
        stem, j, conf = b
        if num and stem == "JOH": stem = "JO"
        if stem in NUMBERED and num is None:
            if stem == "JO": stem = "JOH"
            else:  # "samuel first book" or "corinthians 1 13 4"
                n = number_at(t, self._skip(t, j, 2))
                if not n or not 1 <= n[0] <= NUMBERED[stem]: return None
                nxt = self._skip(t, n[1], 2)
                if nxt < len(t) and t[nxt].key in CHAP | {":"}: return None
                if not number_at(t, nxt): return None
                num, j, conf = n[0], n[1], conf * .9
        elif stem == "JOH":  # "யோவான் முதலாம் நிருபம் 4"
            n = number_at(t, j)
            if n and n[0] <= 3 and n[1] < len(t) and t[n[1]].key in W("நிருபம் நிருபத்தில் epistle letter"): stem, num, j = "JO", n[0], n[1] + 1
        code = f"{num}{stem}" if stem in NUMBERED else stem
        book = IDX[code]
        # chapter
        if self.chapters[book] == 1 and j < len(t) and t[j].key in VERS: j += 1  # "Jude verse 24"
        k, strayed, chap_word = self._walk(t, j, CHAP)
        n = number_at(t, k)
        if not n: return None
        if k < len(t) and strayed and stem in AMBIG and not chap_word: return None
        c, k2, sure = n; v = ev = 0; conf *= (1 if sure else .6 if sure is None and t[k2 - 1].text != 'பத்து' else .9 if sure is False else 1) * (1 - .12 * strayed)
        digits = t[k].text
        one = self.chapters[book] == 1
        if not self.ok(book, c):  # "John 316" means 3:16
            cand = [(int(digits[:x]), int(digits[x:])) for x in range(1, len(digits)) if digits.isdigit() and digits[x] != "0" and self.ok(book, int(digits[:x]), int(digits[x:]))] if digits.isdigit() else []
            if one and 1 <= c <= self.vc[(book, 1)]: return Ref(book, 1, c, 0, conf * .95, t[i].start, t[k2 - 1].end), k2
            if not cand: return None
            c, v = cand[0]; conf *= .85 if len(cand) == 1 else .6
            return Ref(book, c, v, 0, conf, t[i].start, t[k2 - 1].end, also=tuple(cand[1:])), k2  # 221 can be 2:21 or 22:1
        end = k2; saw_chap = chap_word
        m = k2
        while m < len(t) and m < k2 + 3 and (t[m].key in FILL or t[m].key in CHAP or t[m].text in ":-"):
            saw_chap |= t[m].key in CHAP; m += 1
            if t[m - 1].key in CHAP: end = m
        if m < len(t) and t[m].key in VERS and not number_at(t, m + 1) and not saw_chap and one:
            return Ref(book, 1, c, 0, conf, t[i].start, t[m].end), m + 1
        if m < len(t) and t[m].key in VERS and chap_word and not one and t[m].text[0] > "z" and not number_at(t, self._skip(t, m + 1, 2)): return None  # "யோவான் … அதிகாரம் 16 ஆம் வசனம்": the number of the chapter was not heard
        if m < len(t) and t[m].key in VERS and not saw_chap and not number_at(t, self._skip(t, m + 1, 2)): return Ref(book, 0, c, kind="lost", start=t[i].start, end=t[m].end), m + 1
        vk, vs, vword = self._walk(t, m, VERS)
        n = number_at(t, vk)
        # An English/other number right after with words between is not trusted unless "verse" was said
        if n and (vs == 0 or vword) and self.ok(book, c, n[0]) and n[0] > 0 and not self._starts_book(t, vk):
            v, end = n[0], n[1]; conf *= 1 if n[2] or t[n[1] - 1].text == 'பத்து' else .6 if n[2] is None else .9
            e = self._range(t, end, book, c, v)
            if e: ev, end = e
            while end < len(t) and (t[end].key in VERS or (t[end].key in FILL and end + 1 < len(t) and t[end + 1].key in VERS)): end += 1
        if not v and not saw_chap and stem in AMBIG: conf *= .75
        split = tuple((int(digits[:x]), int(digits[x:])) for x in range(1, len(digits)) if digits[x] != "0" and self.ok(book, int(digits[:x]), int(digits[x:]))) if digits.isdigit() and not v and not saw_chap else ()
        return Ref(book, c, v, ev, round(min(conf, 1), 3), t[i].start, t[end - 1].end, also=split), end  # "Genesis 21" can be "Genesis two, one"
    def _starts_book(self, t, k):  # "psalm 23 1 john 4"
        n = number_at(t, k)
        if not (n and n[0] <= 3): return False
        b = book_at(t, n[1])
        return bool(b and (b[0] in NUMBERED or b[0] == "JOH") and number_at(t, self._walk(t, b[1], CHAP)[0]))
    def _range(self, t, k, b, c, v):
        m = k; joined = False
        while m < len(t) and m < k + 5 and (t[m].key in TO or t[m].key in VERS or t[m].key in FILL or t[m].text in "-–"):
            joined |= t[m].key in TO or t[m].text in "-–"; m += 1
        n = number_at(t, m)
        if joined and n and v < n[0] and self.ok(b, c, n[0]) and not self._starts_book(t, m):
            e = n[1]
            while e < len(t) and (t[e].key in VERS or t[e].key in TO): e += 1
            return n[0], e
    def _skip(self, t, k, most):
        m = k
        while m < len(t) and m < k + most and t[m].key in FILL: m += 1
        return m
    def _walk(self, t, k, want):
        """Step over filler words (and at most one unknown word) to the next number."""
        stray = 0; word = False; m = k
        while m < len(t) and m < k + 5:
            if t[m].key in want: word = True
            elif number_at(t, m): break
            elif t[m].key in FILL or t[m].text in ":,-": pass
            else:
                stray += 1
                if stray > 1 or book_at(t, m): return len(t), stray, word
            m += 1
        return m, stray, word
    def _follow(self, t, i, ctx):
        b, c, v = ctx; k = t[i].key
        if k in NEXT | PREV and i + 1 < len(t):
            d = 1 if k in NEXT else -1
            if t[i + 1].key in VERS: return Ref(b, c, v + d, 0, .9, t[i].start, t[i + 1].end, kind="next" if d > 0 else "prev"), i + 2
            if t[i + 1].key in CHAP and self.ok(b, c + d): return Ref(b, c + d, 0, 0, .85, t[i].start, t[i + 1].end), i + 2
        if k in VERS:
            n = number_at(t, i + 1)
            if n and n[0] and self.ok(b, c, n[0]):
                e = self._range(t, n[1], b, c, n[0])
                return Ref(b, c, n[0], e[0] if e else 0, .88, t[i].start, t[(e[1] if e else n[1]) - 1].end), e[1] if e else n[1]
        if k in CHAP:
            n = number_at(t, i + 1)
            if n and self.ok(b, n[0]) and n[0]: return self._chap(t, i, n[0], n[1], b)
        n = number_at(t, i)
        if n and n[0]:
            m = self._skip(t, n[1], 2)
            if m < len(t) and t[m].key in CHAP and self.ok(b, n[0]): return self._chap(t, i, n[0], m + 1, b)
            e = self._range(t, n[1], b, c, n[0])
            if e and t[e[1] - 1].key in VERS and self.ok(b, c, n[0]): return Ref(b, c, n[0], e[0], .88, t[i].start, t[e[1] - 1].end), e[1]
            if m < len(t) and t[m].key in VERS and self.ok(b, c, n[0]): return Ref(b, c, n[0], 0, .88, t[i].start, t[m].end), m + 1
        return None
    def _chap(self, t, i, c, k, b):
        vk, vs, word = self._walk(t, k, VERS); n = number_at(t, vk); v = 0; end = k
        if n and (word or vs == 0) and n[0] and self.ok(b, c, n[0]) and not self._starts_book(t, vk): v, end = n[0], n[1]
        return Ref(b, c, v, 0, .82, t[i].start, t[end - 1].end), end
