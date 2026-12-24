"""Builds and opens a whole chain of layers in memory (§7.4, §7.5)."""

from collections.abc import Callable, Generator
from dataclasses import dataclass, field

from . import detect, envelope, pack, recipe, seedfile, stego, wrap
from .archive import Entry
from .errors import CorruptError, I8stError, UsageError, VerifyError
from .kdf import ARGON2ID, DEFAULTS

RECIPE_TYPE = {
    detect.SEVEN_ZIP: recipe.SEVEN_ZIP,
    detect.ZIP: recipe.ZIP,
    detect.PNG: recipe.PNG,
    detect.ENVELOPE: recipe.ENVELOPE,
}
RETRYABLE = ("password-or-corrupt", "nothing-hidden")  # maybe just a typing error


@dataclass(frozen=True)
class Inner:
    password: str
    kdf_name: str = ARGON2ID
    params: dict | None = None
    kind: str | None = None  # one of `password.KINDS`, written in the recipe


@dataclass(frozen=True)
class Hiding:
    cover: bytes
    password: str
    stricter: int = 0


@dataclass(frozen=True)
class Container:
    kind: str
    entry_name: str
    password: str


def inner_layers(data: bytes, entry: Entry, kind: str | None = None) -> list[dict]:
    """The three recipe entries that describe an envelope and what it holds."""
    parsed = envelope.parse(data)
    details = {"kdf": parsed.header["kdf"], "params": parsed.header["params"], **({"password": kind} if kind else {})}
    return [
        recipe.layer(recipe.ENVELOPE, data, **details),
        recipe.layer(recipe.INNER, parsed.payload),
        recipe.layer(recipe.SEED if wrap.is_seed(entry) else recipe.FILE),
    ]


def container_layer(data: bytes, file: str | None) -> dict:
    return recipe.layer(RECIPE_TYPE[detect.layer_of(data)], data, file)


class Builder:
    """Adds layers from the inside out, one at a time. Every layer can be skipped (C16)."""

    def __init__(self, entry: Entry) -> None:
        self.entry, self.data = entry, entry.content
        self.layers: list[dict] = []
        self.lost_metadata: list[str] = []

    def add_inner(self, inner: Inner) -> None:
        params = inner.params or DEFAULTS[inner.kdf_name]
        self.data = wrap.wrap(self.entry, inner.password, inner.kdf_name, params)
        self.layers = inner_layers(self.data, self.entry, inner.kind)

    def add_hiding(self, hiding: Hiding) -> None:
        self.data, self.lost_metadata = stego.hide(hiding.cover, self.data, hiding.password, hiding.stricter)
        self.layers.insert(0, recipe.stego_layer(self.data, None))

    def add_container(self, container: Container) -> None:
        self.name_outermost(container.entry_name)
        self.data = pack.pack(Entry(container.entry_name, self.data), container.password, container.kind)
        self.layers.insert(0, container_layer(self.data, None))

    def name_outermost(self, name: str) -> None:
        """Record in the recipe the file name of the outermost layer so far."""
        if self.layers:
            self.layers[0]["file"] = name


def protect(
    entry: Entry, output_name: str,
    inner: Inner | None = None, hiding: Hiding | None = None, container: Container | None = None,
) -> Builder:
    """Apply the chosen layers in one go."""
    result = Builder(entry)
    if inner:
        result.add_inner(inner)
    if hiding:
        result.add_hiding(hiding)
    if container:
        result.add_container(container)
    if not result.layers:
        raise UsageError("no-layers")
    result.name_outermost(output_name)
    return result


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


def _ask_and_remove(kind: str, data: bytes) -> Generator[Question, str | None, Entry | None]:
    error = None
    while (password := (yield Question(kind, error))) is not None:
        try:
            return _remove(kind, data, password)
        except CorruptError as failure:
            if failure.key not in RETRYABLE:
                raise
            error = failure
    return None


def opening(data: bytes, known: recipe.Recipe | None = None) -> Opening:
    """Remove the layers one at a time, down to the protected content (R-REC-1, R-REC-5).

    Yields a question for each password; the answer None means "stop here".
    """
    result = Opened(None, data)
    steps = [item for item in known.layers if item["type"] in RECIPE_TYPE.values()] if known else None
    while True:
        kind = detect.layer_of(result.content)
        if steps is not None:
            if len(result.removed) == len(steps):
                break
            if RECIPE_TYPE.get(kind) != steps[len(result.removed)]["type"]:
                raise UsageError("recipe-mismatch")
            recipe.Recipe(steps[len(result.removed) :]).check_outermost(result.content)
        if kind is None:
            break
        if kind == detect.ENVELOPE:
            envelope.parse(result.content)  # a damaged header needs no password to be found
        entry = yield from _ask_and_remove(kind, result.content)
        if entry is None:
            break
        result.name, result.content = entry.name or None, entry.content
        result.removed.append(kind)
        if kind == detect.ENVELOPE:
            break  # always the content being protected, whatever its type (D38)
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


def open_chain(
    data: bytes, ask: Callable[[str, CorruptError | None], str | None], known: recipe.Recipe | None = None
) -> Opened:
    """The same, with a function that answers the questions."""
    steps = opening(data, known)
    try:
        question = next(steps)
        while True:
            question = steps.send(ask(question.kind, question.error))
    except StopIteration as end:
        return end.value
