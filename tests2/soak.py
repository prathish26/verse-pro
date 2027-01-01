"""python -m tests2.soak 1..8: one quarter of an hour each of a two-hour sermon at high speed, against the SIMULATED VerseView: together 7200 finished sentences, 400 of them with a reference. Checks that none is lost, doubled or out of order."""
import asyncio, random, sys, time, tracemalloc
from scriptureconnect.engine import Engine
from scriptureconnect.refs import COUNTS, label
from .mock_verseview import Mock
async def main():
    random.seed(int(sys.argv[1])); m = await Mock().start(); e = Engine(); e.s.update(mode="auto", port=m.port, hold=0, repeat=0); await e.connect(); tracemalloc.start(); want = []; t0 = time.time()
    talk = ["There were 300 people in the church.", "அவர் 12 சீஷரை அழைத்தார்", "God is good all the time", "கர்த்தர் நல்லவர்", "I have a job for two people", "Peter and 2 friends", "we sang 3 songs", "நேற்று நான்கு பேர் சபைக்கு வந்தார்கள்"]
    keys = sorted(COUNTS); first = None
    for i in range(900):
        if i % 18 == 9:
            b, c = random.choice(keys); r = (b, c, random.randint(1, COUNTS[(b, c)])); want.append(r); text = label(r, random.choice(("en", "ta"))); e.heard(text, "en", False); e.heard(text, "en", True)
            end = time.time() + 5
            while len(m.log) < len(want) and time.time() < end: await asyncio.sleep(.005)
        else: e.heard(random.choice(talk), "en", False); e.heard(random.choice(talk), "en", True)
        if i == 200: first = tracemalloc.get_traced_memory()[0]
        if i % 50 == 0: await asyncio.sleep(0)
    await asyncio.sleep(.5); bad = [(w, g) for w, g in zip(want, m.log) if w != g]
    print(f"{len(want)} references wanted, {len(m.log)} sent, {len(bad)} different {[(label(a), label(b)) for a, b in bad[:5]]}; log {len(e.log)} entries; memory {first / 1e6:.1f} -> {tracemalloc.get_traced_memory()[0] / 1e6:.1f} MB; {time.time() - t0:.0f} s"); await e.disconnect()
asyncio.run(asyncio.wait_for(main(), 60))
