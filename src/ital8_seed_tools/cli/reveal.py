"""i8st-reveal: extracts what an image hides (R-REC-1)."""

from ..base.errors import CorruptError
from ..base.messages import text
from ..layers import png, stego
from .common import check_output, confirm_environment, parser, read_input, run, write_output
from .terminal import ATTEMPTS, Terminal


def command(args) -> None:
    check_output(args.output)
    image = read_input(args.file)
    png.read(image)
    terminal = Terminal()
    confirm_environment(terminal)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            payload = stego.reveal(image, terminal.password(text("cli.password.png")))
            break
        except CorruptError as error:
            if attempt == ATTEMPTS:
                raise
            terminal.say(str(error))
    write_output(payload, args.output)


def main() -> int:
    return run(parser("reveal"), command)
