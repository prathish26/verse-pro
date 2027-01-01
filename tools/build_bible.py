"""Builds data/bible.sqlite from the source files in data/src."""
import json, re, sqlite3, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from versepro.books import CODES
ROOT = Path(__file__).parents[1] / "data"
V = [  # id, lang, short, title, credit
 ("taov", "ta", "Tamil O.V.", "பரிசுத்த வேதாகமம் (O.V.)", "Tamil Old Version text, from github.com/godlytalias/Bible-Database (no licence stated there)"),
 ("tam2017", "ta", "Tamil IRV", "இண்டியன் ரிவைஸ்டு வெர்ஸன்", "Indian Revised Version Tamil © 2017, 2019 Bridge Connectivity Solutions, CC BY-SA 4.0, eBible.org"),
 ("eng-kjv2006", "en", "KJV", "King James Version", "King James Version, public domain, eBible.org"),
 ("engwebp", "en", "WEB", "World English Bible", "World English Bible, public domain, eBible.org"),
 ("mal2015", "ml", "Malayalam 1910", "സത്യവേദപുസ്തകം 1910", "Sathyavedapusthakam 1910 revised © 2015 The Free Bible Foundation, CC BY-SA 4.0, eBible.org"),
 ("mal", "ml", "Malayalam IRV", "ഇന്ത്യൻ റിവൈസ്ഡ് വേർഷൻ", "Indian Revised Version Malayalam © 2017, 2019 Bridge Communication Systems, CC BY-SA 4.0, eBible.org"),
 ("tel2017", "te", "Telugu IRV", "ఇండియన్ రివైజ్డ్ వెర్షన్", "Indian Revised Version Telugu © 2017, 2019 Bridge Connectivity Solutions, CC BY-SA 4.0, eBible.org"),
 ("hin2017", "hi", "Hindi IRV", "इंडियन रिवाइज्ड वर्जन", "Indian Revised Version Hindi © 2017-2019 Bridge Connectivity Solutions, CC BY-SA 4.0, eBible.org"),
 ("kanirv", "kn", "Kannada IRV", "ಇಂಡಿಯನ್ ರಿವೈಜ್ಡ್ ವರ್ಸನ್", "Indian Revised Version Kannada © 2017, 2019 Bridge Connectivity Solutions, CC BY-SA 4.0, eBible.org"),
]
def clean(t):
    t = re.sub(r"[\[\]¶]", "", t)
    return re.sub(r"\s+", " ", t).strip()
def rows(vid):
    if vid == "taov":
        d = json.load(open(ROOT / "src/ta.json", encoding="utf-8"))
        for b, bk in enumerate(d["Book"]):
            for c, ch in enumerate(bk["Chapter"]):
                for v, vs in enumerate(ch["Verse"]):
                    yield b, c + 1, v + 1, v + 1, clean(vs["Verse"])
        return
    z = zipfile.ZipFile(ROOT / f"src/{vid}.zip")
    seen = []
    for line in z.read(f"{vid}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"(\S+) (\d+):(\d+)(?:-(\d+))?\S* (.*)", line)
        if not m:
            if line.strip(): print("  skipped", vid, line[:60])
            continue
        if m[1] not in seen: seen.append(m[1])
        a = int(m[3])
        yield seen.index(m[1]), int(m[2]), a, int(m[4] or a), clean(m[5])
    if seen != CODES: print("  book order differs", vid, [(a, b) for a, b in zip(seen, CODES) if a != b], len(seen))
if __name__ == "__main__":
    out = ROOT / "bible.sqlite"; out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.executescript("create table version(id primary key,lang,short,title,credit);create table verse(ver,b int,c int,v int,v2 int,t,primary key(ver,b,c,v)) without rowid;")
    count = {}
    for meta in V:
        if not (ROOT / "src" / ("ta.json" if meta[0] == "taov" else meta[0] + ".zip")).exists(): print("not there, left out:", meta[2]); continue
        db.execute("insert into version values(?,?,?,?,?)", meta)
        r = [x for x in rows(meta[0]) if x[4]]
        db.executemany("insert or ignore into verse values(?,?,?,?,?,?)", [(meta[0], *x) for x in r])
        count[meta[0]] = {(x[0], x[1], x[2]) for x in r}
        ref = count.get("eng-kjv2006")
        print(meta[0], len(r), "books", len({x[0] for x in r}), "chapters", len({x[:2] for x in r}))
    db.commit()
    k = count["eng-kjv2006"]
    for vid, s in count.items():
        print(vid, "missing vs KJV:", len(k - s), sorted(k - s)[:8], "extra:", len(s - k), sorted(s - k)[:8])
