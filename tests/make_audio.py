"""Makes the synthetic test sermons with the local Maya voice. Run with D:/video-tools/maya-venv."""
import json, os, sys; os.environ["HF_HUB_OFFLINE"] = "1"
from pathlib import Path
import numpy as np, soundfile as sf
from maya3 import Maya3TTS
here = Path(__file__).parent; clips = json.loads((here / "clips.json").read_text(encoding="utf-8"))
t = Maya3TTS.from_pretrained("maya-research/maya2-native", max_seats=1, fuse_rope=False, fused_depth=False, capacity=640, use_graphs=False)
v = t.voices; print("voices", v() if callable(v) else v, flush=True)
for i, (n, lang, text, _) in enumerate(clips):
    p = here / f"audio/{n}.wav"
    if p.exists(): continue
    a = t.generate(text, lang=lang, voice=("Vasant", "Kayal")[i % 2], normalize=True, seed=100 + i); sf.write(p, np.asarray(a, np.float32), 24000); print(n, round(len(a) / 24000, 1), flush=True)
t.close()
