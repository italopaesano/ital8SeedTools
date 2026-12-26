"""When something breaks at the worst moment: the stick is pulled out, the disk is full, the chip stops answering.

Two rules. The error is one of the program's own, or the session would close and take the words with it.
And what was there before is still there, whole.
"""

import errno
import os
import resource
import signal

import pytest

from ital8_seed_tools.base.errors import I8stError
from ital8_seed_tools.seed import generation, password, sources, tpm
from ital8_seed_tools.seed.generation import Generation
from ital8_seed_tools.system import envcheck, outfile

OLD, NEW = b"la ricetta di prima" * 200, b"quella nuova" * 5000
CALLS = ["open", "write", "ftruncate", "fsync", "posix_fadvise", "lseek", "read", "replace", "close"]


class Breaking:
    """The system calls of `outfile`: from the chosen one on, the stick is no longer there."""

    def __init__(self, monkeypatch, call: str, after: int, code: int, gone: bool) -> None:
        self.left, self.code, self.gone, self.broken = after, code, gone, False
        for name in {*CALLS, "unlink"}:
            monkeypatch.setattr(outfile.os, name, self._wrapped(name, getattr(os, name), call))

    def _wrapped(self, name, real, broken_one):
        def call(*arguments, **options):
            if self.broken and self.gone and name in ("unlink", "open", "replace"):  # no file can be reached any more
                raise OSError(errno.EIO, os.strerror(errno.EIO))
            if name == broken_one and not self.broken:
                self.left -= 1
                if self.left < 0:
                    self.broken = True
                    if name == "close":
                        real(*arguments)
                    raise OSError(self.code, os.strerror(self.code))
            return real(*arguments, **options)

        return call


@pytest.mark.parametrize("gone", [False, True], ids=["still-there", "pulled-out"])
@pytest.mark.parametrize("after", [0, 1])
@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("action", ["create", "together", "overwrite", "update"])
def test_a_device_that_breaks(monkeypatch, tmp_path, action, call, after, gone):
    """At any system call: an error that can be shown, and the old file as it was."""
    path, other = str(tmp_path / "ricetta.md"), str(tmp_path / "ricetta.pdf")
    before = {}
    if action in ("overwrite", "update"):
        for name in (path, other):
            with open(name, "wb") as file:
                file.write(OLD)
            before[name] = OLD
    do = {"create": lambda: outfile.create(path, NEW), "together": lambda: outfile.create_together({path: NEW, other: NEW}),
          "overwrite": lambda: outfile.create_together({path: NEW, other: NEW}, overwrite=True), "update": lambda: outfile.update(path, NEW)}[action]
    with monkeypatch.context() as patch:
        breaking = Breaking(patch, call, after, errno.ENOSPC, gone)
        try:
            do()
            failed = False
        except I8stError as error:
            assert "ricetta" in str(error)
            failed = True
    if breaking.broken and call != "close":
        assert failed
    found = {str(item): item.read_bytes() for item in tmp_path.iterdir()}
    if failed and not gone:
        assert found == before or (action == "overwrite" and call == "replace" and after == 1 and set(found) == set(before))
    if failed and action in ("overwrite", "update"):  # each file is either the old one or the new one: never a part
        assert all(found[name] in (OLD, NEW) for name in before)


@pytest.mark.parametrize("action", [lambda path: outfile.create(path, NEW), lambda path: outfile.create_together({path: NEW}, overwrite=True),
                                    lambda path: outfile.update(path, NEW)], ids=["create", "overwrite", "update"])
def test_a_disk_that_is_really_full(tmp_path, action):
    """Not a simulation: the system refuses to write beyond a limit."""
    path = tmp_path / "file"
    if action.__code__.co_names != ("outfile", "create", "NEW"):
        path.write_bytes(OLD)
    existed = path.exists()
    limits, handler = resource.getrlimit(resource.RLIMIT_FSIZE), signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (20_000, limits[1]))
    try:
        with pytest.raises(I8stError):
            action(str(path))
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limits)
        signal.signal(signal.SIGXFSZ, handler)
    assert [item.name for item in tmp_path.iterdir()] == ["file"] * existed and (not existed or path.read_bytes() == OLD)


def test_a_folder_that_is_no_longer_there(tmp_path):
    """The stick was chosen, then removed: every question about it has an answer."""
    path, other = str(tmp_path / "chiavetta" / "file"), str(tmp_path / "file")
    for action in (lambda: outfile.create(path, b"x"), lambda: outfile.create_together({path: b"x"}, overwrite=True), lambda: outfile.update(path, b"x")):
        with pytest.raises(I8stError):
            action()
    assert outfile.is_volatile(path) is False and outfile.same_device(path, other) is False
    assert outfile.free_name(os.path.dirname(path), "file", lambda name: [name]) == "file"


@pytest.mark.skipif(os.getuid() == 0, reason="root can write everywhere")
def test_a_place_where_one_cannot_write(tmp_path):
    tmp_path.chmod(0o500)
    try:
        with pytest.raises(I8stError):
            outfile.create(str(tmp_path / "file"), b"x")
        with pytest.raises(I8stError):
            outfile.create("/proc/file", b"x")
    finally:
        tmp_path.chmod(0o700)


@pytest.mark.parametrize("kind", ["directory", "fifo", "link", "device"])
def test_something_that_is_not_a_file(tmp_path, kind):
    """Nothing is written through a link, nor in place of what is not an ordinary file."""
    path, target = tmp_path / "nome", tmp_path / "altro"
    target.write_bytes(OLD)
    {"directory": path.mkdir, "fifo": lambda: os.mkfifo(path), "link": lambda: path.symlink_to(target), "device": lambda: path.symlink_to("/dev/full")}[kind]()
    with pytest.raises(I8stError):
        outfile.create(str(path), NEW)
    assert target.read_bytes() == OLD
    if kind == "directory":
        with pytest.raises(I8stError):
            outfile.create_together({str(path): NEW}, overwrite=True)
        assert sorted(item.name for item in tmp_path.iterdir()) == ["altro", "nome"]


# --- generators -----------------------------------------------------------------------------------

def broken(*_):
    raise OSError(errno.EIO, "rotto")


def test_a_chip_that_stops_half_way(monkeypatch):
    """First it answers, then it does not: the kernel goes on alone, and the program says whom one is trusting."""
    monkeypatch.setattr(sources, "detect", lambda: sources.TPM)
    answers = iter([bytes(range(32))])
    monkeypatch.setitem(sources._READERS, sources.TPM, lambda: next(answers, None) or broken())
    session = Generation()
    session.add_chip()
    session.add_keys()
    session.add_dice()
    assert session.used == [sources.TPM, sources.KERNEL] and session.trust(24).whom == "two-generators"
    monkeypatch.setitem(sources._READERS, sources.TPM, broken)
    assert password.generate().source == sources.KERNEL


@pytest.mark.parametrize("phase", ["add_chip", "add_keys", "add_dice"])
def test_no_words_after_a_phase_that_failed(monkeypatch, phase):
    """Even the kernel can fail: then there is no seed at all, rather than a weaker one."""
    session = Generation()
    order = ["add_chip", "add_keys", "add_dice"]
    for name in order[:order.index(phase)]:
        getattr(session, name)()
    monkeypatch.setattr(sources, "read_hardware", broken)
    monkeypatch.setattr(sources, "kernel_bytes", broken)
    with pytest.raises(OSError):
        session.add_keys(computer=True) if phase == "add_keys" else getattr(session, phase)()
    monkeypatch.undo()
    for name in order:
        with pytest.raises(RuntimeError):
            getattr(session, name)()
    for ask in (lambda: session.words(24), lambda: session.inner_password("words"), lambda: session.trust(12)):
        with pytest.raises(RuntimeError):
            ask()


@pytest.mark.parametrize("answer", [b"", b"\x80\x01", bytes(4096), b"\x80\x01\x00\x00\x00\x0c\x00\x00\x00\x00\x00\x00"], ids=["nothing", "short", "zeros", "no-data"])
def test_a_tpm_that_answers_nonsense(answer):
    with pytest.raises(tpm.TpmError):
        tpm.collect(32, lambda request: answer)


def test_the_generators_never_give_the_same_twice():
    """Not a proof that they are good: only that nobody has left a fixed value behind."""
    readings = {sources.kernel_bytes() for _ in range(2000)}
    assert len(readings) == 2000 and all(len(item) == 32 for item in readings)
    seeds = set()
    for _ in range(50):
        session = Generation()
        session.add_chip()
        session.add_keys()
        session.add_dice()
        seeds.add(tuple(session.words(24)))
        session.wipe()
    assert len(seeds) == 50 and generation.LABEL


# --- the checks on the computer ----------------------------------------------------------------------

@pytest.mark.parametrize("mountinfo", ["", "\n", "x", "1 2 3", "1 2 8:1 / /mnt rw", "1 2 8:1 / /mnt rw - ext4", " - ", "1 2 8:1 / /m rw - ext4 /dev/", "é" * 50])
def test_system_files_that_say_something_strange(tmp_path, mountinfo):
    """Another kernel, another distribution: the checks may not know, but they do not stop the program."""
    (tmp_path / "proc/self").mkdir(parents=True)
    (tmp_path / "proc/self/mountinfo").write_text(mountinfo)
    (tmp_path / "proc/swaps").write_text(mountinfo)
    (tmp_path / "sys/class/net/eth0").mkdir(parents=True)
    assert len(envcheck.run(tmp_path)) == 4
