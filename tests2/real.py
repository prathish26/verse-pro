"""Against a REAL VerseView with its remote enabled, through the whole program. It shows many verses on its screen!
python -m tests2.real 127.0.0.1 50000 [first book] [last book]"""
import asyncio, sys
from scriptureconnect.engine import Engine
from scriptureconnect.refs import COUNTS, label
async def main():
    e = Engine(); e.s.update(mode="auto", host=sys.argv[1], port=int(sys.argv[2]), hold=0, repeat=0); await e.connect(); print(e.state, flush=True); right = 0; bad = []; ms = []
    async def go(ref):
        nonlocal right
        n = len(e.log); e.project(ref)
        for _ in range(100):
            await asyncio.sleep(.03); x = [i for i in list(e.log)[n:] if i["kind"] == "ref"]
            if x and x[-1]["state"] in ("confirmed", "failed", "invalid"): break   # "ack" comes just before "confirmed"
        if x and x[-1]["state"] == "confirmed": right += 1; ms.append(x[-1]["ms"]["wall"])
        else: bad.append((label(ref), x and (x[-1]["state"], x[-1]["note"]), e.now.title)); e.go_on()
    a, z = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 65)
    for b in range(a, z + 1):
        c = max(c for x, c in COUNTS if x == b); await go((b, 1, 1)); await go((b, c, COUNTS[(b, c)]))
    print(f"first and last verse of books {a}-{z}: {right} confirmed, {len(bad)} not:", bad[:14]); ms.sort(); ms and print(f"until confirmed: middle {ms[len(ms)//2]} ms, slowest {ms[-1]} ms")
    await go((42, 3, 16)); x = e.now; print("John 3:16 ->", repr(x.title), repr(x.text[:60]), repr(x.text2[:40])); await e.hide(); await asyncio.sleep(1.5); print("after Hide, empty:", e.now.empty); await e.disconnect()
asyncio.run(asyncio.wait_for(main(), 85))
