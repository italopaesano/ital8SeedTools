"""Builds and opens a whole chain of layers in memory (§7.4, §7.5)."""

from collections.abc import Callable
from dataclasses import dataclass, field

from . import detect, envelope, pack, recipe, seedfile, stego, wrap
from .archive import Entry
from .errors import CorruptError, UsageError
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


@dataclass
class Protected:
    data: bytes
    layers: list[dict] = field(default_factory=list)
    lost_metadata: list[str] = field(default_factory=list)


def inner_layers(data: bytes, entry: Entry) -> list[dict]:
    """The three recipe entries that describe an envelope and what it holds."""
    parsed = envelope.parse(data)
    details = {"kdf": parsed.header["kdf"], "params": parsed.header["params"]}
    return [
        recipe.layer(recipe.ENVELOPE, data, **details),
        recipe.layer(recipe.INNER, parsed.payload),
        recipe.layer(recipe.SEED if wrap.is_seed(entry) else recipe.FILE),
    ]


def container_layer(data: bytes, file: str | None) -> dict:
    return recipe.layer(RECIPE_TYPE[detect.layer_of(data)], data, file)


def protect(
    entry: Entry, output_name: str,
    inner: Inner | None = None, hiding: Hiding | None = None, container: Container | None = None,
) -> Protected:
    """Apply the chosen layers, from the inside out. Every layer can be skipped (C16)."""
    result = Protected(entry.content)
    if inner:
        params = inner.params or DEFAULTS[inner.kdf_name]
        result.data = wrap.wrap(entry, inner.password, inner.kdf_name, params)
        result.layers = inner_layers(result.data, entry)
    if hiding:
        result.data, result.lost_metadata = stego.hide(
            hiding.cover, result.data, hiding.password, hiding.stricter
        )
        result.layers.insert(0, recipe.stego_layer(result.data, None))
    if container:
        if result.layers:
            result.layers[0]["file"] = container.entry_name
        inside = Entry(container.entry_name, result.data)
        result.data = pack.pack(inside, container.password, container.kind)
        result.layers.insert(0, container_layer(result.data, None))
    if not result.layers:
        raise UsageError("no-layers")
    result.layers[0]["file"] = output_name
    return result


@dataclass
class Opened:
    """What was found: `name` is only a suggestion written in the archive, never a path."""

    name: str | None
    content: bytes
    seed: seedfile.SeedFile | None = None
    removed: list[str] = field(default_factory=list)


# Asks for the password of a layer, after an error if there was one; None means "stop here".
Ask = Callable[[str, CorruptError | None], str | None]


def _remove(kind: str, data: bytes, password: str) -> Entry:
    if kind == detect.ENVELOPE:
        return wrap.unwrap(data, password)
    if kind == detect.PNG:
        return Entry("", stego.reveal(data, password))
    return pack.unpack(data, password)


def _ask_and_remove(kind: str, data: bytes, ask: Ask) -> Entry | None:
    error = None
    while (password := ask(kind, error)) is not None:
        try:
            return _remove(kind, data, password)
        except CorruptError as failure:
            if failure.key not in RETRYABLE:
                raise
            error = failure
    return None


def open_chain(data: bytes, ask: Ask, known: recipe.Recipe | None = None) -> Opened:
    """Remove the layers one at a time, down to the protected content (R-REC-1, R-REC-5)."""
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
        entry = _ask_and_remove(kind, result.content, ask)
        if entry is None:
            break
        result.name, result.content = entry.name or None, entry.content
        result.removed.append(kind)
        if kind == detect.ENVELOPE:
            break  # always the content being protected, whatever its type (D38)
    if result.name == seedfile.NAME or not result.removed and detect.layer_of(data) is None:
        result.seed = seedfile.parse(result.content)
    return result
