"""i8st-pack: outer container, 7z or zip, with a password chosen by the user (R-PACK)."""

from ..base.errors import UsageError
from ..base.messages import text
from ..layers import chain, detect, pack
from ..layers.archive import Entry, check_name
from .common import (add_to_recipe, base_name, check_output, check_recipe, confirm_environment, parser, read_input, run, warn_if_used,
                     write_output)
from .terminal import Terminal


def command(args) -> None:
    check_output(args.output)
    name = args.name or base_name(args.file)
    if name is None:
        raise UsageError("name-needed")
    entry = Entry(check_name(name), read_input(args.file))
    check_recipe(args.recipe, entry.content)
    terminal = Terminal()
    confirm_environment(terminal)
    password = terminal.new_password(text("cli.new-container-password"))
    warn_if_used(password, entry.content)
    data = pack.pack(entry, password, args.container)
    write_output(data, args.output)
    add_to_recipe(args.recipe, chain.container_layer(data, base_name(args.output)), entry.content, name)


def main() -> int:
    arguments = parser("pack", recipe_option=True)
    arguments.add_argument("--format", "--formato", dest="container", choices=[detect.SEVEN_ZIP, detect.ZIP],
                           default=detect.SEVEN_ZIP, help=text("help.pack.format"))
    arguments.add_argument("--name", "--nome", dest="name", metavar="NAME", help=text("help.pack.name"))
    return run(arguments, command)
