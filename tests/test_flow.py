"""Two overlapping listeners: what is shown, and only once."""
import sys; from pathlib import Path
R = Path(__file__).parents[1]; sys.path[:0] = [str(R), str(R / "online")]
import pytest
from flow import Flow
from versepro.bible import Bible
from versepro.parser import Parser
P = Parser(Bible().counts)
class App:
    def __init__(s): s.now = None; s.parser = P; s.s = {"quotes": False}; s.quote = None; s.shown = []; s.asked = []; s.cut = []
    def finish(s, sid): s.cut.append(sid)
    def found(s, r, t): s.now = [r.book, r.chapter, r.verse or 1, r.end_verse]; s.shown.append((r.chapter, r.verse, r.end_verse) if r.kind == "ref" else r.kind)
    def enqueue(s, ref, *a): s.asked.append(tuple(ref[1:3]))
@pytest.fixture
def f():
    a = App(); x = Flow(a, lambda: x.t); x.t = 100.0; x.a = a
    def say(sid, text, final=False, dt=.5, **k): x.t += dt; x.hear(sid, text, "en", final, **k); x.tick()
    def wait(s):
        for _ in range(int(s / .4)): x.t += .4; x.tick()
    x.say, x.wait = say, wait; return x
def test_same_words_twice_show_once(f):
    f.say(1, "turn to John 3:16"); f.say(1, "turn to John 3:16 for God"); f.say(2, "John 3:16 for God"); f.say(2, "John 3:16 for God so loved"); f.say(1, "turn to John 3:16 for God so loved", True); f.wait(5); assert f.a.shown == [(3, 16, 0)]
def test_chapter_waits_for_its_verse(f):
    f.say(1, "Psalm 118"); f.say(1, "Psalm 118 verse 6"); f.say(1, "Psalm 118 verse 6 the Lord"); f.wait(5); assert f.a.shown == [(118, 6, 0)]
def test_chapter_alone_after_a_pause(f): f.say(1, "let us read Psalm 23"); f.wait(4); assert f.a.shown == [(23, 0, 0)]
def test_lost_book_name_never_reaches_the_wall(f):
    f.a.now = [49, 4, 13, 0]; f.say(1, "amen chapter 2 verse 28"); f.say(2, "Joel chapter 2 verse 28"); f.say(1, "amen chapter 2 verse 28 says"); f.say(2, "Joel chapter 2 verse 28 says the Lord"); f.wait(5); assert f.a.shown == [(2, 28, 0)] and f.a.now[0] == 28 and not f.a.asked
def test_chapter_without_any_book_asks(f): f.a.now = [49, 4, 13, 0]; f.say(1, "amen chapter 2 verse 8"); f.say(1, "amen chapter 2 verse 8 says"); f.wait(4); assert not f.a.shown and f.a.asked == [(2, 8)]
def test_next_place_in_the_same_chapter(f):
    f.say(1, "John 3:16 for God so loved"); f.say(1, "John 3:16 for God so loved the world now verse 17"); f.say(1, "John 3:16 for God so loved the world now verse 17 for God"); f.wait(4); assert f.a.shown == [(3, 16, 0), (3, 17, 0)]
def test_next_verse_counts_once(f): f.a.now = [42, 3, 16, 0]; f.say(1, "the next verse please"); f.say(2, "next verse please"); f.say(1, "the next verse please now"); f.say(2, "next verse please now"); f.wait(4); assert f.a.shown == ["next"]
def test_number_cut_in_half(f): f.a.now = [42, 3, 16, 0]; f.say(1, "verse 8 says", clean=False); f.say(1, "verse 8 says the Lord", clean=False); f.wait(4); assert not f.a.shown
def test_two_hearings_disagree(f):
    f.say(1, "John 3:16 for God"); f.say(1, "John 3:16 for God so loved"); f.say(2, "John 3:6 for God"); f.say(2, "John 3:6 for God so loved"); f.wait(4); assert f.a.shown == [(3, 16, 0)] and f.a.asked == [(3, 6)]
def test_twenty_one_asks_chrome_first(f):  # "Genesis two, one" is also written 21
    f.say(1, "Genesis 21"); f.wait(1); assert f.a.cut == [1] and not f.a.shown
    f.say(1, "Genesis 2:1", True); f.wait(4); assert f.a.shown == [(2, 1, 0)] and not f.a.asked
def test_real_chapter_twenty_one(f): f.say(1, "Genesis 21"); f.wait(1); f.say(1, "Genesis 21", True); f.wait(4); assert f.a.shown == [(21, 0, 0)] and f.a.asked == [(2, 1)]
def test_221_is_never_guessed(f): f.say(1, "Genesis 221"); f.wait(1); f.say(1, "Genesis 221", True); f.wait(4); assert not f.a.shown and set(f.a.asked) == {(2, 21), (22, 1)}
def test_verse_of_a_lost_book_is_not_put_in_the_old_chapter(f):
    f.a.now = [22, 41, 10, 0]; f.say(1, "so chapter 4 verse 13 first"); f.say(2, "verse 13 first corinthians"); f.say(1, "so chapter 4 verse 13 first corinthians"); f.say(2, "verse 13 first corinthians again"); f.wait(5); assert not f.a.shown
