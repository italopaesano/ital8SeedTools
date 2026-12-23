"""Checks on the machine, made when the program starts (§4.1).

`root` lets the tests replace the system directories with a prepared tree.
"""

import os
from dataclasses import dataclass
from pathlib import Path

_DOWN = {"down", "notpresent", "lowerlayerdown"}


@dataclass(frozen=True)
class Check:
    name: str  # network, swap, disks, hwrng, tpm: keys of `messages`
    ok: bool
    detail: str = ""


def _text(path: Path) -> str:
    try:
        return path.read_text("utf-8", "replace")
    except OSError:
        return ""


def _network(root: Path) -> list[str]:
    interfaces = root / "sys/class/net"
    names = sorted(entry.name for entry in interfaces.iterdir()) if interfaces.is_dir() else []
    return [
        name for name in names
        if name != "lo" and _text(interfaces / name / "operstate").strip() not in _DOWN | {""}
    ]


def _swap(root: Path) -> list[str]:
    return [line.split()[0] for line in _text(root / "proc/swaps").splitlines()[1:] if line.strip()]


def _whole_disks(name: str, root: Path) -> set[Path]:
    """The disks behind a block device, through partitions, LUKS and LVM."""
    node = (root / "sys/class/block" / name).resolve()
    slaves = node / "slaves"
    below = sorted(slaves.iterdir()) if slaves.is_dir() else []
    if below:
        return set().union(*(_whole_disks(entry.name, root) for entry in below))
    return {node.parent if (node / "partition").exists() else node}


def _is_internal(disk: Path) -> bool:
    if not disk.exists() or "virtual" in disk.parts:  # loop, zram, ram
        return False
    external = (
        any(part.startswith("usb") for part in disk.parts)
        or _text(disk / "removable").strip() == "1"
        or _text(disk / "device/type").strip() == "SD"
    )
    return not external


def _internal_mounts(root: Path) -> list[str]:
    found = []
    for line in _text(root / "proc/self/mountinfo").splitlines():
        before, _, after = line.partition(" - ")
        fields, source = before.split(), after.split()[1:2]
        if not source or not source[0].startswith("/dev/"):
            continue
        name = os.path.basename(os.path.realpath(root / source[0].lstrip("/")))
        if any(_is_internal(disk) for disk in _whole_disks(name, root)):
            found.append(fields[4].replace("\\040", " "))
    return list(dict.fromkeys(found))


def run(root: str | Path = "/") -> list[Check]:
    root = Path(root)
    network, swap, disks = _network(root), _swap(root), _internal_mounts(root)
    generator = _text(root / "sys/class/misc/hw_random/rng_current").strip()
    return [
        Check("network", not network, ", ".join(network)),
        Check("swap", not swap, ", ".join(swap)),
        Check("disks", not disks, ", ".join(disks)),
        Check("hwrng", generator not in ("", "none"), generator),
        Check("tpm", os.access(root / "dev/tpmrm0", os.R_OK | os.W_OK)),
    ]


def failed(checks: list[Check]) -> list[Check]:
    return [check for check in checks if not check.ok]
