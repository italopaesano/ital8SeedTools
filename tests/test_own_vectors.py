"""The accepted vectors: this implementation, the document and the self test (R-TEST-3, 8, 11)."""

import json
import re
from pathlib import Path

import own_vectors
import pytest

from ital8_seed_tools.cli import selftest

DOCUMENT = next((Path(__file__).resolve().parent.parent / "docs").glob("05 *.md"))


def test_this_implementation_gives_the_accepted_values():
    assert own_vectors.everything() == own_vectors.accepted()


def values(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from values(value)
    elif isinstance(node, list) and all(isinstance(item, int) for item in node):
        yield ", ".join(map(str, node))
    elif isinstance(node, list):
        yield from (item for value in node for item in values(value))
    elif not isinstance(node, bool):
        yield str(node)


def test_the_document_shows_the_same_values():
    """Files for programs and document for people must stay aligned (Test Vectors §8)."""
    text = re.sub(r"\s+", "", DOCUMENT.read_text("utf-8"))
    assert "PENDING" not in text.replace("thevaluereads`PENDING`", "")
    accepted = own_vectors.accepted()
    for name in ("SEEDJSON-1", "RECIPE-1"):
        del accepted[name]["json"]  # the document gives their inputs and their hash
    del accepted["STEGO-3"]  # by definition the same values as STEGO-1
    for name in ("WRAP-1", "PACK-1", "PACK-2"):
        del accepted[name]["sha256"]  # the document describes the content
    for value in values(accepted):
        assert re.sub(r"\s+", "", value) in text, value


@pytest.mark.parametrize("test", selftest.TESTS, ids=lambda t: t.__name__)
def test_self_test(test):
    assert test()


def test_self_test_notices_a_wrong_value(monkeypatch, tmp_path):
    for file in own_vectors.VECTORS.iterdir():
        (tmp_path / file.name).write_bytes(file.read_bytes())
    data = json.loads((tmp_path / "stego.json").read_text("utf-8"))
    data["ORDER-2"][-1] += 1
    (tmp_path / "stego.json").write_text(json.dumps(data), "utf-8")
    monkeypatch.setattr(selftest, "folder", lambda: tmp_path)
    assert not selftest.steganography() and selftest.generation()
