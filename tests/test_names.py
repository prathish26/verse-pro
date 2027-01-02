"""What Chrome really wrote for Tamil places, and what Verse Pro has to make of it."""
import gzip, json, sys; from pathlib import Path
import pytest
R = Path(__file__).parents[1]; CODE = """
import sys, json; sys.path[:0] = [r"%s", r"%s/online"]
import online; online.post = lambda *a: None
online.start(open(r"%s/site/bible/index.json", encoding="utf-8").read(), "")
for t, others in json.loads(sys.stdin.buffer.read()):
    o = [online.mend(x, "ta") for x in others]; print(json.dumps([[online.PR.CODES[r.book], r.chapter, r.verse] for r in online.place(online.better(online.mend(t, "ta"), o))]))
""" % (R, R, R)
CASES = [("உபதியா ஒன்றாம் அதிகாரம் மூன்றாம் வசனம்", [], ["OBA", 1, 3]), ("லேபியராகவும் 24 16", ["லேவியராகமம் 24 16"], ["LEV", 24, 16]), ("முதலாம் நாளாகவும் 26 ஆம் அதிகாரம் 26 ஆம் வசனம்", [], ["1CH", 26, 26]),
 ("யோகல் ஒன்றாம் அதிகாரம் 18 ஆம் வசனம்", ["யோவேல் ஒன்றாம் அதிகாரம் 18 ஆம் வசனம்"], ["JOE", 1, 18]), ("இரண்டாம் தேதி இரண்டாம் அதிகாரம் 10 ஆம் வசனம்", [], ["2PE", 2, 10]), ("ஆதியாகமம் 21", ["ஆதியாகமம் 2 1"], ["GEN", 2, 1]), ("ஆதியாகமம் 21", [], ["GEN", 21, 0]),
 ("மார்க்யூ 2 10", [], ["MAT", 2, 10]), ("மாட்டியூட்டு 10", [], ["MAT", 2, 10]), ("மார்க் 2 10", [], ["MAR", 2, 10]), ("மேத்யூ டூ டென்", [], ["MAT", 2, 10]), ("ஜெனிசிஸ் சாப்டர் ட்வென்டி டூ அண்ட் ஒன்", [], ["GEN", 22, 1]), ("Genesis chapter 22 and 1", [], ["GEN", 22, 1]), ("யோவான் சித்ரா அதிகாரம் 16ஆம் வசனத்தை வாசிப்போம்", [], None),
 ("இன்றைக்கு இரண்டாம் தேதி 10 மணிக்கு கூட்டம்", [], None), ("எல்லாருக்கும் மூன்று நான்கு பேர் வந்தார்கள்", [], None), ("குழு செயல் இரண்டு ஆறு", ["ஜோயல் இரண்டு ஆறு"], None)]
@pytest.mark.skipif(not (R / "site/bible/index.json").exists(), reason="run tools/build_site.py first")
def test_names():
    import subprocess
    p = subprocess.run([sys.executable, "-X", "utf8", "-c", CODE], input=json.dumps([c[:2] for c in CASES]).encode(), capture_output=True, cwd=R / "site"); got = [json.loads(x) for x in p.stdout.decode().splitlines()]; assert got, p.stderr.decode()[-600:]
    assert [(c[0], g) for c, g in zip(CASES, got)] == [(c[0], [c[2]] if c[2] else []) for c in CASES]
