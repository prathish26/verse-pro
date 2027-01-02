"""The local bridge: serves the dashboard to this computer only and talks to VerseView."""
import asyncio, importlib.util, json, os, subprocess, sys, threading, time, webbrowser
from pathlib import Path
from urllib.parse import urlparse
from aiohttp import web, WSMsgType
from . import VERSION
from .adapters import NoAnswer, Refused
from .adapters.verseview import find_here, parse_url
from .engine import Engine
from .gemini import Gemini, Trouble
from .refs import label
ROOT = Path(__file__).parents[1]; WEB = Path(__file__).parent / "web"; PORT = int(os.environ.get("CONNECT_PORT", 4550))

class Ears:
    """Listening on this computer with the Verse Pro listener, when it is installed (needs an NVIDIA card)."""
    def __init__(self, engine, tell): self.e, self.tell, self.l, self.beat, self.guard, self.on = engine, tell, None, 0, None, False
    @staticmethod
    def there(): return all(importlib.util.find_spec(x) for x in ("faster_whisper", "sounddevice", "soxr"))
    def start(self):
        from versepro.listen import Listener
        loop = asyncio.get_running_loop(); later = lambda f, *a: loop.call_soon_threadsafe(f, *a)
        def level(x): self.beat = time.time(); later(self.tell, {"level": round(x, 3)})
        self.l = self.l or Listener(lambda t, la, fin, late: later(self._heard, t, la, fin), level, lambda t, ok: later(self._say, t, ok))
        self.l.langs = {"auto": ["ta", "en"]}.get(self.e.s["lang"], [self.e.s["lang"]]); self.on = True; self.beat = time.time() + 120
        self.l.start(self.e.s["device"], self.e.s["channel"])
        if not self.guard or self.guard.done(): self.guard = asyncio.create_task(self._guard())
    def _heard(self, t, la, fin):
        if self.on: self.e.heard(t, la, fin)
    def _say(self, t, ok):
        if t == "Listening": self.beat = time.time()
        if self.on: self.tell({"mic": {"text": t, "ok": ok, "on": self.on}})
    async def _guard(self):
        """The microphone was pulled out: try again until it is back."""
        while self.on:
            await asyncio.sleep(2)
            if self.on and time.time() - self.beat > 5:
                self.tell({"mic": {"text": "No sound comes from the microphone. Trying again…", "ok": False, "on": True}}); self.e.note("error", "No sound from the microphone", False)
                self.l.stop(); await asyncio.sleep(1)
                if self.on: self.start()
    def stop(self):
        self.on = False
        if self.l: self.l.stop()

def make(engine):
    clients = set()
    def tell(m):
        t = json.dumps(m, ensure_ascii=False)
        for w in list(clients):
            if not w.closed: asyncio.ensure_future(push(w, t))
    async def push(w, t):
        try: await w.send_str(t)
        except Exception: clients.discard(w)
    engine.tell = tell; ears = Ears(engine, tell)
    gem = Gemini(lambda t, la, fin: engine.stopped or engine.heard(t, la, fin), lambda t, ok, hush=False: tell({"mic": {"text": t, "ok": ok, "on": not hush, "hush": hush}}), lambda t: engine.note("error", t, False))
    def check(req):
        o = req.headers.get("Origin")
        if req.remote not in ("127.0.0.1", "::1") or req.host.split(":")[0] not in ("localhost", "127.0.0.1") or (o and urlparse(o).netloc != req.host): raise web.HTTPForbidden(text="The dashboard only opens on the computer where it runs.")
    def hello():
        d = []
        if ears.there():
            try: from versepro.listen import devices; d = devices()
            except Exception: d = []
        return {"version": VERSION, "settings": engine.public(), "log": list(engine.log)[-400:], "pc": ears.there(), "devices": d}
    async def do(m, say):
        k = m.get("do"); e = engine
        if k == "heard":
            if not e.stopped: e.heard(m["text"], m.get("lang", "ta"), bool(m["final"]), m.get("sure"))
        elif k == "set":
            e.set(m["values"])
            if ears.on and {"lang", "device", "channel"} & m["values"].keys(): ears.start()
            if e.s["speech"] != "pc" and ears.on: ears.stop()
            if e.s["speech"] != "gemini" or "gemkey" in m["values"]: gem.hush()
        elif k == "url": h, p = parse_url(m["url"]); e.set({"host": h, "url": m["url"].strip(), "where": "same" if h in ("127.0.0.1", "localhost", "::1") else "lan", **({"port": p} if p else {})}); await say({"parsed": {"host": h, "port": p}})
        elif k == "test": await say({"test": await e.test()})
        elif k == "connect": await e.connect()
        elif k == "disconnect": await e.disconnect()
        elif k == "find":
            f = await find_here(); await say({"found": [{"host": h, "port": p} for h, p in f]})
        elif k == "trial": await say({"trial": await e.trial()})
        elif k == "trust": await e.trust()
        elif k == "report": from .diagnose import report; await say({"report": await report(e.s["host"], e.s["port"], e.s["timeout"], e.s["pin"])})
        elif k == "project":
            x = e.entry(m["id"]) if m.get("id") else None; e.project(x["maybe"] if x and m.get("maybe") and x["maybe"] else m.get("ref") or x["ref"], x if not m.get("maybe") else None)
        elif k == "ignore":
            x = e.entry(m["id"])
            if x and x.get("state") in ("waiting", "valid", "failed"): e.mark(x, "ignored", "Ignored by the operator")
        elif k == "typed":
            h = e.find.typed(m["text"], e.spoken)
            await say({"typed": {"text": m["text"], "state": h.state if h else "none", "label": label(h.ref) if h else "", "ref": list(h.ref) if h else None, "reason": h.reason if h else "No Bible reference found. Write it like John 3:16 or யோவான் 3:16."}})
        elif k == "hide": await e.hide()
        elif k == "pause": e.pause()
        elif k == "go": e.go_on()
        elif k == "gemini":
            if m["on"]: await gem.start(e.s["gemkey"], e.s["lang"])
            else: gem.hush()
        elif k == "gemtest":
            try: t = {"ok": True, "text": f"The key works. Model: {await Gemini(None, None, None).once(e.s['gemkey'])}"}
            except Trouble as x: t = {"ok": False, "text": str(x)}
            await say({"gemtest": t})
        elif k == "stop": ears.stop(); gem.hush(); e.stop(); tell({"mic": {"text": "Stopped", "ok": True, "on": False, "hush": True}})
        elif k == "listen":
            if m["on"]:
                if not ears.there(): raise Refused("Listening on this computer is not installed here. Choose “Chrome” instead.")
                ears.start(); e.note("mic", "Listening started")
            else: ears.stop(); tell({"mic": {"text": "Not listening", "ok": True, "on": False}}); e.note("mic", "Listening stopped")
        elif k == "mic": e.note("mic" if m.get("ok", True) else "error", str(m["text"])[:200], m.get("ok", True))
        elif k == "clear": e.log.clear(); tell({"log": []})
    async def ws(req):
        check(req); w = web.WebSocketResponse(heartbeat=20, max_msg_size=200000); await w.prepare(req)
        say = lambda m: w.send_str(json.dumps(m, ensure_ascii=False)); await say(await asyncio.get_running_loop().run_in_executor(None, hello)); clients.add(w); engine.status(); jobs = set()
        async def one(m):
            try: await do(m, say)
            except (Refused, NoAnswer, ValueError) as x: await say({"error": str(x)})
            except Exception as x: await say({"error": f"{type(x).__name__}: {x}"})
        try:
            async for m in w:
                if m.type == WSMsgType.BINARY: gem.feed(m.data); continue
                if m.type != WSMsgType.TEXT: continue
                d = json.loads(m.data)
                if d.get("do") in ("test", "connect", "find", "report", "trial", "hide", "gemtest") or d.get("do") == "gemini" and d.get("on"): t = asyncio.create_task(one(d)); jobs.add(t); t.add_done_callback(jobs.discard)   # these wait for the network
                else: await one(d)
        finally: clients.discard(w)
        return w
    async def page(req):
        check(req); n = req.match_info.get("name") or "index.html"; f = WEB / n
        if n not in ("index.html", "app.js", "speech.js", "tap.js", "pcm.js", "style.css") or not f.is_file(): raise web.HTTPNotFound()
        return web.FileResponse(f, headers={"Cache-Control": "no-cache"})
    async def up(app):
        loop = asyncio.get_running_loop(); usual = lambda l, c: None if isinstance(c.get("exception"), ConnectionError) else l.default_exception_handler(c); loop.set_exception_handler(usual)   # a closed browser window is not an error
        if engine.s["reconnect"] and engine.s["port"] and engine.file and engine.file.exists(): asyncio.create_task(engine.connect())
        async def tick():
            while True: await asyncio.sleep(1); clients and engine.status()
        app["tick"] = asyncio.create_task(tick())
    async def down(app): app["tick"].cancel(); ears.stop(); await gem.close(); await engine.disconnect(False)
    a = web.Application(); a.add_routes([web.get("/ws", ws), web.static("/fonts", ROOT / "web/fonts"), web.get("/", page), web.get("/{name}", page)]); a.on_startup.append(up); a.on_cleanup.append(down); return a

def open_window():
    url = f"http://localhost:{PORT}/"
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        c = Path(os.environ.get(base, "?")) / "Google/Chrome/Application/chrome.exe"
        if c.exists(): subprocess.Popen([str(c), f"--app={url}"]); return
    webbrowser.open(url)
def main():
    import urllib.error, urllib.request
    try: text = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{PORT}/", timeout=2).read().decode("utf-8", "replace")
    except (urllib.error.HTTPError, TimeoutError): text = "another program"
    except OSError: text = ""
    if "<title>AI Scripture Connect" in text: print("AI Scripture Connect is already running. Opening it."); "--no-browser" in sys.argv or open_window(); return
    if text: print(f"Another program already uses port {PORT}. Close it, then start again."); return
    print(f"\n  AI Scripture Connect {VERSION} is running\n  Dashboard: http://localhost:{PORT}/\n\n  Keep this window open during the service. Close it to stop.\n", flush=True)
    if "--no-browser" not in sys.argv: threading.Timer(1.2, open_window).start()
    web.run_app(make(Engine(os.environ.get("CONNECT_SETTINGS") or ROOT / "data/scripture-connect.json")), host="127.0.0.1", port=PORT, print=None)
if __name__ == "__main__": main()
