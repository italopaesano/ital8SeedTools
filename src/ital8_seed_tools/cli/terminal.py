"""The controlling terminal: the only place for questions, passwords and words (R-CLI-2)."""

import getpass
import os
import select
import sys
import termios
import time
import tty
from collections.abc import Iterator
from contextlib import contextmanager

from ..base.errors import I8stError, UsageError
from ..base.messages import text
from ..seed.password import OWN_LENGTH, OWN_VARIETY, too_simple

SHOW_SECONDS = 120
ATTEMPTS = 3


class Terminal:
    def __init__(self) -> None:
        try:
            self._descriptor = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY | os.O_CLOEXEC)
        except OSError:
            raise I8stError("no-terminal") from None

    def write(self, value: str) -> None:
        os.write(self._descriptor, value.encode("utf-8", "replace"))

    def say(self, value: str) -> None:
        self.write(value + "\n")

    def confirm(self, question: str) -> bool:
        termios.tcflush(self._descriptor, termios.TCIFLUSH)  # ignore keys pressed before the question
        self.write(f"{question} {text('cli.yes-no')} ")
        answer = os.read(self._descriptor, 1024).decode("utf-8", "replace")
        return answer.strip().lower() in text("cli.yes").split()

    def password(self, prompt: str) -> str:
        try:
            return getpass.getpass(f"{prompt}: ")
        except UnicodeDecodeError:
            raise UsageError("password-text") from None

    def new_password(self, prompt: str, own: bool = False) -> str:
        """Typed twice, because a mistake would make the layer impossible to open. `own` is a password in place of a generated one: it has a minimum."""
        least = OWN_LENGTH if own else 1
        for _ in range(ATTEMPTS):
            first = self.password(prompt)
            if not first.isascii():
                self.say(text("cli.non-ascii"))
            if len(first) < least:
                self.say(text("cli.short-password", least=least) if first else text("cli.empty-password"))
            elif own and too_simple(first):
                self.say(text("cli.simple-password", least=OWN_VARIETY))
            elif first == self.password(text("cli.again")):
                return first
            else:
                self.say(text("cli.different"))
        raise I8stError("too-many-attempts")

    @contextmanager
    def _keys(self) -> Iterator[None]:
        saved = termios.tcgetattr(self._descriptor)
        try:
            tty.setcbreak(self._descriptor)
            yield
        finally:
            termios.tcsetattr(self._descriptor, termios.TCSAFLUSH, saved)

    def key(self, seconds: float | None = None) -> str:
        """Wait for a key; return an empty string when the time is over."""
        if not select.select([self._descriptor], [], [], seconds)[0]:
            return ""
        return os.read(self._descriptor, 1).decode("ascii", "replace")

    def room(self) -> os.terminal_size:
        return os.get_terminal_size(self._descriptor)

    def show_briefly(self, content: str) -> None:
        """Alternate screen: when it closes, nothing is left in the scrollback (R-PWD-4)."""
        with self._keys():
            self.write(f"\x1b[?1049h\x1b[H\x1b[2J{content}\n\n{text('cli.hide', seconds=SHOW_SECONDS)}")
            try:
                self.key(SHOW_SECONDS)
            finally:
                self.write("\x1b[H\x1b[2J\x1b[3J\x1b[?1049l")

    def dice(self, count: int) -> list[tuple[int, int]]:
        """Physical rolls typed as single keys, each with its time. The values are not echoed."""
        rolls: list[tuple[int, int]] = []
        with self._keys():
            while len(rolls) < count:
                self.write(f"\r{text('cli.dice', done=len(rolls), count=count)}")
                key = self.key()
                if key in "123456" and key:
                    rolls.append((int(key), time.monotonic_ns()))
        self.say(f"\r{text('cli.dice', done=count, count=count)}")
        return rolls


def numbered(words: list[str], columns: int = 2) -> str:
    """Words with their position, read down each column."""
    rows = -(-len(words) // columns)
    lines = []
    for row in range(rows):
        cells = [f"{i + 1:2}. {words[i]:<10}" for i in range(row, len(words), rows)]
        lines.append("   ".join(cells).rstrip())
    return "\n".join(lines)


def inform(value: str) -> None:
    print(value, file=sys.stderr, flush=True)
