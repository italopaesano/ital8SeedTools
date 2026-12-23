"""Runs a path written as a generator: forward only, one page at a time (R-GUI-2).

A path yields pages and background work, and receives their results. Closing the
generator runs its `finally` blocks, which overwrite the secrets.
"""

import threading
from collections.abc import Callable, Generator
from dataclasses import dataclass

from gi.repository import GLib

from ..errors import I8stError
from ..messages import text
from .page import BusyPage, Page


@dataclass
class Background:
    """Work that takes time, done while a page says what is happening."""

    work: Callable[[], object]
    message: str


Path = Generator[Page | Background, object, None]


class Runner:
    def __init__(self, path: Path, show: Callable[[Page], None], ended: Callable[[str | None, object], None]) -> None:
        self._path, self._show, self._ended = path, show, ended
        self._page: Page | None = None
        self._cancelled = False

    def start(self) -> None:
        self._advance(None, None)

    def cancel(self) -> None:
        """Abandon the path for good; running work ends on its own and is ignored (D34)."""
        self._cancelled = True
        self._leave()
        self._path.close()

    def _leave(self) -> None:
        if self._page:
            self._page.on_done = None
            self._page.closed()
            self._page = None

    def _advance(self, value: object, error: BaseException | None) -> None:
        if self._cancelled:
            return
        try:
            step = self._path.throw(error) if error else self._path.send(value)
        except StopIteration as end:
            self._leave()
            self._ended(None, end.value)
        except I8stError as failure:
            self._leave()
            self._ended(str(failure), None)
        except Exception as failure:  # never show its text: it could contain a secret
            self._leave()
            self._ended(text("gui.unexpected", kind=type(failure).__name__), None)
        else:
            self._enter(step)

    def _enter(self, step: Page | Background) -> None:
        page = BusyPage(step.message) if isinstance(step, Background) else step
        self._page = page
        page.on_done = lambda value: self._advance(value, None)
        self._show(page)
        if isinstance(step, Background):
            threading.Thread(target=self._work, args=(step.work,), daemon=True).start()

    def _work(self, work: Callable[[], object]) -> None:
        try:
            result, error = work(), None
        except Exception as failure:
            result, error = None, failure
        GLib.idle_add(self._advance, result, error)
