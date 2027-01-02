"""Verse Pro inside a web page: the rules of the PC program (versepro/server.py) without its server, microphone and network parts."""
import asyncio, gzip, json, re, sys, types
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
from versepro import bible as B, server as S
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
    def send(self, msg, everyone=False): post(json.dumps(msg, ensure_ascii=False), everyone)
    async def push(self): pass  # OBS and vMix are reached by the page itself
    def save(self): post(json.dumps({"save": self.s}, ensure_ascii=False), False)
    async def index_quotes(self):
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
    asyncio.ensure_future(a.index_quotes())
async def command(text):
    m = json.loads(text)
    async def reply(x): post(json.dumps(x, ensure_ascii=False), False)
    try: await app.command(m, reply)
    except Exception as e: await reply({"error": f"{type(e).__name__}: {e}"})
FIX = [(r"\b(?:versus|verses|worse)\b(?= \d)", "verse"), (r"(?<=\d) (?:was|were|worst|first)(?= \d)", " verse"), (r"\bsome(?= \d+ (?:verse|chapter|and verse))|(?<=\bto )some(?= \d)|\b(?:sam|salm|sum|palm)(?= \d)", "psalm"), (r"\b(first|second|1st|2nd|1|2) (?:koreans|corinthian|carinthians|korean)\b", r"\1 corinthians"), (r"\b(first|second|1st|2nd|1|2) (?:theologians|thessalonian)\b", r"\1 thessalonians")]
SAID = {"sex": "6", "six": "6", "to": "2", "too": "2", "two": "2", "for": "4", "four": "4", "ate": "8", "eight": "8", "tree": "3", "free": "3", "won": "1", "one": "1", "tan": "10", "ten": "10"}
BLOCKS = {"ta": "\u0b80-\u0bff", "ml": "\u0d00-\u0d7f", "te": "\u0c00-\u0c7f", "hi": "\u0900-\u097f", "kn": "\u0c80-\u0cff"}
def heard(text, lang, final):
    if lang == "auto": lang = next((k for k, x in BLOCKS.items() if re.search(f"[{x}]", text)), "en")
    app.heard(mend(text, lang), lang, final)
def lane(sid, text, lang, final, others="", clean=True): flow.hear(sid, mend(text, lang), lang, final, [mend(x, lang) for x in others.split("\n") if x], clean)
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
EAR = [(r"யோவில்|யோவேள்|யோபேல்|ஜோவேல்", "யோவேல்"), (r"எதிரேயர்|எதிரெயர்|எபிரேயர்|எபிரேயா்|எதிரே(?= (?:\d|\S+ அதிகார))", "எபிரெயர்"), (r"குறைந்தியர்|கொறிந்தியர்|குரிந்தியர்", "கொரிந்தியர்"),
       (r"ஜான்\s?(?:சேப்டர்|சாப்டர்|சேப்)(?!\S)", "யோவான் அதிகாரம்"), (r"ஜான்(?= (?:\d|சேப்டர்|அதிகார))", "யோவான்"), (r"சேப்டர்|சாப்டர்", "அதிகாரம்"), (r"வெர்ஸ்|வேர்ஸ்|வெர்சஸ்|(?<=[\dீ] )வேர்(?= \d)", "வசனம்")]  # how Chrome writes some names that it misheard
TWIN = dict(zip("ஒன் டூ த்ரீ திரீ ஃபோர் போர் ஃபைவ் சிக்ஸ் செவன் எய்ட் நைன் டென்".split(), "1 2 3 3 4 4 5 6 7 8 9 10".split()))
def mend(text, lang):
    if lang == "ta":
        for a, b in EAR: text = re.sub(a, b, text)
        text = re.sub(r"முதலாவது(?! (?:வசன|அதிகார))", "முதன்மையாக", text)  # "firstly", not verse 1
        text = re.sub(r"(அதிகாரம்|வசனம்) (" + "|".join(TWIN) + r")(?!\S)", lambda m: m[1] + " " + TWIN[m[2]], text)
    if lang == "ta": text = re.sub(r"(?:சப்போர்ட்|சப்போட்|சாப்ட்)(?= \d)", "அதிகாரம்", text); text = re.sub(r"(?<=\d) (?:ஸ்|வெர்|வர்|வேஸ்|வர்சஸ்)(?= \d)", " வசனம்", text)
    if lang == "en":  # common mishearings of the browser, only where a number follows or comes before
        text = re.sub(r"\b(verse|chapter) (" + "|".join(SAID) + r")\b", lambda m: m[1] + " " + SAID[m[2].lower()], text, flags=re.I)
        for a, b in FIX: text = re.sub(a, b, text, flags=re.I)
    return tidy(text)
def status(text, ok, on):
    if not on: flow.lanes.clear()
    app.listener.run = on; app.set_status(text, ok)
