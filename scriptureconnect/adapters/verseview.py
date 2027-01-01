"""VerseView's own remote control ("Remote VerseVIEW"), the one a phone browser uses.

Plain HTTP GET, commands by number:  /bible_present.html?command=N&value=X?
Sources: the official page code and readme (github.com/verseview/remoteverseview10), and the server code inside VerseVIEW 8.4.0.3.

  1  show a verse, value "John 3 16"; answers "Presenting verse..." or an error text
  4  close the presentation              7  read a chapter (shows nothing)
  8  show a verse, value book:chapter:verse by position          9  read what is on the screen now

Versions count differently in command 8. Up to version 8: John 3:16 = 42:2:15. Version 10: 43:3:15. A wrong guess shows a wrong
chapter, so nothing is sent before command 7 has told which kind answers. Older versions are sent command 1, which has no positions.
Version 10.1 and 11 can ask for a PIN: POST /vvauth {"pin"} gives a token for the header X-VV-Token."""
import asyncio, html, ipaddress, json, re, socket, time
from urllib.parse import quote, urlsplit
from versepro.books import NAMES
from . import Adapter, NoAnswer, Probe, Refused, Shown

BOOK = [("Song" if n.startswith("Song") else "Psalm" if n.startswith("Psalm") else n) for n in NAMES["en"]]   # one word, as VerseView cuts at spaces
JOHN = 42

def parse_url(text):
    """(host, port) from a pasted Remote Control address; port 0 when it is not in there."""
    t = text.strip()
    u = urlsplit(t if "//" in t else "//" + t)
    if not u.hostname: raise ValueError("This is not a web address. Copy it exactly as VerseView shows it, for example http://192.168.1.105:50000/")
    if u.scheme not in ("", "http"): raise ValueError("VerseView uses an address that starts with http://")
    try: return u.hostname, u.port or 0
    except ValueError: raise ValueError("The port in this address is not a number from 1 to 65535.")

async def resolve(host):
    """Only this computer or the local network; never an address on the internet."""
    try: found = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError: raise NoAnswer(f"The name “{host}” was not found on this network.")
    ips = sorted({x[4][0].split("%")[0] for x in found}, key=lambda i: ":" in i)
    if not ips or not all((ipaddress.ip_address(i).is_private or ipaddress.ip_address(i).is_loopback) and not ipaddress.ip_address(i).is_unspecified for i in ips):
        raise Refused(f"{host} is not on your local network. VerseView must run on this computer or in the same network.")
    return ips[0]

def unhtml(t): return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>", "\n", t or ""))).strip()

class VerseView(Adapter):
    name = "VerseView"; can = frozenset({"hide", "shown"})
    def __init__(self, host, port, timeout=4.0, pin="", trusted=""):
        self.host, self.port, self.timeout, self.pin, self.trusted = host, int(port or 0), float(timeout), str(pin or ""), trusted
        self.family = ""; self.token = ""; self.lock = asyncio.Lock(); self.latency = 0; self.ip = ""
    # ---- one request. Written by hand, because the older server sends headers with bare line feeds and no length.
    async def _raw(self, head, body=b""):
        r, w = await asyncio.open_connection(self.ip, self.port)
        try:
            w.write(head.encode("ascii") + body); await w.drain(); data = b""
            while True:
                part = await r.read(65536); data += part
                m = re.search(rb"\r?\n\r?\n", data)
                n = re.search(rb"(?i)content-length:\s*(\d+)", data[:m.start()]) if m else None
                if not part or (n and len(data) >= m.end() + int(n[1])) or len(data) > 4_000_000: break
        finally: w.close()
        if not m: raise Refused("The answer was not understood.")
        top, rest = data[:m.start()].decode("latin-1"), data[m.end():]
        if re.search(r"(?i)transfer-encoding:\s*chunked", top):
            out = b""
            while (k := re.match(rb"([0-9a-fA-F]+)[^\r\n]*\r\n", rest)) and int(k[1], 16): n = int(k[1], 16); out += rest[k.end():k.end() + n]; rest = rest[k.end() + n + 2:]
            rest = out
        s = re.match(r"HTTP/\S+ (\d+)", top)
        if not s: raise Refused("This is not a web server.")
        return int(s[1]), rest.decode("utf-8", "replace")
    async def get(self, path):
        async with self.lock:
            if not self.port: raise Refused("The port is missing. VerseView shows it beside the address, after the colon.")
            self.ip = self.ip or await resolve(self.host); t0 = time.perf_counter(); host = f"[{self.host}]" if ":" in self.host else self.host
            ask = lambda: self._raw(f"GET /{path} HTTP/1.1\r\nHost: {host}:{self.port}\r\nAccept: */*\r\n" + (f"X-VV-Token: {self.token}\r\n" if self.token else "") + "Connection: close\r\n\r\n")
            try:
                code, text = await asyncio.wait_for(ask(), self.timeout)
                if code == 401:
                    if not self.pin: raise Refused("VerseView asks for its Remote PIN. Type it in the connection settings.")
                    body = json.dumps({"pin": self.pin}).encode()
                    c, t = await asyncio.wait_for(self._raw(f"POST /vvauth HTTP/1.1\r\nHost: {host}:{self.port}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n", body), self.timeout)
                    try: d = json.loads(t)
                    except ValueError: d = {}
                    if c == 429: raise Refused("VerseView blocks the PIN for a while after too many wrong tries.")
                    token = str(d.get("token", "")) if d.get("ok") else ""
                    if not re.fullmatch(r"[\x21-\x7e]{1,500}", token): raise Refused("VerseView did not accept the PIN.")
                    self.token = token; code, text = await asyncio.wait_for(ask(), self.timeout)
            except asyncio.TimeoutError: raise NoAnswer(f"VerseView did not answer within {self.timeout:g} seconds.")
            except ConnectionRefusedError: raise NoAnswer(f"Nothing answers at {self.host}:{self.port}. Is VerseView open, and is Remote VerseVIEW enabled with exactly this address and port?")
            except OSError: self.ip = ""; raise NoAnswer(f"No connection to {self.host}:{self.port}.")
            self.latency = round((time.perf_counter() - t0) * 1000)
            if code != 200: raise Refused(f"VerseView answered with error {code}.")
            return text
    def command(self, n, value="0"): return self.get(f"bible_present.html?command={n}&value={quote(str(value), safe=':')}?")
    # ---- finding out who answers, without showing anything
    async def probe(self):
        self.family = ""; p = Probe(); page = ""
        try: page = await self.get("")
        except Refused as e:
            if "PIN" in str(e): raise
        title = re.search(r"(?is)<title>(.*?)</title>", page); p.name = unhtml(title[1]) if title else ""
        if not p.name or not re.search(r"(?i)verse\s?view|vv\d", page): p.notes.append("The start page does not name VerseVIEW.")
        try: chapter = await self.command(7, "John 3")
        except (Refused, NoAnswer) as e: chapter = ""; p.notes.append(f"Reading John 3: {e}")
        bits = chapter.split("<break>")
        if len(bits) > 30 and bits[1].strip() == str(JOHN) and bits[2].strip() == "3": self.family = "classic"
        else:
            try: d = json.loads(chapter)
            except ValueError: d = None
            if isinstance(d, list) and len(d) > 30 and isinstance(d[0], dict) and str(d[0].get("bValue")) == str(JOHN + 1) and str(d[0].get("chValue")) == "3": self.family = "ten"
        if self.family: p.ok = True; p.text = f"Connected to {p.name or 'VerseView'}."
        else:
            try: script = await self.get("bible_present.js")
            except (Refused, NoAnswer): script = ""
            sent = sorted({int(x) for x in re.findall(r"^(?!\s*//).*?command=(\d+)&", script, re.M)}); p.notes.append(f"Commands in its own page: {sent or 'none found'}"); p.notes.append(f"Answer to reading John 3: {chapter[:160]!r}")
            if 1 in sent:
                self.family = "classic"; p.ok = self.trusted == self.stamp(p.name)
                p.text = "Connected." if p.ok else "VerseView answers, but this version could not be recognised. Press “Show John 3:16” and check the wall once."
            else: p.text = "Something answers here, but not in a way this program knows. Save the report and send it to us." if page else "This does not look like VerseView."
        p.family = self.family; return p
    def stamp(self, name): return f"{self.host}:{self.port} {name}"
    # ---- commands
    async def show(self, b, c, v):
        if self.family == "classic": t = await self.command(1, f"{BOOK[b]} {c} {v}")
        elif self.family == "ten": t = await self.command(8, f"{b + 1}:{c}:{v - 1}")
        else: raise Refused("The connection is not verified yet.")
        t = unhtml(t)
        if not t.lower().startswith("presenting"): raise Refused(f"VerseView said: {t[:120] or 'nothing'}")
        return t
    async def hide(self): return unhtml(await self.command(4))
    async def shown(self):
        t = await self.get("index.html?command=9&value=0?")
        try: d = json.loads(t)
        except ValueError: d = None
        if isinstance(d, dict): return Shown(unhtml(str(d.get("title") or "")), unhtml(str(d.get("content1") or "")), unhtml(str(d.get("content2") or "")))
        x = t.split("<newelement>")
        return Shown(unhtml(x[0]), unhtml(x[3]), unhtml(x[4]) if len(x) > 4 else "") if len(x) >= 4 else Shown()

async def find_here():
    """Addresses where a program called VerseView listens on this computer."""
    import csv, io, subprocess
    run = lambda *a: subprocess.run(a, capture_output=True, text=True, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=15).stdout
    def look():
        names = {r[1]: r[0] for r in csv.reader(io.StringIO(run("tasklist", "/fo", "csv", "/nh"))) if len(r) > 1}; out = []
        for l in run("netstat", "-ano", "-p", "TCP").splitlines():
            f = l.split()
            if len(f) == 5 and f[3].upper() not in ("ESTABLISHED", "TIME_WAIT", "CLOSE_WAIT") and f[2].endswith(":0") and "verseview" in names.get(f[4], "").lower().replace(" ", ""):
                h, p = f[1].rsplit(":", 1); out.append(("127.0.0.1" if h == "0.0.0.0" else h, int(p)))
        return sorted(set(out))
    return await asyncio.get_running_loop().run_in_executor(None, look)
