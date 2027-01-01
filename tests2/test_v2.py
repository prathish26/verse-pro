"""Every test here uses the SIMULATED VerseView of mock_verseview.py, never the real program."""
import asyncio, time, pytest
from scriptureconnect.adapters import NoAnswer, Refused
from scriptureconnect.adapters.verseview import VerseView, parse_url, resolve
from scriptureconnect.engine import Engine
from scriptureconnect.refs import Finder, label, COUNTS
from .mock_verseview import Mock, EN
F = Finder(); J = (42, 3, 16)
@pytest.mark.parametrize("text,ctx,want", [("John chapter three verse sixteen", None, ["John 3:16"]), ("யோவான் மூன்றாம் அதிகாரம் பதினாறாம் வசனம்", None, ["John 3:16"]), ("John மூன்றாம் அதிகாரம் பதினாறாம் வசனம்", None, ["John 3:16"]),
  ("First Corinthians thirteen four", None, ["1 Corinthians 13:4"]), ("Now go to Romans eight twenty-eight", None, ["Romans 8:28"]), ("Not verse sixteen, verse seventeen.", J, ["John 3:17"]), ("Next verse.", J, ["John 3:17"]),
  ("Same chapter, verse twenty.", J, ["John 3:20"]), ("Read verses one to five.", J, ["John 3:1–5"]), ("There were 300 people in the church.", J, []), ("we have 12 verses", J, []), ("Psalm 23:1–6", None, ["Psalm 23:1–6"]),
  ("யோவான் 3:16 இல்லை 3:17", None, ["John 3:17"]), ("பதினாறாம் வசனம் அல்ல பதினேழாம் வசனம்", J, ["John 3:17"]), ("Psalm 23:1 and John 3:16", None, ["Psalm 23:1", "John 3:16"]), ("Jude 24", None, ["Jude 1:24"]), ("the service is at 10:30", J, [])])
def test_words(text, ctx, want): assert [label(h.ref) for h in F.find(text, ctx) if h.state == "ok"] == want
@pytest.mark.parametrize("text", ["Genesis 23:23", "Mark 22:7", "John 3:999", "John 41", "Psalm 180", "ஆதியாகமம் 23:23"])
def test_invalid(text): h = F.find(text); assert [x.state for x in h] == ["invalid"] and h[0].reason
def test_chapter_only(): assert F.find("John chapter 3")[0].state == "chapter"
def test_address():
    assert parse_url("http://192.168.1.105:50000/") == ("192.168.1.105", 50000) and parse_url("127.0.0.1:50010/control.html") == ("127.0.0.1", 50010) and parse_url("http://church-pc/") == ("church-pc", 0)
    for bad in ("", "https://x:1/", "http://a:999999/"):
        with pytest.raises(ValueError): parse_url(bad)
    with pytest.raises(Refused, match="local network"): asyncio.run(resolve("8.8.8.8"))

async def until(f, t=4):
    end = time.time() + t
    while not f():
        assert time.time() < end, "waited too long"; await asyncio.sleep(.02)
def live(mode="auto", connect=True, **opts):
    """Runs a test with the simulated VerseView and a connected engine."""
    def deco(f):
        def run(tmp_path):
            async def go():
                kw = {k: opts[k] for k in ("kind", "books", "pin", "two", "shift") if k in opts}; m = await Mock(**kw).start(); e = Engine(tmp_path / "s.json")
                e.set({"mode": mode, "port": m.port, "hold": .6, "settle": .3, "timeout": 1, "takeover": 1, "pin": kw.get("pin", ""), **opts.get("set", {})})
                if connect: await e.connect(); assert e.state == "on", e.state_text
                try: await f(e, m)
                finally: await e.disconnect(); m.server.close()
            asyncio.run(asyncio.wait_for(go(), 40))
        run.__name__ = f.__name__; return run
    return deco
refs = lambda e: [x for x in e.log if x["kind"] == "ref"]
@live()
async def test_classic_every_book(e, m):
    for b in range(66): c = max(x for (k, x) in COUNTS if k == b); v = COUNTS[(b, c)]; await e.link.show(b, c, v); assert m.at == (b, c, v)
@live(kind="ten", books=EN)
async def test_ten_every_book(e, m):
    assert e.link.family == "ten"
    for b in range(66): c = max(x for (k, x) in COUNTS if k == b); v = COUNTS[(b, c)]; await e.link.show(b, c, v); assert m.at == (b, c, v)
@live(kind="ten", pin="1234")
async def test_pin(e, m): e.heard("John 3:16"); await until(lambda: m.at == J)
@live(connect=False, pin="1234", set={"pin": "9"})
async def test_wrong_pin(e, m): r = await e.test(); assert not r["ok"] and "PIN" in r["text"]
@live()
async def test_probe_shows_nothing(e, m): assert (await e.test())["ok"] and m.log == []
@live()
async def test_tamil_then_confirmed(e, m):
    e.heard("யோவான் மூன்றாம் அதிகாரம் பதினாறாம் வசனம்"); await until(lambda: refs(e)[0]["state"] == "confirmed"); assert m.log == [J] and set(refs(e)[0]["ms"]) == {"sent", "ack", "wall"} and refs(e)[0]["ms"]["wall"] < 1000
@live()
async def test_partial_words_wait(e, m):
    for t in ("John", "John 3", "John 3:1", "John 3:16"): e.heard(t, "en", False); await asyncio.sleep(.1)
    await until(lambda: m.log); e.heard("John 3:16", "en", True); await asyncio.sleep(.8); assert m.log == [J]
@live()
async def test_recogniser_changes_its_mind(e, m): e.heard("John 3:2", "en", False); await until(lambda: m.log); e.heard("John 3:28", "en", True); await until(lambda: len(m.log) == 2); assert m.log == [(42, 3, 2), (42, 3, 28)]
@live()
async def test_invalid_is_not_sent(e, m):
    for t in ("Mark 22:7", "Genesis 23:23", "John 3:999"): e.heard(t, "en")
    await asyncio.sleep(.3); assert m.log == [] and [x["state"] for x in refs(e)] == ["invalid"] * 3
@live()
async def test_chapter_then_verse(e, m):
    e.heard("John chapter 3", "en"); await asyncio.sleep(.2); assert m.log == []; e.heard("verse sixteen", "en"); await until(lambda: m.log == [J])
@live()
async def test_duplicate(e, m):
    e.heard("John 3:16", "en"); await until(lambda: refs(e)[0]["state"] == "confirmed"); e.heard("as John 3:16 says", "en"); await asyncio.sleep(.3); assert m.log == [J] and refs(e)[1]["state"] == "duplicate"
@live(set={"hold": 5})
async def test_correction_overtakes(e, m):
    e.heard("Psalm 23:1 and John 3:16", "en"); await until(lambda: m.log); t = time.time(); e.heard("sorry, John 3:17", "en"); await until(lambda: len(m.log) == 2); assert time.time() - t < 2 and m.log == [(18, 23, 1), (42, 3, 17)]
@live()
async def test_two_in_order(e, m): e.heard("Psalm 23:1 and John 3:16", "en"); await until(lambda: len(m.log) == 2); assert m.log == [(18, 23, 1), J]
@live()
async def test_next_verse(e, m): e.heard("John 3:36", "en"); await until(lambda: m.log); e.heard("next verse", "en"); await until(lambda: len(m.log) == 2); assert m.log[1] == (42, 4, 1)
@live("confirm")
async def test_confirm_mode(e, m):
    e.heard("John 3:16", "en"); await asyncio.sleep(.3); x = refs(e)[0]; assert m.log == [] and x["state"] == "waiting"; e.project(x["ref"], x); await until(lambda: x["state"] == "confirmed"); assert m.log == [J]
@live("preview")
async def test_testing_mode(e, m):
    e.heard("John 3:16", "en"); await asyncio.sleep(.3); assert m.log == [] and refs(e)[0]["state"] == "valid"
    with pytest.raises(Refused): e.project([42, 3, 16, 0])
@live()
async def test_manual_and_hide(e, m):
    h = e.find.typed("யோவான் 3:16"); e.project(h.ref); await until(lambda: m.at == J); await until(lambda: e.visible); await e.hide(); assert m.at is None and e.visible is False
    with pytest.raises(Refused, match="only 36"): e.project([42, 3, 99, 0])
@live()
async def test_operator_takes_over(e, m):
    e.heard("John 3:16", "en"); await until(lambda: refs(e)[0]["state"] == "confirmed"); await asyncio.sleep(.6); m.show(44, 8, 28); await until(lambda: e.taken > time.time())
    e.heard("Psalm 23:1", "en"); await asyncio.sleep(.2); assert refs(e)[-1]["state"] == "waiting" and m.at == (44, 8, 28); await asyncio.sleep(1); e.heard("Psalm 24:1", "en"); await until(lambda: m.at == (18, 24, 1))
@live()
async def test_away_and_back(e, m):
    await m.stop(); await until(lambda: e.state == "again", 8); e.heard("John 3:16", "en"); assert refs(e)[0]["state"] == "waiting"
    await m.start(); await until(lambda: e.state == "on", 12); await asyncio.sleep(.5); assert m.log == []; e.heard("Psalm 23:1", "en"); await until(lambda: m.log == [(18, 23, 1)])
@live(set={"hold": 2})
async def test_emergency_stop(e, m):
    e.heard("Psalm 23:1 and John 3:16", "en"); await until(lambda: m.log); e.stop(); e.heard("Romans 8:28", "en"); await asyncio.sleep(2.3); assert m.log == [(18, 23, 1)]
    e.project([0, 1, 1, 0]); await until(lambda: m.at == (0, 1, 1)); e.go_on(); await asyncio.sleep(.1); e.heard("Romans 8:28", "en"); await until(lambda: m.at == (44, 8, 28))
@live(shift=1)
async def test_wrong_verse_pauses(e, m): e.heard("John 3:16", "en"); await until(lambda: e.paused); assert refs(e)[0]["state"] == "failed" and "instead" in refs(e)[0]["note"]
@live(two=True)
async def test_two_verses_at_once(e, m): e.heard("John 3:16", "en"); await until(lambda: refs(e)[0]["state"] == "confirmed")
@live(books=[f"Libro{chr(65 + i % 26)}{chr(65 + i // 26)}" for i in range(66)])
async def test_unknown_book_names(e, m): e.heard("John 3:16", "en"); await until(lambda: refs(e)[0]["state"] == "confirmed")
@live()
async def test_no_answer(e, m): m.deaf = True; e.project([42, 3, 16, 0]); await until(lambda: refs(e)[0]["state"] == "failed", 6); assert m.log == []
def test_settings_stay(tmp_path):
    async def go(): e = Engine(tmp_path / "a.json"); e.set({"port": 50123, "mode": "auto", "timeout": 99}); f = Engine(tmp_path / "a.json"); assert (f.s["port"], f.s["mode"], f.s["timeout"]) == (50123, "auto", 20)
    asyncio.run(go())


def test_title_in_two_languages():
    """The form a real VerseView 8.4 uses when two Bibles are shown."""
    from scriptureconnect.adapters import Shown
    e = Engine(); ta = __import__("versepro.books", fromlist=["NAMES"]).NAMES
    for b in range(66):
        for t in (f"{ta['en'][b]} ( {ta['ta'][b]} ) 1", f"{ta['ta'][b]} ({ta['en'][b]} ) 1", f"{ta['en'][b]} 1", f"{ta['ta'][b]} 1"):
            s = Shown(t, "1 x"); assert (e.book_of(s.book), s.chapter) == (b, 1), t
    s = Shown("1 Corinthians ( 1 \u0d15\u0d4a\u0d30\u0d3f\u0d28\u0d4d\u0d24\u0d4d\u0d2f\u0d7c ) 16", "24 x"); assert (e.book_of(s.book), s.chapter, s.verses) == (45, 16, [24])


def test_same_verse_after_verseview_was_closed():
    """Seen with the real program: it was closed and opened again, and the same verse was wrongly held back as a repetition."""
    async def go():
        m = await Mock().start(); e = Engine(); e.s.update(mode="auto", port=m.port, hold=0, timeout=1); await e.connect(); e.heard("John 3:16", "en", True); await asyncio.sleep(1)
        assert m.at == (42, 3, 16); await m.stop(); end = time.time() + 15
        while e.state == "on" and time.time() < end: await asyncio.sleep(.05)
        m.at = None; await m.start()
        while e.state != "on" and time.time() < end: await asyncio.sleep(.05)
        e.heard("John 3:16", "en", True); await asyncio.sleep(1); assert m.at == (42, 3, 16); await e.disconnect(); await m.stop()
    asyncio.run(go())
