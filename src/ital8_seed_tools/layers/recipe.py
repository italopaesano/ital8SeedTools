"""Recipe: the chain of layers, without secrets, for people and for the program (Format §9)."""

import hashlib
import re
from dataclasses import dataclass, field

from ..base.buildinfo import FLAKE_LOCK_SHA256, libraries, program
from ..base.errors import CorruptError, I8stError, UsageError
from ..base.messages import text
from ..seed.password import KINDS
from . import canonical_json, stego
from .envelope import check_format
from .kdf import ARGON2ID

INFO_STRING = "ital8-seed-tools-recipe"
VERSION = 1
SEVEN_ZIP, ZIP, PNG, OPEN_ZIP = "7z-outer", "zip-outer", "png-lsb-perm", "open-zip"
ENVELOPE, INNER, SEED, FILE = "envelope", "7z-inner", "seed-json", "file"
TYPES = (SEVEN_ZIP, ZIP, PNG, OPEN_ZIP, ENVELOPE, INNER, SEED, FILE)
CONTENTS = (SEED, FILE)
_BLOCK = re.compile(rf"^```{INFO_STRING}[ \t]*\r?\n(.*?)\r?\n```", re.MULTILINE | re.DOTALL)


def layer(kind: str, data: bytes | None = None, file: str | None = None, **details: object) -> dict:
    """Describe a layer. The last one gets neither name nor hash, and an open archive no hash: whoever finds the recipe could try contents
    until one matches."""
    result: dict = {"type": kind, **details}
    if data is not None:
        result["sha256"] = hashlib.sha256(data).hexdigest()
    if file is not None:
        result["file"] = file
    return result


def stego_layer(image: bytes, file: str | None) -> dict:
    return layer(
        PNG, image, file, method=stego.METHOD, method_version=stego.METHOD_VERSION,
        kdf=ARGON2ID, params=stego.PARAMS,
    )


@dataclass
class Recipe:
    layers: list[dict]
    created: str = field(default_factory=canonical_json.timestamp)
    author: dict = field(default_factory=lambda: {**program(), "flake_lock_sha256": FLAKE_LOCK_SHA256, "libraries": libraries()})
    fingerprint: str | None = None
    location: str | None = None

    def check_outermost(self, data: bytes) -> None:
        """Whether this file is the one that the recipe describes. Of an open archive it says nothing: there, only the kind counts."""
        if not self.layers or self.layers[0]["type"] == OPEN_ZIP and "sha256" not in self.layers[0]:
            return
        if self.layers[0].get("sha256") != hashlib.sha256(data).hexdigest():
            raise UsageError("recipe-mismatch")

    @property
    def image_alone(self) -> bool:
        """The outermost layer is the image: whoever converts it loses what is inside (R-STEGO-8)."""
        return bool(self.layers) and self.layers[0]["type"] == PNG

    @property
    def made_with(self) -> str:
        """The versions of the libraries, for whoever has to find them again; nothing, if the recipe does not have them."""
        found = self.author.get("libraries")
        return ", ".join(f"{name} {version}" for name, version in sorted(found.items())) if isinstance(found, dict) else ""

    def to_json(self) -> bytes:
        value: dict = {
            "recipe": VERSION, "created": self.created, "program": self.author, "layers": self.layers,
        }
        if self.fingerprint:
            value["fingerprint"] = self.fingerprint
        if self.location:
            value["location"] = self.location
        return canonical_json.dump(value)

    def to_markdown(self) -> bytes:
        """The readable part is generated from the same data as the block (R-RIC-3)."""
        lines = [
            text("recipe.title"), "",
            text("recipe.created", created=self.created, version=self.author.get("version", "?"),
                 commit=self.author.get("commit", "?")), "",
            *([text("recipe.libraries", libraries=_code(self.made_with)), ""] if self.made_with else []),
            text("recipe.warning"), "",
        ]
        if self.image_alone:
            lines += [text("recipe.image-alone"), ""]
        if self.fingerprint:
            lines += [text("recipe.fingerprint", fingerprint=_code(self.fingerprint)), ""]
        if self.location:
            lines += [text("recipe.location", location=_code(self.location)), ""]
        lines += [text("recipe.chain"), ""]
        for number, item in enumerate(self.layers, 1):
            name, *details = describe(item)
            lines += [f"{number}. {name}", *(f"   - {detail}" for detail in details)]
        lines += ["", text("recipe.block"), "", f"```{INFO_STRING}", self.to_json().decode("utf-8"), "```", ""]
        return "\n".join(lines).encode("utf-8")


def _code(value: object) -> str:
    return "`" + re.sub(r"[`\r\n]", "'", str(value)) + "`"


def describe(item: dict) -> list[str]:
    """What a layer is, then its details, in Markdown."""
    details = [text(f"recipe.layer.{item['type']}")]
    if "file" in item:
        details.append(text("recipe.file", file=_code(item["file"])))
    if item.get("password") in KINDS:
        details.append(text(f"recipe.password.{item['password']}"))
    if "kdf" in item:
        params = ", ".join(f"{name} {value}" for name, value in sorted(item["params"].items()))
        details.append(text("recipe.kdf", kdf=item["kdf"], params=params))
    if "sha256" in item:
        details.append(text("recipe.sha256", sha256=_code(item["sha256"])))
    return details


def parse(data: bytes) -> Recipe:
    block = _BLOCK.search(data.decode("utf-8", "replace"))
    if block is None:
        raise CorruptError("no-recipe")
    value = canonical_json.load_object(block[1].encode("utf-8"))
    check_format(value.get("recipe"), VERSION)
    layers = value.get("layers")
    valid = (
        isinstance(layers, list)
        and all(isinstance(item, dict) and item.get("type") in TYPES for item in layers)
        and all(isinstance(item.get("params"), dict) for item in layers if "kdf" in item)
        and not any(item["type"] in CONTENTS for item in layers[:-1])
        and all(type(item.get("method_version")) is int for item in layers if item["type"] == PNG)
        and isinstance(value.get("program"), dict)
        and all(isinstance(value.get(name, ""), str) for name in ("fingerprint", "location"))
    )
    if not valid:
        raise CorruptError("no-recipe")
    for item in layers:
        if item["type"] == PNG and item["method_version"] != stego.METHOD_VERSION:
            raise I8stError("image-method", version=item["method_version"])
    canonical_json.parse_timestamp(value.get("created"))
    return Recipe(layers, value["created"], value["program"], value.get("fingerprint") or None, value.get("location") or None)
