"""Accepts the generation vectors, only if both implementations agree on every value (R-TEST-11).

Usage, inside `nix develop`: python dev/accept_gen.py OUTPUT_OF_NODE COMMIT
OUTPUT_OF_NODE is what `crosscheck/vectors.mjs` printed. Writes `vectors/gen.json` and section 4
of the Test Vectors; every other vector is compared with the accepted one and left alone.
"""

import json
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import own_vectors as own  # noqa: E402


def main(node_output: str, commit: str) -> None:
    ours, node = own.everything(), json.loads(Path(node_output).read_text("utf-8"))
    if ours != node:
        sys.exit("DIFFERENT: " + ", ".join(k for k in sorted({*ours, *node}) if ours.get(k) != node.get(k)))

    reduced = [{"label": label, "data": own.DATA} for label in own.PASSWORD_LABELS]
    cases = {"GEN-ACC-1": ("seed", own.played()), "GEN-ACC-2": ("seed", own.skipped()),
             "GEN-PWD-1": ("seed", own.played()), "GEN-PWD-2": ("password", reduced),
             "GEN-PWD-3": ("seed", own.played()), "GEN-PWD-4": ("password", reduced)}
    states = {"seed": ours["GEN-ACC-1"]["states"], "password": ours["GEN-PWD-2"]["states"]}
    vectors = {name: {"kind": kind, "records": records, "states": states[kind], **ours[name]}
               for name, (kind, records) in cases.items()}
    (own.VECTORS / "gen.json").write_text(json.dumps({"vectors": vectors}, indent=1, ensure_ascii=False) + "\n", "utf-8")
    assert own.accepted() == ours, "a vector of the file format has changed: nothing is accepted"
    fill_document(vectors, commit)
    print("accepted:", ", ".join(cases))


def fill_document(vectors: dict, commit: str) -> None:
    document = next((ROOT / "docs").glob("05 *.md"))
    text = document.read_text("utf-8")

    def replace(old: str, new: str) -> None:
        nonlocal text
        assert text.count(old) == 1, (text.count(old), old)
        text = text.replace(old, new)

    def states(name: str) -> list[str]:
        digits = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
        return [f"{'acc' + str(i).translate(digits):<5} = {state}" for i, state in enumerate(vectors[name]["states"])]

    def words(label: str, value: str) -> list[str]:
        return textwrap.wrap(f"{label} = {value}", 86, subsequent_indent=" " * (len(label) + 3))

    def block(lines: list[str]) -> str:
        return ".\n\n  ```text\n" + "\n".join("  " + line for line in lines) + "\n  ```\n"

    def seeds(name: str) -> list[str]:
        both = [[f"entropy, {n} words = {vectors[name][f'entropy{n}']}", *words("words", vectors[name][f"words{n}"])] for n in (12, 24)]
        return [*states(name), *both[0], *both[1]]

    def password(name: str) -> list[str]:
        value = vectors[name]
        return [f"okm   = {value['okm']}", *(words("words", value["words"]) if "words" in value else [f"code  = {value['code']}"])]

    replace("for 12 words and for 24, all `PENDING`.", "for 12 words and for 24" + block(seeds("GEN-ACC-1")))
    replace("Expected: as for GEN-ACC-1, all `PENDING`.", "Expected: as for GEN-ACC-1" + block(seeds("GEN-ACC-2")))
    replace("of GEN-ACC-1 and the 8 words, all `PENDING`.", "of GEN-ACC-1 and the 8 words" + block(password("GEN-PWD-1")))
    replace("Expected: `acc₀` … `acc₃`, the 11-byte expansion and the 8 words, all `PENDING`.",
            "Expected: `acc₀` … `acc₃`, the 11-byte expansion and the 8 words" + block([*states("GEN-PWD-2"), *password("GEN-PWD-2")]))
    replace("the 12-byte expansion of `acc₇` of GEN-ACC-1 and the 18 characters, all `PENDING`.",
            "the 12-byte expansion of `acc₇` of GEN-ACC-1 and the 18 characters" + block(password("GEN-PWD-3")))
    replace("the 12-byte expansion of `acc₃` of GEN-PWD-2 and the 18 characters, all `PENDING`.",
            "the 12-byte expansion of `acc₃` of GEN-PWD-2 and the 18 characters" + block(password("GEN-PWD-4")))
    text, found = re.subn(r"The generation vectors of section 4 were replaced and accepted again on [\d-]+, in the same way, at commit `\w+`\.",
                          "The generation vectors of section 4 were replaced and accepted again on 2026-12-24, at commit "
                          f"`{commit}`: B was updated from the documents by the same author as A.", text)
    assert found == 1
    document.write_text(text, "utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])
