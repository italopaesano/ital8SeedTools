"""Makes the backups of a released version, with the program of that version, to keep them in `tests/backups` for ever.

Usage, inside `nix develop`: python dev/old_backups.py COMMIT. Once for each release: they are never made again.
"""

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAKER = r'''
import hashlib, io, json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, sys.argv[1] + "/src")
import ital8_seed_tools
assert ital8_seed_tools.__file__.startswith(sys.argv[1])
try:  # the folders came with the 0.0.5
    from ital8_seed_tools.base import buildinfo
    from ital8_seed_tools.layers import chain, recipe, seedfile
    from ital8_seed_tools.layers.archive import Entry
except ImportError:
    from ital8_seed_tools import buildinfo, chain, recipe, seedfile
    from ital8_seed_tools.archive import Entry
import mnemonic

words = mnemonic.Mnemonic("english").to_mnemonic(hashlib.sha256(b"una seed di prova, pubblica").digest()).split()
image, whole = io.BytesIO(), Image.new("RGB", (1700, 1600))
tile = Image.merge("RGB", [Image.linear_gradient("L").resize((320, 320), Image.Resampling.BICUBIC).rotate(90 * turn) for turn in range(3)])  # full of shades, and yet small
for place in range(30):
    whole.paste(tile, (place % 6 * 320, place // 6 * 320))
whole.save(image, "PNG", optimize=True)
cover, fast = image.getvalue(), {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
seed, other = Entry("seed.json", seedfile.build(words)), Entry("però è un file.txt", "àèìòù\n".encode() * 40)
cases = {
    "tutto.7z": (seed, chain.Inner("zoo zone zero youth young you yellow year", params=fast), chain.Hiding(cover, "nascosta"), chain.Container("7z", "foto.png", "debole")),
    "scrypt.zip": (other, chain.Inner("La mia nonna, nel 1962", "scrypt", {"log2_n": 10, "r": 8, "p": 1}), None, chain.Container("zip", "dati.i8st", "perché così")),
    "immagine.png": (other, chain.Inner("caffè di prova lungo", params=fast), chain.Hiding(cover, "è nascosta"), None),
    "vero.i8st": (seed, chain.Inner("zoo zone zero youth young you yellow year"), None, None),
}
if hasattr(chain.Builder, "carry"):  # from the 0.0.3 on, encryption can be taken away
    cases["aperto.7z"] = (seed, None, None, chain.Container("7z", "contenuto.zip", "debole"))
out, said = Path(sys.argv[2]), {}
for name, (entry, inner, hiding, container) in cases.items():
    built = chain.protect(entry, name, inner, hiding, container)
    (out / name).write_bytes(built.data)
    text = recipe.Recipe(built.layers, location="nel cassetto").to_markdown()
    (out / (name + ".md")).write_bytes(text)
    said[name] = {"file": hashlib.sha256(built.data).hexdigest(), "entry": entry.name, "content": hashlib.sha256(entry.content).hexdigest(),
                  "words": words if entry is seed else None,
                  "passwords": {"envelope": inner and inner.password, "png": hiding and hiding.password, "7z": container and container.password, "zip": container and container.password}}
(out / "contenuto.json").write_text(json.dumps(said, indent=1, ensure_ascii=False) + "\n", "utf-8")
print(buildinfo.VERSION)
'''


def main(commit: str) -> None:
    with tempfile.TemporaryDirectory() as place, tempfile.TemporaryDirectory() as made:
        archive = subprocess.run(["git", "archive", commit], cwd=ROOT, capture_output=True, check=True).stdout
        subprocess.run(["tar", "x", "-C", place], input=archive, check=True)
        run = subprocess.run([sys.executable, "-W", "ignore", "-c", MAKER, place, made], capture_output=True, text=True, cwd=made, env={**os.environ, "PYTHONPATH": ""})
        if run.returncode:
            sys.exit(run.stderr)
        folder = ROOT / "tests" / "backups" / run.stdout.strip()
        folder.mkdir(parents=True)  # refuses to make them twice
        for path in Path(made).iterdir():
            (folder / path.name).write_bytes(path.read_bytes())
        print(folder.name, sum(path.stat().st_size for path in folder.iterdir()) // 1024, "KiB", hashlib.sha256((folder / "contenuto.json").read_bytes()).hexdigest()[:12])


if __name__ == "__main__":
    main(sys.argv[1])
