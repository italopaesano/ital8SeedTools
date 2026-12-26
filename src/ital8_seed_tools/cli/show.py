"""i8st-show: words or SeedQR on the terminal, for a limited time (R-EST-1)."""

import io

import segno

from ..base.errors import VerifyError
from ..base.messages import text
from ..layers import seedfile
from ..seed import extract
from .common import confirm_environment, parser, read_input, run
from .terminal import Terminal, numbered


def seedqr(words: list[str]) -> str:
    code = segno.make(extract.seedqr_digits(words), error="l", mode="numeric", boost_error=False, micro=False)
    output = io.StringIO()
    code.terminal(output, compact=True)
    return output.getvalue()


def command(args) -> None:
    seed = seedfile.read(read_input(args.file))
    terminal = Terminal()
    confirm_environment(terminal)
    if args.qr and not seed.problem:  # a code would only hide what is wrong with the words
        content = f"{seedqr(seed.words)}\n{text('cli.no-photos')}"
    else:
        content = numbered(seed.words)
    if seed.problem:
        content = f"{text('cli.unverified', problem=text(f'error.{seed.problem}'))}\n\n{content}"
    terminal.show_briefly(f"{content}\n\n{text('cli.fingerprint', fingerprint=seed.fingerprint)}")
    if seed.problem:
        raise VerifyError(seed.problem)


def main() -> int:
    arguments = parser("show", output=False)
    arguments.add_argument("--qr", action="store_true", help=text("help.show.qr"))
    return run(arguments, command)
