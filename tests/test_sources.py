import os
from collections import Counter

import pytest

from ital8_seed_tools.base import messages
from ital8_seed_tools.seed import sources, tpm
from ital8_seed_tools.system import settings

REAL = os.getrandom


def response(data: bytes, code=0, tag=0x8001, size=None, inner=None) -> bytes:
    body = (len(data) if inner is None else inner).to_bytes(2, "big") + data if code == 0 else b""
    total = 10 + len(body) if size is None else size
    return tag.to_bytes(2, "big") + total.to_bytes(4, "big") + code.to_bytes(4, "big") + body


class Recorded:
    """Replays prepared responses and keeps the requests (R-TEST-12)."""

    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []

    def __call__(self, request):
        self.requests.append(request)
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(tpm.time, "sleep", lambda _: None)


def test_tpm_command_bytes():
    assert tpm.command(32).hex(" ") == "80 01 00 00 00 0c 00 00 01 7b 00 20"
    assert tpm.command(100) == tpm.command(32)


def test_tpm_success_and_short_responses():
    device = Recorded(response(b"a" * 32))
    assert tpm.collect(32, device) == b"a" * 32
    device = Recorded(response(b"a" * 20), response(b"b" * 12))
    assert tpm.collect(32, device) == b"a" * 20 + b"b" * 12
    assert device.requests == [tpm.command(32), tpm.command(12)]


@pytest.mark.parametrize("code", [0x922, 0x908, 0x90A])
def test_tpm_retries_up_to_three_times(code):
    busy = response(b"", code)
    assert tpm.collect(32, Recorded(busy, busy, busy, response(b"a" * 32))) == b"a" * 32
    device = Recorded(*[busy] * 5)
    with pytest.raises(tpm.TpmError):
        tpm.collect(32, device)
    assert len(device.requests) == 4


@pytest.mark.parametrize("bad", [
    b"", response(b"a" * 32)[:9], response(b"a" * 32)[:-1], response(b"a" * 32, tag=0x8002),
    response(b"a" * 32, size=99), response(b"a" * 32, inner=31), response(b""), response(b"a" * 33),
    response(b"", 0x101), response(b"a" * 32)[:10],
], ids=range(10))
def test_tpm_failures(bad):
    with pytest.raises(OSError):
        tpm.collect(32, Recorded(bad, bad, bad, bad))


def test_cascade(monkeypatch):
    order = []

    def broken(name):
        def read():
            order.append(name)
            raise OSError(name)
        return read

    monkeypatch.setitem(sources._READERS, "hwrng", broken("hwrng"))
    monkeypatch.setitem(sources._READERS, "tpm", lambda: b"t" * 32)
    reading = sources.read_hardware("hwrng")
    assert (reading.source, reading.data) == ("tpm", b"t" * 32) and reading.before_ns <= reading.after_ns
    monkeypatch.setitem(sources._READERS, "tpm", broken("tpm"))
    assert sources.read_hardware("hwrng").source == "kernel"
    assert order == ["hwrng", "hwrng", "tpm"]
    assert sources.read_hardware("kernel").source == "kernel"


def test_detection(monkeypatch, tmp_path):
    current, hwrng, chip = tmp_path / "current", tmp_path / "hwrng", tmp_path / "tpm"
    monkeypatch.setattr(sources, "HWRNG_CURRENT", str(current))
    monkeypatch.setattr(sources, "HWRNG_DEVICE", str(hwrng))
    monkeypatch.setattr(tpm, "DEVICE", str(chip))
    assert sources.detect() == "kernel"
    chip.touch()
    assert sources.detect() == "tpm"
    current.write_text("tpm-rng-0\n")
    assert sources.detect() == "tpm"  # registered, but not readable by this user
    hwrng.write_bytes(b"x" * 10)
    assert sources.detect() == "hwrng"
    with pytest.raises(OSError):
        sources.hwrng_bytes()  # ends before 32 bytes
    current.write_text("none\n")
    assert sources.detect() == "tpm"


def test_the_kernel_gives_all_the_bytes(monkeypatch):
    """32 different bytes for each reading, asked all together, and passed on as they are."""
    given = []

    def getrandom(count):
        given.append(REAL(count))
        return given[-1]

    monkeypatch.setattr(sources.os, "getrandom", getrandom)
    assert sources.read_kernel().data == given[0] and len(given) == 1 and len(given[0]) == 32


def test_kernel_reading():
    one, two = sources.read_kernel(), sources.read_kernel()
    assert one.data != two.data and len(one.record()) == 48


def test_uniform_values(monkeypatch):
    values = iter(b"\xff\xfc\x05")  # 252 and above are unfair for a die
    monkeypatch.setattr(os, "getrandom", lambda n: bytes([next(values)]))
    assert sources.virtual_die() == 6
    with pytest.raises(StopIteration):
        sources.below(6)


def test_die_and_shuffle_cover_everything():
    rolls = Counter(sources.virtual_die() for _ in range(6000))
    assert set(rolls) == set(range(1, 7)) and min(rolls.values()) > 800
    firsts = Counter()
    for _ in range(2000):
        items = list(range(5))
        sources.shuffle(items)
        assert sorted(items) == [0, 1, 2, 3, 4]
        firsts[items[0]] += 1
    assert min(firsts.values()) > 300
    chosen = sources.positions(24, 3)
    assert len(set(chosen)) == 3 and chosen == sorted(chosen) and max(chosen) < 24


@pytest.fixture
def config(monkeypatch, tmp_path):
    user, system = tmp_path / "user.toml", tmp_path / "system.toml"
    monkeypatch.setattr(settings, "paths", lambda: [user, system])
    return user, system


def test_settings_order(config):
    user, system = config
    assert settings.load() == (settings.Settings(), [])
    system.write_text("[stego]\nmin_pixels = 500\n")
    assert settings.load() == (settings.Settings(500), [])
    user.write_text("[stego]\nmin_pixels = 900\n")
    assert settings.load() == (settings.Settings(900), [])


@pytest.mark.parametrize("content, warnings", [
    ("[stego]\nmin_pixels = -1", 1), ("[stego]\nmin_pixels = true", 1), ("[stego]\nmin_pixels = '9'", 1),
    ("[stego]\nother = 1\n[altro]\nx = 1", 2), ("stego = 3", 1), ("not toml [", 1), ("", 0),
])
def test_bad_settings_are_ignored_with_a_warning(config, content, warnings):
    config[0].write_text(content)
    loaded, found = settings.load()
    assert loaded == settings.Settings() and len(found) == warnings


def test_theme(config):
    user, _ = config
    for name in settings.THEMES:
        user.write_text(f'[gui]\ntheme = "{name}"\n[stego]\nmin_pixels = 7\n')
        assert settings.load() == (settings.Settings(7, name), [])
    for wrong in ('"dama"', "3", "[]"):
        user.write_text(f"[gui]\ntheme = {wrong}\n")
        loaded, warnings = settings.load()
        assert loaded.theme == "scacchi-chiaro" and "gui.theme" in warnings[0] and len(warnings) == 1


def test_language(config, monkeypatch):
    user, _ = config
    user.write_text('language = "en"\n[stego]\nmin_pixels = 7\n')
    assert settings.load() == (settings.Settings(7, language="en"), [])
    user.write_text('language = "eo"\n')
    loaded, warnings = settings.load()
    assert loaded.language == "it" and len(warnings) == 1 and "language" in warnings[0]
    monkeypatch.setattr(messages, "_language", "it")
    messages.speak("en")
    assert messages.text("gui.next") == "Next" and messages.spoken() == "en"
    messages.speak("fr")  # one text inside another: the space before the colon is not taken for something suspicious
    assert "\N{REPLACEMENT CHARACTER}" not in messages.text("cli.unverified", problem=messages.text("error.checksum"))
    messages.speak("it")
    assert messages.text("gui.next") == "Avanti"


@pytest.mark.parametrize("variables, expected", [
    ({"LANG": "de_CH.UTF-8"}, "de"), ({"LANG": "pt_BR.UTF-8"}, "pt"), ({"LANG": "ru_RU"}, "ru"), ({"LANG": "it_IT@euro"}, "it"),
    ({"LANG": "de_DE.UTF-8", "LC_MESSAGES": "fr_FR.UTF-8"}, "fr"), ({"LANG": "de_DE.UTF-8", "LC_MESSAGES": "fr_FR.UTF-8", "LC_ALL": "es_ES.UTF-8"}, "es"),
    ({"LANG": "de_DE.UTF-8", "LC_ALL": ""}, "de"),  # empty is like missing
    ({"LANG": "nl_NL.UTF-8", "LANGUAGE": "nl:fr:en"}, "fr"), ({"LANG": "nl_NL.UTF-8", "LANGUAGE": ""}, "en"),
    ({"LANG": "nl_NL.UTF-8"}, "en"), ({"LANG": "C.UTF-8"}, "en"), ({"LC_ALL": "POSIX", "LANG": "it_IT.UTF-8"}, "en"), ({}, "en"),
    ({"LANG": "../../it"}, "en"), ({"LANG": "italiano"}, "en"),
])
def test_language_of_the_system(config, monkeypatch, variables, expected):
    """The first one it wants, among ours; English for all the others. What is written in the settings comes first."""
    assert settings.language_of_the_system(variables) == expected
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    user, _ = config
    user.unlink(missing_ok=True)
    assert settings.load()[0].language == expected
    user.write_text('language = "ru"\n')
    assert settings.load()[0].language == "ru"


def test_settings_paths(monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/x")
    assert [str(p) for p in settings.paths()] == [
        "/x/ital8-seed-tools/settings.toml", "/etc/xdg/ital8-seed-tools/settings.toml"]
    monkeypatch.delenv("XDG_CONFIG_HOME")
    monkeypatch.setenv("HOME", "/home/me")
    assert str(settings.paths()[0]) == "/home/me/.config/ital8-seed-tools/settings.toml"
