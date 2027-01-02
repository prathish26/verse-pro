"""Two listeners take turns and overlap, so every word is heard twice. This decides which verse was meant, and shows it once."""
import re, time
HOLD = 1.5   # a place without a book name waits this long: the other listener may have caught the name
CALM = 2.0   # a chapter without a verse counts when nothing follows for this long
KEEP = 12.0  # the same verse from the same words is not shown again
class Lane:
    def __init__(self, t): self.text = ""; self.refs = []; self.seen = {}; self.changed = t; self.end = None; self.asked = False; self.used = set(); self.hold = {}
class Flow:
    def __init__(self, app, clock=time.time): self.app = app; self.clock = clock; self.lanes = {}; self.done = []
    def hear(self, sid, text, lang, final, others=(), clean=True):
        """clean: this listener began in a pause, so its first word is whole."""
        now = self.clock(); L = self.lanes.setdefault(sid, Lane(now)); L.clean = clean; ctx = self.app.now and tuple(self.app.now[:3])
        if L.end: return
        if text != L.text: L.changed = now
        L.text = text; L.refs = self.app.parser.parse(text, ctx)
        for i in {r.id for r in L.refs}: L.seen[i] = L.seen.get(i, 0) + 1
        if final: L.end = now
        self.look(sid, L)
        if final:
            if self.app.s["quotes"] and not L.refs and self.app.quote: self.app.suggest(text)
            self.others(sid, L, others)
    def tick(self):
        now = self.clock(); self.done = [d for d in self.done if now - d[0] < KEEP]
        for sid, L in list(self.lanes.items()):
            self.look(sid, L)
            if L.end and now - L.end > 5: del self.lanes[sid]
    def named(self, but=None): return [r for s, L in self.lanes.items() if s != but for r in L.refs if not r.follow and r.kind == "ref"]
    def look(self, sid, L):
        now = self.clock(); calm = now - L.changed > CALM
        for r in L.refs:
            after = len(L.text[r.end:].strip(" .,"))
            if r.kind == "ref" and not r.follow and L.end and after < 8 and any(x.book == r.book and x.id != r.id for x in self.named(sid)): continue  # cut off in the middle; the other one has all of it
            if r.also and not r.follow and not L.end:  # "21" can be 21 or 2, 1: Chrome's other guesses tell, and they come when this listener stops
                if not L.asked and (now - L.changed > .6 or after > 10): L.asked = True; self.app.finish(sid)
                if now - L.changed < 3: continue
            growing = not r.verse or (after == 0 and not r.text[-1:].isdigit() and max(r.verse, r.end_verse) % 10 == 0)
            if not (calm or r.also and L.end or after > (25 if r.verse else 30) or (r.verse and L.seen[r.id] > 1 and not growing)): continue
            if r.follow:
                k = (r.kind, r.follow == "c" and r.chapter, r.kind == "ref" and r.verse)
                if k in L.used: continue
                mine = [x for x in self.named() if x.verse == r.verse and (r.follow == "v" or x.chapter == r.chapter)]
                if r.kind == "ref" and mine and not any(x.book == r.book and x.chapter == r.chapter for x in mine): L.used.add(k); continue
                if r.follow == "v" and any(x.follow == "c" and x.chapter != r.chapter and (x.verse == r.verse or str(r.verse) in M.text[x.end:].split()) for s, M in self.lanes.items() if s != sid for x in M.refs): L.used.add(k); continue  # the other one heard another chapter with this verse
                if r.follow == "v" and any(x.verse > 20 and x.verse % 10 == r.verse for s, M in self.lanes.items() if s != sid for x in M.refs): L.used.add(k); continue  # "eight" is the end of "twenty eight"
                if any(x.start > r.start and not x.follow and x.book == r.book and x.chapter == r.chapter for x in L.refs): continue  # the place was named only after these words
                if r.start < 2 and not L.clean and r.kind == "ref" and not any(x.verse == r.verse for s, M in self.lanes.items() if s != sid for x in M.refs): continue  # perhaps only the second half of a number
                if now - L.hold.setdefault(k, now) < HOLD: continue
                L.used.add(k)
            self.take(sid, L, r)
    def take(self, sid, L, r):
        now = self.clock(); new = (r.book, r.chapter, r.verse, r.end_verse); near = [d for d in self.done if now - d[0] < KEEP]
        if r.kind != "ref":
            if any(d[2] == r.kind and now - d[0] < 6 for d in near): return
            self.done.append((now, sid, r.kind, "")); return self.app.found(r, L.text)
        near = [d for d in near if not isinstance(d[2], str)]
        if r.also:
            if any(d[2][0] == r.book and (d[2][1:3] in r.also or d[2][1:3] == (r.chapter, r.verse)) for d in near): return
            if r.verse or r.book != 18:  # a psalm is often named without a verse
                for c, v in r.also if r.verse else r.also[:1]: self.app.enqueue([r.book, c, v, 0], .5, r.text, "heard")
            if r.verse: self.done.append((now, sid, new, "")); return self.app.enqueue([r.book, r.chapter, r.verse, 0], .5, r.text, "heard")
        if any(d[2] == new or d[2][:2] == new[:2] and (not r.verse or d[2][2] == r.verse and d[2][3] and not r.end_verse) for d in near): return
        ids = [(x.book, x.chapter, x.verse) for x in L.refs]; sure = True
        for t, s, old, follow in near:  # the two heard the same words differently: the first one stays, the other waits for a yes
            if s != sid and old[2] and r.verse and now - t < 7 and (old[:2] == new[:2] or old[1:3] == new[1:3]) and old[:3] not in ids and not follow \
               and not any(sx != sid and (x.book, x.chapter, x.verse) == new[:3] for sx, Lx in self.lanes.items() for x in Lx.refs): sure = False
        if r.follow and self.app.now and [r.book, r.chapter] != self.app.now[:2]: sure = False  # no book name was heard: better to ask
        self.done.append((now, sid, new, r.follow))
        if sure: self.app.found(r, L.text)
        elif r.verse or not r.follow: self.app.enqueue([r.book, r.chapter, r.verse or 1, r.end_verse], min(r.confidence, .7), r.text, "heard")
    def others(self, sid, L, texts):
        """Chrome's other guesses for the same sound: a verse that two of them agree on is offered, never shown by itself."""
        if any(r.kind == "ref" and not r.follow for r in L.refs): return
        votes = {}
        for t in texts:
            for r in {x.id: x for x in self.app.parser.parse(t, None) if x.kind == "ref" and x.verse and not x.follow}.values(): votes.setdefault(r.id, []).append(r)
        for rs in votes.values():
            r = rs[0]; new = (r.book, r.chapter, r.verse, r.end_verse)
            if len(rs) < 2 or any(d[2] == new for d in self.done) or any(x.chapter == r.chapter and x.verse == r.verse for x in self.named(sid)): continue
            self.done.append((self.clock(), sid, new, "")); self.app.enqueue([*new], .6, r.text, "heard")
