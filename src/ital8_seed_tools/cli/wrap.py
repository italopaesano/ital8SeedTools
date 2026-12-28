"""i8st-wrap: inner layer, with a password that the program generates or the user chooses (R-WRAP, R-PWD)."""

import os

from ..base.errors import I8stError, UsageError
from ..base.messages import text
from ..layers import chain, kdf, recipe, seedfile, wrap
from ..layers.archive import Entry, check_name
from ..seed import assurance, password
from ..system import outfile
from .common import base_name, check_output, confirm_environment, parser, read_input, run, write_output
from .terminal import ATTEMPTS, Terminal, numbered

KINDS = {**{kind: kind for kind in password.KINDS}, **dict(zip(("parole", "codice", "propria"), password.KINDS))}


def _entry(content: bytes, args) -> tuple[Entry, seedfile.SeedFile | None]:
    """A valid seed is always stored as `seed.json`; any other file keeps its name."""
    try:
        return Entry(seedfile.NAME, content), seedfile.parse(content)
    except I8stError:
        name = args.name or base_name(args.file)
        if name is None:
            raise UsageError("name-needed") from None
        return Entry(check_name(name), content), None


def _parameters(kdf_name: str, given: list[str]) -> dict:
    params = dict(kdf.DEFAULTS[kdf_name])
    for item in given:
        name, _, value = item.partition("=")
        if name not in params or not value.isdecimal():
            raise UsageError("parameter", parameter=item, known=", ".join(params))
        params[name] = int(value)
    try:
        return kdf.check(kdf_name, params)
    except I8stError as error:
        raise UsageError(error.key) from None


def _new_password(terminal: Terminal, kind: str, with_dice: bool) -> str:
    if kind == password.OWN:
        terminal.say(text("password.own-warning"))
        return terminal.new_password(text("cli.new-inner-password"), own=True)
    rolls = terminal.dice(assurance.ENOUGH_ROLLS[password.WORD_COUNT]) if with_dice else []
    generated = password.generate(kind, rolls)
    terminal.say(text("cli.source", source=text(f"source.{generated.source}")))
    terminal.say(" ".join(generated.trust.explain()))
    shown = numbered(generated.value.split()) if kind == password.WORDS else "   ".join(password.grouped(generated.value))
    for _ in range(ATTEMPTS):
        terminal.show_briefly(f"{text(f'cli.write-down.{kind}')}\n\n{shown}")
        if generated.value in password.readings(terminal.password(text("cli.retype"))):
            return generated.value
        terminal.say(text("cli.different"))
    raise I8stError("too-many-attempts")


def command(args) -> None:
    check_output(args.output)
    if args.recipe:
        check_output(args.recipe)  # always a new recipe (R-CLI-4)
    params, kind = _parameters(args.kdf, args.parameters), KINDS[args.password]
    if args.dice and kind == password.OWN:
        raise UsageError("dice-for-nothing")
    entry, seed = _entry(read_input(args.file), args)
    terminal = Terminal()
    confirm_environment(terminal)
    if kdf.weaker(args.kdf, params):
        terminal.say(text("cli.weak-parameters"))
    data = wrap.wrap(entry, _new_password(terminal, kind, args.dice), args.kdf, params)
    write_output(data, args.output)
    if args.recipe:
        layers = chain.inner_layers(data, entry, kind)
        if args.output:
            layers[0]["file"] = os.path.basename(args.output)
        fingerprint = seed.fingerprint if seed and args.fingerprint else None
        value = recipe.Recipe(layers, fingerprint=fingerprint, location=args.location)
        outfile.create(args.recipe, value.to_markdown())


def main() -> int:
    arguments = parser("wrap", recipe_option=True)
    add = arguments.add_argument
    add("--name", "--nome", dest="name", metavar="NAME", help=text("help.wrap.name"))
    add("--password", choices=list(KINDS), default=next(iter(KINDS)), help=text("help.wrap.password"))
    add("--dice", "--dadi", dest="dice", action="store_true", help=text("help.wrap.dice"))
    add("--kdf", choices=list(kdf.DEFAULTS), default=kdf.ARGON2ID, help=text("help.wrap.kdf"))
    add("--parameter", "--parametro", dest="parameters", action="append", default=[], metavar="NAME=VALUE",
        help=text("help.wrap.parameter"))
    add("--fingerprint", action="store_true", help=text("help.wrap.fingerprint"))
    add("--location", "--luogo", dest="location", metavar="TEXT", help=text("help.wrap.location"))
    return run(arguments, command)
