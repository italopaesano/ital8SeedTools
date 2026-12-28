"""i8st-gen: the guided generation, in the graphical interface; the seed goes only to another command."""

import os
import stat
import sys

from ..base.errors import I8stError, UsageError
from ..base.messages import text
from ..layers import seedfile
from .common import parser, run, write_output


def command(args) -> None:
    mode = os.fstat(sys.stdout.fileno()).st_mode
    if sys.stdout.isatty() or stat.S_ISREG(mode):
        raise UsageError("seed-on-disk" if stat.S_ISREG(mode) else "terminal-output")
    from ..gui import app, flows  # GTK is loaded only when it is needed
    from gi.repository import Gtk

    if not Gtk.init_check():
        raise I8stError("no-display")
    collected: list[list[str]] = []

    def path(progress):
        session = yield from flows.sail(progress)
        try:
            collected.append(session.words(int(args.words or (yield flows.length_page(session)))))
        finally:
            session.wipe()

    window = app.show(path)
    if not collected:
        raise I8stError("not-completed", reason=window.problem or text("cli.interrupted"))
    write_output(seedfile.build(collected[0]), None, is_seed=True)


def main() -> int:
    arguments = parser("gen", takes_file=False, output=False)
    arguments.add_argument("--words", "--parole", dest="words", choices=["12", "24"], help=text("help.gen.words"))
    return run(arguments, command)
