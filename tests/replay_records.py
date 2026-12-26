"""Repeats a generation from saved records and prints every intermediate state (R-TEST-5).

It lives with the tests, outside the package: the production program has no way
to replace its sources. Input, as JSON: {"kind": "seed" or "password",
"records": [{"label": "...", "data": "hex"}, ...]}.
"""

import json
import sys

from ital8_seed_tools.seed import password
from ital8_seed_tools.seed.accumulator import Accumulator
from ital8_seed_tools.seed.extract import entropy_from_state, hkdf_expand, words_from_state


def replay(case: dict) -> dict:
    seed = case["kind"] == "seed"
    accumulator = Accumulator.for_seed() if seed else Accumulator.for_password()
    states = [accumulator.state.hex()]
    for record in case["records"]:
        accumulator.absorb(record["label"], bytes.fromhex(record["data"]))
        states.append(accumulator.state.hex())
    result = {"states": states}
    for count in (12, 24) if seed else ():
        result[f"entropy{count}"] = entropy_from_state(accumulator.state, count).hex()
        result[f"words{count}"] = " ".join(words_from_state(accumulator.state, count))
    for kind, info, length in ((password.WORDS, password.WORDS_INFO, 11), (password.CODE, password.CODE_INFO, 12)):
        result[f"okm_{kind}"] = hkdf_expand(accumulator.state, info, length).hex()
        result[f"password_{kind}"] = password.from_state(accumulator.state, kind)
    return result


if __name__ == "__main__":
    print(json.dumps(replay(json.load(sys.stdin)), indent=2))
