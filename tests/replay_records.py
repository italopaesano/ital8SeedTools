"""Repeats a generation from saved records and prints every intermediate value (R-TEST-5).

It lives with the tests, outside the package: the production program has no way
to replace its sources. Input, as JSON: {"kind": "seed" or "password",
"records": [{"label": "...", "data": "hex"}, ...]}.
"""

import json
import sys

from ital8_seed_tools.seed import extract, generation, password, pool


def replay(case: dict) -> dict:
    seed = case["kind"] == "seed"
    label = generation.LABEL if seed else password.LABEL
    gathered, line = pool.Pool(label), []
    for record in case["records"]:
        data = bytes.fromhex(record["data"])
        gathered.add(record["label"], data)
        line.append(pool.encode_record(record["label"], data))
    result = {"line": b"".join(line).hex(), "key": pool.extract(label, line).hex()}
    for count in (12, 24) if seed else ():
        result[f"entropy{count}"] = extract.entropy(gathered, count).hex()
        result[f"words{count}"] = " ".join(extract.words(gathered, count))
    for kind in (password.WORDS, password.CODE):
        result[f"okm_{kind}"] = gathered.draw(password.PURPOSES[kind], password.BYTES[kind]).hex()
        result[f"password_{kind}"] = password.drawn(gathered, kind)
    return result


if __name__ == "__main__":
    print(json.dumps(replay(json.load(sys.stdin)), indent=2))
