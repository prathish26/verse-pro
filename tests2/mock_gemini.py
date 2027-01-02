"""A SIMULATED Google Gemini: gives prepared answers, so it says nothing about how well the real one hears."""
import base64, io, os, sys, wave
import asyncio
from aiohttp import web
class Fake:
    def __init__(self, answers=(), key="test-key", model="gemini-3.5-flash-lite"): self.answers = list(answers); self.key = key; self.model = model; self.got = []; self.raw = []; self.fail = []; self.open = 0; self.most = 0
    def app(self):
        def bad(s, t): return web.json_response({"error": {"code": s, "message": t}}, status=s)
        async def models(r):
            if r.headers.get("x-goog-api-key") != self.key: return bad(400, "API key not valid. Please pass a valid API key.")
            return web.json_response({"models": [{"name": f"models/{self.model}", "supportedGenerationMethods": ["generateContent"]}]})
        async def say(r):
            if r.headers.get("x-goog-api-key") != self.key: return bad(400, "API key not valid. Please pass a valid API key.")
            assert r.match_info["m"] == f"{self.model}:generateContent" and "key" not in r.query_string
            if self.fail: return bad(self.fail.pop(0), "no")
            j = await r.json(); w = wave.open(io.BytesIO(base64.b64decode(j["contents"][0]["parts"][0]["inlineData"]["data"]))); assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
            n = len(self.got); self.got.append(w.getnframes() / 16000); self.raw.append(w.readframes(10**9)); a = self.answers[n] if n < len(self.answers) else "-"; wait, text = a if isinstance(a, tuple) else (.05, a)
            self.open += 1; self.most = max(self.most, self.open); await asyncio.sleep(wait); self.open -= 1
            return web.json_response({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]})
        a = web.Application(client_max_size=10**7); a.add_routes([web.get("/models", models), web.post("/models/{m}", say)]); return a
if __name__ == "__main__": web.run_app(Fake(sys.argv[2:]).app(), host="127.0.0.1", port=int(sys.argv[1]), print=None)
