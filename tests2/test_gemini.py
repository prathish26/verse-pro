import array, asyncio, json, math, random, pytest
from pathlib import Path
from aiohttp import web
from scriptureconnect import gemini as G
from scriptureconnect.engine import Engine
from tests2.mock_gemini import Fake
R = random.Random(1)
def sound(sec, loud=.2): return [array.array("h", [int(32767 * (loud * math.sin(i / 9) + R.uniform(-.001, .001))) for i in range(1600)]).tobytes() for _ in range(round(sec * 10))]
quiet = lambda sec: sound(sec, 0)
def cut(frames): c = G.Cutter(); return [len(p) / 32000 for f in frames if (p := c.add(f))]
def test_cutter_pauses(): assert len(cut(quiet(1) + sound(2) + quiet(1) + sound(1.5) + quiet(1))) == 2
def test_cutter_silence_and_knock(): assert cut(quiet(20)) == [] and cut(quiet(1) + sound(.1) + quiet(2)) == []
def test_cutter_long_speech_loses_nothing():
    a = sound(5) + sound(.1, .01) + sound(14) + quiet(1); p = cut(quiet(1) + a); assert max(p) <= 8.1 and 19 <= sum(p) <= 20.5 and len(p) >= 3
def test_cutter_loud_hall(): assert len(cut(sound(8, .02) + sound(2, .3) + sound(1, .02) + sound(2, .3) + sound(1, .02))) >= 2
@pytest.mark.parametrize("id", ["en01", "en02", "ta02", "ta09", "ta16"])
def test_cutter_keeps_real_voice(id):
    from versepro.listen import read_audio
    import numpy as np
    a = (read_audio(f"tests/audio/{id}.wav") * 32767).astype("<i2"); z = np.zeros(16000, "<i2"); x = np.concatenate([z, a, z]); c = G.Cutter(); got = b"".join(p for i in range(0, len(x) - 1600, 1600) if (p := c.add(x[i:i + 1600].tobytes())))
    e = lambda v: float((np.frombuffer(v, "<i2").astype(float) ** 2).sum()); assert e(got) > .99 * e(a.tobytes())
def test_clean():
    assert G.clean("-", 3) == G.clean("[music]", 3) == G.clean("", 3) == G.clean("word " * 100, 2) == ""
    assert G.clean(" யோவான் 3 அதிகாரம் 16 வசனம் ", 4) == "யோவான் 3 அதிகாரம் 16 வசனம்"
async def setup(fake, heard, said, notes, monkeypatch):
    r = web.AppRunner(fake.app()); await r.setup(); s = web.TCPSite(r, "127.0.0.1", 0); await s.start(); monkeypatch.setattr(G, "BASE", f"http://127.0.0.1:{s._server.sockets[0].getsockname()[1]}/")
    return r, G.Gemini(lambda *a: heard.append(a), lambda t, ok, hush=False: said.append((t, ok, hush)), notes.append)
def play(g, frames):
    for f in frames: g.feed(f)
def run(fake, go, monkeypatch):
    heard, said, notes = [], [], []
    async def all():
        r, g = await setup(fake, heard, said, notes, monkeypatch)
        try: await go(g, heard, said, notes)
        finally: await g.close(); await r.cleanup()
    asyncio.run(asyncio.wait_for(all(), 30))
SAY = lambda n: sum((sound(1) + quiet(.8) for _ in range(n)), quiet(.5))
def test_order_is_kept(monkeypatch):
    f = Fake([(.6, "John 3:16"), (.02, "-"), (.05, "சங்கீதம் 23")])
    async def go(g, h, s, n): await g.start("test-key", "auto"); play(g, SAY(3)); await asyncio.sleep(1); assert h == [("John 3:16", "en", True), ("சங்கீதம் 23", "ta", True)] and s == [("Listening", True, False)] and f.most == 3 and not g.row
    run(f, go, monkeypatch)
def test_wrong_and_missing_key(monkeypatch):
    async def go(g, h, s, n):
        await g.start("wrong-secret", "auto"); assert not g.on and s[-1][1:] == (False, True) and "did not accept" in s[-1][0] and "wrong-secret" not in str(s + n)
        await g.start("", "auto"); assert "Add your Gemini key" in s[-1][0]; assert await g.once("test-key") == "gemini-3.5-flash-lite"
    run(Fake(), go, monkeypatch)
def test_newer_model_when_ours_is_gone(monkeypatch):
    async def go(g, h, s, n): assert await g.check("test-key") == "gemini-4.0-flash-lite"
    run(Fake(model="gemini-4.0-flash-lite"), go, monkeypatch)
def test_pause_drops_what_is_on_its_way(monkeypatch):
    async def go(g, h, s, n): await g.start("test-key", "auto"); play(g, SAY(1)); await asyncio.sleep(.1); g.hush(); await asyncio.sleep(.6); play(g, SAY(1)); assert h == [] and not g.jobs
    run(Fake([(.4, "John 3:16")]), go, monkeypatch)
def test_short_trouble_is_repeated(monkeypatch):
    f = Fake(["John 3:16"]); f.fail = [503]
    async def go(g, h, s, n): await g.start("test-key", "auto"); play(g, SAY(1)); await asyncio.sleep(.4); assert len(h) == 1 and n == []
    run(f, go, monkeypatch)
def test_limit_is_told_once_and_recovers(monkeypatch):
    f = Fake(["John 3:16"]); f.fail = [429]
    async def go(g, h, s, n):
        await g.start("test-key", "auto"); play(g, SAY(1)); await asyncio.sleep(.3); assert "limit" in n[0] and not s[-1][1] and g.on; play(g, SAY(1)); await asyncio.sleep(.2); assert f.got == []
        g.rest = 0; play(g, SAY(1)); await asyncio.sleep(.3); assert len(h) == 1 and s[-1][:2] == ("Listening", True) and len(n) == 1
    run(f, go, monkeypatch)
def test_slow_internet_does_not_pile_up(monkeypatch):
    f = Fake([(2, "x")] * 9)
    async def go(g, h, s, n): await g.start("test-key", "auto"); play(g, SAY(8)); await asyncio.sleep(.2); assert len(g.row) == 5 and "too slow" in n[0]
    run(f, go, monkeypatch)
def test_key_is_hidden(tmp_path):
    e = Engine(tmp_path / "s.json"); told = []; e.tell = told.append; e.set({"gemkey": "secret1", "speech": "gemini"}); e.set({"gemkey": "••••"}); assert e.s["gemkey"] == "secret1" and "secret1" not in json.dumps(told) and Engine(tmp_path / "s.json").s["gemkey"] == "secret1"
