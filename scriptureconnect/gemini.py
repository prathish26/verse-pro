"""Listening with Google Gemini and the church's own key: short pieces of sound go out, the spoken words come back, in order."""
import array, asyncio, base64, io, math, os, re, sys, time, wave
import aiohttp
BASE = os.environ.get("GEMINI_BASE", "https://generativelanguage.googleapis.com/v1beta/")
MODEL = "gemini-3.5-flash-lite"; SR = 16000; STEP = .1                 # the page sends pieces of 0.1 s, 16 bit, one channel
PAUSE, LONGEST, LEAST = .6, 8.0, .3                                     # a sentence ends after this pause; longer speech is cut at its quietest moment
SPEECH = {"auto": "The preacher mixes Tamil and English.", "ta": "The preacher speaks Tamil, with some English words.", "en": "The preacher speaks English, often with an Indian accent."}
ASK = """You write down the words of a church sermon for a live display. {speech}
Write exactly the words that are spoken, in the order they are spoken. Tamil words in Tamil letters, English words in English letters. Numbers as digits.
Never translate, explain, correct, finish or summarise. When the preacher quotes the Bible without naming the place, do NOT name the book, chapter or verse. A wrong verse on the wall is worse than none.
Bible book names, chapter (அதிகாரம்) and verse (வசனம்) are often spoken: listen closely to them and to the numbers after them.
If there is no clear speech, or only singing, music or noise, answer with a single hyphen."""
class Trouble(Exception):
    def __init__(self, text, stop=False, rest=0): super().__init__(text); self.stop, self.rest = stop, rest

class Cutter:
    """Cuts the sound into sentences by its loudness."""
    def __init__(self): self.reset()
    def reset(self): self.parts = []; self.floor = .004; self.still = 0; self.voiced = 0; self.talking = False
    def add(self, data):
        """Takes 0.1 s, returns a finished piece or None."""
        a = array.array("h"); a.frombytes(data[:len(data) // 2 * 2])
        if sys.byteorder == "big": a.byteswap()
        if not a: return None
        v = math.sqrt(sum(x * x for x in a) / len(a)) / 32768
        self.floor = self.floor * .7 + v * .3 if v < self.floor else min(self.floor * 1.01 + 1e-6, .03)
        loud = v > max(.005, self.floor * 2.5); self.parts.append((v, data))
        if loud: self.talking = True; self.still = 0; self.voiced += 1
        else: self.still += 1
        if not self.talking: self.parts = self.parts[-3:]; return None   # keep the soft beginning of the first word
        if self.still * STEP >= PAUSE - .01: return self._take(len(self.parts))
        if len(self.parts) * STEP >= LONGEST:
            n = len(self.parts); return self._take(min(range(n // 2, n), key=lambda i: self.parts[i][0]) + 1, True)
    def _take(self, n, more=False):
        out, rest, enough = self.parts[:n], self.parts[n:], self.voiced * STEP >= LEAST
        self.parts = rest; self.talking = more; self.voiced = len(rest) if more else 0; self.still = 0
        return b"".join(d for _, d in out) if enough else None

def clean(text, seconds):
    """The words, or nothing: no remarks such as [music], and no run-away answer that is longer than anyone can speak."""
    t = re.sub(r"[\[(<*][^\])>*]{0,60}[\])>*]", " ", text or ""); t = " ".join(t.split()).strip("\"“” ")
    return t if re.search(r"\w", t) and len(t) <= 40 + 32 * seconds else ""

class Gemini:
    def __init__(self, heard, say, note): self.heard, self.say, self.note = heard, say, note; self.cut = Cutter(); self.net = None; self.model = None; self.key = ""; self.lang = "auto"; self.on = False; self.turn = 0; self.row = []; self.rest = 0; self.fed = 0; self.bad = ""; self.jobs = set(); self.times = []
    async def _call(self, path, body=None, wait=12):
        if not self.net or self.net.closed: self.net = aiohttp.ClientSession()
        try:
            async with self.net.request("POST" if body else "GET", BASE + path, json=body, headers={"x-goog-api-key": self.key}, timeout=aiohttp.ClientTimeout(total=wait), allow_redirects=False) as r:
                try: j = await r.json(content_type=None)
                except ValueError: j = {}
                if r.status == 200 and isinstance(j, dict): return j
                why = str(((j or {}).get("error") or {}).get("message", "")) if isinstance(j, dict) else ""
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError): raise Trouble("No answer from Gemini. Is the internet working? Trying again…")
        if r.status in (401, 403) or r.status == 400 and "key" in why.lower(): raise Trouble("Google did not accept the Gemini key. Check it in Settings.", stop=True)
        if r.status == 429: raise Trouble("The Gemini limit of this key is used up for now. Choose Chrome in Settings to go on.", rest=15)
        if r.status >= 500: raise Trouble("Gemini is busy. Trying again…")
        raise Trouble(f"Gemini answered with an error ({r.status}).", rest=5)
    async def check(self, key):
        """Is the key good, and which model does it offer? Costs nothing."""
        self.key = key
        if not key: raise Trouble("Add your Gemini key in Settings first.", stop=True)
        have = [m["name"].split("/")[-1] for m in (await self._call("models?pageSize=1000")).get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
        lite = sorted((x for x in have if re.fullmatch(r"gemini-[\d.]+-flash-lite", x)), key=lambda x: [int(n) for n in re.findall(r"\d+", x)])
        self.model = MODEL if MODEL in have else lite[-1] if lite else None
        if not self.model: raise Trouble("This key offers no Gemini model that can listen.", stop=True)
        return self.model
    async def once(self, key):
        try: return await self.check(key)
        finally:
            if self.net: await self.net.close()
    async def start(self, key, lang):
        self.hush(); self.lang = lang; turn = self.turn
        while True:
            try: await self.check(key); break
            except Trouble as x:
                if turn != self.turn: return
                self.trouble(x)
                if x.stop: return
                await asyncio.sleep(max(3, x.rest))
                if turn != self.turn: return
        if turn == self.turn: self.on = True; self.bad = ""; self.say("Listening", True)
    def hush(self):
        """Pause, stop or emergency stop: nothing that is still on its way counts any more."""
        self.on = False; self.turn += 1; self.cut.reset(); self.rest = 0; self.bad = ""
        for t in list(self.jobs): t.cancel()
        self.row.clear()
    def trouble(self, x):
        if x.rest: self.rest = time.time() + x.rest
        if str(x) != self.bad: self.bad = str(x); self.note(self.bad)
        if x.stop: self.hush()
        self.say(str(x), False, x.stop)
    def feed(self, data):
        if not self.on: return
        now = time.time()
        if now - self.fed > 1.5: self.cut.reset()
        self.fed = now; piece = self.cut.add(data)
        if not piece or now < self.rest: return
        if len(self.row) >= 5: return self.trouble(Trouble("The internet is too slow for Gemini. Some words were skipped."))
        t = asyncio.ensure_future(self._words(piece)); self.jobs.add(t); t.add_done_callback(self.jobs.discard)
        d = asyncio.ensure_future(self._hand_over(t, self.row[-1] if self.row else None, self.turn, now)); self.jobs.add(d); d.add_done_callback(self.jobs.discard); self.row.append(d)
    async def _words(self, piece):
        b = io.BytesIO()
        with wave.open(b, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(piece)
        body = {"systemInstruction": {"parts": [{"text": ASK.format(speech=SPEECH[self.lang])}]}, "contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(b.getvalue()).decode()}}]}], "generationConfig": {"temperature": 0, "maxOutputTokens": 600}}
        for go in (1, 2):
            try: j = await self._call(f"models/{self.model}:generateContent", body, 6); break
            except Trouble as x:
                if go == 2 or x.stop or x.rest: raise
        c = (j.get("candidates") or [{}])[0]
        if c.get("finishReason") not in (None, "STOP"): return ""
        return clean("".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []) if not p.get("thought")), len(piece) / 2 / SR)
    async def _hand_over(self, t, before, turn, at):
        """In the order of speaking, also when a later answer comes first."""
        if before: await asyncio.wait([before])
        try: words = await t
        except Trouble as x: words = None; turn == self.turn and self.trouble(x)
        except (KeyError, TypeError, AttributeError, IndexError): words = None; turn == self.turn and self.trouble(Trouble("Gemini gave an answer that could not be read."))
        if turn != self.turn: return
        if self.row: self.row.pop(0)
        if words is None: return
        if self.bad: self.bad = ""; self.say("Listening", True)
        self.times = self.times[-199:] + [round(time.time() - at, 2)]
        if words: self.heard(words, "ta" if re.search(r"[\u0b80-\u0bff]", words) else "en", True)
    async def close(self):
        self.hush()
        if self.net: await self.net.close()
