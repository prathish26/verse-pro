"""Asks the running VerseView how it talks and writes that down. Only reads, except the one test verse, and that only after a yes.
python -m scriptureconnect.diagnose [address from VerseView]"""
import asyncio, re, sys, time
from pathlib import Path
from .adapters import NoAnswer, Refused
from .adapters.verseview import VerseView, find_here, parse_url
ASK = [("Start page", ""), ("Control page", "control.html"), ("Its program", "bible_present.js"), ("Its reference program", "bible_reference.js"), ("Read John 3 (command 7)", "bible_present.html?command=7&value=John%203?"), ("What is on the screen (command 9)", "index.html?command=9&value=0?")]
async def report(host, port, timeout=4, pin=""):
    """A text with everything needed to support this version. Holds no PIN and no address."""
    a = VerseView(host, port, timeout, pin); out = [f"AI Scripture Connect report, {time.strftime('%Y-%m-%d %H:%M')}", "Connection: " + ("this computer" if host in ("127.0.0.1", "localhost") else "local network")]
    try: p = await a.probe(); out += [f"Recognised: {p.ok}, kind: {p.family or '-'}, name: {p.name or '-'}", p.text, *p.notes]
    except (Refused, NoAnswer) as e: return "\n".join([*out, str(e)]).replace(host, "<address>")
    for name, path in ASK:
        try: t = await a.get(path)
        except (Refused, NoAnswer) as e: t = f"({e})"
        out += ["", f"===== {name}: /{path} ({len(t)} characters)", t[:60000 if path.endswith(".js") else 3000]]
    return "\n".join(out).replace(host, "<address>")
async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else ""
    if not url:
        f = await find_here(); print("\nVerseView found at:", ", ".join(f"http://{h}:{p}/" for h, p in f) or "nothing found by itself")
        url = input("\nType or paste the address VerseView shows under Remote VerseVIEW" + (" (Enter = the one above)" if f else "") + ": ").strip() or (f"http://{f[0][0]}:{f[0][1]}/" if f else "")
    try: host, port = parse_url(url)
    except ValueError as e: return print(e)
    text = await report(host, port); print("\n" + text.split("\n\n=====")[0])
    a = VerseView(host, port)
    try: p = await a.probe()
    except (Refused, NoAnswer): p = None
    if p and p.family and input("\nShow John 3:16 on the wall now as a test? Type yes: ").strip().lower() == "yes":
        try: text += "\n\n===== Test verse John 3:16\n" + await a.show(42, 3, 16); await asyncio.sleep(1.5); x = await a.shown(); text += f"\nVerseView then reports: {x.title!r} {x.text[:80]!r}"
        except (Refused, NoAnswer) as e: text += f"\n{e}"
        text += "\nThe person at the screen saw: " + input("What does the wall show? "); print(await a.hide() if input("Close it again? Type yes: ").strip().lower() == "yes" else "Left open.")
    f = Path.cwd() / f"verseview-report-{time.strftime('%Y%m%d-%H%M')}.txt"; f.write_text(text, encoding="utf-8"); print(f"\nSaved: {f}\nSend this file back. It holds no password and no address.")
if __name__ == "__main__": asyncio.run(main())
