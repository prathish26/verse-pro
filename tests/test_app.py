"""Server, control rules and the three connections (mock servers built from the official documents)."""
import asyncio, base64, hashlib, json
import pytest
from aiohttp import web, WSMsgType
from aiohttp.test_utils import TestClient, TestServer
from versepro.connect import OBS, VMix, ProPresenter
from versepro.server import App, make
@pytest.fixture(scope="module")
def base(tmp_path_factory): return App(tmp_path_factory.mktemp("s") / "settings.json")
@pytest.fixture
def app(base):
    base.now = None; base.visible = False; base.queue = []; base.history.clear(); base.tail = ""; base.utter = {}; base.prev_ids = set(); base.said.clear(); base.s["auto"] = True; base.quote = None
    return base
def run(c): return asyncio.run(c)
def on(app, f):
    async def go(): app.loop = asyncio.get_running_loop(); f(); await asyncio.sleep(0)
    run(go())
def test_partial_then_verse(app):
    def f():
        app.heard("சங்கீதம் 11", "ta", False); assert app.now is None  # may still grow to 118
        app.heard("சங்கீதம் 118", "ta", False); assert app.now is None
        app.heard("சங்கீதம் 118 ஆம்", "ta", False); assert app.now is None
        app.heard("சங்கீதம் 118 ஆம் அதிகாரம் 6 ஆம் வசனம்", "ta", False); assert app.now is None
        app.heard("சங்கீதம் 118 ஆம் அதிகாரம் 6 ஆம் வசனம்", "ta", False); assert app.now == [18, 118, 6, 0]
        app.heard("அடுத்த வசனம்", "ta", True); assert app.now == [18, 118, 7, 0]
        app.heard("கர்த்தர் நல்லவர்", "ta", True); assert app.now == [18, 118, 7, 0]
    on(app, f)
def test_split_over_a_pause(app):
    def f(): app.heard("நாம் வாசிப்போம் யோவான்", "ta", True); app.heard("3 ஆம் அதிகாரம்", "ta", True); app.heard("16 ஆம் வசனம்", "ta", True); assert app.now == [42, 3, 16, 0]
    on(app, f)
def test_ask_first(app):
    def f(): app.s["auto"] = False; app.heard("John 3:16", "en", True); assert app.now is None and app.queue[0]["ref"] == [42, 3, 16, 0]
    on(app, f)
def test_joined_verses(app):
    for (b, c), n in app.bible.counts.items():
        for v in ("taov", "tam2017", "eng-kjv2006"):
            if v in app.bible.by_id: assert all(app.bible.verse(v, b, c, x) for x in range(1, n + 1)), (v, b, c)
def test_output_cannot_control(app):
    async def go():
        async with TestClient(TestServer(make(app))) as c:
            async with c.ws_connect("/ws?role=output") as w:
                await w.receive_json(); await w.send_json({"do": "show", "ref": [0, 1, 1, 0]}); await asyncio.sleep(.1); assert app.now is None
            r = await c.get("/ws?role=operator", headers={"Origin": "http://evil.example"}); assert r.status == 403
            async with c.ws_connect("/ws?role=operator") as w:
                m = await w.receive_json(); assert m["settings"]["obs"]["password"] in ("", "••••")
                await w.send_json({"do": "show", "ref": [42, 3, 16, 0]})
                while "slide" not in (m := await w.receive_json()): pass
                assert m["slide"]["parts"][0]["ref"] == "யோவான் 3:16"
    run(go())
async def serve(routes):
    a = web.Application(); a.add_routes(routes); s = TestServer(a); await s.start_server(); return s
def test_obs():
    log = []
    async def ws(r):
        w = web.WebSocketResponse(protocols=("obswebsocket.json",)); await w.prepare(r)
        await w.send_json({"op": 0, "d": {"rpcVersion": 1, "authentication": {"challenge": "c", "salt": "s"}}})
        d = (await w.receive_json())["d"]; h = lambda x: base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
        if d["authentication"] != h(h("pw" + "s") + "c"): await w.close(code=4009); return w
        await w.send_json({"op": 2, "d": {"negotiatedRpcVersion": 1}})
        async for m in w:
            if m.type != WSMsgType.TEXT: break
            d = json.loads(m.data)["d"]; log.append((d["requestType"], d["requestData"]))
            data = {"GetVersion": {"obsVersion": "31.0"}, "GetInputList": {"inputs": []}, "GetCurrentProgramScene": {"sceneName": "Main", "currentProgramSceneName": "Main"}}.get(d["requestType"])
            await w.send_json({"op": 7, "d": {"requestType": d["requestType"], "requestId": d["requestId"], "requestStatus": {"result": True, "code": 100}, **({"responseData": data} if data else {})}})
        return w
    async def go():
        s = await serve([web.get("/", ws)]); cfg = {"host": "127.0.0.1", "port": s.port, "password": "pw"}
        assert "31.0" in await OBS(cfg).test(); await OBS(cfg).add("http://127.0.0.1:4510/output")
        assert log[-1][0] == "CreateInput" and log[-1][1]["sceneName"] == "Main" and log[-1][1]["inputSettings"]["url"].endswith("/output")
        with pytest.raises(RuntimeError, match="password"): await OBS({**cfg, "password": "no"}).test()
        await s.close()
    run(go())
def test_vmix():
    log = []
    async def api(r):
        if r.query: log.append(dict(r.query)); return web.Response(text="Function completed successfully.")
        return web.Response(text='<vmix><version>28</version><inputs><input key="k" number="1" type="GT" title="Verse"><text index="0" name="Headline.Text">a</text></input></inputs></vmix>')
    async def go():
        s = await serve([web.get("/api/", api)]); cfg = {"host": "127.0.0.1", "port": s.port, "input": "Verse", "ref_field": "Headline.Text", "text_field": "Description.Text", "text2_field": "", "overlay": "1"}
        v = VMix(cfg); assert "Verse" in await v.test(); await v.show({"ref": "யோவான் 3:16", "text": "தேவன் & அன்பு", "text2": "x"}); await v.clear()
        assert log[0] == {"Function": "SetText", "Input": "Verse", "SelectedName": "Headline.Text", "Value": "யோவான் 3:16"} and log[1]["Value"] == "தேவன் & அன்பு"
        assert [x["Function"] for x in log] == ["SetText", "SetText", "OverlayInput1In", "OverlayInput1Out"]
        with pytest.raises(RuntimeError, match="no input"): await VMix({**cfg, "input": "Nope"}).test()
        await s.close()
    run(go())
def test_propresenter():
    log = []; msgs = []
    async def post(r): b = await r.json(); b["id"]["uuid"] = "U1"; msgs.append(b); return web.json_response(b)
    async def trig(r): log.append(("trigger", await r.json())); return web.Response(status=204)
    async def clr(r): log.append(("clear", r.match_info["i"])); return web.Response(status=204)
    async def stage(r): log.append((r.method, await r.json() if r.method == "PUT" else None)); return web.Response(status=204)
    async def go():
        s = await serve([web.get("/version", lambda r: web_json({"name": "x", "host_description": "ProPresenter 7"})), web.get("/v1/messages", lambda r: web_json(msgs)), web.post("/v1/messages", post), web.post("/v1/message/U1/trigger", trig), web.get("/v1/message/{i}/clear", clr), web.put("/v1/stage/message", stage), web.delete("/v1/stage/message", stage)])
        p = ProPresenter({"host": "127.0.0.1", "port": s.port, "message": "Verse Pro", "stage": True})
        assert "not there" in await p.test(); await p.add(); assert "found" in await p.test()
        await p.show({"ref": "John 3:16", "text": "T", "text2": "E"}); await p.clear()
        assert log[0] == ("trigger", [{"name": "Reference", "text": {"text": "John 3:16"}}, {"name": "Verse", "text": {"text": "T"}}, {"name": "Second", "text": {"text": "E"}}])
        assert [x[0] for x in log] == ["trigger", "PUT", "clear", "DELETE"]; await s.close()
    run(go())
async def web_json(x): return web.json_response(x)
