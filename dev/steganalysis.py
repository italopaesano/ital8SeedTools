"""Can one tell that an image hides something? The program against those who look for it, on real photographs (R-TEST-20).

Usage: nix develop .#steganalysis --command python dev/steganalysis.py [COPIES_OF_EACH_PHOTOGRAPH]

Every eye is shown the same images twice, with and without a secret: first with the method of the textbooks, that the program
used until 0.0.5, and then with ours. If an eye does not see the first one, what it says of ours is worth nothing. It takes a quarter of an hour.
"""

import glob
import io
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.fft import dctn, idctn
from scipy.signal import convolve2d

from ital8_seed_tools.base.errors import I8stError
from ital8_seed_tools.layers import coins, cover, png, stego

DRAWINGS = ("abstract", "odin", "Float", "Flow", "Gulp", "Stripes", "Ubuntu", "SpaceX", "Blinds")
PAYLOAD_SIZE, FALSE_ALARMS = 741, 0.05  # a seed; and one image out of twenty suspected by mistake
QUALITY = 85  # of the JPEG from which the old method started: the one of many phones and sites
LUMINANCE = np.array([16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
                      18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101,
                      72, 92, 95, 98, 112, 100, 103, 99]).reshape(8, 8)  # the table of the JPEG standard


def photographs() -> list[str]:
    found: dict[str, str] = {}
    for path in sorted(p for end in ("jpg", "jxl") for p in glob.glob(f"{os.environ['I8ST_PHOTOS']}/**/*.{end}", recursive=True)):
        name = os.path.basename(path)
        if not any(word in name for word in DRAWINGS) and os.path.getsize(os.path.realpath(path)) > 200_000:
            found.setdefault(name.split("_")[0], path)
    return list(found.values())


def as_png(path: str) -> bytes:
    if path.endswith("jpg"):
        return Path(path).read_bytes()
    return subprocess.run(["djxl", path, "-", "--output_format", "png"], capture_output=True, check=True).stdout


def values(image: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(image)).convert("RGB")).astype(np.int16)


# --- the two methods: an image that hides nothing, and the same one with a secret -----------------------------------

def of_today(photo: bytes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What `stego.prepare` and `stego.hide` do; and, before them, the same copy as any other program would round it."""
    copy = cover.reduced(photo, stego.PIXELS_PER_BLOCK * 12)
    size = copy.height, copy.width, 3
    ordinary = np.floor(np.clip(np.array(copy.values), 0, 255) + 0.5).astype(np.int16).reshape(size)
    pixels, found = coins.rounded(copy.values, copy.width * copy.height // stego.PIXELS_PER_BLOCK)
    canvas = stego.Canvas(png.Picture(copy.width, copy.height, pixels), found)
    before = np.frombuffer(bytes(pixels), np.uint8).astype(np.int16).reshape(size)
    stego.embed(canvas, b"I8ST" + os.urandom(PAYLOAD_SIZE - 4), os.urandom(32))
    return before, np.frombuffer(bytes(pixels), np.uint8).astype(np.int16).reshape(size), ordinary


def of_the_textbooks(photo: bytes) -> tuple[np.ndarray, np.ndarray]:
    """A PNG copy of a photograph as it comes from a phone, and the secret in the least significant bits of values taken at random."""
    small = cover.reduced(photo, 270_000)
    jpeg, plain = io.BytesIO(), io.BytesIO()
    rounded = np.clip(np.round(np.array(small.values)), 0, 255).astype(np.uint8).reshape(small.height, small.width, 3)
    Image.fromarray(rounded).save(jpeg, "JPEG", quality=QUALITY)
    Image.open(jpeg).save(plain, "PNG")
    before = values(plain.getvalue())
    after, rng = before.copy().reshape(-1), np.random.default_rng()
    places = rng.choice(after.size, 32 + 8 * PAYLOAD_SIZE, replace=False)
    after[places] = after[places] & ~1 | rng.integers(0, 2, places.size)
    return before, after.reshape(before.shape)


# --- the eyes: each one gives a number, that grows with the suspicion ------------------------------------------------

def odd_ones_out(x: np.ndarray) -> float:
    """Values that differ by one from eight neighbours, all the same."""
    around = [x[1 + i : x.shape[0] - 1 + i, 1 + j : x.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
    same = np.logical_and.reduce([one == around[0] for one in around])
    return float(np.sum(same & (np.abs(x[1:-1, 1:-1] - around[0]) == 1)))


def pairs(x: np.ndarray) -> float:
    """Sample pairs (Dumitrescu, Wu, Wang, 2003): how many least significant bits look replaced."""
    result = []
    for a in np.moveaxis(x.astype(int), 2, 0):
        u, v = (np.concatenate([a[:, s : a.shape[1] - 1 + s].ravel(), a[s : a.shape[0] - 1 + s].ravel()]) for s in (0, 1))
        down, up = np.sum(((v % 2 == 0) & (u < v)) | ((v % 2 == 1) & (u > v))), np.sum(((v % 2 == 0) & (u > v)) | ((v % 2 == 1) & (u < v)))
        p, q, r = 2.0 * np.sum(u // 2 == v // 2), 2.0 * (2.0 * down - u.size), float(up - down)
        root = np.sqrt(max(q * q - 4 * p * r, 0))
        result.append(min((-q + root) / (2 * p), (-q - root) / (2 * p), key=abs) if p else 0)
    return abs(float(np.mean(result)))


def neighbours(x: np.ndarray) -> float:
    """Weighted stego image (Fridrich, Goljan, 2004): each value against what its neighbours suggest."""
    guess, square, result = np.array([[-1, 2, -1], [2, 0, 2], [-1, 2, -1]]) / 4, np.ones((3, 3)) / 9, []
    for whole in np.moveaxis(x, 2, 0):
        a, inner = whole.astype(float), whole[1:-1, 1:-1]
        weight = 1 / (5 + convolve2d(a * a, square, "valid") - convolve2d(a, square, "valid") ** 2)
        result.append(2 * np.sum(weight * (inner - (inner ^ 1)) * (inner - convolve2d(a, guess, "valid"))) / weight.sum())
    return float(np.mean(result))


def not_from_the_jpeg(x: np.ndarray) -> float:
    """Where the image is what a JPEG gives when it is opened, the values that no JPEG could give (Fridrich, 2001)."""
    rows, columns = x.shape[0] // 8, x.shape[1] // 8
    blocks = x[: rows * 8, : columns * 8].reshape(rows, 8, columns, 8, 3).swapaxes(1, 2).reshape(-1, 8, 8, 3)
    light = (blocks[(blocks.min((1, 2, 3)) > 3) & (blocks.max((1, 2, 3)) < 252)] * [0.299, 0.587, 0.114]).sum(3)
    table = np.clip((LUMINANCE * (200 - 2 * QUALITY) + 50) // 100, 1, 255)
    again = idctn(table * np.round(dctn(light - 128, axes=(1, 2), norm="ortho") / table), axes=(1, 2), norm="ortho") + 128
    low, high = np.floor(again + 0.38), np.floor(again + 0.62)  # not every program rounds in the same way
    wrong = (np.minimum(np.abs(light - low), np.abs(light - high)) > 0.502).sum((1, 2))
    explained = wrong < 6
    return float(wrong[explained].mean()) if explained.sum() > 200 else 0.0


EYES = (odd_ones_out, pairs, neighbours, not_from_the_jpeg)


def texture(x: np.ndarray) -> np.ndarray:
    """What the trained eye looks at: how often each group of four neighbouring differences occurs (rich models, 2012, in small)."""
    def groups(residual: np.ndarray, step: int) -> np.ndarray:
        r, total = np.clip(np.round(residual / step), -2, 2).astype(int) + 2, np.zeros(625)
        for a in (r, r.T):
            total += np.bincount((((a[:, :-3] * 5 + a[:, 1:-2]) * 5 + a[:, 2:-1]) * 5 + a[:, 3:]).ravel(), minlength=625)
        total = (total + total[::-1]) / total.sum()  # light and dark are the same thing
        return total[:313]

    small = np.array([[-1, 2, -1], [2, -4, 2], [-1, 2, -1]])
    large = np.array([[-1, 2, -2, 2, -1], [2, -6, 8, -6, 2], [-2, 8, -12, 8, -2], [2, -6, 8, -6, 2], [-1, 2, -2, 2, -1]])
    result = []
    for a in np.moveaxis(x.astype(int), 2, 0):
        by_small, by_large = convolve2d(a, small, "valid"), convolve2d(a, large, "valid")
        result.append(np.concatenate([groups(np.diff(a, axis=1), 1), groups(np.diff(a, 2, axis=1), 1), groups(np.diff(a, 2, axis=1), 2),
                                      groups(np.diff(a, 3, axis=1), 3), groups(by_small, 2), groups(by_small, 4), groups(by_large, 6), groups(by_large, 12)]))
    return np.mean(result, 0).astype(np.float32)


def trained(without: np.ndarray, within: np.ndarray, photos: np.ndarray, voters: int = 61, size: int = 300) -> float:
    """How often it is wrong, after having studied other photographs, with and without a secret. 50 % is guessing."""
    rng, wrong = np.random.default_rng(1), []
    for part in np.array_split(rng.permutation(np.unique(photos)), 5):
        exam = np.isin(photos, part)
        votes = np.zeros((2, exam.sum()))
        for _ in range(voters):
            some = rng.choice(without.shape[1], size, replace=False)
            one, other = without[~exam][:, some], within[~exam][:, some]
            spread = np.cov(one.T) + np.cov(other.T)
            line = np.linalg.solve(spread + np.eye(size) * (1e-6 * np.trace(spread) / size + 1e-12), other.mean(0) - one.mean(0))
            middle = ((one @ line).mean() + (other @ line).mean()) / 2
            votes += [without[exam][:, some] @ line > middle, within[exam][:, some] @ line > middle]
        wrong.append((np.mean(votes[0] > voters / 2) + np.mean(votes[1] <= voters / 2)) / 2)
    return float(np.mean(wrong))


def examine(job: tuple[str, int]) -> tuple | None:
    path, _ = job
    photo = as_png(path)
    try:
        shown = [method(photo) for method in (of_the_textbooks, of_today)]
    except I8stError:  # too small, or without enough colours: the program refuses it
        return None
    return os.path.basename(path), [[([eye(x) for eye in EYES], texture(x)) for x in images] for images in shown]


def main() -> None:
    copies = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as workers:
        seen = [one for one in workers.map(examine, [(path, k) for path in photographs() for k in range(copies)]) if one]
    names = np.array([name for name, _ in seen])
    print(f"{len(seen)} copies of {len(set(names))} photographs. How many images with a secret are recognized, with {FALSE_ALARMS:.0%} of false alarms:")
    for number, method in enumerate(("textbook", "ours")):
        suspicion = np.array([[side[0] for side in shown[number]] for _, shown in seen])
        print(f"  {method:12}", "  ".join(f"{eye.__name__} {np.mean(suspicion[:, 1, i] > np.quantile(suspicion[:, 0, i], 1 - FALSE_ALARMS)):.0%}" for i, eye in enumerate(EYES)))
        looked = [np.array([shown[number][side][1] for _, shown in seen]) for side in range(2 + number)]
        print(f"  {'':12} trained: wrong {trained(*looked[:2], names):.1%} of the times (50% is guessing)", flush=True)
    print(f"That a copy comes from this program, and not from another one: wrong {trained(looked[2], looked[0], names):.1%} of the times")


if __name__ == "__main__":
    main()
