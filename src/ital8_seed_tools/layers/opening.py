"""Opens a whole chain of layers in memory, from the outside in (§7.4)."""

from collections.abc import Callable, Generator, Iterable
from dataclasses import dataclass, field

from ..base.errors import CorruptError, I8stError, UsageError, VerifyError
from . import detect, envelope, pack, recipe, seedfile, stego, wrap
from .archive import Entry
from .chain import RECIPE_TYPE

RETRYABLE = ("password-or-corrupt", "nothing-hidden")  # maybe just a typing error
LAST = (detect.ENVELOPE, detect.OPEN_ZIP)  # what they hold is the content being protected, whatever its type (D38)


@dataclass
class Opened:
    """What was found: `name` is only a suggestion written in the archive, never a path."""

    name: str | None
    content: bytes
    seed: seedfile.SeedFile | None = None
    problem: I8stError | None = None  # a seed that fails its checks: the content is delivered all the same
    removed: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Question:
    """Request for the password of a layer, after an error if there was one."""

    kind: str
    error: CorruptError | None = None


Opening = Generator[Question, str | None, Opened]


def _remove(kind: str, data: bytes, password: str) -> Entry:
    if kind == detect.ENVELOPE:
        return wrap.unwrap(data, password)
    if kind == detect.PNG:
        return Entry("", stego.reveal(data, password))
    return pack.unpack(data, password)


def opened_by(password: str, doors: Iterable[bytes]) -> list[str]:
    """Which of these closed layers the same password opens, each one tried by itself (R-PWD-6).

    Nobody has to remember the passwords already used, nor any sign of them: the locks themselves say it.
    """
    found = []
    for data in doors:
        kind = detect.layer_of(data)
        if kind is None or kind == detect.OPEN_ZIP:
            continue
        try:
            _remove(kind, data, password)
            found.append(kind)
        except I8stError:  # it does not open, or there is no memory to try: in both cases nothing to say
            continue
    return found


def _ask_and_remove(kind: str, data: bytes) -> Generator[Question, str | None, Entry | None]:
    if kind == detect.OPEN_ZIP:
        return pack.unpack(data)  # nothing to ask
    error = None
    while (password := (yield Question(kind, error))) is not None:
        try:
            return _remove(kind, data, password)
        except CorruptError as failure:
            if failure.key not in RETRYABLE:
                raise
            error = failure
    return None


def steps(data: bytes, known: recipe.Recipe | None = None) -> Opening:
    """Remove the layers one at a time, down to the protected content (R-REC-1, R-REC-5).

    Yields a question for each password; the answer None means "stop here".
    """
    result = Opened(None, data)
    expected = [item for item in known.layers if item["type"] in RECIPE_TYPE.values()] if known else None
    while True:
        kind = detect.layer_of(result.content)
        if expected is not None:
            if len(result.removed) == len(expected):
                break
            if RECIPE_TYPE.get(kind) != expected[len(result.removed)]["type"]:
                raise UsageError("recipe-mismatch")
            recipe.Recipe(expected[len(result.removed) :]).check_outermost(result.content)
        if kind is None:
            break
        if kind == detect.ENVELOPE:
            envelope.parse(result.content)  # a damaged header needs no password to be found
        entry = yield from _ask_and_remove(kind, result.content)
        if entry is None:
            break
        result.name, result.content = entry.name or None, entry.content
        result.removed.append(kind)
        if kind in LAST:
            break
    if result.name == seedfile.NAME or not result.removed and detect.layer_of(data) is None:
        _interpret_seed(result)
    return result


def _interpret_seed(result: Opened) -> None:
    try:
        result.seed = seedfile.read(result.content)
        if result.seed.problem:
            result.problem = VerifyError(result.seed.problem)
    except I8stError as error:
        if not result.removed:
            raise  # nothing was opened: this is simply not a backup
        result.problem = error


def whole(
    data: bytes, ask: Callable[[str, CorruptError | None], str | None], known: recipe.Recipe | None = None
) -> Opened:
    """The same, with a function that answers the questions."""
    layers = steps(data, known)
    try:
        question = next(layers)
        while True:
            question = layers.send(ask(question.kind, question.error))
    except StopIteration as end:
        return end.value
