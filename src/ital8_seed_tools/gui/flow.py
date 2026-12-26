"""Runs a path written as a generator: forward only, one page at a time (R-GUI-2).

A path yields pages and background work, and receives their results. Closing the
generator runs its `finally` blocks, which overwrite the secrets.
"""

import threading
from collections.abc import Callable, Generator
from dataclasses import dataclass

from gi.repository import GLib

from ..base.errors import I8stError
from ..base.messages import text
from .journey import Journey
from .page import BusyPage, Page

PATIENCE = 400  # milliseconds before a page says that the program is working


@dataclass
class Progress:
    """What a path tells the window while it runs."""

    journey: Journey | None = None  # what the strip in the header shows
    saved: bool = False  # at least one file has been written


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
        self._waiting = 0

    def start(self) -> None:
        self._advance(None, None)

    def cancel(self) -> None:
        """Abandon the path for good; running work ends on its own and is ignored (D34)."""
        self._cancelled = True
        self._stop_waiting()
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
        self._stop_waiting()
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
        if isinstance(step, Background):
            # Work that takes a moment does not deserve a page that would only flash by.
            self._waiting = GLib.timeout_add(PATIENCE, self._say, step.message)
            threading.Thread(target=self._work, args=(step.work,), daemon=True).start()
        else:
            self._present(step)

    def _present(self, page: Page) -> None:
        self._page = page
        page.on_done = lambda value: self._advance(value, None)
        self._show(page)

    def _say(self, message: str) -> bool:
        self._waiting = 0
        self._present(BusyPage(message))
        return False

    def _stop_waiting(self) -> None:
        if self._waiting:
            GLib.source_remove(self._waiting)
            self._waiting = 0

    def _work(self, work: Callable[[], object]) -> None:
        try:
            result, error = work(), None
        except Exception as failure:
            result, error = None, failure
        # Before any drawing: on a slow computer the page that says « wait » would always have something to draw, and wait for ever.
        GLib.idle_add(self._advance, result, error, priority=GLib.PRIORITY_DEFAULT)
