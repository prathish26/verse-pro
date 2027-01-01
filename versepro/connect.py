"""OBS (WebSocket 5), vMix (HTTP API) and ProPresenter 7 (HTTP API) connections."""
import asyncio, base64, hashlib, json, uuid
import xml.etree.ElementTree as ET
import aiohttp
T = aiohttp.ClientTimeout(total=3)
class OBS:
    def __init__(self, cfg): self.url, self.pw = f"ws://{cfg['host']}:{cfg['port']}", cfg.get("password", "")
    async def call(self, *requests):
        async with aiohttp.ClientSession() as s, s.ws_connect(self.url, protocols=("obswebsocket.json",), timeout=aiohttp.ClientWSTimeout(ws_close=3)) as ws:
            d = (await ws.receive_json(timeout=3))["d"]; ident = {"rpcVersion": 1, "eventSubscriptions": 0}
            if a := d.get("authentication"):
                h = lambda x: base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
                ident["authentication"] = h(h(self.pw + a["salt"]) + a["challenge"])
            await ws.send_json({"op": 1, "d": ident}); m = await ws.receive(timeout=3)
            if m.type != aiohttp.WSMsgType.TEXT: raise RuntimeError("OBS refused the password" if ws.close_code == 4009 else f"OBS closed the connection ({ws.close_code})")
            out = []
            for kind, data in requests:
                if callable(data): data = data(out)
                rid = uuid.uuid4().hex
                await ws.send_json({"op": 6, "d": {"requestType": kind, "requestId": rid, "requestData": data or {}}})
                while True:
                    r = await ws.receive_json(timeout=3)
                    if r["op"] == 7 and r["d"]["requestId"] == rid: break
                if not r["d"]["requestStatus"]["result"]: raise RuntimeError(f"OBS: {r['d']['requestStatus'].get('comment', kind)}")
                out.append(r["d"].get("responseData") or {})
            return out
    async def test(self):
        r = await self.call(("GetVersion", None)); return f"Connected to OBS {r[0].get('obsVersion', '')}"
    async def add(self, url, w=1920, h=1080, name="Verse Pro"):
        have = await self.call(("GetInputList", {"inputKind": "browser_source"}))
        st = {"url": url, "width": w, "height": h, "shutdown": False, "restart_when_active": False}
        if any(i["inputName"] == name for i in have[0]["inputs"]):
            await self.call(("SetInputSettings", {"inputName": name, "inputSettings": st})); return "The Verse Pro source in OBS is updated"
        await self.call(("GetCurrentProgramScene", None), ("CreateInput", lambda o: {"sceneName": o[0].get("sceneName") or o[0]["currentProgramSceneName"], "inputName": name, "inputKind": "browser_source", "inputSettings": st, "sceneItemEnabled": True}))
        return "Verse Pro is added to your current OBS scene"
class VMix:
    def __init__(self, cfg): self.cfg, self.url = cfg, f"http://{cfg['host']}:{cfg['port']}/api/"
    async def call(self, fn=None, **kw):
        async with aiohttp.ClientSession(timeout=T) as s, s.get(self.url, params={"Function": fn, **kw} if fn else None) as r:
            t = await r.text()
            if r.status != 200: raise RuntimeError(f"vMix refused: {t[:80]}")
            return t
    async def test(self):
        x = ET.fromstring(await self.call()); n = self.cfg.get("input")
        names = [i.get("title") for i in x.iter("input") if i.find("text") is not None]
        if n and not any(n in (i.get("title"), i.get("number"), i.get("key")) for i in x.iter("input")): raise RuntimeError(f"vMix is connected, but it has no input called “{n}”. Titles found: {', '.join(names) or 'none'}")
        return f"Connected to vMix {x.findtext('version', '')}. Titles: {', '.join(names) or 'none'}"
    async def show(self, s):
        i = self.cfg["input"]
        for f, v in ((self.cfg["ref_field"], s["ref"]), (self.cfg["text_field"], s["text"]), (self.cfg.get("text2_field"), s["text2"])):
            if f: await self.call("SetText", Input=i, SelectedName=f, Value=v)
        if self.cfg.get("overlay"): await self.call(f"OverlayInput{self.cfg['overlay']}In", Input=i)
    async def clear(self):
        if self.cfg.get("overlay"): await self.call(f"OverlayInput{self.cfg['overlay']}Out")
class ProPresenter:
    def __init__(self, cfg): self.cfg, self.url = cfg, f"http://{cfg['host']}:{cfg['port']}"
    async def call(self, method, path, body=None):
        async with aiohttp.ClientSession(timeout=T) as s, s.request(method, self.url + path, json=body) as r:
            if r.status >= 300: raise RuntimeError(f"ProPresenter answered {r.status} for {path}")
            return json.loads(await r.text() or "null") if r.status == 200 else None
    async def find(self):
        return next((m["id"]["uuid"] for m in await self.call("GET", "/v1/messages") if m["id"]["name"] == self.cfg["message"]), None)
    async def test(self):
        v = await self.call("GET", "/version")
        return f"Connected to ProPresenter on {v.get('host_description') or v.get('name')}. Message “{self.cfg['message']}”: {'found' if await self.find() else 'not there yet – press “Create message”'}"
    async def add(self):
        if await self.find(): return "The message is already in ProPresenter"
        tok = [{"name": n, "text": {"text": ""}} for n in ("Reference", "Verse", "Second")]
        await self.call("POST", "/v1/messages", {"id": {"name": self.cfg["message"], "uuid": "", "index": 0}, "message": "{Reference}\n{Verse}\n{Second}", "tokens": tok, "theme": {"name": "Default", "uuid": "", "index": 0}, "visible_on_network": True, "is_active": False})
        return "The message is created. Choose its look in ProPresenter under Messages."
    async def show(self, s):
        u = await self.find()
        if not u: raise RuntimeError(f"ProPresenter has no message called “{self.cfg['message']}”")
        await self.call("POST", f"/v1/message/{u}/trigger", [{"name": n, "text": {"text": v}} for n, v in (("Reference", s["ref"]), ("Verse", s["text"]), ("Second", s["text2"]))])
        if self.cfg.get("stage"): await self.call("PUT", "/v1/stage/message", f"{s['ref']}  {s['text']}")
    async def clear(self):
        if u := await self.find(): await self.call("GET", f"/v1/message/{u}/clear")
        if self.cfg.get("stage"): await self.call("DELETE", "/v1/stage/message")
