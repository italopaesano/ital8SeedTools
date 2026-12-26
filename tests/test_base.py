import pytest

from ital8_seed_tools.base import buildinfo
from ital8_seed_tools.base.errors import CorruptError
from ital8_seed_tools.base.secret_buffer import SecretStore, wipe
from ital8_seed_tools.layers import canonical_json


def test_canonical_json_sorts_and_keeps_utf8():
    assert canonical_json.dump({"b": 1, "a": "è"}) == '{"a":"è","b":1}'.encode()


def test_canonical_json_reads_any_valid_json():
    assert canonical_json.load_object(b'{ "b" : 1,\n "a" : "\\u00e8" }') == {"a": "è", "b": 1}


@pytest.mark.parametrize("data", [b"", b"[1]", b'{"a":NaN}', b'{"a":1', b"\xff\xfe", b"[" * 100_000])
def test_canonical_json_refuses(data):
    with pytest.raises(CorruptError):
        canonical_json.load_object(data)


def test_wipe_overwrites_in_place():
    buffer = bytearray(b"secret")
    view = memoryview(buffer)
    wipe(buffer)  # would raise BufferError if the memory were reallocated
    assert bytes(view) == bytes(6)


def test_store_wipes_everything_even_after_an_error():
    with pytest.raises(RuntimeError), SecretStore() as store:
        kept = [store.keep(b"one"), store.keep(b"two")]
        raise RuntimeError
    assert kept == [bytearray(3), bytearray(3)]


def test_program_object():
    assert set(buildinfo.program()) == {"name", "version", "commit"}
    assert buildinfo.program()["name"] == "ital8-seed-tools"
