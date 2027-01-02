"""Verse Pro server: operator screen, output page and live control."""
import asyncio, json, os, re, sys, time, webbrowser
from collections import deque
from pathlib import Path
from urllib.parse import urlparse
from aiohttp import web, WSMsgType
from .bible import Bible, QuoteFinder
from .books import CODES, NAMES
from .connect import OBS, VMix, ProPresenter
from .listen import Listener, devices
from .parser import Parser, tidy
ROOT = Path(__file__).parents[1]; PORT = int(os.environ.get("VERSEPRO_PORT", 4510))
DEFAULTS = {"primary": "taov", "secondary": "eng-kjv2006", "langs": ["ta", "en"], "auto": True, "threshold": 0.8, "quotes": True, "device": None, "channel": 0,
  "style": "navy", "layout": "lower", "scale": 1.0, "names": False, "tone": "", "bg": "", "dim": 0.3, "stay": False, "fonts": {"ta": "", "te": "", "ml": "", "en": "", "hi": "", "kn": ""}, "network": False,
  "obs": {"on": False, "host": "127.0.0.1", "port": 4455, "password": ""},
  "vmix": {"on": False, "host": "127.0.0.1", "port": 8088, "input": "", "ref_field": "Headline.Text", "text_field": "Description.Text", "text2_field": "", "overlay": ""},
  "propresenter": {"on": False, "host": "127.0.0.1", "port": 50001, "message": "Verse Pro", "stage": False}}
LOOK = ("style", "layout", "scale", "names", "tone", "bg", "dim", "stay", "fonts")
CONNECT = {"obs": OBS, "vmix": VMix, "propresenter": ProPresenter}
class App:
    def __init__(self, settings_file=None):
        self.file = Path(settings_file or ROOT / "data/settings.json"); self.s = json.loads(json.dumps(DEFAULTS))
        if self.file.exists():
            for k, v in json.loads(self.file.read_text(encoding="utf-8")).items():
                if k in DEFAULTS: self.s[k] = {**DEFAULTS[k], **v} if isinstance(DEFAULTS[k], dict) else v
        self.bible = Bible(); ids = list(self.bible.by_id)
        if self.s["primary"] not in ids: self.s["primary"] = next((v["id"] for v in self.bible.versions if v["lang"] == "ta"), ids[0])
        if self.s["secondary"] and self.s["secondary"] not in ids: self.s["secondary"] = ""
        self.parser = Parser(self.bible.counts); self.quote = None
        self.now = None; self.visible = False; self.queue = []; self.history = deque(maxlen=60); self.n = 0
        self.clients = {}; self.tail = ""; self.tail_time = 0; self.utter = {}; self.prev_ids = set(); self.loop = None; self.status = {"text": "Not listening", "ok": True}; self.link = {}; self.said = deque(maxlen=40); self.pushing = None
        self.listener = Listener(self._text, self._level, self._status, langs=self.s["langs"])
    # ---- from the listening thread
    def _later(self, f, *a): self.loop.call_soon_threadsafe(f, *a)
    def _text(self, *a): self._later(self.heard, *a)
    def _level(self, x): self._later(self.send, {"level": round(x, 3)})
    def _status(self, t, ok): self._later(self.set_status, t, ok)
    def set_status(self, t, ok): self.status = {"text": t, "ok": ok, "on": self.listener.run}; self.send({"status": self.status})
    # ---- references in speech
    def heard(self, text, lang, final, late=0):
        text = tidy(text); t0 = time.time(); self.send({"heard": {"text": text, "lang": lang, "final": final, "late": round(late, 2)}})
        tail = self.tail + " " if self.tail and t0 - self.tail_time < 12 else ""
        ctx = self.now and tuple(self.now[:3]); refs = [r for r in self.parser.parse(tail + text, ctx) if r.end > len(tail)]
        ids = set()
        for r in refs:
            ids.add(r.id)
            if r.kind != "ref":
                if final: self.found(r, text)
                continue
            old = self.utter.setdefault((r.book, r.chapter), set())  # shown already from these same words
            if (r.verse, r.end_verse) in old or (not r.verse and old): continue
            after = len((tail + text)[r.end:].strip(" .,"))
            # wait for the end of the sentence when more may follow: a chapter without a verse, or "twenty…" that may become "twenty eight"
            growing = not r.verse or (after == 0 and not r.text[-1:].isdigit() and max(r.verse, r.end_verse) % 10 == 0)
            settled = final or after > (25 if r.verse else 45) or (r.id in self.prev_ids and not growing)
            if settled: old.add((r.verse, r.end_verse)); self.found(r, text)
        self.prev_ids = ids
        if final:
            self.tail = text[-45:].split(" ", 1)[-1] if len(text) > 45 else text
            self.tail_time = t0; self.utter = {}; self.prev_ids = set(); self.said.append(text)
            if self.s["quotes"] and not refs and self.quote: self.suggest(" ".join(list(self.said)[-2:]))
    def suggest(self, text):
        q = max((x for x in (self.quote.find(text, v) for v in self.quote.index) if x), key=lambda x: x["confidence"], default=None)
        if not q or (self.now and tuple(self.now[:3]) == q["ref"]) or any(i["ref"][:3] == list(q["ref"]) for i in self.queue): return
        self.enqueue([*q["ref"], 0], q["confidence"], text[-120:], "quote")
    def found(self, r, text):
        if r.kind in ("next", "prev"):
            if self.now and self.s["auto"]: self.step(1 if r.kind == "next" else -1)
            return
        ref = [r.book, r.chapter, r.verse or 1, r.end_verse]
        if self.now == ref and self.visible: return
        if self.s["auto"] and r.confidence >= self.s["threshold"]: self.show(ref, "heard", r.confidence, r.text)
        else:
            for c, v in r.also if r.verse else r.also[:1]: self.enqueue([r.book, c, v, 0], r.confidence, r.text, "heard")
            self.enqueue(ref, r.confidence, r.text, "heard")
    def enqueue(self, ref, conf, said, kind):
        if any(i["ref"] == ref for i in self.queue): return
        self.n += 1
        self.queue = [{"id": self.n, "ref": ref, "label": self.bible.label(self.lang, *ref), "text": self.bible.passage(self.s["primary"], *ref)["text"][:160], "confidence": conf, "said": said, "kind": kind}] + self.queue[:7]
        self.send({"queue": self.queue})
    @property
    def lang(self): return self.bible.by_id[self.s["primary"]]["lang"]
    # ---- the screen
    def show(self, ref, how="manual", conf=None, said=""):
        b, c, v, e = ref
        if (b, c) not in self.bible.counts: return
        v = max(1, min(v, self.bible.counts[(b, c)])); e = min(e, self.bible.counts[(b, c)], v + 7) if e > v else 0
        self.now = [b, c, v, e]; self.visible = True
        self.queue = [q for q in self.queue if q["ref"][:3] != self.now[:3]]
        self.n += 1; self.history.appendleft({"id": self.n, "ref": self.now, "label": self.bible.label(self.lang, *self.now), "time": time.strftime("%H:%M"), "how": how, "confidence": conf, "said": said})
        self.publish(); self.send({"queue": self.queue, "history": list(self.history)})
    def step(self, d):
        if self.now:
            b, c, v, e = self.now; self.show([*self.bible.step(b, c, max(v, e) if d > 0 else v, d), 0], "step")
    def slide(self):
        if not self.now: return None
        b, c, v, e = self.now; one = self.bible.passage(self.s["primary"], *self.now)
        two = self.bible.passage(self.s["secondary"], *self.now) if self.s["secondary"] else None
        return {"at": self.now, "parts": [x for x in (one, two) if x and x["text"]], "last": self.bible.counts[(b, c)]}
    def look(self): return {k: self.s[k] for k in LOOK}
    def publish(self):
        self.send({"slide": self.slide(), "visible": self.visible, "look": self.look()}, True)
        if self.pushing and not self.pushing.done(): self.pushing.cancel()
        self.pushing = asyncio.ensure_future(self.push())
    async def push(self):
        sl = self.slide(); p = sl["parts"] if sl else []
        flat = {"ref": " / ".join(x["ref"] for x in p), "text": p[0]["text"] if p else "", "text2": p[1]["text"] if len(p) > 1 else ""}
        async def one(k):
            try: c = CONNECT[k](self.s[k]); await (c.show(flat) if self.visible and p else c.clear()); self.link[k] = {"ok": True, "text": "Connected"}
            except asyncio.CancelledError: raise
            except Exception as e: self.link[k] = {"ok": False, "text": str(e) or "No answer"}
            self.send({"link": self.link})
        await asyncio.gather(*(one(k) for k in ("vmix", "propresenter") if self.s[k]["on"]))
    def send(self, msg, everyone=False):
        t = json.dumps(msg, ensure_ascii=False)
        for ws, role in list(self.clients.items()):
            if (everyone or role == "operator") and not ws.closed: asyncio.ensure_future(self._send(ws, t))
    async def _send(self, ws, t):
        try: await ws.send_str(t)
        except Exception: self.clients.pop(ws, None)
    def public(self):
        s = json.loads(json.dumps(self.s)); s["obs"]["password"] = "••••" if s["obs"]["password"] else ""; return s
    def save(self): self.file.write_text(json.dumps(self.s, ensure_ascii=False, indent=1), encoding="utf-8")
    async def command(self, m, reply):
        do = m.get("do")
        if do == "show": self.show([int(x) for x in m["ref"]], m.get("how", "manual"))
        elif do == "step": self.step(1 if m["d"] > 0 else -1)
        elif do == "clear": self.visible = False; self.publish()
        elif do == "again" and self.now: self.visible = True; self.publish()
        elif do == "drop": self.queue = [q for q in self.queue if q["id"] != m["id"]]; self.send({"queue": self.queue})
        elif do == "find": await reply({"results": self.search(m["text"])})
        elif do == "near": await reply({"near": self.near(int(m["b"]), int(m["c"]))})
        elif do == "say": self.heard(m["text"], m.get("lang", "ta"), True)
        elif do == "listen":
            if m["on"]: self.listener.langs = list(self.s["langs"]); self.listener.start(self.s["device"], self.s["channel"]); self.set_status("Starting…", True)
            else: self.listener.stop(); self.set_status("Not listening", True)
        elif do == "set":
            for k, v in m["values"].items():
                if k not in DEFAULTS: continue
                if k in ("primary", "secondary") and v and v not in self.bible.by_id: continue
                if isinstance(DEFAULTS[k], dict):
                    if v.get("password") == "••••": v.pop("password")
                    self.s[k].update({a: b for a, b in v.items() if a in DEFAULTS[k]})
                else: self.s[k] = v
            self.save(); self.send({"settings": self.public()})
            if {"device", "langs", "channel"} & m["values"].keys() and self.listener.run: await self.command({"do": "listen", "on": True}, reply)
            if {"primary", "secondary"} & m["values"].keys(): await self.index_quotes(); self.publish()
            elif set(LOOK) & m["values"].keys(): self.send({"look": self.look()}, True)
        elif do in ("test", "add"):
            k = m["what"]
            try:
                c = CONNECT[k](self.s[k])
                text = await (c.test() if do == "test" else c.add(f"http://127.0.0.1:{PORT}/output") if k == "obs" else c.add()); self.link[k] = {"ok": True, "text": text}
            except Exception as e:
                self.link[k] = {"ok": False, "text": str(e) if isinstance(e, RuntimeError) else f"No answer from { {"obs": "OBS", "vmix": "vMix", "propresenter": "ProPresenter"}[k] } at {self.s[k]['host']}:{self.s[k]['port']}. Is it open, and is its network control switched on?"}
            self.send({"link": self.link})
    def near(self, b, c):
        """A chapter for the grid: how many chapters the book has, and how each verse begins."""
        c = max(1, min(c, self.parser.chapters[b])); n = self.bible.counts[(b, c)]; vs = [self.bible.verse(self.s["primary"], b, c, v) for v in range(1, n + 1)]
        return {"b": b, "c": c, "chapters": self.parser.chapters[b], "books": NAMES[self.lang], "text": [x[2][:90] if x else "" for x in vs]}
    def search(self, text):
        r = self.parser.parse(text, self.now and tuple(self.now[:3]))
        if r: refs = [[x.book, x.chapter, x.verse or 1, x.end_verse] for x in r if x.kind == "ref"]
        else:
            words = [w for w in text.lower().split() if len(w) > 1]; refs = []
            for ver in filter(None, (self.s["primary"], self.s["secondary"])):
                for k, (_, t) in self.bible.v[ver].items():
                    if words and all(w in t.lower() for w in words): refs.append([*k, 0])
                    if len(refs) >= 20: break
        return [{"ref": x, "label": self.bible.label(self.lang, *x), "text": self.bible.passage(self.s["primary"], *x)["text"][:200]} for x in refs[:20]]
    async def index_quotes(self):
        vs = [v for v in (self.s["primary"], self.s["secondary"]) if v]
        self.quote = await asyncio.get_running_loop().run_in_executor(None, QuoteFinder, self.bible, vs)
def local(req): return req.remote in ("127.0.0.1", "::1")
OWN = ROOT / "data/own"; KINDS = {".jpg": "i", ".jpeg": "i", ".png": "i", ".webp": "i", ".gif": "i", ".mp4": "v", ".webm": "v", ".mov": "v", ".m4v": "v"}
def own_routes():
    """The user's own background pictures and videos: kept in data/own, changed only from this computer, readable by the screens."""
    def check(req):
        o = req.headers.get("Origin")
        if not local(req) or req.host.split(":")[0] not in ("localhost", "127.0.0.1") or (o and urlparse(o).netloc != req.host): raise web.HTTPForbidden()
    def find(req):
        n = req.match_info["id"]; p = OWN / n
        if not re.fullmatch(r"[iv]\d+\.\w+", n) or not p.is_file(): raise web.HTTPNotFound()
        return p
    names = lambda: json.loads((OWN / "names.json").read_text(encoding="utf-8")) if (OWN / "names.json").exists() else {}
    def keep(n): (OWN / "names.json").write_text(json.dumps(n, ensure_ascii=False), encoding="utf-8")
    async def lst(req): check(req); return web.json_response([{"id": k, "name": v} for k, v in names().items() if (OWN / k).is_file()])
    async def add(req):
        check(req); name = req.query.get("name", "")[:80]; ext = Path(name).suffix.lower()
        if ext not in KINDS: return web.json_response({"error": "Use a picture (JPG, PNG, WEBP) or a video (MP4, WEBM)."}, status=400)
        OWN.mkdir(parents=True, exist_ok=True); i = f"{KINDS[ext]}{time.time_ns() // 1000}{ext}"; tmp = OWN / (i + ".part")
        try:
            with tmp.open("wb") as f:
                async for b in req.content.iter_chunked(1 << 20): f.write(b)
            tmp.replace(OWN / i)
        finally: tmp.unlink(missing_ok=True)
        keep({**names(), i: Path(name).stem}); return web.json_response({"id": i})
    async def drop(req): check(req); p = find(req); p.unlink(); keep({k: v for k, v in names().items() if k != p.name}); return web.json_response({})
    async def get(req): return web.FileResponse(find(req))
    return [web.get("/own", lst), web.post("/own", add), web.delete("/own/{id}", drop), web.get("/own/{id}", get)]
def make(app):
    page = lambda f: (lambda r: web.FileResponse(ROOT / "web" / f, headers={"Cache-Control": "no-cache"}))
    async def ws(req):
        role = "operator" if req.query.get("role") == "operator" else "output"
        o = req.headers.get("Origin"); same = not o or urlparse(o).netloc == req.host
        if role == "operator" and (not local(req) or not same or req.host.split(":")[0] not in ("localhost", "127.0.0.1")): raise web.HTTPForbidden(text="The control screen only works on the Verse Pro computer.")
        w = web.WebSocketResponse(heartbeat=20, max_msg_size=100000); await w.prepare(req); app.clients[w] = role
        reply = lambda m: w.send_str(json.dumps(m, ensure_ascii=False))
        first = {"slide": app.slide(), "visible": app.visible, "look": app.look()}
        if role == "operator": first |= {"settings": app.public(), "queue": app.queue, "history": list(app.history), "status": app.status, "link": app.link, "versions": app.bible.versions, "devices": await asyncio.get_running_loop().run_in_executor(None, safe_devices), "books": [{"n": n, "c": app.parser.chapters[i]} for i, n in enumerate(NAMES["en"])]}
        await reply(first)
        try:
            async for m in w:
                if m.type == WSMsgType.TEXT and role == "operator":
                    try: await app.command(json.loads(m.data), reply)
                    except Exception as e: await reply({"error": f"{type(e).__name__}: {e}"})
        finally: app.clients.pop(w, None)
        return w
    async def up(a): app.loop = asyncio.get_running_loop(); a["q"] = asyncio.create_task(app.index_quotes())
    async def down(a): app.listener.stop()
    a = web.Application(); a.add_routes([web.get("/", page("operator.html")), web.get("/output", page("output.html")), web.get("/ws", ws), web.get("/looks.js", page("looks.js")), *(web.static("/" + d, ROOT / "web" / d) for d in ("fonts", "bg", "looks") if (ROOT / "web" / d).is_dir()), *own_routes()])
    a.on_startup.append(up); a.on_cleanup.append(down); return a
def safe_devices():
    try: return devices()
    except Exception: return []
def main():
    import socket
    with socket.socket() as x:
        if x.connect_ex(("127.0.0.1", PORT)) == 0: print("Verse Pro is already running. Opening it in the browser."); webbrowser.open(f"http://localhost:{PORT}"); return
    app = App(); host = "0.0.0.0" if app.s["network"] else "127.0.0.1"
    print(f"\n  Verse Pro is running\n  Control screen:  http://localhost:{PORT}\n  Output page:     http://localhost:{PORT}/output\n\n  Keep this window open. Close it to stop.\n")
    if "--no-browser" not in sys.argv:
        import threading; threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    web.run_app(make(app), host=host, port=PORT, print=None)
if __name__ == "__main__": main()
