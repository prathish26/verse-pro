"""Makes the ready-to-run folder and ZIP of AI Scripture Connect for the church computer: dist/AI-Scripture-Connect(.zip).
Everything is inside (Python too); nothing is installed or downloaded there. Holds no Bible text, no settings and no PIN."""
import shutil, sys, zipfile
from pathlib import Path
R = Path(__file__).parents[1]; D = R / "dist/AI-Scripture-Connect"; base = Path(sys.base_prefix).resolve(); site = R / ".venv/Lib/site-packages"
if D.exists(): shutil.rmtree(D)
(D / "python").mkdir(parents=True); skip = shutil.ignore_patterns("__pycache__", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages", "lib2to3", "pydoc_data", "config-*", "turtle.py", "*.pyi", "*.pyx", "*.pxd", "*.c", "*.h")
for f in ("python.exe", "python3.dll", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"): shutil.copy2(base / f, D / "python" / f)
shutil.copytree(base / "Lib", D / "python/Lib", ignore=skip)
shutil.copytree(base / "DLLs", D / "python/DLLs", ignore=shutil.ignore_patterns("_test*", "tcl*", "tk*", "_tkinter*", "*.ico", "*.pdb"))
P = D / "python/Lib/site-packages"; P.mkdir()
for n in ("aiohttp", "aiohappyeyeballs", "aiosignal", "attr", "attrs", "frozenlist", "idna", "multidict", "propcache", "yarl", "rapidfuzz", "rapidfuzz.libs"): shutil.copytree(site / n, P / n, ignore=skip)
for n in site.glob("*.dist-info"):
    if n.name.split("-")[0] in ("aiohttp", "aiohappyeyeballs", "aiosignal", "attrs", "frozenlist", "idna", "multidict", "propcache", "yarl", "rapidfuzz", "typing_extensions"): shutil.copytree(n, P / n.name)
shutil.copy2(site / "typing_extensions.py", P)
shutil.copytree(R / "scriptureconnect", D / "scriptureconnect", ignore=shutil.ignore_patterns("__pycache__"))
(D / "versepro").mkdir()
for n in ("__init__", "books", "numbers", "parser", "phonetic"): shutil.copy2(R / f"versepro/{n}.py", D / f"versepro/{n}.py")
(D / "web").mkdir(); shutil.copytree(R / "web/fonts", D / "web/fonts")
for n in ("Start AI Scripture Connect.cmd", "Check VerseView.cmd", "Operator guide.html"): shutil.copy2(R / n, D / n)
z = R / "dist/AI-Scripture-Connect.zip"; z.unlink(missing_ok=True)
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as f:
    for p in sorted(D.rglob("*")):
        if p.is_file(): f.write(p, Path(D.name) / p.relative_to(D))
print(z, round(z.stat().st_size / 1e6, 1), "MB")
