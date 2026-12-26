"""i8st-unwrap: removes the layers one at a time, down to the content (R-REC)."""

from ..base.errors import CorruptError, VerifyError
from ..base.messages import text
from ..layers import detect, opening, recipe, seedfile
from .common import check_output, confirm_environment, parser, read_file, read_input, run, write_output
from .terminal import ATTEMPTS, Terminal, inform


class Questions:
    """Asks for the password of each layer, at most three times (R-REC-2)."""

    def __init__(self, terminal: Terminal, known: recipe.Recipe | None) -> None:
        self._terminal, self._known, self._attempts = terminal, known, 0

    def __call__(self, kind: str, error: CorruptError | None) -> str | None:
        name = text(f"layer.{kind}")
        if error is None:
            self._attempts = 0
            # Nothing in an image tells that it hides something: only the recipe or the user can.
            if kind == detect.PNG and not self._known and not self._terminal.confirm(text("cli.try-image")):
                return None
            self._terminal.say(text("cli.found", layer=name))
        else:
            self._attempts += 1
            if self._attempts == ATTEMPTS:
                inform(text("cli.failed-layer", layer=name))
                raise error
            self._terminal.say(f"{name}: {error}")
        return self._terminal.password(text(f"cli.password.{kind}")) or None


def command(args) -> None:
    check_output(args.output)
    known = recipe.parse(read_file(args.recipe)) if args.recipe else None
    data = read_input(args.file)
    terminal = Terminal()
    confirm_environment(terminal)
    opened = opening.whole(data, Questions(terminal, known), known)
    is_seed = opened.seed is not None or opened.name == seedfile.NAME
    if opened.name and not is_seed:
        inform(text("cli.original-name", name=opened.name))
    write_output(opened.content, args.output, is_seed=is_seed)
    if opened.problem:  # delivered all the same: it may be the last copy
        inform(str(opened.problem))
        raise VerifyError("unverified-seed")


def main() -> int:
    return run(parser("unwrap", recipe_option=True), command)
