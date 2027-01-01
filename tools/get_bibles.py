"""Downloads the public domain and CC BY-SA Bible texts from eBible.org into data/src."""
import urllib.request
from pathlib import Path
D = Path(__file__).parents[1] / "data/src"; D.mkdir(parents=True, exist_ok=True)
for v in ("tam2017", "eng-kjv2006", "engwebp", "mal2015", "mal", "tel2017", "hin2017", "kanirv"):
    f = D / f"{v}.zip"
    if f.exists(): continue
    print("downloading", v, flush=True); r = urllib.request.Request(f"https://ebible.org/Scriptures/{v}_vpl.zip", headers={"User-Agent": "Mozilla/5.0"}); t = f.with_suffix(".part"); t.write_bytes(urllib.request.urlopen(r, timeout=60).read()); t.replace(f)
