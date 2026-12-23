import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
VECTORS = ROOT / "vectors"


@pytest.fixture(scope="session")
def ext():
    """Vectors published by the RFCs, by BIP32 and by SeedSigner."""
    return json.loads((VECTORS / "ext.json").read_text("utf-8"))
