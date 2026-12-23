import pytest

from ital8_seed_tools import envcheck

SWAPS = "Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n"


class Machine:
    """A prepared copy of the few system files the checks read."""

    def __init__(self, root):
        self.root, self.mounts = root, []
        for folder in ("sys/class/net/lo", "sys/class/block", "proc/self", "dev/mapper", "sys/class/misc/hw_random"):
            (root / folder).mkdir(parents=True)
        self.write("sys/class/net/lo/operstate", "unknown\n")
        self.write("proc/swaps", SWAPS)
        self.write("sys/class/misc/hw_random/rng_current", "tpm-rng-0\n")
        self.write("dev/tpmrm0", "")

    def write(self, path, content):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(content)

    def disk(self, name, bus, partition=None, removable="0", kind=None):
        base = f"sys/devices/{bus}/block/{name}"
        self.write(f"{base}/removable", removable + "\n")
        if kind:
            self.write(f"{base}/device/type", kind + "\n")
        for node, path in ((name, base), (partition, f"{base}/{partition}")):
            if node:
                (self.root / path).mkdir(exist_ok=True)
                (self.root / "sys/class/block" / node).symlink_to(self.root / path)
                self.write(f"dev/{node}", "")
        if partition:
            self.write(f"{base}/{partition}/partition", "1\n")

    def mapper(self, name, node, *slaves):
        base = f"sys/devices/virtual/block/{node}"
        (self.root / base / "slaves").mkdir(parents=True)
        for slave in slaves:
            (self.root / base / "slaves" / slave).symlink_to(self.root / "sys/class/block" / slave)
        (self.root / "sys/class/block" / node).symlink_to(self.root / base)
        self.write(f"dev/{node}", "")
        (self.root / "dev/mapper" / name).symlink_to(f"../{node}")

    def mount(self, source, where, kind="ext4"):
        self.mounts.append(f"36 35 0:33 / {where} rw,noatime shared:1 - {kind} {source} rw\n")
        self.write("proc/self/mountinfo", "".join(self.mounts))

    def result(self, name):
        return next(check for check in envcheck.run(self.root) if check.name == name)


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def test_everything_in_order(machine):
    machine.mount("tmpfs", "/", "tmpfs")
    checks = envcheck.run(machine.root)
    assert [c.name for c in checks] == ["network", "swap", "disks", "hwrng", "tpm"]
    assert envcheck.failed(checks) == []


@pytest.mark.parametrize("state, ok", [("up", False), ("unknown", False), ("dormant", False), ("down", True), ("lowerlayerdown", True)])
def test_network(machine, state, ok):
    machine.write("sys/class/net/wlan0/operstate", state + "\n")
    assert machine.result("network") == envcheck.Check("network", ok, "" if ok else "wlan0")


def test_swap(machine):
    machine.write("proc/swaps", SWAPS + "/dev/zram0  partition 1 0 5\n")
    assert machine.result("swap") == envcheck.Check("swap", False, "/dev/zram0")


def test_internal_disks(machine):
    machine.disk("nvme0n1", "pci0000:00/nvme/nvme0", "nvme0n1p2")
    machine.disk("sda", "pci0000:00/usb1/1-2/host0/target0", "sda1")
    machine.disk("mmcblk0", "pci0000:00/mmc_host/mmc0", "mmcblk0p1", kind="SD")
    machine.disk("mmcblk1", "platform/mmc_host/mmc1", "mmcblk1p1", kind="MMC")
    machine.disk("sr0", "pci0000:00/ata1/host1", removable="1")
    machine.mapper("cifrato", "dm-0", "nvme0n1p2")
    machine.mapper("chiavetta", "dm-1", "sda1")
    machine.mapper("loop", "dm-2")
    for source in ("/dev/sda1", "/dev/mmcblk0p1", "/dev/sr0", "/dev/mapper/chiavetta", "/dev/mapper/loop", "/dev/missing"):
        machine.mount(source, "/media" + source)
    assert machine.result("disks").ok
    machine.mount("/dev/mapper/cifrato", "/home/con\\040spazi", "btrfs")
    machine.mount("/dev/mmcblk1p1", "/emmc")
    assert machine.result("disks").detail == "/home/con spazi, /emmc"


def test_generators(machine):
    machine.write("sys/class/misc/hw_random/rng_current", "none\n")
    (machine.root / "dev/tpmrm0").unlink()
    assert not machine.result("hwrng").ok and not machine.result("tpm").ok


def test_this_machine_can_be_checked():
    assert len(envcheck.run()) == 5


def test_missing_files_do_not_stop_the_program(tmp_path):
    assert [c.ok for c in envcheck.run(tmp_path)] == [True, True, True, False, False]
