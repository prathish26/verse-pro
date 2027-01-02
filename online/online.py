"""Verse Pro inside a web page: the rules of the PC program (versepro/server.py) without its server, microphone and network parts."""
import asyncio, gzip, importlib.util, json, re, sys, types
from collections import defaultdict
import fuzzy; fuzzy.install()
post = None  # set by worker.js: post(json text, for every screen?)
class Listener:
    """The browser does the listening; this only tells the page to start or stop."""
    def __init__(self, text, level, status, langs): self.langs = langs; self.run = False
    def start(self, device=None, channel=0): self.run = True; post(json.dumps({"listen": self.langs[0]}), False)
    def stop(self): self.run = False; post(json.dumps({"listen": None}), False)
for n, d in {"sqlite3": {}, "aiohttp": {"web": None, "WSMsgType": None}, "versepro.connect": dict.fromkeys(("OBS", "VMix", "ProPresenter")), "versepro.listen": {"Listener": Listener, "devices": list}}.items():
    m = types.ModuleType(n); m.__dict__.update(d); sys.modules[n] = m
from versepro import bible as B, parser as PR, server as S
from versepro.books import NAMES
from versepro.parser import tidy
from flow import Flow
class Bible(B.Bible):
    def __init__(self, info):
        self.versions = info["versions"]; self.by_id = {v["id"]: v for v in self.versions}; self.v = defaultdict(dict)
        self.counts = {(b, c): n for b, c, n in info["counts"]}
    def load(self, ver, lines):
        d = {}
        for l in lines: b, c, v, v2, t = l.split("\t", 4); d[(int(b), int(c), int(v))] = (int(v2), t)
        self.v[ver] = d
    def own(self, text, name):
        """A Bible file of the user: the godlytalias JSON form, or lines like 'JHN 3:16 text' in the usual order of the 66 books."""
        out = []
        if text.lstrip("\ufeff \n\r")[:1] == "{":
            for b, bk in enumerate(json.loads(text.lstrip("\ufeff"))["Book"]):
                for c, ch in enumerate(bk["Chapter"]):
                    for v, x in enumerate(ch["Verse"]): out.append((b, c + 1, v + 1, v + 1, " ".join(x["Verse"].split())))
        else:
            seen = []
            for l in text.lstrip("\ufeff").splitlines():
                if m := re.match(r"(\S+) (\d+):(\d+)(?:-(\d+))?\S* (.*)", l):
                    if m[1] not in seen: seen.append(m[1])
                    out.append((seen.index(m[1]), int(m[2]), int(m[3]), int(m[4] or m[3]), " ".join(re.sub(r"[\[\]¶]", "", m[5]).split())))
        books = len({x[0] for x in out})
        if books not in (27, 39, 66) or len(out) < 5000: raise ValueError("This file is not a complete Bible text in a form Verse Pro can read.")
        if books == 27: out = [(x[0] + 39, *x[1:]) for x in out]
        s = "".join(x[4] for x in out[:300]); blocks = {"ta": 0xB80, "ml": 0xD00, "te": 0xC00, "hi": 0x900, "kn": 0xC80}
        lang = max(blocks, key=lambda k: sum(blocks[k] <= ord(ch) < blocks[k] + 128 for ch in s))
        if not any(blocks[lang] <= ord(ch) < blocks[lang] + 128 for ch in s): lang = "en"
        name = name.strip()[:40] or "My own Bible"; self.versions[:] = [v for v in self.versions if v["id"] != "own"] + [{"id": "own", "lang": lang, "short": name, "title": name, "credit": "Your own file. It stays in this browser."}]
        self.by_id = {v["id"]: v for v in self.versions}; self.v["own"] = {x[:3]: x[3:] for x in out}
class App(S.App):
    def finish(self, sid): post(json.dumps({"finish": sid}), False)
    def send(self, msg, everyone=False): post(json.dumps(msg, ensure_ascii=False), everyone)
    async def push(self): pass  # OBS and vMix are reached by the page itself
    def save(self): post(json.dumps({"save": self.s}, ensure_ascii=False), False)
    async def index_quotes(self):
        if "numpy" not in sys.modules and not importlib.util.find_spec("numpy"): return  # comes a little later
        want = [v for v in (self.s["primary"], self.s["secondary"]) if v]; self.want = want
        q = S.QuoteFinder.__new__(S.QuoteFinder)
        for _ in q.build(self.bible, want):
            await asyncio.sleep(0)
            if self.want is not want: return
        self.quote = q
app = bible = flow = None
def start(info, saved):
    global app, bible, flow
    bible = Bible(json.loads(info)); S.Bible = lambda: bible
    with open("/settings.json", "w", encoding="utf-8") as f: f.write(saved or "{}")
    app = App("/settings.json"); app.loop = asyncio.get_event_loop(); app.s["langs"] = app.s["langs"][:1]; flow = Flow(app)
    return json.dumps([v for v in (app.s["primary"], app.s["secondary"]) if v])
def load(ver, data): bible.load(ver, gzip.decompress(bytes(data)).decode("utf-8").split("\n"))
def own(text, name): bible.own(text, name)
def has(ver): return ver in bible.v
def first():
    a = app; post(json.dumps({"slide": a.slide(), "visible": a.visible, "look": a.look(), "settings": a.public(), "queue": a.queue, "history": list(a.history), "status": a.status, "versions": bible.versions}, ensure_ascii=False), True)
def quotes(): importlib.invalidate_caches(); asyncio.ensure_future(app.index_quotes())
async def command(text):
    m = json.loads(text)
    async def reply(x): post(json.dumps(x, ensure_ascii=False), False)
    try: await app.command(m, reply)
    except Exception as e: await reply({"error": f"{type(e).__name__}: {e}"})
FIX = [(r"\b(?:jur ?maya|j maya|jermaya|jeremaya)\b(?= \d)", "jeremiah"), (r"\b(?:versus|verses|worse)\b(?= \d)", "verse"), (r"(?<=\d) (?:was|were|worst|first)(?= \d)", " verse"), (r"\bsome(?= \d+ (?:verse|chapter|and verse))|(?<=\bto )some(?= \d)|\b(?:sam|salm|sum|palm)(?= \d)", "psalm"), (r"\b(first|second|1st|2nd|1|2) (?:koreans|corinthian|carinthians|korean)\b", r"\1 corinthians"), (r"\b(first|second|1st|2nd|1|2) (?:theologians|thessalonian)\b", r"\1 thessalonians")]
SAID = {"sex": "6", "six": "6", "to": "2", "too": "2", "two": "2", "for": "4", "four": "4", "ate": "8", "eight": "8", "tree": "3", "free": "3", "won": "1", "one": "1", "tan": "10", "ten": "10"}
BLOCKS = {"ta": "\u0b80-\u0bff", "ml": "\u0d00-\u0d7f", "te": "\u0c00-\u0c7f", "hi": "\u0900-\u097f", "kn": "\u0c80-\u0cff"}
def place(text): return [r for r in app.parser.parse(text, None) if r.kind == "ref" and not r.follow]
_W = {PR.key(re.sub(r"[\s123]", "", w)) for w in NAMES["ta"] + NAMES["en"] + [w for s in PR.EXTRA.values() for w in s.split("|") if "\u0b80" <= w[0] <= "\u0bff"]}  # names as said in Tamil or English
_A = {k: c for k, c in PR.ALIAS.items() if len(k) >= 4 and k in _W}; _L = {True: [k for k, c in _A.items() if c in PR.NUMBERED], False: [k for k, c in _A.items() if c not in PR.NUMBERED]}
def rescue(text, sure=True):
    """A misheard book name right before a chapter and a verse: 'உபதியா ஒன்றாம் அதிகாரம் மூன்றாம் வசனம்'. The sound decides which of the 66 books it was."""
    t = PR.tokenize(text); i = 1
    while i < len(t):
        n = PR.number_at(t, i)
        if not n: i += 1; continue
        k = app.parser._skip(t, n[1], 2); strong = k < len(t) and t[k].key in PR.CHAP; v = PR.number_at(t, app.parser._skip(t, k + 1, 2) if strong else n[1])
        if not v or not (strong or v[1] == len(t) or t[v[1]].key in PR.VERS): i = n[1]; continue
        best = []
        for w in range(1, 5):
            a = i - w
            if a < 0 or not t[a].key or t[a].text.isdigit() or t[a].key in PR.CHAP | PR.VERS: break
            if (b := PR.book_at(t, a)) and b[2] >= .95: best = []; break
            q = PR.key("".join(x.text for x in t[a:i])); before = next((m[0] for s in (1, 2, 3) if a >= s and (m := PR.number_at(t, a - s)) and m[1] == a), 0); numbered = 1 <= before <= 3
            if len(q) < 4 or numbered and w == 1 and len(q) < 5 and not strong: continue
            for c, r, _ in PR.process.extract(q, _L[numbered], scorer=PR.fuzz.ratio, limit=12, score_cutoff=50):
                code = f"{before}{_A[c]}" if numbered else _A[c]
                if code in PR.IDX and app.parser.ok(PR.IDX[code], n[0], v[0]): best.append((r + 8 * numbered + min(len(q), 12) * .8 - 5, code, a, numbered))  # a long match says more than a short one
        if any(x[3] for x in best): best = [x for x in best if x[3] or x[0] > 92]  # "second …" belongs to Samuel, Kings, Corinthians and so on
        if best:
            best.sort(reverse=True); r, code, a, _ = best[0]; second = max((x[0] for x in best if x[1] != code), default=0)
            if r >= (81 if sure else 57) + (0 if strong else 4) and r - second >= (6 if sure else 3):
                name = NAMES["ta"][PR.IDX[code]]; name = name[2:] if name[0] in "123" else name; text = text[:t[a].start] + name + " " + text[t[i].start:]; return rescue(text, sure) if text.count(name) < 3 else text
        i = n[1]
    return text
def better(text, others):
    """Chrome writes 'two, one' and 'twenty one' both as 21, but only for the first its other guesses hold '2 1'."""
    for r in app.parser.parse(text, None):
        if not r.also or r.follow: continue
        for o in others:
            for x in app.parser.parse(o, None):
                if x.verse and not x.also and not x.follow and x.chapter and ((x.chapter, x.verse) in r.also or (r.verse and (x.chapter, x.verse) == (r.chapter, r.verse))) and (x.book == r.book or len(app.parser.parse(text, None)) == 1):
                    at = re.search(r"\d+", text[r.start:r.end]); i = r.start + at.start(); return text[:i] + f"{x.chapter}:{x.verse}" + text[r.start + at.end():]
    votes = {}
    for o in others:
        for r in place(o):
            if r.verse and not r.also: votes.setdefault((r.book, r.chapter, r.verse), []).append(o)
    if votes:
        top = place(text); (b, c, v), texts = max(votes.items(), key=lambda x: len(x[1])); alone = len({k[0] for k in votes}) == 1
        nums = [int(x) for x in re.findall(r"\d+", text)]; t = PR.tokenize(text); i = 0
        while i < len(t): n = PR.number_at(t, i); nums += [n[0]] if n else []; i = n[1] if n else i + 1
        if not top and alone and (len(texts) > 1 or c in nums and v in nums and re.search("அதிகாரம்|chapter", text)): return texts[0]  # the book name is right in another guess for the same sound
        if len(top) == 1 and top[0].confidence < .9 and len(texts) > 1 + len(votes.get((top[0].book, top[0].chapter, top[0].verse), [])) and top[0].book == b and (top[0].chapter, top[0].verse) != (c, v) and not top[0].also: return texts[0]
    return text
def maybe(text, others):
    """For a name that is less clear: twice the same guess means that it is offered under 'Waiting for you', not shown."""
    if place(text): return others
    return others + [x for x in others if place(x)] + [x for o in [text, *others[:4]] if (x := rescue(o, False)) != o for _ in (0, 1)]
def heard(text, lang, final, others=""):
    if lang == "auto": lang = next((k for k, x in BLOCKS.items() if re.search(f"[{x}]", text)), "en")
    text = mend(text, lang); others = [mend(x, lang) for x in others.split("\n") if x]
    if final: text = better(text, others)
    app.heard(text, lang, final)
    if final and lang == "ta": flow.others(0, types.SimpleNamespace(refs=place(text)), maybe(text, others))
def lane(sid, text, lang, final, others="", clean=True):
    text = mend(text, lang); others = [mend(x, lang) for x in others.split("\n") if x]
    flow.hear(sid, (text := better(text, others)) if final else text, lang, final, maybe(text, others) if final and lang == "ta" else others, clean)
def tick(): flow.tick()
def places(text):
    """Places named by the AI search. Only the ones that exist are kept, and the words come from the Bible text here, never from the AI."""
    out = []
    for p in json.loads(text):
        try: ref = [NAMES["en"].index(p["book"]), int(p["chapter"]), int(p["verse"]), int(p.get("end") or 0)]
        except (KeyError, ValueError, TypeError): continue
        if not 1 <= ref[2] <= app.bible.counts.get(tuple(ref[:2]), 0) or any(x[:3] == ref[:3] for x in out): continue
        ref[3] = min(ref[3], app.bible.counts[tuple(ref[:2])], ref[2] + 7) if ref[3] > ref[2] else 0; out.append(ref)
    post(json.dumps({"ai": [{"ref": x, "label": app.bible.label(app.lang, *x), "text": app.bible.passage(app.s["primary"], *x)["text"][:200]} for x in out[:8]]}, ensure_ascii=False), False)
EAR = [(r"(?:ஜெனஸஸ்|ஜெனிசஸ்|ஜெனிஸஸ்|ஜெனஸிஸ்|ஜெனசிஸ்|ஜென்ஸஸ்|ஜெனசிஸ்ட்|ஜெனிசிஸ்ட்)(?!\S)", "ஆதியாகமம்"), (r"(?:மாட்டியூட்டு|மாட்டிவிட்டு|மாட்டியூடு|மேத்யூட்டு)(?= \d)", "மத்தேயு 2"), (r"(?:மார்க்யூ|மேக்யூ|மேக்கியூ|மேட்யூ|மேட்டியூ|மாட்டியூ|மேத்யு|மேத்தியு)(?= ?\d| \S+ அதிகார| சாப்டர| சேப்டர)", "மத்தேயு "), (r"யோவில்|யோவேள்|யோபேல்|ஜோவேல்", "யோவேல்"), (r"எதிரிகள்(?= \S+ (?:ஆம் )?அதிகார)|எதிரியர்|எதிரர்|எதிரேயர்|எதிரெயர்|எபிரேயர்|எபிரேயா்|எதிரே(?= (?:\d|\S+ அதிகார))", "எபிரெயர்"), (r"குறைந்தியர்|கொறிந்தியர்|குரிந்தியர்", "கொரிந்தியர்"),
       (r"ஜான்\s?(?:சேப்டர்|சாப்டர்|சேப்)(?!\S)", "யோவான் அதிகாரம்"), (r"ஜான்(?= (?:\d|சேப்டர்|அதிகார))", "யோவான்"), (r"சேப்டர்|சாப்டர்", "அதிகாரம்"), (r"எக்ஸ்ட்ரா(?= \S+ (?:ஆம் )?(?:அதிகார|\d))", "எஸ்றா"), (r"((?:முதலாம்|இரண்டாம்) )(?:தேதி|பேத்தி|பேதி)(?= \S+ (?:ஆம் )?அதிகார)", r"\1பேதுரு"), (r"வெர்ஸ்|வேர்ஸ்|வெர்சஸ்|(?<=[\dீ] )வேர்(?= \d)", "வசனம்")]  # how Chrome writes some names that it misheard
_U = "ஒன்|வன்:1 டூ|டு:2 த்ரீ|திரீ|ஸ்ரீ|ஃப்ரீ|ப்ரீ:3 ஃபோர்|போர்|ஃபோர:4 ஃபைவ்|பைவ்:5 சிக்ஸ்|செக்ஸ்:6 செவன்:7 எய்ட்|எயிட்:8 நைன்:9 டென்:10 லெவன்|லெவென்:11 ட்வெல்வ்|டுவெல்வ்:12 தர்ட்டீன்|தர்டீன்:13 ஃபோர்ட்டீன்|போர்டீன்:14 ஃபிஃப்டீன்|பிப்டீன்:15 சிக்ஸ்டீன்:16 செவன்டீன்:17 எய்ட்டீன்|எயிட்டீன்:18 நைன்டீன்:19 ட்வென்டி|டுவென்டி|ட்வெண்டி|டுவெண்டி|ட்வென்ட்டி:20 தர்ட்டி|தர்டி|தேர்ட்டி:30 ஃபார்ட்டி|ஃபோர்ட்டி|போர்ட்டி:40 ஃபிஃப்டி|பிப்டி|ஃபிப்டி:50 சிக்ஸ்டி:60 செவன்டி|செவன்ட்டி:70 எய்ட்டி|எயிட்டி:80 நைன்டி|நைன்ட்டி:90"
SPOKEN = {w: int(x.split(":")[1]) for x in _U.split() for w in x.split(":")[0].split("|")}  # English numbers in Tamil letters
def spoken(text):
    """ஜெனிசிஸ் சாப்டர் ட்வென்டி டூ அண்ட் ஒன் = 22 1. Only where numbers stand together, or beside chapter or verse."""
    w = text.split(); num = lambda x: x in SPOKEN or x.isdigit(); out = []; i = 0
    while i < len(w):
        if w[i] in ("அண்ட்", "அன்ட்") and out and num(w[i - 1]) and i + 1 < len(w) and num(w[i + 1]): i += 1; continue
        near = [x for x in (w[i - 1] if i else "", w[i + 1] if i + 1 < len(w) else "")]
        if w[i] in SPOKEN and any(num(x) or x in ("அண்ட்", "அன்ட்", "அதிகாரம்", "வசனம்") for x in near):
            n = SPOKEN[w[i]]
            if n >= 20 and i + 1 < len(w) and 0 < SPOKEN.get(w[i + 1], 0) < 10: n += SPOKEN[w[i + 1]]; i += 1
            out.append(str(n))
        else: out.append(w[i])
        i += 1
    return " ".join(out)
_B = "|".join(sorted({n.split()[-1].lower() for n in NAMES["en"]} | {"psalm", "revelations"}, key=len, reverse=True)); _N = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
def english(text):
    """What Chrome makes of 'Matthew two ten' and 'Genesis twenty two and one'."""
    text = re.sub(rf"\b({_B})( chapter)? ([2-9]0) (?:to|too|two) (?:and )?(\d+)\b", lambda m: f"{m[1]}{m[2] or ''} {int(m[3]) + 2} {m[4]}" if int(m[4]) < int(m[3]) else m[0], text, flags=re.I)
    text = re.sub(rf"\b({_B})( chapter)? ({'|'.join(SAID)}) (?=(?:and )?\d)", lambda m: f"{m[1]}{m[2] or ''} {SAID[m[3].lower()]} ", text, flags=re.I)
    return re.sub(rf"(\S+) ({_N}) (?:and|end|colon|point|dot) (?={_N}\b)", lambda m: m[0] if m[1].lower() in ("verse", "verses", "chapters", "and", "to", "number") else f"{m[1]} {m[2]} ", text, flags=re.I)
def mend(text, lang):
    if re.search("[a-zA-Z]{3}", text): text = english(text)
    if lang == "ta":
        for a, b in EAR: text = re.sub(a, b, text)
        text = re.sub(r"முதலாவது(?! (?:வசன|அதிகார))", "முதன்மையாக", text)  # "firstly", not verse 1
        text = spoken(text); text = re.sub(r"(?<=\d) (?:வோர்ஸ்|வாட்ஸ்|வஸ்|வார்ஸ்|வோல்ஸ்)(?= |$)", " வசனம்", text)
    if lang == "ta": text = re.sub(r"(?:சப்போர்ட்|சப்போட்|சாப்ட்)(?= \d)", "அதிகாரம்", text); text = re.sub(r"(?<=\d) (?:ஸ்|வெர்|வர்|வேஸ்|வர்சஸ்)(?= \d)", " வசனம்", text)
    if lang == "ta":
        text = re.sub(r"(?<=ாக)வும்(?= (?:\d|\S+ (?:\d|அதிகார)))|(?<=ாக)மும்(?= (?:\d|\S+ (?:\d|அதிகார)))", "மம்", text); text = re.sub(r"(அதிகாரம் \S+(?: ஆம்)?) (?:வகுப்பு|வருஷம்|வருடம்)(?= |$)", r"\1 வசனம்", text); text = re.sub(r"(ாம்|\d ?ஆம்) (?:அதிபரம்|அதிகாரி|அதிகம்)(?= )", r"\1 அதிகாரம்", text)
        text = rescue(tidy(text))
    if lang == "en":  # common mishearings of the browser, only where a number follows or comes before
        text = re.sub(r"\b(verse|chapter) (" + "|".join(SAID) + r")\b", lambda m: m[1] + " " + SAID[m[2].lower()], text, flags=re.I)
        for a, b in FIX: text = re.sub(a, b, text, flags=re.I)
    return tidy(text)
def status(text, ok, on):
    if not on: flow.lanes.clear()
    app.listener.run = on; app.set_status(text, ok)
