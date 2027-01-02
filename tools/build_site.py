"""Makes the web version in site/ from the PC version and online/. Needs data/bible.sqlite. The Tamil O.V. text is never put in."""
import gzip, hashlib, io, json, shutil, sqlite3, zipfile
from pathlib import Path
R = Path(__file__).parents[1]; S = R / "site"; shutil.rmtree(S, ignore_errors=True); (S / "bible").mkdir(parents=True)
db = sqlite3.connect(R / "data/bible.sqlite"); vs = []; cnt = {}
for i, lang, short, title, credit in db.execute("select id,lang,short,title,credit from version"):
    if i == "taov" or not ("CC BY-SA" in credit or "public domain" in credit): continue
    rows = list(db.execute("select b,c,v,v2,t from verse where ver=? order by b,c,v", (i,))); f = f"bible/{i}.gz"
    (S / f).write_bytes(gzip.compress("\n".join("\t".join(map(str, r)) for r in rows).encode(), 9, mtime=0)); vs.append(dict(id=i, lang=lang, short=short, title=title, credit=credit, file=f))
    if i == "eng-kjv2006":
        for b, c, v, *_ in rows: cnt[(b, c)] = max(cnt.get((b, c), 0), v)
(S / "bible/index.json").write_text(json.dumps({"versions": vs, "counts": [[b, c, n] for (b, c), n in cnt.items()]}, ensure_ascii=False), encoding="utf-8")
with zipfile.ZipFile(S / "python.zip", "w", zipfile.ZIP_DEFLATED) as z:
    def put(n, p): z.writestr(zipfile.ZipInfo(n, (2027, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
    for n in ("__init__", "bible", "books", "numbers", "parser", "phonetic", "server"): put(f"versepro/{n}.py", R / f"versepro/{n}.py")
    for n in ("online", "fuzzy", "flow"): put(f"{n}.py", R / f"online/{n}.py")
def page(src, *rep):
    t = (R / "web" / src).read_text(encoding="utf-8")
    for a, b in rep: assert t.count(a) == 1, (src, a, t.count(a)); t = t.replace(a, b)
    return t
(S / "index.html").write_text(page("operator.html", ("<header><h1>", (R / "online/login.html").read_text(encoding="utf-8") + "<header><h1>"), ('<button id="done" class="main">Done</button>', '<button onclick="signOut()">Sign out</button><button id="done" class="main">Done</button>'), ('src="/output"', 'src="output.html"'), ("location.origin+'/output'", "new URL('output.html',location.href).href"), ("<script>\nconst $=", '<script src="ai.js"></script><script src="page.js"></script><script src="ears.js"></script><script src="screens.js"></script>\n<script>\nconst $=')), encoding="utf-8", newline="\n")
(S / "output.html").write_text(page("output.html", ("<script>\nconst q=", '<script src="screen.js"></script>\n<script>\nconst q=')), encoding="utf-8", newline="\n")
for n in ("page.js", "ears.js", "ear.js", "ai.js", "screens.js", "screen.js", "worker.js"): shutil.copy(R / "online" / n, S / n)
shutil.copy(R / "web/looks.js", S / "looks.js")
for n in ("fonts", "bg", "looks"): shutil.copytree(R / "web" / n, S / n)
h = hashlib.sha1(b"".join(p.read_bytes() for p in sorted(S.rglob("*")) if p.is_file())).hexdigest()[:10]
(S / "sw.js").write_text((R / "online/sw.js").read_text().replace("BUILD", h), newline="\n"); (S / ".nojekyll").touch()
print("site", h, round(sum(p.stat().st_size for p in S.rglob("*") if p.is_file()) / 1e6, 1), "MB")
