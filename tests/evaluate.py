"""Plays test recordings through the real listening path. usage: evaluate.py [speed] [clip prefixes...]"""
import asyncio, json, subprocess, sys, tempfile, time
from pathlib import Path
from versepro.books import CODES
from versepro.server import App
here = Path(__file__).parent; speed = float(sys.argv[1]) if len(sys.argv) > 1 else 4; only = tuple(x for x in sys.argv[2:] if x not in ("hall", "near")); hall = {"hall": (.035, 12), "near": (.014, 18)}.get(next((x for x in sys.argv if x in ("hall", "near")), ""))
clips = [c for c in json.loads((here / "clips.json").read_text(encoding="utf-8")) if not only or c[0].startswith(only)]
def church(f, echo, snr):
    """The same recording with a 1.2 s hall echo and background noise. hall: microphone far away; near: microphone near the preacher."""
    import numpy as np, soundfile as sf
    a, r = sf.read(f); g = np.random.default_rng(1); n = int(r * 1.2); ir = g.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n) * echo; ir[0] = 1
    N = len(a) + n; x = np.fft.irfft(np.fft.rfft(a, N) * np.fft.rfft(ir, N), N); w = np.cumsum(g.standard_normal(N)); w -= np.convolve(w, np.ones(400) / 400, "same")
    w += g.standard_normal(N) * w.std() * .5; x += w * (x.std() / w.std()) * 10 ** (-snr / 20); o = Path(tempfile.mkdtemp()) / f.name; sf.write(o, x / abs(x).max() * .8, r); return o
async def main():
    app = App(tempfile.mkdtemp() + "/s.json"); app.loop = asyncio.get_running_loop(); await app.index_quotes(); ok = 0; delays = []
    await asyncio.to_thread(app.listener.load); import soundfile as sf; from faster_whisper.vad import get_speech_timestamps; from versepro.listen import read_audio
    for name, lang, _, want in clips:
        app.now = None; app.visible = False; app.queue = []; app.history.clear(); app.tail = ""; app.utter = {}; app.said.clear(); shown = []; heard = []
        orig = type(app).show
        app.show = lambda ref, *a, **k: (orig(app, ref, *a, **k), shown.append((time.time(), list(app.now))))
        h0 = type(app).heard
        app.heard = lambda t, l, f, late=0: (heard.append((l, t)) if f else None, h0(app, t, l, f, late))
        app.listener.langs = ["ta", "en"] if lang in ("ta", "en") else [lang, "en"]
        f = here / f"audio/{name}.wav"
        if hall: f = church(f, *hall)
        end = get_speech_timestamps(read_audio(f))[-1]["end"] / 16000
        t0 = time.time(); app.listener.start(file=f, speed=speed); await asyncio.sleep(.2)
        while app.listener.run: await asyncio.sleep(.05)
        await asyncio.sleep(.1)
        lab = lambda r: f"{CODES[r[0]]} {r[1]}:{r[2]}" + (f"-{r[3]}" if r[3] else "")
        w = want.lstrip("~"); w = w if not w or ":" in w else w + ":1"
        got = [lab(r) for _, r in shown]; sug = [lab(q["ref"]) for q in app.queue]
        good = (got[-1:] == [w] if w else not got) if not want.startswith("~") else w in sug
        ok += good; first = next((t for t, r in shown if lab(r) == w), None)
        if first and speed == 1: delays.append(first - t0 - end)
        print("OK  " if good else "MISS", name, "want", want or "nothing", "| shown", got, "| suggested", sug, f"| {delays[-1]:.1f}s after speech" if first and speed == 1 else "", "" if good and "-v" not in only else "\n      heard: " + str(heard), flush=True)
    print(f"{ok}/{len(clips)}"); print("delay after the end of speech:", [round(d, 1) for d in delays]) if delays else None
    print("GPU MB used:", subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip())
asyncio.run(main())
