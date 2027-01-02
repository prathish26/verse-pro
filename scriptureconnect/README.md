# AI Scripture Connect 2.0

Listens for Bible references and tells VerseView to show them, through VerseView's own remote control. Version 1 (`versepro/`, Verse Pro) is unchanged and remains the fallback.

    speech (Chrome, Gemini, or Whisper on this PC) -> refs.py (find and check) -> engine.py (modes, order, safeguards) -> adapters/verseview.py -> VerseView -> LED wall

`server.py` is the local bridge. It is needed because VerseView sends no CORS header: a web page cannot read its answers, and an https page cannot reach a http address in the network. The bridge listens on 127.0.0.1:4550 only and refuses addresses outside the local network.

## The VerseView protocol
Plain HTTP GET, no WebSocket: `/bible_present.html?command=N&value=X?` (the last question mark belongs to it).

| Command | Does | Value | Answer |
|---|---|---|---|
| 1 | show a verse | `John 3 16` | `Presenting verse...` or an error text |
| 2, 3 | next, previous slide | `0` | text |
| 4 | close the presentation | `0` | `Close Activated` |
| 7 | read a chapter, shows nothing | `John 3` | v8: `font<break>42<break>3<break>verses…`; v10: JSON with `bValue` 43, `chValue` 3 |
| 8 | show a verse by position | v8: `42:2:15`; v10: `43:3:15` (both John 3:16) | `Presenting Verse...` |
| 9 | what is on the screen | `0` | v8: `title<newelement>font<newelement>font<newelement>text<newelement>text2`; v10: JSON |
| 13, 14, 15 | theme, logo, blank | `0` | text |

Version 10.1 and 11 can require a PIN: `POST /vvauth {"pin":"…"}`, then header `X-VV-Token`.

Where this comes from, and how sure it is:
- Version 10: the official page code and readme, https://github.com/verseview/remoteverseview10
- Version 8.4.0.3: **tested with the real program** on 1 January 2027 (its internal name is still `verseview7`)
- PIN: the page of a version 11 copy and the client of joel-devbox/voice-assist-for-verseview
- **Version 7 and 7.2: not seen.** The official package is refused by the download server. The 8.4 program, of the same line, uses this protocol. The connection test checks it with command 7, without showing anything.

The chapter counting differs between versions, so nothing is sent before command 7 has shown which one answers. Older versions get command 1, which has no positions. After each verse, command 9 is read: only when it reports the same book, chapter and verse does the dashboard say "On the wall". It is VerseView's own word, not a look at the LED wall. When it reports another verse, automation pauses.
The remote shows one verse at a time, so a range starts at its first verse.

## Run
Church computer: unpack `dist/AI-Scripture-Connect.zip`, double-click `Start AI Scripture Connect.cmd`. See `Operator guide.html`.
Developer: the same file uses `.venv` (`setup.cmd`, or `pip install aiohttp rapidfuzz numpy` without local speech).
`python tools/build_connect.py` makes the ZIP. `Check VerseView.cmd` writes a report about an unknown version.
Settings and connection: `data/scripture-connect.json`, only on that computer. The PIN and the Gemini key are stored there as plain text and are never sent back to the page.

## Gemini
`gemini.py` cuts the microphone sound into sentences and asks `gemini-3.5-flash-lite` (`generateContent`, the person's own key in the `x-goog-api-key` header) for the spoken words only. Answers are used in the order of speaking. Google's live transcription model `gemini-transcribe-live-1` is not used: Tamil is missing in its language list (January 2027) and a session ends after 10 minutes. **Not yet tried with a real key**: how well and how fast it hears is unknown.

## Tests
With a **real** VerseView 8.4.0 (it shows many verses, so never during a service):
- `python -m tests2.real 127.0.0.1 50000`: first and last verse of all 66 books, each confirmed by VerseView. Passed with Tamil, Spanish, and English with Malayalam as the main Bible, one or two languages.
- `node tests2/speech_real.mjs ta`: real speech recognition of Chrome into the real VerseView

With a **simulated** VerseView (`tests2/mock_verseview.py`):
- `python -m pytest tests2`: references, both protocol versions, modes, corrections, duplicates, lost connection, takeover, emergency stop
- `node tests2/ui.mjs classic|ten`: the dashboard in Chrome (`PW` = path of playwright-core)
- `node tests2/speech.mjs ta|en`: real speech recognition of Chrome with computer-made voices
- `node tests2/mic.mjs`: microphone unplugged and back
- `node tests2/gemini.mjs`: the Gemini way through the dashboard, with a simulated Google (`tests2/mock_gemini.py`)
- `python -m tests2.soak 1` to `8`: a two-hour sermon at high speed

## Another presentation program
Write a class with the methods of `adapters/__init__.py` and pass it to `Engine(make=…)`.
