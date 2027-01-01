"""SIMULATED VerseView for tests. It is NOT the real program. Written after the server code inside VerseVIEW 8.4.0.3 ("classic") and the official page
code of version 10 ("ten"): same addresses, same counting, same bare line feeds, same answers. python -m tests2.mock_verseview [classic|ten] [port]"""
import asyncio, json, sys
from urllib.parse import unquote
from versepro.books import NAMES
from scriptureconnect.refs import COUNTS
TA = NAMES["ta"]; EN = [n.replace("Psalms", "Psalm") for n in NAMES["en"]]
class Mock:
    def __init__(self, kind="classic", books=TA, pin="", two=False, both=False, shift=0, slow=0): self.kind, self.books, self.pin, self.two, self.both, self.shift, self.slow = kind, books, pin, two, both, shift, slow; self.at = None; self.log = []; self.server = None; self.port = 0; self.deaf = False; self.commands = []
    async def start(self, port=0): self.server = await asyncio.start_server(self.serve, "127.0.0.1", port or self.port); self.port = self.server.sockets[0].getsockname()[1]; return self
    async def stop(self): self.server.close(); await self.server.wait_closed()
    def slide(self, v):
        if self.two: a = (v - 1) // 2 * 2 + 1; return [x for x in (a, a + 1) if x <= COUNTS[self.at[:2]]]
        return [v]
    def content(self):
        if not self.at: return ("", "", "") if self.kind == "ten" else None
        b, c, v = self.at; return f"{NAMES['en'][b]} ( {self.books[b]} ) {c}" if self.both else f"{self.books[b]} {c}", "<BR>".join(f"{x} simulated text" for x in self.slide(v)), f"{v} simulated second text"
    def show(self, b, c, v): self.at = (b, c, v + self.shift); self.log.append(self.at)
    def reply(self, n, val):
        ten = self.kind == "ten"
        if n == "1":
            w = val.split(" "); i = 2 if w[0].isdigit() else 1; name = " ".join(w[:i]).lower(); nums = " ".join(w[i:]).replace(":", " ").split()
            b = next((k for k, x in enumerate(NAMES["en"]) if x.lower().startswith(name)), None)
            if b is None: return f"Did not find matching book name to {name}"
            if not all(x.isdigit() for x in nums): return "Invalid chapter number."
            c, v = [int(x) for x in (nums + [1, 1])[:2]]
            if (b, c) not in COUNTS: return f"Invalid chapter number for the book {self.books[b]}"
            if not 1 <= v <= COUNTS[(b, c)]: return f"Invalid verse number for {self.books[b]} {c}"
            self.show(b, c, v); return "Presenting verse..."
        if n == "8": b, c, v = map(int, val.split(":")); o = 1 if ten else 0; self.show(b - o, c + 1 - o, v + 1); return "Presenting Verse..."
        if n == "7":
            w = val.split(); b = next(k for k, x in enumerate(NAMES["en"]) if x.lower().startswith(w[0].lower())); c = int(w[1]); vs = [f"{x} simulated" for x in range(1, COUNTS[(b, c)] + 1)]
            return json.dumps([{"goodref": True, "bValue": b + 1, "chValue": c, "word": x} for x in vs]) if ten else "<break>".join(["Arial", str(b), str(c), *vs]) + "<break>"
        if n == "9":
            x = self.content()
            if ten: return json.dumps({"title": x[0], "font1": "a", "font2": "b", "content1": x[1], "content2": x[2], "content1next": "", "content2next": ""})
            return "<newelement>".join([x[0], "a", "b", x[1], x[2], ""]) if x else ""
        if n == "4": self.at = None; return "Close Activated"
        if n in "23": b, c, v = self.at; self.show(b, c, v + (1 if n == "2" else -1)); return "Next slide OK...."
    async def serve(self, r, w):
        try:
            head = (await r.readuntil(b"\r\n\r\n")).decode(); path = head.split(" ")[1]; self.commands.append(path)
            if self.deaf: await asyncio.sleep(30); return
            await asyncio.sleep(self.slow); nl = "\r\n" if self.kind == "ten" else "\n"; code = 200; body = None
            if self.pin and path == "/vvauth":
                d = json.loads(await r.readexactly(int(head.lower().split("content-length:")[1].split()[0]))); body = json.dumps({"ok": True, "token": "tok"} if d["pin"] == self.pin else {"ok": False}); code = 200 if d["pin"] == self.pin else 403
            elif self.pin and "x-vv-token: tok" not in head.lower(): code, body = 401, ""
            elif "?" in path: q = dict(x.split("=", 1) for x in path.split("?")[1].split("&")); body = self.reply(q["command"], unquote(q["value"]))
            elif path in ("/", "/index.html"): body = f"<html><title>{'VV10 Remote January 2024' if self.kind == 'ten' else 'VerseVIEW Remote 8.0.0'}</title></html>"
            elif path == "/bible_present.js": body = "var str = 'bible_present.html?command=1&value=' + ref + '?';"
            else: code, body = 404, ""
            if body is None: await asyncio.sleep(30); return      # the older server says nothing to a command it does not know
            w.write(f"HTTP/1.1 {code} OK{nl}Content-Type: text/html{nl}{nl}{body}".encode()); await w.drain()
        except (asyncio.IncompleteReadError, ConnectionError, StopIteration): pass
        finally: w.close()
if __name__ == "__main__":
    async def main():
        m = await Mock(sys.argv[1] if len(sys.argv) > 1 else "classic").start(int(sys.argv[2]) if len(sys.argv) > 2 else 50000); print(f"SIMULATED VerseView ({m.kind}) at http://127.0.0.1:{m.port}/", flush=True); await asyncio.Event().wait()
    asyncio.run(main())
