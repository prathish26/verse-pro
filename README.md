# Verse Pro

Listens to the preacher and puts the Bible verse on the screen.

**Web version: https://prathish26.github.io/verse-pro/** Open it in Google Chrome. Chrome turns the speech into words, so the sound goes to Google and it needs internet. It works with a projector window, OBS and vMix.

- **Displays:** press *Find my displays* once and choose Allow. Then press the display that should show the verses; one more click anywhere on the page makes it full screen. Allow pop-ups for the page and the window opens by itself next time.
- **Listening:** two listeners take turns, each starts fresh after 8 seconds, and they overlap so no word falls between them. A place heard without a book name is offered under *Waiting for you*, not shown.
- **Gemini (own key, optional):** search by meaning, and a second way of listening. The key stays in the browser. The AI names only the places; the words always come from the Bible text here.
- **Grid:** under *Find a verse* are the next verses, all verses of the chapter and all chapters of the book.

**PC version** (the rest of this page): runs fully on this computer; no sound leaves it. It also works with ProPresenter.

## Set up on a new computer
Windows with an NVIDIA card. Install [uv](https://docs.astral.sh/uv/), download this project, and double-click `setup.cmd` once (it downloads about 6 GB). The program runs on that computer; GitHub only stores it.

## Start
1. Double-click `start.cmd`. Keep the black window open. The control screen opens at http://localhost:4510
2. Settings → choose the microphone or mixer, and only the languages used in the service.
3. Press **Start listening**.

Use a direct feed from the sound mixer, or a microphone close to the preacher. A microphone far away in a hall with echo gives poor results in Tamil.

**Show automatically** puts a clearly heard verse on the screen at once. **Ask me first** waits for your yes. Unclear verses always wait for your yes.
Keys: left and right arrows change the verse, Esc clears the screen, / goes to search.

## Screen design
Under the preview: **Designs** (28 ready looks, 16 for a full projector screen and 12 to lay over a camera picture), **Background** (16 pictures, 6 films, plain colours, moving light, or your own picture or video), **Fonts** (13 Tamil, 9 Telugu, 7 Malayalam, 13 English, 3 Hindi, 3 Kannada) and **Colour and size**. Your own files stay on your computer: in the browser in the web version, in `data/own` in the PC version. A font is loaded from the internet the first time it is used; without internet the built-in font is shown.

## Connect
**OBS**: add a *Browser* source with `http://localhost:4510/output`, 1920 x 1080. Or switch on Tools → WebSocket Server Settings in OBS, type its password in Verse Pro settings and press *Add to the current OBS scene*.

**vMix**: Add Input → Web Browser → `http://localhost:4510/output`, 1920 x 1080, and put it on an overlay. Or fill your own vMix title: switch on the web controller in vMix settings, then type the title's input name and field names in Verse Pro settings.

**ProPresenter 7**: Settings → Network → switch on, and copy the port to Verse Pro settings. Press *Create message*, choose its look in ProPresenter under Messages, and tick *Send verses to ProPresenter*.

**Projector without other software**: open `http://localhost:4510/output?solid&fill` on the projector screen and press F11.

If Verse Pro runs on a different computer, tick *Let other computers on this network open the output page*, restart, and use this computer's network address instead of `localhost`.

## Bible texts
Tamil IRV, English KJV and WEB, Malayalam 1910 and IRV, Telugu, Hindi and Kannada IRV. The IRV and Malayalam 1910 texts are CC BY-SA 4.0: keep *Show the Bible version name* on when you use them. The Tamil O.V. text is not part of this project, because its source states no licence. If you have the right to use it, `tools/build_bible.py` shows the file it reads.

## For developers
`tools/build_site.py` makes the web version in `site/` from `web/`, `versepro/` and `online/`; it is published from the `gh-pages` branch. `tests/online.mjs` and `tests/online_clips.mjs` check it in real Chrome, `tests/online_flow.mjs` with speech that does not stop, `tests/screens.mjs` with two displays, `tests/web_gemini.mjs` with a stand-in for Google.

`.venv\Scripts\python -m pytest tests` runs the checks. `python -m tests.evaluate 1` plays the spoken test clips (computer-made voices) through the real listener; add `near` or `hall` for echo and noise.
Another computer needs an NVIDIA card with about 3 GB free for good speed; without one a smaller, weaker model is used.

The pictures and films in `web/bg` were made for this project with Z-Image and Wan 2.2. The other fonts are open fonts (SIL Open Font License) from Fontsource, loaded over jsDelivr. `tests/thumbs.mjs` draws the small pictures of the designs and checks that the text fits; `tests/design.mjs` clicks through the design part.

Fonts in `web/fonts` are under the SIL Open Font License, see `LICENSE.txt` there. `tests/look.mjs` takes pictures of the web version.
