"""i8st-check: verifies a seed, an envelope or a recipe, and the program itself (R-CLI-7)."""

import hashlib
import os
from datetime import UTC, datetime, timedelta

from ..base.errors import I8stError, UsageError, VerifyError
from ..base.messages import text
from ..layers import canonical_json, detect, envelope, kdf, recipe, seedfile
from . import selftest
from .common import parser, read_file, read_input, run

HORIZON = timedelta(days=3653)  # 10 years (C17)


def renewal_reasons(created: str, kdf_name: str | None = None, params: dict | None = None) -> list[str]:
    """Why a layer should be encrypted again: age, or parameters below the recommended ones."""
    reasons = []
    if datetime.now(UTC) - canonical_json.parse_timestamp(created) > HORIZON:
        reasons.append(text("check.old"))
    try:
        params = kdf.check(kdf_name, params)
    except I8stError:  # nothing to say about what this program does not know
        pass
    else:
        default = kdf.DEFAULTS[kdf_name]
        weak = kdf.memory_needed(kdf_name, params) < kdf.memory_needed(kdf_name, default)
        if weak or params.get("passes", 1) < default.get("passes", 1):
            reasons.append(text("check.weak"))
    return reasons


def _renewal(created: str, kdf_name: str | None = None, params: dict | None = None) -> str:
    reasons = renewal_reasons(created, kdf_name, params)
    return text("check.renew", reasons=", ".join(reasons)) if reasons else text("check.recent")


def _seed(data: bytes, _: object) -> str:
    seed = seedfile.parse(data)
    print(text("check.seed", count=len(seed.words), fingerprint=seed.fingerprint))
    return _renewal(seed.created)


def _envelope(data: bytes, _: object) -> str:
    header = envelope.parse(data).header
    params = ", ".join(f"{name} {value}" for name, value in sorted(header["params"].items()))
    program = header["program"]
    print(text("check.envelope", created=header["created"], kdf=header["kdf"], params=params,
               version=program.get("version", "?"), commit=program.get("commit", "?")))
    return _renewal(header["created"], header["kdf"], header["params"])


def _recipe(data: bytes, path: str | None) -> str:
    value = recipe.parse(data)
    print(text("check.recipe", created=value.created))
    wrong = False
    for item in value.layers:
        status = ""
        file = os.path.join(os.path.dirname(path or ""), os.path.basename(str(item.get("file", ""))))
        if path and item.get("file") and item.get("sha256") and os.path.isfile(file):
            same = hashlib.sha256(read_file(file)).hexdigest() == item["sha256"]
            wrong = wrong or not same
            status = " — " + text("check.file-ok" if same else "check.file-wrong", file=item["file"])
        print(f"  {item['type']}{status}")
    if wrong:
        raise VerifyError("recipe-files")
    protected = next((item for item in value.layers if item["type"] == recipe.ENVELOPE), {})
    return _renewal(value.created, protected.get("kdf"), protected.get("params"))


def _verifier(data: bytes):
    if detect.layer_of(data) == detect.ENVELOPE:
        return _envelope
    if detect.layer_of(data):
        raise UsageError("needs-unwrap")
    return _recipe if f"```{recipe.INFO_STRING}".encode() in data else _seed


def _vectors() -> None:
    failed = False
    for test in selftest.TESTS:
        try:
            passed = test()
        except I8stError as error:
            print(error)
            passed = False
        failed = failed or not passed
        print(f"{text('check.test.' + test.__name__)}: {text('check.passed' if passed else 'check.failed')}")
    if failed:
        raise VerifyError("vectors")


def command(args) -> None:
    if args.vectors:
        _vectors()
        if args.file is None:
            return
    data = read_input(args.file)
    renewal = _verifier(data)(data, args.file)
    if args.age:
        print(renewal)


def main() -> int:
    arguments = parser("check", output=False)
    arguments.add_argument("--vettori", dest="vectors", action="store_true", help=text("help.check.vectors"))
    arguments.add_argument("--eta", dest="age", action="store_true", help=text("help.check.age"))
    return run(arguments, command)
