"""i8st-wrap: inner layer with a generated password (R-WRAP, R-PWD)."""

import os

from .. import assurance, chain, kdf, outfile, password, recipe, seedfile, wrap
from ..archive import Entry, check_name
from ..errors import I8stError, RefusedError, UsageError
from ..messages import text
from .common import base_name, check_output, confirm_environment, parser, read_input, run, write_output
from .terminal import ATTEMPTS, Terminal, numbered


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


def _new_password(terminal: Terminal, with_dice: bool) -> str:
    rolls = terminal.dice(assurance.full_rolls(password.WORDS)) if with_dice else []
    generated = password.generate(rolls)
    level = generated.assurance.level
    terminal.say(text("cli.source", source=text(f"source.{generated.source}")))
    terminal.say(text("cli.level", level=text(f"level.{level}")))
    if level != assurance.COMPLETE:
        missing = ", ".join(text(f"missing.{item}") for item in generated.assurance.missing)
        if not terminal.confirm(text("cli.below-complete", missing=missing)):
            raise RefusedError("assurance")
    expected = password.join(generated.words)
    for _ in range(ATTEMPTS):
        terminal.show_briefly(f"{text('cli.write-down')}\n\n{numbered(generated.words)}")
        if password.normalize(terminal.password(text("cli.retype"))) == expected:
            return expected
        terminal.say(text("cli.different"))
    raise I8stError("too-many-attempts")


def command(args) -> None:
    check_output(args.output)
    if args.recipe:
        check_output(args.recipe)  # always a new recipe (R-CLI-4)
    params = _parameters(args.kdf, args.parameters)
    entry, seed = _entry(read_input(args.file), args)
    terminal = Terminal()
    confirm_environment(terminal)
    data = wrap.wrap(entry, _new_password(terminal, args.dice), args.kdf, params)
    write_output(data, args.output)
    if args.recipe:
        layers = chain.inner_layers(data, entry)
        if args.output:
            layers[0]["file"] = os.path.basename(args.output)
        fingerprint = seed.fingerprint if seed and args.fingerprint else None
        value = recipe.Recipe(layers, fingerprint=fingerprint, location=args.location)
        outfile.create(args.recipe, value.to_markdown())


def main() -> int:
    arguments = parser("wrap", recipe_option=True)
    add = arguments.add_argument
    add("--nome", dest="name", metavar="NOME", help=text("help.wrap.name"))
    add("--dadi", dest="dice", action="store_true", help=text("help.wrap.dice"))
    add("--kdf", choices=list(kdf.DEFAULTS), default=kdf.ARGON2ID, help=text("help.wrap.kdf"))
    add("--parametro", dest="parameters", action="append", default=[], metavar="NOME=VALORE",
        help=text("help.wrap.parameter"))
    add("--fingerprint", action="store_true", help=text("help.wrap.fingerprint"))
    add("--luogo", dest="location", metavar="TESTO", help=text("help.wrap.location"))
    return run(arguments, command)
