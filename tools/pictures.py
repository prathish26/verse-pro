import asyncio, aiohttp, subprocess, pathlib, shutil
c=r"C:\Program Files\Google\Chrome\Application\chrome.exe"
def shot(n,u,s):
    subprocess.run([c,"--headless=new","--disable-gpu","--force-prefers-reduced-motion","--user-data-dir="+str(pathlib.Path("shots/_"+n).resolve()),"--window-size="+s,"--timeout=4000","--screenshot="+str(pathlib.Path(f"shots/{n}.png").resolve()),u],capture_output=True,timeout=40)
    shutil.rmtree("shots/_"+n,ignore_errors=True)
async def main():
    async with aiohttp.ClientSession() as s, s.ws_connect("http://localhost:4510/ws?role=operator") as w:
        await w.send_json({"do":"again"}); await w.send_json({"do":"set","values":{"auto":False}}); await w.send_json({"do":"say","text":"யோவான் மூன்றாம் அதிகாரம் பதினாறாம் வசனத்தை வாசிப்போம்"}); await asyncio.sleep(.5)
        await asyncio.gather(asyncio.to_thread(shot,"control","http://localhost:4510/","1440,860"),asyncio.to_thread(shot,"screen","http://localhost:4510/output?solid","1920,1080"))
        await w.send_json({"do":"set","values":{"auto":True}}); await w.send_json({"do":"clear"}); await asyncio.sleep(.5)
asyncio.run(main())
