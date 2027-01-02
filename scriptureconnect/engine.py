"""From heard words to a command for the presentation program, with the safeguards for a live service."""
import asyncio, json, re, time
from collections import deque
from pathlib import Path
from versepro.parser import book_at, tokenize
from versepro.books import CODES
from .adapters import NoAnswer, Refused, Shown
from .adapters.verseview import VerseView, find_here, parse_url
from .refs import Finder, label, step

DEFAULTS = {"mode": "confirm", "host": "127.0.0.1", "port": 0, "url": "", "where": "same", "pin": "", "timeout": 4.0, "reconnect": True, "trusted": "",
  "speech": "browser", "gemkey": "", "lang": "auto", "device": None, "channel": 0,
  "match": 0.75, "sure": 0.0, "settle": 0.7, "repeat": 30, "hold": 3.0, "stale": 12, "takeover": 20, "context": 10}
LIMITS = {"timeout": (1, 20), "match": (.5, 1), "sure": (0, 1), "settle": (.3, 3), "repeat": (0, 600), "hold": (0, 30), "stale": (3, 120), "takeover": (0, 600), "context": (1, 60), "port": (0, 65535)}
CHOICES = {"mode": ("auto", "confirm", "preview"), "where": ("same", "lan"), "speech": ("browser", "pc", "gemini"), "lang": ("auto", "ta", "en")}
# what Chrome often writes for these words, only beside a number (the same list as Verse Pro online)
FIX = [(r"\b(?:versus|worse)\b(?= \d)", "verse"), (r"(?<=\d) (?:was|were|worst|first)(?= \d)", " verse"), (r"\bsome(?= \d+ (?:verse|chapter|and verse))|(?<=\bto )some(?= \d)|\b(?:sam|salm|sum|palm)(?= \d)", "psalm"),
  (r"\b(first|second|1st|2nd|1|2) (?:koreans|corinthian|carinthians|korean)\b", r"\1 corinthians"), (r"\b(first|second|1st|2nd|1|2) (?:theologians|thessalonian)\b", r"\1 thessalonians"),
  (r"(?:சப்போர்ட்|சப்போட்|சாப்ட்)(?= \d)", "அதிகாரம்"), (r"(?<=\d) (?:ஸ்|வெர்|வர்|வேஸ்|வர்சஸ்)(?= \d)", " வசனம்")]
NUM = {"sex": "6", "six": "6", "to": "2", "too": "2", "two": "2", "for": "4", "four": "4", "ate": "8", "eight": "8", "tree": "3", "free": "3", "won": "1", "one": "1", "tan": "10", "ten": "10"}
def mend(text):
    text = re.sub(r"\b(verse|chapter) (" + "|".join(NUM) + r")\b(?! (?:hundred|thousand))", lambda m: m[1] + " " + NUM[m[2].lower()], text, flags=re.I)
    for a, b in FIX: text = re.sub(a, b, text, flags=re.I)
    return text

class Engine:
    def __init__(self, file=None, tell=lambda m: None, make=VerseView):
        self.file = Path(file) if file else None; self.tell = tell; self.make = make; self.s = dict(DEFAULTS)
        if self.file and self.file.exists():
            try: self.s.update({k: self._clean(k, v) for k, v in json.loads(self.file.read_text(encoding="utf-8")).items() if k in DEFAULTS})
            except (ValueError, TypeError): pass
        self.find = Finder(); self.link = None; self.state = "off"; self.state_text = ""; self.name = ""; self.contact = 0
        self.log = deque(maxlen=3000); self.n = 0; self.queue = []; self.pump = None; self.watcher = None; self.wake = asyncio.Event()
        self.paused = False; self.stopped = False; self.taken = 0          # pause button, emergency stop, operator works in VerseView until
        self.spoken = None; self.spoken_at = 0                              # last reference that was named, for "verse 8"
        self.last = None; self.last_sent = 0; self.now = Shown(); self.now_ref = None; self.visible = None; self.ours_until = 0; self.names = {}
        self.tail = ""; self.tail_at = 0; self.done = []; self.before = set(); self.timer = None; self.part = None; self.times = deque(maxlen=200)
    # ---- settings
    def _clean(self, k, v):
        if k in CHOICES: return v if v in CHOICES[k] else DEFAULTS[k]
        if k in LIMITS: lo, hi = LIMITS[k]; v = min(hi, max(lo, float(v))); return int(v) if isinstance(DEFAULTS[k], int) else v
        if isinstance(DEFAULTS[k], bool): return bool(v)
        if isinstance(DEFAULTS[k], str): return str(v).strip()[:300]
        return v
    def save(self):
        if self.file: self.file.parent.mkdir(parents=True, exist_ok=True); self.file.write_text(json.dumps(self.s, ensure_ascii=False, indent=1), encoding="utf-8")
    def set(self, values):
        new = {k: self._clean(k, v) for k, v in values.items() if k in DEFAULTS and not (k in ("pin", "gemkey") and v == "••••")}
        if new.get("mode") and new["mode"] != self.s["mode"]:
            self.drop("The mode was changed"); self.note("mode", {"auto": "Automatic mode", "confirm": "Manual confirmation mode", "preview": "Testing mode, nothing is sent"}[new["mode"]])
        self.s.update(new); self.save(); self.tell({"settings": self.public()}); self.status()
    def public(self): return {**self.s, **{k: "••••" if self.s[k] else "" for k in ("pin", "gemkey")}}   # never sent back to the page
    # ---- the log: one entry per reference or event
    def note(self, kind, text, ok=True, **more):
        self.n += 1; e = {"id": self.n, "at": time.time(), "kind": kind, "text": text, "ok": ok, **more}; self.log.append(e); self.tell({"entry": e}); return e
    def mark(self, e, state, note="", **more): e.update(state=state, note=note, **more); self.tell({"entry": e})
    def entry(self, i): return next((e for e in reversed(self.log) if e["id"] == i), None)
    def status(self):
        left = max(0, self.taken - time.time()) if self.taken != float("inf") else -1
        self.tell({"status": {"state": self.state, "text": self.state_text, "name": self.name, "contact": self.contact, "latency": self.link.latency if self.link else 0, "family": self.link.family if self.link else "",
          "mode": self.s["mode"], "paused": self.paused, "stopped": self.stopped, "taken": left, "can": sorted(self.link.can) if self.link else [], "pending": len(self.queue),
          "wall": {"title": self.now.title, "verses": self.now.verses[:2], "text": self.now.text[:400], "ref": self.now_ref and label(self.now_ref), "visible": self.visible}, "sent": self.last and label(self.last), "sent_at": self.last_sent,
          "times": {"n": len(self.times), "median": sorted(self.times)[len(self.times) // 2] if self.times else 0, "worst": max(self.times, default=0)}}})
    def set_state(self, s, text=""):
        if (s, text) != (self.state, self.state_text): self.state, self.state_text = s, text; self.status()
    # ---- connection
    def _link(self): return self.make(self.s["host"], self.s["port"], self.s["timeout"], self.s["pin"], self.s["trusted"])
    async def test(self):
        """Looks who answers at the address. Shows nothing on the wall."""
        if self.state in ("on", "again"): a = self.link
        else: a = self._link(); self.set_state("trying", "Looking for VerseView…")
        fam = a.family
        try: p = await a.probe()
        except (Refused, NoAnswer) as e:
            a.family = fam
            if self.state == "trying": self.set_state("failed", str(e))
            self.note("link", f"Connection test: {e}", False); return {"ok": False, "text": str(e), "notes": []}
        if self.state == "trying": self.set_state("off" if p.ok else "check", "" if p.ok else p.text)
        text = f"{p.text} Answer in {a.latency} ms." if p.ok else p.text
        self.note("link", "Connection test: " + text, p.ok); return {"ok": p.ok, "text": text, "notes": p.notes, "family": p.family, "name": p.name}
    async def connect(self):
        await self.disconnect(False); self.link = a = self._link(); self.set_state("trying", "Connecting…")
        if await self._open(a, first=True) or self.s["reconnect"]: self.watcher = asyncio.create_task(self._watch(a))
    async def _open(self, a, first=False):
        try: p = await a.probe()
        except (Refused, NoAnswer) as e:
            if self.link is a:
                if first: self.note("link", f"Not connected: {e}", False)
                self.set_state("failed" if first and not self.s["reconnect"] else "gone" if isinstance(e, NoAnswer) else "failed", str(e))
            return False
        if self.link is not a: return False
        self.name = p.name; self.contact = time.time()
        if not p.ok: self.set_state("check", p.text); self.note("link", p.text, False); return False
        try: self.see(await a.shown(), ours=True)
        except (Refused, NoAnswer): pass
        self.set_state("on", p.text); self.note("link", p.text); self.kick(); return True
    async def _watch(self, a):
        """Keeps an eye on VerseView: is it there, and what does it show?"""
        bad = 0; wait = 1
        while self.link is a:
            if self.state == "on":
                await asyncio.sleep(1.2)
                try: self.see(await a.shown()); self.contact = time.time(); bad = 0
                except Refused: self.contact = time.time(); bad = 0
                except NoAnswer as e:
                    bad += 1
                    if bad >= 2 and self.link is a: self.lost(str(e)); wait = 1
            elif self.state == "check": await asyncio.sleep(1)
            else:
                if not self.s["reconnect"]: return
                await asyncio.sleep(wait); wait = min(wait * 2, 10)
                if self.link is a and self.state not in ("on", "check"): await self._open(a)
    def lost(self, why):
        self.now = Shown(); self.now_ref = None; self.visible = None; self.last = None   # after this nothing is known to be on the wall
        for e in self.queue: self.mark(e, "waiting", "VerseView was away. Project it only if it is still wanted.")
        self.queue.clear(); self.note("link", "Connection to VerseView lost", False); self.set_state("again" if self.s["reconnect"] else "gone", why)
    async def disconnect(self, say=True):
        w, self.watcher, had = self.watcher, None, self.link
        self.link = None; self.drop("Disconnected"); self.now = Shown(); self.now_ref = None; self.visible = None
        if w: w.cancel()
        if had and say: self.note("link", "Disconnected by the operator")
        self.set_state("off")
    async def trial(self):
        """Unknown version: show John 3:16 once; the operator then says whether it was right."""
        if not self.link or self.state != "check" or not self.link.family: raise Refused("Connect first.")
        return await self.link.show(42, 3, 16)
    async def trust(self):
        a = self.link
        if not a or self.state != "check" or not a.family: return
        self.s["trusted"] = a.trusted = a.stamp(self.name); self.save(); self.note("link", "The operator confirmed that the right verse was shown"); await self.connect()
    # ---- what VerseView shows
    def book_of(self, title):
        if title in self.names: return self.names[title]
        m = re.match(r"(.*?)\(([^()]*)\)\s*$", title)      # both languages: either name will do
        for name in (*(m.groups() if m else ()), title):
            r = self.find.strict.parse(f"{name.strip()} 1") if name.strip() else []
            if r and r[0].kind == "ref": return r[0].book
    def read(self, x):
        """The reference on the wall, or None for a song, a slide or an unknown book name."""
        v = x.verses; b = self.book_of(x.book)
        return (b, x.chapter, v[0], v[1] if len(v) > 1 else 0) if v and x.chapter and b is not None else None
    def see(self, x, ours=False):
        if x.key == self.now.key: return
        was, self.now = self.now, x; self.now_ref = self.read(x); self.visible = not x.empty
        if not ours and time.time() > self.ours_until:
            if x.empty: self.note("wall", "Closed in VerseView"); self.last = None
            else:
                if self.now_ref: self.spoken, self.spoken_at = self.now_ref[:3], time.time(); self.last = self.now_ref
                self.note("wall", f"Changed by hand in VerseView: {label(self.now_ref) if self.now_ref else x.title or 'another slide'}"); self.take_over()
        self.status()
    def take_over(self):
        self.taken = time.time() + self.s["takeover"] if self.s["takeover"] else float("inf")
        for e in self.queue[:]:
            if e.get("auto"): self.queue.remove(e); self.mark(e, "waiting", "The operator was working in VerseView")
        self.status()
    # ---- heard words
    def heard(self, text, lang="ta", final=True, sure=None):
        text = mend(str(text)[:2000]); now = time.time(); self.tell({"heard": {"text": text, "lang": lang, "final": final, "sure": sure}})
        if self.timer: self.timer.cancel(); self.timer = None
        self._scan(text, lang, final, sure, False)
        if not final: self.timer = asyncio.get_running_loop().call_later(self.s["settle"], self._scan, text, lang, False, sure, True)
    def _scan(self, text, lang, final, sure, still):
        now = time.time(); tail = self.tail + " " if self.tail and now - self.tail_at < 12 else ""; whole = tail + text
        ctx = self.spoken if self.spoken and now - self.spoken_at < self.s["context"] * 60 else None
        hits = [h for h in self.find.find(whole, ctx if not self.done else self.done[0][1]) if h.end > len(tail)]
        if not self.done: first_ctx = ctx
        else: first_ctx = self.done[0][1]
        ids = {h.id for h in hits}
        for h in hits:
            if any(h.id == d[0] for d in self.done): continue
            after = len(whole[h.end:].strip(" .,"))
            ready = final or (h.state == "ok" and (after > 12 or still))   # a finished sentence, words after it, or a pause in speaking
            if not ready or (h.state != "ok" and not final): continue
            # the recogniser changed its mind about the same words: the newer reading replaces the older one
            redo = any(d[0] not in ids and d[0][1] == h.book for d in self.done if d[0][0] == "ref")
            self.done.append((h.id, first_ctx)); self.detected(h, whole, lang, sure if final else None, h.correction or redo)
        if final:
            self.tail = text[-45:].split(" ", 1)[-1] if len(text) > 45 else text; self.tail_at = now; self.done = []
            if hits: self.tail = whole[hits[-1].end:][-45:] if hits[-1].state != "chapter" else self.tail
            if hits and hits[-1].state == "chapter": self.tail = ""   # the next "verse 16" belongs to it through the context
    def detected(self, h, text, lang, sure, correction):
        t = time.time()
        if h.kind in ("next", "prev"):
            base = self.now_ref or self.last or self.spoken
            to = step(base, 1 if h.kind == "next" else -1) if base else None
            if not to: return
            h.book, h.chapter, h.verse, h.end_verse = to
        ref = h.ref
        e = self.note("ref", label(ref), ref=list(ref), said=h.said.strip(), heard=text[-160:], lang=lang, match=round(h.match, 2), sure=sure, state="detected", note="", auto=True, maybe=list(h.maybe), maybe_text=label(h.maybe) if h.maybe else "", ms={}, correction=correction, t=t)
        if h.state == "invalid": return self.mark(e, "invalid", h.reason + "." + (f" Was {label(h.maybe)} meant?" if h.maybe else ""))
        self.spoken, self.spoken_at = ref[:3], t
        if h.state == "chapter": return self.mark(e, "waiting", "No verse was named yet.")
        if correction:
            for q in self.queue[:]:
                if q["auto"]: self.queue.remove(q); self.mark(q, "cancelled", f"Corrected to {label(ref)}")
            for q in reversed(self.log):
                if t - q["at"] > 20: break
                if q["kind"] == "ref" and q is not e and q.get("state") == "waiting": self.mark(q, "cancelled", f"Corrected to {label(ref)}")
        if (why := self.same(ref, t)): return self.mark(e, "duplicate", why)
        if self.s["mode"] == "preview": return self.mark(e, "valid", "Testing mode: not sent")
        hold = ("Stopped" if self.stopped else "Automation is paused" if self.paused else "The operator is working in VerseView" if t < self.taken else "" if self.s["mode"] == "auto" else "Waiting for your yes")
        if not hold and h.match < self.s["match"]: hold = "Not clearly a reference. Check it."
        if not hold and sure is not None and 0 < sure < self.s["sure"]: hold = "The words were not heard clearly."
        if not hold and self.state != "on": hold = "VerseView is not connected"
        if hold: return self.mark(e, "waiting", hold)
        self.add(e)
    def same(self, ref, t):
        if any(tuple(q["ref"][:3]) == ref[:3] for q in self.queue): return "Already on its way"
        if self.now_ref and not self.now.empty and self.now_ref[0] == ref[0] and self.now_ref[1] == ref[1] and ref[2] in self.now_ref[2:]: return "Already on the wall"
        if self.last and self.last[:3] == ref[:3] and t - self.last_sent < self.s["repeat"]: return f"Shown less than {self.s['repeat']} seconds ago"
    # ---- sending, one at a time and in order
    def add(self, e): self.mark(e, "queued", ""); self.queue.append(e); self.kick()
    def kick(self):
        self.wake.set()
        if not self.pump or self.pump.done(): self.pump = asyncio.create_task(self._pump())
    def drop(self, why):
        for e in self.queue: self.mark(e, "cancelled", why)
        self.queue.clear()
    async def _pump(self):
        while self.queue:
            e = self.queue[0]; t = time.time()
            if e["auto"] and not e["correction"]:   # two references in one sentence: the first stays readable for a moment
                left = self.last_sent + self.s["hold"] - t
                if left > 0:
                    self.wake.clear(); t0 = time.time()
                    try: await asyncio.wait_for(self.wake.wait(), left)
                    except asyncio.TimeoutError: pass
                    e["ms"]["hold"] = e["ms"].get("hold", 0) + round((time.time() - t0) * 1000); continue
            self.queue.pop(0)
            if e["auto"] and t - e["t"] > self.s["stale"] + self.s["hold"] * 3: self.mark(e, "waiting", "Too old to show without asking"); continue
            await self._send(e)
    async def _send(self, e):
        a = self.link; ref = tuple(e["ref"])
        if not a or self.state != "on": return self.mark(e, "waiting", "VerseView is not connected")
        if e["auto"] and (self.stopped or self.paused or self.s["mode"] != "auto"): return self.mark(e, "cancelled", "Automation was switched off")
        before = self.now.key; self.mark(e, "sent", ""); self.ours_until = time.time() + 6; ms = e["ms"]; ms["sent"] = round((time.time() - e["t"]) * 1000)
        for turn in (1, 2):
            try: answer = await a.show(*ref[:3]); break
            except Refused as x: self.ours_until = 0; self.mark(e, "failed", str(x)); return
            except NoAnswer as x:
                # the same verse twice does no harm, but never a second time when something newer is waiting
                if turn == 2 or self.queue or self.stopped: self.ours_until = 0; self.mark(e, "failed", str(x)); return
                await asyncio.sleep(.3)
        self.contact = time.time(); self.last, self.last_sent = ref, self.contact; self.spoken, self.spoken_at = ref[:3], self.contact
        ms["ack"] = round((self.contact - e["t"]) * 1000); self.mark(e, "ack", f"VerseView: {answer}"); self.status()
        if "shown" not in a.can: return
        x = None; end = time.time() + 2.5
        while time.time() < end:
            try: x = await a.shown()
            except (Refused, NoAnswer): break
            if x.chapter == ref[1] and ref[2] in x.verses:
                b = self.book_of(x.book)
                if b is None and x.key != before and x.book: self.names[x.book] = b = ref[0]
                if b == ref[0]:
                    ms["wall"] = round((time.time() - e["t"]) * 1000)
                    if e["auto"]: self.times.append(ms["wall"] - ms.get("hold", 0))
                    self.see(x, ours=True); self.ours_until = time.time() + .5; self.mark(e, "confirmed", ""); return self.status()
            await asyncio.sleep(.12)
        self.ours_until = 0
        if x and not x.empty and x.key != before and x.chapter and x.verses:   # it shows a verse, but another one: never go on alone after that
            self.see(x, ours=True); self.paused = True; self.mark(e, "failed", f"VerseView shows {x.title}:{x.verses[0]} instead. Automation is paused."); self.note("error", "VerseView showed a different verse than asked. Automation is paused.", False); self.status()
        else: self.mark(e, "ack", "Sent. VerseView did not say what is on the wall, so look at the wall.")
    # ---- the operator
    def project(self, ref, e=None):
        ref = [int(x) for x in ref][:4]; ref += [0] * (4 - len(ref)); ref[2] = ref[2] or 1
        from .refs import check
        if not 0 <= ref[0] <= 65 or ref[1] < 1 or ref[2] < 1 or (why := check(*ref[:3])): raise Refused((why if 0 <= ref[0] <= 65 and ref[1] >= 1 and ref[2] >= 1 else "This reference does not exist") + ".")
        if self.s["mode"] == "preview": raise Refused("Testing mode is on, so nothing is sent. Choose Automatic or Confirm first.")
        if self.state != "on": raise Refused("VerseView is not connected.")
        if e is None or e.get("state") not in ("waiting", "valid", "failed", "ack"): e = self.note("ref", label(ref), ref=ref, said="", heard="", lang="", match=None, sure=None, state="detected", note="", maybe=[], maybe_text="", ms={}, correction=False, auto=False, t=time.time())
        e.update(ref=ref, text=label(ref), auto=False, t=time.time(), ms={}); self.drop("The operator chose another verse"); self.add(e)
    async def hide(self):
        if not self.link or self.state != "on": raise Refused("VerseView is not connected.")
        self.drop("The verse was hidden"); self.ours_until = time.time() + 3
        try: t = await self.link.hide()
        finally: self.ours_until = time.time() + .5
        try: self.see(await self.link.shown(), ours=True)
        except (Refused, NoAnswer): pass
        self.last = None; self.note("wall", "Hidden. " + ("VerseView shows nothing now." if self.now.empty else f"VerseView said: {t[:80]}")); self.status()
    def stop(self):
        self.stopped = True; self.drop("Emergency stop")
        if self.timer: self.timer.cancel(); self.timer = None
        self.note("error", "Emergency stop: automation and listening are off", False); self.status()
    def go_on(self): self.stopped = self.paused = False; self.taken = 0; self.note("mode", "Automation continues"); self.status()
    def pause(self): self.paused = True; self.drop("Automation was paused"); self.note("mode", "Automation paused"); self.status()
