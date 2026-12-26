"""i8st-hide: hides an envelope or an archive in a PNG image (R-STEGO)."""

from ..base.errors import UsageError
from ..base.messages import text
from ..layers import cover, detect, recipe, stego
from ..system import settings
from .common import (add_to_recipe, base_name, check_output, check_recipe, confirm_environment, parser, read_file, read_input, run,
                     warn_if_used, write_output)
from .terminal import Terminal, inform


def command(args) -> None:
    check_output(args.output)
    payload, picture = read_input(args.file), read_file(args.cover)
    check_recipe(args.recipe, payload)
    preferences, warnings = settings.load()
    for warning in warnings:
        inform(warning)
    # Everything that can be refused is refused before asking for a password.
    if detect.layer_of(payload) is None:
        raise UsageError("not-hideable")
    if cover.look(picture, stego.min_pixels(len(payload), preferences.min_pixels)).is_jpeg:
        inform(text("cli.from-jpeg"))
    picture = cover.prepare(picture)
    terminal = Terminal()
    confirm_environment(terminal)
    password = terminal.new_password(text("cli.new-stego-password"))
    warn_if_used(password, payload)
    image, lost = stego.hide(picture, payload, password, preferences.min_pixels)
    if lost:
        inform(text("cli.lost-metadata", names=", ".join(lost)))
    write_output(image, args.output)
    if args.output:
        inform(text("cli.image-alone"))
    add_to_recipe(args.recipe, recipe.stego_layer(image, base_name(args.output)), payload)


def main() -> int:
    arguments = parser("hide", recipe_option=True)
    arguments.add_argument("--copertura", dest="cover", metavar="FILE", required=True, help=text("help.hide.cover"))
    return run(arguments, command)
