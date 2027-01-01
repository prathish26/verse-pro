"""Spoken numbers 1-176 in Tamil, English, Malayalam, Telugu and Hindi, as phonetic keys."""
from .phonetic import key
def _ta():
    u = "ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது".split()
    alt = {1: ["ஒன்னு", "ஒண்ணு", "ஒண்டு", "முதலாம்", "முதலாவது", "முதல்"], 2: ["ரெண்டு", "ரெண்டாவது", "ரெண்டாம்"], 3: ["மூணு", "மூணாவது", "மூணாம்"], 4: ["நாலு", "நாலாவது", "நாலாம்"], 5: ["அஞ்சு", "அஞ்சாவது", "அஞ்சாம்"], 9: ["ஒம்பது"]}
    teens = {10: "பத்து", 11: "பதினொன்று", 12: "பன்னிரண்டு", 13: "பதிமூன்று", 14: "பதினான்கு", 15: "பதினைந்து", 16: "பதினாறு", 17: "பதினேழு", 18: "பதினெட்டு", 19: "பத்தொன்பது"}
    alt.update({11: ["பதினொன்னு", "பதினொண்ணு", "பதினோராம்", "பதினோராவது", "பதினொராம்"], 12: ["பன்னெண்டு", "பன்னிரெண்டு"], 13: ["பதிமூணு"], 14: ["பதினாலு"], 15: ["பதினஞ்சு"], 19: ["பத்தொம்பது"]})
    tens = {20: ("இருபது", "இருபத்து", "இருபத்தி"), 30: ("முப்பது", "முப்பத்து", "முப்பத்தி"), 40: ("நாற்பது", "நாற்பத்து", "நாற்பத்தி", "நாப்பது", "நாப்பத்தி"), 50: ("ஐம்பது", "ஐம்பத்து", "ஐம்பத்தி", "அம்பது", "அம்பத்தி"), 60: ("அறுபது", "அறுபத்து", "அறுபத்தி"), 70: ("எழுபது", "எழுபத்து", "எழுபத்தி"), 80: ("எண்பது", "எண்பத்து", "எண்பத்தி", "எம்பது", "எம்பத்தி"), 90: ("தொண்ணூறு", "தொண்ணூற்று", "தொண்ணூத்தி", "தொன்னூறு", "தொன்னூற்றி")}
    f = {i + 1: [w] + alt.get(i + 1, []) for i, w in enumerate(u)}
    for n, w in teens.items(): f[n] = [w] + alt.get(n, [])
    for t, ws in tens.items():
        f[t] = list(ws)
        for i in range(1, 10): f[t + i] = [a + b for a in ws for b in f[i]] + [a + b[1:] for a in ws for b in f[i][:1] if b[0] in "ஒஐஆஏஎஇ"]
    joined = {"ஒ": "ொ", "இ": "ி", "ஐ": "ை", "ஆ": "ா", "ஏ": "ே", "எ": "ெ"}
    for t, ws in tens.items():
        for i in range(1, 10):
            for b in f[i]:
                if b[0] in joined: f[t + i] += [w[:-1] + joined[b[0]] + b[1:] for w in ws if w[-1] in "ுி"]
    f[100] = ["நூறு", "நூற்று", "நூத்தி", "நூற்றி"]
    for n in range(101, 177): f[n] = [h + w for h in ("நூற்று", "நூத்தி", "நூற்றி") for w in f[n - 100]] + [h + joined[w[0]] + w[1:] for h in ("நூற்ற", "நூத்த") for w in f[n - 100] if w[0] in joined]
    f = {n: [w.replace("ற்றா", "ற்றா") for w in ws] for n, ws in f.items()}
    for n, ws in f.items():  # ordinals: மூன்றாம், மூன்றாவது, மூன்றில்
        f[n] = ws + [w[:-1] + e for w in ws if w.endswith("ு") for e in ("ாம்", "ா", "ாவது", "ில்", "ாவதாக", "ாவதில்")] + [w[:-1] + "ாம்" for w in ws if w.endswith("ி")]
    return f
def _en():
    u = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    o = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split()
    t = dict(zip(range(20, 100, 10), "twenty thirty forty fifty sixty seventy eighty ninety".split()))
    f = {i + 1: [a, b] for i, (a, b) in enumerate(zip(u, o))}
    for n, w in t.items():
        f[n] = [w, w[:-1] + "ieth"]
        for i in range(1, 10): f[n + i] = [w + x for x in f[i]]
    f[100] = ["hundred", "onehundred", "hundredth"]
    for n in range(101, 177): f[n] = [h + w for h in ("onehundred", "onehundredand", "hundredand", "hundred") for w in f[n - 100]]
    return f
def _ml():
    u = "ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് പതിനൊന്ന് പന്ത്രണ്ട് പതിമൂന്ന് പതിനാല് പതിനഞ്ച് പതിനാറ് പതിനേഴ് പതിനെട്ട് പത്തൊമ്പത്".split()
    t = dict(zip(range(20, 100, 10), "ഇരുപത് മുപ്പത് നാല്പത് അമ്പത് അറുപത് എഴുപത് എൺപത് തൊണ്ണൂറ്".split()))
    j = {"ഒ": "ൊ", "അ": "", "ആ": "ാ", "ഏ": "േ", "എ": "െ"}
    f = {i + 1: [w] for i, w in enumerate(u)}
    f[1] += ["ഒന്നാം", "ഒന്നാമത്തെ"]; f[9] += ["ഒൻപത്"]
    for n, w in t.items():
        f[n] = [w]
        b = "തൊണ്ണൂറ്റി" if n == 90 else w[:-1] + "ത്തി"
        for i in range(1, 10):
            f[n + i] = [b + f[i][0]] + ([b[:-1] + j[f[i][0][0]] + f[i][0][1:], b + "യ" + j[f[i][0][0]] + f[i][0][1:]] if f[i][0][0] in j else [])
    f[100] = ["നൂറ്"]
    for n in range(101, 177): f[n] = ["നൂറ്റി" + w for w in f[n - 100]] + ["നൂറ്റ" + j[w[0]] + w[1:] for w in f[n - 100] if w[0] in j]
    return {n: ws + [w[:-1] + e for w in ws if w.endswith("്") for e in ("ാം", "ാമത്തെ", "ാമത്", "")] for n, ws in f.items()}
def _te():
    u = "ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది".split()
    t = dict(zip(range(20, 100, 10), "ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై".split()))
    f = {i + 1: [w] for i, w in enumerate(u)}
    f[1] += ["మొదటి", "ఒకటవ"]; f[14] += ["పధ్నాలుగు"]; f[16] += ["పదహారవ"]
    for n, w in t.items():
        f[n] = [w]
        for i in range(1, 10): f[n + i] = [w + x for x in f[i]]
    f[100] = ["వంద", "నూరు", "వందవ"]
    for n in range(101, 177): f[n] = [h + w for h in ("నూట", "వంద") for w in f[n - 100]]
    return {n: ws + [(w[:-1] if w[-1] in "ుి" else w) + "వ" for w in ws] + [w + "వ" for w in ws] + [w[:-1] + "ో" for w in ws if w[-1] in "ుి"] for n, ws in f.items()}
def _hi():
    w = ("एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
         "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
    f = {i + 1: [x] for i, x in enumerate(w)}
    f[1] += ["पहला", "पहले", "पहली"]; f[2] += ["दूसरा", "दूसरे", "दूसरी"]; f[3] += ["तीसरा", "तीसरे"]; f[4] += ["चौथा", "चौथे"]
    f[100] = ["सौ", "एकसौ"]
    for n in range(101, 177): f[n] = ["एकसौ" + x for x in f[n - 100]]
    return {n: ws + [x + "वें" for x in ws] + [x + "वां" for x in ws] for n, ws in f.items()}
def build():
    """{script: {phonetic key: value}}. Kept apart because Telugu "7" sounds like Tamil "8"."""
    def table(*fns):
        out, bad = {}, set()
        for fn in fns:
            for n, ws in fn().items():
                for w in ws:
                    k = key(w)
                    if out.setdefault(k, n) != n: bad.add(k)
        return {k: n for k, n in out.items() if k not in bad}
    return {"latin": table(_en, _ta), "ta": table(_ta, _en), "ml": table(_ml), "te": table(_te), "hi": table(_hi)}
RAW = {w: n for fn in (_hi, _te, _ml) for n, ws in fn().items() for w in ws}  # exact spelling, for words that sound alike
