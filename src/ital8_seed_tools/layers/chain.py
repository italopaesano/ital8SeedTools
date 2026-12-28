"""Builds a whole chain of layers in memory, from the inside out (§7.5); `opening` does the opposite."""

from dataclasses import dataclass

from ..base.errors import UsageError
from . import detect, envelope, pack, recipe, stego, wrap
from .archive import Entry
from .kdf import ARGON2ID, DEFAULTS

RECIPE_TYPE = {
    detect.SEVEN_ZIP: recipe.SEVEN_ZIP,
    detect.ZIP: recipe.ZIP,
    detect.PNG: recipe.PNG,
    detect.OPEN_ZIP: recipe.OPEN_ZIP,
    detect.ENVELOPE: recipe.ENVELOPE,
}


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


@dataclass(frozen=True)
class Container:
    kind: str
    entry_name: str
    password: str


def content_layer(entry: Entry) -> dict:
    return recipe.layer(recipe.SEED if wrap.is_seed(entry) else recipe.FILE)


def inner_layers(data: bytes, entry: Entry, kind: str | None = None) -> list[dict]:
    """The three recipe entries that describe an envelope and what it holds."""
    parsed = envelope.parse(data)
    details = {"kdf": parsed.header["kdf"], "params": parsed.header["params"], **({"password": kind} if kind else {})}
    return [
        recipe.layer(recipe.ENVELOPE, data, **details),
        recipe.layer(recipe.INNER, parsed.payload),
        content_layer(entry),
    ]


def container_layer(data: bytes, file: str | None) -> dict:
    return recipe.layer(RECIPE_TYPE[detect.layer_of(data)], data, file)


class Builder:
    """Adds layers from the inside out, one at a time. Every layer can be skipped (C16).

    Without the inner one the content is only hidden: an open ZIP carries it (Format §8.1).
    """

    def __init__(self, entry: Entry) -> None:
        self.entry, self.data = entry, entry.content
        self.layers: list[dict] = []
        self.doors: list[bytes] = []  # each layer that has a password, as it is once closed

    def add_inner(self, inner: Inner) -> None:
        params = inner.params or DEFAULTS[inner.kdf_name]
        self.data = wrap.wrap(self.entry, inner.password, inner.kdf_name, params)
        self.layers = inner_layers(self.data, self.entry, inner.kind)
        self.doors = [self.data]

    def carry(self) -> None:
        """What takes the place of the inner layer, if there is none."""
        if not self.layers:
            self.data = pack.carry(self.entry)
            self.layers = [recipe.layer(recipe.OPEN_ZIP), content_layer(self.entry)]  # no hash: nothing in this archive is unknown but the content

    def add_hiding(self, canvas: stego.Canvas, password: str) -> None:
        self.carry()
        self.data = stego.hide(canvas, self.data, password)
        self.layers.insert(0, recipe.stego_layer(self.data, None))
        self.doors.append(self.data)

    def add_container(self, container: Container) -> None:
        self.carry()
        self.name_outermost(container.entry_name)
        self.data = pack.pack(Entry(container.entry_name, self.data), container.password, container.kind)
        self.layers.insert(0, container_layer(self.data, None))
        self.doors.append(self.data)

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
        result.carry()
        result.add_hiding(stego.prepare(hiding.cover, len(result.data)), hiding.password)
    if container:
        result.add_container(container)
    if not result.layers:
        raise UsageError("no-layers")
    result.name_outermost(output_name)
    return result
