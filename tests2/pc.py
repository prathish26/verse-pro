"""Listening on this computer (Whisper on the graphics card) with the recorded test clips, into the SIMULATED VerseView."""
import asyncio, json, threading, time
from versepro.listen import Listener, read_audio
from scriptureconnect.engine import Engine
from scriptureconnect.refs import label
from .mock_verseview import Mock
CLIPS = {c[0]: c[3] for c in json.load(open("tests/clips.json", encoding="utf-8"))}
async def main():
    m = await Mock().start(); e = Engine(); e.s.update(mode="auto", port=m.port, hold=0); await e.connect(); loop = asyncio.get_running_loop(); said = []
    L = Listener(lambda t, la, f, late: loop.call_soon_threadsafe(e.heard, t, la, f), lambda x: None, lambda t, ok: said.append(t)); await loop.run_in_executor(None, L.load)
    for i in ("ta02", "ta09", "ta12", "ta16", "en01", "en04"):
        n = len(e.log); L.start(file=f"tests/audio/{i}.wav", speed=1.5); end = time.time() + 14
        while (L.run or len(said) == 0) and time.time() < end: await asyncio.sleep(.05)
        await asyncio.sleep(.5); print(i, "wanted", CLIPS[i] or "nothing", "|", "; ".join(f"{x['text']} {x['state']}" for x in list(e.log)[n:] if x["kind"] == "ref") or "nothing"); e.spoken = None; e.tail = ""
    L.stop(); await e.disconnect()
asyncio.run(asyncio.wait_for(main(), 100))
