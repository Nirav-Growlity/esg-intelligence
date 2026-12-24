"""The marks an answer's text uses to place what the server builds: `[[table:r1]]`.

Text arrives in pieces that can end inside a mark, so an unfinished one is held back until it
closes or can't be one any more.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

_MARK: Final = re.compile(r"\[\[(table|chart|link|page):([a-z0-9_-]{1,40})\]\]")
_LONGEST: Final = len("[[table:]]") + 40


@dataclass(frozen=True)
class Mark:
    kind: str
    name: str


class Marks:
    def __init__(self) -> None:
        self._held = ""

    def feed(self, text: str) -> Iterator[str | Mark]:
        self._held += text
        yield from self._take()

    def flush(self) -> Iterator[str | Mark]:
        """At the end of a reply nothing more can close a mark, so what is held is text."""
        if self._held:
            held, self._held = self._held, ""
            yield held

    def _take(self) -> Iterator[str | Mark]:
        while found := _MARK.search(self._held):
            if before := self._held[: found.start()]:
                yield before
            self._held = self._held[found.end() :]
            yield Mark(found[1], found[2])
        keep = self._open_at()
        ready, self._held = self._held[:keep], self._held[keep:]
        if ready:
            yield ready

    def _open_at(self) -> int:
        """Where a mark that may still close begins, or the end."""
        start = self._held.rfind("[[")
        if start == -1:
            return len(self._held) - self._held.endswith("[")
        tail = self._held[start:]
        if "\n" in tail or "]]" in tail or len(tail) > _LONGEST:
            return len(self._held)
        return start
