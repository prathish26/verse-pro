"""One adapter per presentation program. The rest of the program only knows this interface."""
import re
from dataclasses import dataclass, field
class Refused(RuntimeError): """The program answered, but did not do it."""
class NoAnswer(ConnectionError): """The program could not be reached."""
@dataclass
class Shown:
    """What the program says is on the screen now. Empty title and text: nothing."""
    title: str = ""; text: str = ""; text2: str = ""
    @property
    def empty(self): return not (self.title or self.text or self.text2)
    @property
    def chapter(self):
        m = re.search(r"[^\W\d_]\D*?(\d+)", self.title); return int(m[1]) if m else 0
    @property
    def book(self):
        m = re.search(r"^(.*?[^\W\d_]\D*?)\s*\d+", self.title); return m[1].strip() if m else ""
    @property
    def verses(self):
        """Verse numbers at the start of the text; two when the program shows two verses at once."""
        return [int(x) for x in re.findall(r"(?:^|\n)\s*(\d+)", self.text)]
    @property
    def key(self): return (self.title, self.text[:80])
@dataclass
class Probe:
    ok: bool = False           # the way of talking to it is verified
    name: str = ""
    family: str = ""
    text: str = ""             # one sentence for the operator
    notes: list = field(default_factory=list)
class Adapter:
    name = ""; can = frozenset()        # of: hide, shown
    async def probe(self) -> Probe: raise NotImplementedError
    async def show(self, b, c, v) -> str: raise NotImplementedError
    async def hide(self) -> str: raise NotImplementedError
    async def shown(self) -> Shown: raise NotImplementedError
