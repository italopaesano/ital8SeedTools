"""TPM2_GetRandom written directly to `/dev/tpmrm0` (§6.3.1)."""

import os
import struct
import time
from collections.abc import Callable

DEVICE = "/dev/tpmrm0"
_NO_SESSIONS = 0x8001
_GET_RANDOM = 0x017B
_RETRY_CODES = (0x922, 0x908, 0x90A)  # RETRY, YIELDED, TESTING
_RETRIES = 3
_CHUNK = 32

Exchange = Callable[[bytes], bytes]


class TpmError(OSError):
    """Any failure: the caller falls back to the next source (R-TPM-5)."""


def command(count: int) -> bytes:
    return struct.pack(">HIIH", _NO_SESSIONS, 12, _GET_RANDOM, min(count, _CHUNK))


def parse(response: bytes) -> tuple[int, bytes]:
    """Return response code and random bytes, after checking tag and lengths (R-TPM-3)."""
    if len(response) < 10:
        raise TpmError("short response")
    tag, size, code = struct.unpack(">HII", response[:10])
    if tag != _NO_SESSIONS or size != len(response):
        raise TpmError("malformed response")
    if code != 0:
        return code, b""
    if len(response) < 12 or int.from_bytes(response[10:12], "big") != len(response) - 12:
        raise TpmError("inconsistent lengths")
    return code, response[12:]


def _request(count: int, exchange: Exchange) -> bytes:
    for attempt in range(_RETRIES + 1):
        code, data = parse(exchange(command(count)))
        if code == 0:
            if not 0 < len(data) <= count:
                raise TpmError("unexpected amount of data")
            return data
        if code not in _RETRY_CODES:
            break
        time.sleep(0.02 * (attempt + 1))
    raise TpmError(f"response code {code:#x}")


def collect(count: int, exchange: Exchange) -> bytes:
    """The TPM may return fewer bytes than requested: ask again for the rest (R-TPM-4)."""
    data = b""
    while len(data) < count:
        data += _request(count - len(data), exchange)
    return data


def random_bytes(count: int = 32) -> bytes:
    descriptor = os.open(DEVICE, os.O_RDWR | os.O_CLOEXEC)

    def exchange(request: bytes) -> bytes:
        os.write(descriptor, request)
        return os.read(descriptor, 4096)

    try:
        return collect(count, exchange)
    finally:
        os.close(descriptor)
