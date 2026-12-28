"""What every command shares: arguments, input, output and exit codes (§8.1)."""

import argparse
import os
import stat
import sys
from collections.abc import Callable

from ..base import buildinfo
from ..base.errors import I8stError, RefusedError, UsageError
from ..base.messages import speak, table, text
from ..base.secret_buffer import forbid_memory_dumps
from ..layers import archive, opening, recipe
from ..system import envcheck, outfile, settings
from .terminal import Terminal, inform


def _translate_argparse() -> None:
    """argparse looks its texts up through these two names, meant for translations."""
    translations = table("argparse")
    argparse._ = lambda message: translations.get(message, message)
    argparse.ngettext = lambda one, many, n: argparse._(one if n == 1 else many)


def version_line(program: str) -> str:
    version = text("cli.version", version=buildinfo.VERSION, commit=buildinfo.COMMIT, format=buildinfo.FORMAT_VERSION)
    return f"{program} {version}"


class _Version(argparse.Action):
    """The version action of argparse breaks long lines, and the commit makes this one long."""

    def __call__(self, parser: argparse.ArgumentParser, *_: object) -> None:
        print(version_line(parser.prog))
        parser.exit()


def parser(command: str, takes_file: bool = True, output: bool = True, recipe_option: bool = False) -> argparse.ArgumentParser:
    """Every option has two names, the English one and the Italian one: both always work, whatever the language of the texts."""
    speak(settings.load()[0].language)  # what is wrong with the settings, if anything, is said by who uses the others
    _translate_argparse()
    result = argparse.ArgumentParser(
        prog=f"i8st-{command}", description=text(f"help.{command}.description"),
        epilog=text("help.epilog"), add_help=False, allow_abbrev=False,
    )
    if takes_file:
        result.add_argument("file", nargs="?", metavar="FILE", help=text("help.file"))
    if output:
        result.add_argument("-o", dest="output", metavar="FILE", help=text("help.output"))
    if recipe_option:
        result.add_argument("--recipe", "--ricetta", dest="recipe", metavar="FILE", help=text("help.recipe"))
    result.add_argument("--help", action="help", help=text("help.help"))
    result.add_argument("--version", action=_Version, nargs=0, help=text("help.version"))
    return result


def run(arguments: argparse.ArgumentParser, command: Callable[[argparse.Namespace], None]) -> int:
    forbid_memory_dumps()
    try:
        command(arguments.parse_args())
        sys.stdout.flush()
        return 0
    except I8stError as error:
        failure, code = str(error), error.exit_code
    except KeyboardInterrupt:
        failure, code = text("cli.interrupted"), 1
    except EOFError:
        failure, code = text("error.no-terminal"), 1
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())  # avoid a second error at exit
        failure, code = text("cli.broken-pipe"), 1
    except OSError as error:
        failure, code = f"{error.strerror}: {error.filename}" if error.filename else str(error), 1
    inform(f"{arguments.prog}: {failure}")
    return code


def read_file(path: str) -> bytes:
    with open(path, "rb") as file:
        data = file.read(archive.MAX_CONTENT + 1)
    archive.check_size(data)
    return data


def read_input(path: str | None) -> bytes:
    """Read everything before asking anything: in a pipeline the questions come one at a time (D37)."""
    if path is not None:
        return read_file(path)
    if sys.stdin.isatty():
        raise UsageError("no-input")
    data = sys.stdin.buffer.read(archive.MAX_CONTENT + 1)
    archive.check_size(data)
    if not data:
        raise UsageError("empty-input")
    return data


def check_output(path: str | None) -> None:
    """Refuse early what `write_output` would refuse after all the questions."""
    if path is None and sys.stdout.isatty():
        raise UsageError("terminal-output")
    if path is not None and os.path.lexists(path):
        raise UsageError("file-exists", path=path)


def write_output(data: bytes, path: str | None, is_seed: bool = False) -> None:
    check_output(path)
    if is_seed and (path is not None or stat.S_ISREG(os.fstat(sys.stdout.fileno()).st_mode)):
        raise UsageError("seed-on-disk")  # D43
    if path is None:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    else:
        outfile.create(path, data)


def confirm_environment(terminal: Terminal) -> None:
    """Each failed check needs an explicit confirmation (R-AMB-2)."""
    failed = envcheck.failed(envcheck.run())
    if not failed:
        return
    terminal.say(text("env.title"))
    for check in failed:
        terminal.say(f"  - {text('env.' + check.name, detail=check.detail)}")
    terminal.say(text("env.explanation"))
    if not terminal.confirm(text("env.question")):
        raise RefusedError("environment")


def warn_if_used(password: str, inside: bytes) -> None:
    """The same password for the layer that goes inside: only a warning (R-PWD-6)."""
    for kind in opening.opened_by(password, [inside]):
        inform(text(f"cli.same-password.{kind}"))


def add_to_recipe(path: str | None, new: dict, content: bytes, inner_name: str | None = None) -> None:
    """Put the new layer on top of the recipe, creating the file if it is missing (R-CLI-4)."""
    if path is None:
        return
    exists = os.path.exists(path)
    value = recipe.parse(read_file(path)) if exists else recipe.Recipe([])
    value.check_outermost(content)
    if inner_name and value.layers:
        value.layers[0]["file"] = inner_name  # the name this layer has inside the new one
    value.layers.insert(0, new)
    (outfile.update if exists else outfile.create)(path, value.to_markdown())


def check_recipe(path: str | None, content: bytes) -> None:
    """Refuse early a recipe that describes another file."""
    if path is not None and os.path.exists(path):
        recipe.parse(read_file(path)).check_outermost(content)


def base_name(path: str | None) -> str | None:
    return os.path.basename(path) if path else None
