"""HOW-TO-VERIFY.md, executed to the letter: whoever follows it must find what it says."""

import re
import subprocess
from pathlib import Path

import own_vectors

from ital8_seed_tools.seed import pool

GUIDE = (Path(__file__).resolve().parent.parent / "HOW-TO-VERIFY.md").read_text("utf-8")
SEED = Path(pool.__file__).parent


def test_the_sum_done_again_without_the_program():
    commands = next(block for block in re.findall(r"```sh\n(.*?)```", GUIDE, re.DOTALL) if "openssl" in block)
    expected = next(block for block in re.findall(r"```text\n(.*?)```", GUIDE, re.DOTALL) if block.startswith("F2:"))
    done = subprocess.run(["bash", "-euc", commands], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == expected.strip()
    vector = own_vectors.accepted()["GEN-ACC-1"]
    assert expected.strip().replace(":", "").lower() == vector["entropy24"] and vector["words24"].startswith("venue damp purchase ")


def test_it_lists_every_file_that_decides_a_seed():
    listed = re.findall(r"^\| \d \| `(\w+\.py)`", GUIDE, re.MULTILINE)
    assert sorted(listed) == sorted(path.name for path in SEED.glob("*.py") if path.stem != "__init__")
    assert sum(len(path.read_text("utf-8").splitlines()) for path in SEED.glob("*.py")) < 600


def test_nothing_leaves_the_program_by_other_ways():
    """No network and no other program, anywhere; and only one file writes."""
    package = SEED.parent
    for path in package.rglob("*.py"):
        source = path.read_text("utf-8")
        assert not re.search(r"\b(socket|urllib|http|requests|ssl|asyncio)\b.*import|import (socket|urllib|http|requests|ssl|asyncio)\b", source), path.name
        assert not re.search(r"os\.(system|exec|spawn|posix_spawn|popen|fork)", source), path.name
        if path.name != "outfile.py":
            assert not re.search(r"""open\([^)\n]*["'][wax]b?\+?["']|O_CREAT|write_bytes|write_text""", source), path.name
