"""i8st-show: words, or a QR code, on the terminal, for a limited time (R-EST-1)."""

import io
import os

import segno

from ..base.errors import UsageError, VerifyError
from ..base.messages import text
from ..layers import seedfile
from ..seed import extract
from .common import confirm_environment, parser, read_input, run
from .terminal import Terminal, numbered


def drawn(words: list[str], kind: str) -> str:
    """The numbers of the words, as a standard SeedQR, or the words themselves."""
    output = io.StringIO()
    segno.make(extract.CODES[kind](words), error="l", boost_error=False, micro=False).terminal(output, compact=True)
    return output.getvalue()


def check_room(content: str, room: os.terminal_size) -> None:
    """Half a code is of no use, and its beginning would scroll away."""
    rows, columns = content.count("\n") + 5, 65
    if room.lines and room.columns and (room.lines < rows or room.columns < columns):  # zero: the terminal does not say
        raise UsageError("terminal-small", rows=rows, columns=columns)


def command(args) -> None:
    seed = seedfile.read(read_input(args.file))
    terminal = Terminal()
    confirm_environment(terminal)
    if args.code and not seed.problem:  # a code would only hide what is wrong with the words
        content = f"{drawn(seed.words, args.code)}\n{text('cli.no-photos')}"
        check_room(content, terminal.room())
    else:
        content = numbered(seed.words)
    if seed.problem:
        content = f"{text('cli.unverified', problem=text(f'error.{seed.problem}'))}\n\n{content}"
    terminal.show_briefly(f"{content}\n\n{text('cli.fingerprint', fingerprint=seed.fingerprint)}")
    if seed.problem:
        raise VerifyError(seed.problem)


def main() -> int:
    arguments = parser("show", output=False)
    codes = arguments.add_mutually_exclusive_group()
    codes.add_argument("--qr", dest="code", action="store_const", const="numbers", help=text("help.show.qr"))
    codes.add_argument("--qr-words", "--qr-parole", dest="code", action="store_const", const="words", help=text("help.show.qr-words"))
    return run(arguments, command)
