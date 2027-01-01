"""Turns Tamil, Malayalam, Telugu, Kannada, Devanagari and Latin text into one shared sound key."""
import re
from functools import lru_cache
# Indic Unicode blocks share one layout, so offsets inside a block mean the same letter.
CONS = {0x15:"k",0x16:"k",0x17:"k",0x18:"k",0x19:"n",0x1A:"s",0x1B:"s",0x1C:"s",0x1D:"s",0x1E:"n",0x1F:"t",0x20:"t",0x21:"t",0x22:"t",0x23:"n",
        0x24:"t",0x25:"t",0x26:"t",0x27:"t",0x28:"n",0x29:"n",0x2A:"p",0x2B:"p",0x2C:"p",0x2D:"p",0x2E:"m",0x2F:"y",0x30:"r",0x31:"r",0x32:"l",
        0x33:"l",0x34:"l",0x35:"v",0x36:"s",0x37:"s",0x38:"s",0x39:"h",0x58:"k",0x59:"k",0x5A:"k",0x5B:"s",0x5C:"r",0x5D:"r",0x5E:"p",0x5F:"y"}
VOW = {0x05:"a",0x06:"a",0x07:"i",0x08:"i",0x09:"u",0x0A:"u",0x0B:"r",0x0E:"e",0x0F:"e",0x10:"ai",0x12:"o",0x13:"o",0x14:"au"}
SIGN = {0x3E:"a",0x3F:"i",0x40:"i",0x41:"u",0x42:"u",0x43:"r",0x46:"e",0x47:"e",0x48:"ai",0x4A:"o",0x4B:"o",0x4C:"au",0x57:"au",0x45:"e",0x49:"o"}
BLOCKS = (0x0900, 0x0B80, 0x0C00, 0x0C80, 0x0D00)
CHILLU = {"ൺ":"n","ൻ":"n","ർ":"r","ൽ":"l","ൾ":"l","ൿ":"k"}
def latin(word):
    out = []; pend = False  # pend: a consonant still carrying its built-in "a"
    for ch in word:
        o = ord(ch)
        if ch in CHILLU:
            if pend: out.append("a")
            out.append(CHILLU[ch]); pend = False; continue
        base = next((b for b in BLOCKS if b <= o < b + 0x80), None)
        if base is None:
            if pend: out.append("a"); pend = False
            out.append(ch); continue
        x = o - base
        if x in CONS:
            if pend: out.append("a")
            out.append(CONS[x]); pend = True
        elif x in SIGN: out.append(SIGN[x]); pend = False
        elif x == 0x4D: pend = False
        elif x in VOW:
            if pend: out.append("a")
            out.append(VOW[x]); pend = False
        elif x in (0x02, 0x01):
            if pend: out.append("a")
            out.append("m"); pend = False
    if pend: out.append("a")
    return "".join(out)
@lru_cache(200000)
def key(word):
    s = re.sub(r"[^\w]", "", latin(word.lower()))
    s = s.replace("zh", "l").replace("ch", "s").replace("sh", "s").replace("ph", "p").replace("x", "ks").replace("ck", "k").replace("q", "k")
    s = s.replace("ee", "i").replace("oo", "u").replace("ou", "u")
    s = s.translate(str.maketrans({"g":"k","c":"k","d":"t","b":"p","f":"p","j":"s","z":"s","w":"v"}))
    s = s.replace("h", "").replace("y", "i")
    s = re.sub(r"m(?=[tksn])", "n", s)
    s = re.sub(r"(.)\1+", r"\1", s).replace("ntr", "nr")
    s = s.replace("nr", "n").replace("tr", "t") if len(s) > 4 else s
    return s
