"""Repeats a generation from saved records and prints every intermediate state (R-TEST-5).

It lives with the tests, outside the package: the production program has no way
to replace its sources. Input, as JSON: {"kind": "seed" or "password",
"records": [{"label": "...", "data": "hex"}, ...]}.
"""

import json
import sys

from ital8_seed_tools import password
from ital8_seed_tools.accumulator import Accumulator
from ital8_seed_tools.extract import entropy_from_state, hkdf_expand, words_from_state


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
    result["password_okm"] = hkdf_expand(accumulator.state, password.PASSWORD_INFO, 11).hex()
    result["password"] = password.join(password.words_from_state(accumulator.state))
    return result


if __name__ == "__main__":
    print(json.dumps(replay(json.load(sys.stdin)), indent=2))
