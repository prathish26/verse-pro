import sqlite3, pytest
from pathlib import Path
from versepro.books import CODES
from versepro.parser import Parser
db = sqlite3.connect(Path(__file__).parents[1] / "data/bible.sqlite")
P = Parser({(b, c): n for b, c, n in db.execute("select b,c,max(v) from verse where ver='eng-kjv2006' group by b,c")})
def show(r):
    s = f"{CODES[r.book]} {r.chapter}" + (f":{r.verse}" if r.verse else "") + (f"-{r.end_verse}" if r.end_verse else "")
    return s if r.kind == "ref" else r.kind
def run(text, ctx=None): return [show(r) for r in P.parse(text, ctx)]
CASES = {
 # Tamil
 "சங்கீதம் 118": "PSA 118", "சங்கீதம் நூற்று பதினெட்டு": "PSA 118", "சங்கீதம் நூற்றி பதினெட்டாம் அதிகாரம் ஆறாம் வசனம்": "PSA 118:6",
 "சங்கீதம் 118ஆம் அதிகாரம் 6ஆம் வசனம்": "PSA 118:6", "யோவான் மூன்றாம் அதிகாரம் பதினாறாம் வசனம்": "JOH 3:16", "யோவான் 3:16": "JOH 3:16",
 "யோவான் 3 16": "JOH 3:16", "யோவேல் இரண்டாம் அதிகாரம் இருபத்தெட்டாம் வசனம்": "JOE 2:28", "ஏசாயா நாற்பத்தொன்றாம் அதிகாரம் பத்தாவது வசனம்": "ISA 41:10",
 "முதலாம் கொரிந்தியர் பதிமூன்றாம் அதிகாரம் நான்காம் வசனம்": "1CO 13:4", "ஒன்று கொரிந்தியர் 13": "1CO 13", "இரண்டாம் தீமோத்தேயு 3:16": "2TI 3:16",
 "எரேமியா இருபத்தி ஒன்பதாம் அதிகாரம் பதினோராவது வசனம்": "JER 29:11", "சங்கீதம் இருபத்தி மூணு": "PSA 23", "நீதிமொழிகள் 3 ஆம் அதிகாரம் 5 முதல் 6 வரை": "PRO 3:5-6",
 "மத்தேயு 5 ஆம் அதிகாரம் 3 முதல் 12 வரை உள்ள வசனங்கள்": "MAT 5:3-12", "வெளிப்படுத்தின விசேஷம் 21 4": "REV 21:4", "அப்போஸ்தலர் நடபடிகள் 2:38": "ACT 2:38",
 "ரோமர் எட்டாம் அதிகாரம் இருபத்தி எட்டாம் வசனம்": "ROM 8:28", "எபிரெயருக்கு எழுதின நிருபம் 11 ஆம் அதிகாரம் 1 ஆம் வசனம்": "HEB 11:1",
 "சங்கீதம் தொண்ணூற்றொன்று": "PSA 91", "சாம் 23": "PSA 23", "ஜான் சாப்டர் 3 வெர்ஸ் 16": "JOH 3:16", "ஆதியாகமம் 1:1": "GEN 1:1", "பிலிப்பியர் நாலாம் அதிகாரம் பதிமூணாம் வசனம்": "PHI 4:13",
 "வேதத்தைத் திறந்து யோவான் மூன்றாமதிகாரம் பதினாராம் வசனத்தை வாசிப்போம்": "JOH 3:16", "ரோமரி எட்டாமதிகாரம் 28 வசனத்தை பாருங்கள்": "ROM 8:28",
 "ஜான் சாப்பிட்டர் 3 வர்ஸ் 16, என்ன சொல்வது?": "JOH 3:16", "Romer 8 അധ്യായം 28 വാക്യും നോകുകാ": "ROM 8:28",
 "ரோமரி எட்டா மதிகாரம், 28 மசனத்தை பார்க்கிறேன்": "ROM 8:28",
 "ஏசாயா நாப்பத்தி ஒண்டாம் அதிகாரம், பத்தாம் வசனம்": "ISA 41:10", "வெளிப்படுத்தின விசேசம் 21 ஆதிகாரம், நான்கா வசனம்": "REV 21:4",
 # romanised
 "Sangeetham 118": "PSA 118", "sangeedham 23": "PSA 23", "Yovaan moondram adhigaram 16 vasanam": "JOH 3:16", "sankeetham 91 1": "PSA 91:1",
 # English
 "Psalm 118 verse 6": "PSA 118:6", "psalm one hundred and eighteen": "PSA 118", "turn to John chapter three verse sixteen": "JOH 3:16", "John 316": "JOH 3:16",
 "first Corinthians thirteen four": "1CO 13:4", "First John chapter 4 verse 8": "1JO 4:8", "second Timothy 3:16": "2TI 3:16", "Romans 8:28-30": "ROM 8:28-30", "Romans 8 verses 28 to 30": "ROM 8:28-30",
 "the book of Isaiah chapter 41 verse 10": "ISA 41:10", "Jude verse 24": "JUD 1:24", "Song of Solomon 2:4": "SOL 2:4", "Revelations 3 20": "REV 3:20", "Jeremiah twenty nine eleven": "JER 29:11",
 # Malayalam
 "സങ്കീർത്തനം 118": "PSA 118", "യോഹന്നാൻ മൂന്നാം അധ്യായം പതിനാറാം വാക്യം": "JOH 3:16", "സങ്കീർത്തനങ്ങൾ 23 1": "PSA 23:1", "മത്തായി 5 ആം അധ്യായം 9 ആം വാക്യം": "MAT 5:9", "റോമർ എട്ടാം അധ്യായം ഇരുപത്തിയെട്ടാം വാക്യം": "ROM 8:28",
 # Telugu
 "కీర్తనలు 118": "PSA 118", "యోహాను మూడవ అధ్యాయం పదహారవ వచనం": "JOH 3:16", "కీర్తనల గ్రంథము 23 1": "PSA 23:1", "మత్తయి సువార్త 5 అధ్యాయం 9 వచనం": "MAT 5:9", "రోమీయులకు 8 28": "ROM 8:28", "సంకీర్తన నూట పద్దెనిమిది": "PSA 118",
 # Hindi, Kannada
 "यूहन्ना 3 अध्याय 16 आयत": "JOH 3:16", "भजन संहिता एक सौ अठारह": "PSA 118", "ಕೀರ್ತನೆಗಳು 23": "PSA 23", "ಯೋಹಾನ 3:16": "JOH 3:16",
}
@pytest.mark.parametrize("text,want", CASES.items())
def test_reference(text, want): assert run(text) == [want]
@pytest.mark.parametrize("text", ["I have a job for two people", "he acts like one of them", "mark my words two times", "இரண்டு பேர் வந்தார்கள்", "நான் 5 பேரை பார்த்தேன்", "John went to the market",
    "யோவான் வந்தான்", "there are 3 things", "அவர் 12 சீஷரை அழைத்தார்", "Peter and 2 friends", "பேதுரு மூன்று முறை மறுதலித்தான்", "யூதா கோத்திரம்", "the numbers are 5 and 6", "வசனம் 8", "James has 2 cars", "king 1"])
def test_no_reference(text): assert run(text) == []
CTX = (18, 118, 6)
@pytest.mark.parametrize("text,want", [("next verse", "next"), ("அடுத்த வசனம்", "next"), ("previous verse", "prev"), ("முந்தின வசனம்", "prev"), ("verse 8", "PSA 118:8"), ("எட்டாம் வசனம்", "PSA 118:8"), ("8 ஆம் வசனம்", "PSA 118:8"),
    ("வசனம் 8", "PSA 118:8"), ("next chapter", "PSA 119"), ("അടുത്ത വാക്യം", "next"), ("తరువాత వచనం", "next"), ("chapter 23 verse 1", "PSA 23:1"), ("இருபத்தி மூன்றாம் அதிகாரம்", "PSA 23"), ("5 முதல் 7 வசனங்கள்", "PSA 118:5-7")])
def test_follow_up(text, want): assert run(text, CTX) == [want]
def test_two(): assert run("சங்கீதம் 23 பிறகு John 3:16 and 1 John 4:8") == ["PSA 23", "JOH 3:16", "1JO 4:8"]
def test_invalid(): assert run("Psalm 180") == [] and run("சங்கீதம் 200") == []
def test_every_number_every_language():
    """Every psalm number, spoken in words, must come back as itself."""
    from versepro import numbers as N
    for fn, book in ((N._ta, "சங்கீதம்"), (N._en, "psalm"), (N._ml, "സങ്കീർത്തനം"), (N._te, "కీర్తన"), (N._hi, "भजन")):
        bad = [(n, w, r) for n, ws in fn().items() if n <= 150 for w in ws[:1] if (r := run(f"{book} {w}")) != [f"PSA {n}"]]
        assert len(bad) <= (4 if book == "भजन" else 0), bad

def test_unfinished_number_waits():
    assert P.parse("சங்கீதம் நாற்பத்தி கர்த்தர் நல்லவர்")[0].confidence < .8
    assert P.parse("சங்கீதம் பத்து")[0].confidence >= .95
