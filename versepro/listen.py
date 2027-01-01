"""Microphone capture and live transcription on the graphics card."""
import os, queue, sys, threading, time, traceback
from pathlib import Path
import numpy as np, soxr
SR = 16000
def _dlls():
    for p in sys.path:
        for d in ("cublas", "cudnn"):
            b = Path(p) / "nvidia" / d / "bin"
            if b.is_dir(): os.add_dll_directory(str(b)); os.environ["PATH"] = f"{b};" + os.environ["PATH"]
_dlls()
PROMPT = {
 "ta": "ஆதியாகமம், சங்கீதம், நீதிமொழிகள், ஏசாயா, எரேமியா, மத்தேயு, மாற்கு, லூக்கா, யோவான், அப்போஸ்தலர், ரோமர், கொரிந்தியர், எபேசியர், பிலிப்பியர், எபிரெயர், அதிகாரம், வசனம்.",
 "en": "A church sermon with Bible references: Genesis, Psalms, Isaiah, Matthew, John, Romans, Corinthians, chapter, verse.",
 "ml": "നമുക്ക് ബൈബിളിൽ നിന്ന് വായിക്കാം. സങ്കീർത്തനം, മത്തായി, യോഹന്നാൻ, റോമർ. ഈ അധ്യായം, ഈ വാക്യം.",
 "te": "మనం బైబిల్ చదువుదాం. కీర్తనలు, మత్తయి సువార్త, యోహాను సువార్త, రోమీయులకు. ఈ అధ్యాయం, ఈ వచనం.",
 "hi": "भजन संहिता, यशायाह, मत्ती, यूहन्ना, रोमियों, कुरिन्थियों, अध्याय, आयत।", "kn": "ಕೀರ್ತನೆಗಳು, ಯೆಶಾಯ, ಮತ್ತಾಯ, ಯೋಹಾನ, ಅಧ್ಯಾಯ, ವಚನ."}
def devices():
    import sounddevice as sd
    out, seen = [], set()
    apis = sd.query_hostapis()
    for want in ("Windows WASAPI", "MME", "Core Audio", "ALSA"):
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] and apis[d["hostapi"]]["name"] == want and "Mapper" not in d["name"]:
                k = d["name"][:28]
                if k not in seen: seen.add(k); out.append({"id": i, "name": d["name"], "channels": d["max_input_channels"]})
    return out
def read_audio(path):
    import soundfile as sf
    a, r = sf.read(str(path), dtype="float32", always_2d=True)  # wav, flac, ogg, mp3
    return soxr.resample(a.mean(1), r, SR).astype(np.float32)
class Listener:
    """on_text(text, lang, final, seconds_late); on_level(0..1); on_status(text, ok)"""
    def __init__(self, on_text, on_level, on_status, model="large-v3", langs=("ta", "en")):
        self.on_text, self.on_level, self.on_status = on_text, on_level, on_status
        self.model_name, self.langs, self.model = model, list(langs), None
        self.q = queue.Queue(); self.stream = None; self.run = False; self.device = self.feeder = None
    def load(self):
        from faster_whisper import WhisperModel
        if self.model: return
        self.on_status("Loading the speech model…", True)
        local = lambda n, **k: WhisperModel(n, **k)
        try: self.model = local(self.model_name, device="cuda", compute_type="int8_float16"); self.gpu = True
        except Exception as e:
            self.on_status(f"Graphics card not available ({str(e)[:80]}). Using the slower processor with the small model.", False)
            self.model = local("small", device="cpu", compute_type="int8"); self.gpu = False
        self.model.transcribe(np.zeros(SR, np.float32), language="ta", beam_size=1)
    def start(self, device=None, channel=0, file=None, speed=1.0):
        self.stop(); self.run = True; self.q = queue.Queue()
        threading.Thread(target=self._start, args=(device, channel, file, speed), daemon=True).start()
    def _start(self, device, channel, file, speed):
        try:
            self.load()
            if not self.run: return
            if file: self.feeder = threading.Thread(target=self._file, args=(file, speed), daemon=True); self.feeder.start()
            else: self._open(device, channel)
            self.on_status("Listening", True); self._work()
        except Exception as e:
            traceback.print_exc(); self.run = False; self.on_status(f"Could not listen: {e}", False)
    def _open(self, device, channel):
        import sounddevice as sd
        info = sd.query_devices(device, "input"); rate = int(info["default_samplerate"]); ch = info["max_input_channels"]
        rs = soxr.ResampleStream(rate, SR, 1, dtype="float32")
        def cb(data, n, t, status):
            x = data.mean(1) if not channel else data[:, min(channel, ch) - 1]
            self.q.put((time.time(), rs.resample_chunk(x.astype(np.float32))))
        self.stream = sd.InputStream(device=device, samplerate=rate, channels=ch, dtype="float32", blocksize=rate // 10, callback=cb); self.stream.start()
    def _file(self, file, speed):
        a = np.concatenate([read_audio(file), np.zeros(SR * 2, np.float32)]); t0 = time.time(); n = SR // 10
        for i in range(0, len(a), n):
            if not self.run: return
            time.sleep(max(0, t0 + (i + n) / SR / speed - time.time())); self.q.put((time.time(), a[i:i + n]))
        self.q.put(None)
    def stop(self):
        self.run = False
        if self.stream:
            try: self.stream.stop(); self.stream.close()
            except Exception: pass
            self.stream = None
    def language(self, audio):
        if len(self.langs) == 1: return self.langs[0]
        _, _, probs = self.model.detect_language(audio); p = dict(probs)
        bonus = {self.langs[0]: 1.6}  # lean to the main language when the preacher mixes
        return max(self.langs, key=lambda l: p.get(l, 0) * bonus.get(l, 1))
    def transcribe(self, audio, lang, beam=1):
        seg, _ = self.model.transcribe(audio, language=lang, beam_size=beam, condition_on_previous_text=False, without_timestamps=True, initial_prompt=PROMPT.get(lang),
                                       temperature=[0.0], max_new_tokens=200, no_repeat_ngram_size=6)
        return " ".join(s.text.strip() for s in seg if not (s.compression_ratio > 3.2 or (s.no_speech_prob > .7 and s.avg_logprob < -.7))).strip()
    def _work(self):
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        opt = VadOptions(min_silence_duration_ms=300, speech_pad_ms=120)
        buf = np.zeros(0, np.float32); last = 0; lang = None; done = False; newest = time.time(); last_text = ""
        while self.run and not done:
            try: item = self.q.get(timeout=.3)
            except queue.Empty: continue
            chunks = []
            while True:
                if item is None: done = True
                else: newest = item[0]; chunks.append(item[1])
                try: item = self.q.get_nowait()
                except queue.Empty: break
            if chunks:
                new = np.concatenate(chunks); buf = np.concatenate([buf, new]); self.on_level(float(min(1, np.sqrt((new ** 2).mean() + 1e-12) * 6)))
            if len(buf) - last < SR * .7 and not done: continue
            sp = get_speech_timestamps(buf, opt)
            if not sp: buf = buf[-SR // 2:]; last = len(buf); lang = None; continue
            a = max(0, sp[0]["start"] - SR // 5); quiet = (len(buf) - sp[-1]["end"]) / SR; size = (sp[-1]["end"] - a) / SR
            final = quiet >= .6 or size > 13 or done
            cut = min(len(buf), sp[-1]["end"] + SR // 5)
            if size > 13 and quiet < .6 and len(sp) > 1: cut = sp[-2]["end"] + SR // 10  # split at the last short pause
            x = buf[a:cut]
            if lang is None or final or len(x) < SR * 3: lang = self.language(x)
            text = self.transcribe(x, lang, (3 if lang in ('ta', 'en') else 5) if final else 1)
            if final: buf = buf[cut:]; last = 0
            else: last = len(buf)
            if text and (final or text != last_text): self.on_text(text, lang, final, time.time() - newest)
            last_text = "" if final else text
            if final: lang = None
        if done and self.run: self.run = False; self.on_status("The recording has finished", True)
