"""Somebody who presses everything, in any order, while sticks disappear and disks fill up.

It opens every folder, writes wherever it can and ejects disks: it never runs on a computer that belongs to somebody.

Usage: dev/recinto.sh xvfb-run -s '-screen 0 1100x820x24' python tests/gui_monkey.py SEED SECONDS. The same seed starts from the same choices; the
work in the background can still change what comes next. On an error it prints the last moves.
"""

import collections
import errno
import os
import random
import shutil
import sys
import time
import traceback
from pathlib import Path

from robot import descendants, on_screen, perform  # sets up GTK before anything else

from gi.repository import Gdk, Gtk

import gui_scenarios as scenarios
from ital8_seed_tools.base.messages import LANGUAGES, speak, text
from ital8_seed_tools.gui import gallery, games, hideout, protection, sea, themes, window, words
from ital8_seed_tools.gui.home import HomePage
from ital8_seed_tools.gui.table import BoardPage
from ital8_seed_tools.layers import seedfile, stego
from ital8_seed_tools.seed.records import PRESSED, RELEASED
from ital8_seed_tools.system import envcheck, outfile

HOME = Path.home()
REAL = ("/run/dbus", "/run/media", "/var/lib", "/srv")  # what neither the fence nor the Nix sandbox have
PASSWORDS = ["nascosta", "una password tutta mia", "debole", "zoo zone"]  # few, so that sometimes they are the right ones
TEXTS = [*PASSWORDS, "", "a", " ", "perché così", "x" * 300, "abandon", "../fuori", "nome.png", "ricetta.md", "backup", "\u200b", "名前", "zoo " * 24, "a\tb"]
KEYS = [*map(ord, "123456abcXYZ "), Gdk.KEY_Return, Gdk.KEY_Tab, Gdk.KEY_BackSpace, Gdk.KEY_Escape, Gdk.KEY_dead_acute, Gdk.KEY_F1, Gdk.KEY_Shift_L]


class Monkey:
    def __init__(self, robot, seed: int) -> None:
        self.main, self.chance = robot.main, random.Random(seed)
        self.moves: collections.deque[str] = collections.deque(maxlen=60)
        self.seen: collections.Counter[str] = collections.Counter()
        self.known: list[str] = []  # what a person would have written on paper
        self.faults: list[str] = []
        self.full = False

    # --- choosing ------------------------------------------------------------------------------

    def move(self) -> str:
        """One move, in the thread of the interface."""
        page = self.main._shown
        self.seen[type(page).__name__] += 1
        if isinstance(page, words.WordsPage) and page._words:
            self.known = [*self.known[-5:], " ".join(page._words)]
        choices = [(9, self.main_button), (5, self.any_button), (4, self.write), (3, self.tick), (4, self.open_file), (1, self.look_around), (1, self.outside)]
        if isinstance(page, BoardPage):
            choices += [(6, self.touch), (4, self.keys)]
        if self.main._question:
            choices = [(1, self.answer)]
        weights, moves = zip(*choices, strict=True)
        for chosen in self.chance.choices(moves, weights, k=12):
            if done := chosen():
                return done
        return "nothing to do"

    def buttons(self, where) -> list[Gtk.Button]:
        if self.main._shown.finished:  # it does not answer to the mouse any more
            return []
        leaving = {text(f"gui.leave.{name}") for name in ("stop", "quit")}
        return [w for w in descendants(where) if isinstance(w, Gtk.Button) and not isinstance(w, Gtk.ToggleButton) and w.get_mapped() and w.is_sensitive()
                and self.name(w) not in leaving]

    @staticmethod
    def name(widget) -> str:
        return next((w.get_label() for w in descendants(widget) if isinstance(w, Gtk.Label)), "").replace("\n", " ")

    def press(self, found: list) -> str:
        if not found:
            return ""
        chosen = self.chance.choice(found)
        name = self.name(chosen)
        chosen.emit("clicked")
        return f"press « {name} »"

    def main_button(self) -> str:
        button = self.main.get_default_widget()  # what Enter presses
        return self.press([button] if button and button.get_mapped() and button.is_sensitive() else [])

    def any_button(self) -> str:
        return self.press(self.buttons(self.main._holder) + self.buttons(self.main._bar))

    def answer(self) -> str:
        """Never the one that closes the program: the run would be over. Sometimes somewhere else: then the question becomes red."""
        if self.chance.random() < 0.3:
            self.main._question.alarm()
            return "press outside the question"
        return self.press([b for b in descendants(self.main._question) if isinstance(b, Gtk.Button) and b.get_mapped() and self.name(b) != text("gui.leave.erase")])

    def write(self) -> str:
        """Often the same text in every field, as who follows the instructions; sometimes anything."""
        if self.main._shown.finished:
            return ""
        fields = [w for w in descendants(self.main._holder) if isinstance(w, (Gtk.PasswordEntry, Gtk.Entry)) and w.get_mapped() and w.is_sensitive()]
        if not fields:
            return ""
        page = self.main._shown
        value = self.chance.choice(PASSWORDS * 6 + self.known * 4 + TEXTS)
        if isinstance(page, words.EnterWordsPage) and self.chance.random() < 0.9:
            if set(page._words[:-1]) - {"abandon"} or len(page._words) > 12:  # it would never be a valid seed
                while page._undo.get_sensitive() and page._words:
                    page._undo.emit("clicked")
                return "all the words away"
            if self.chance.random() < 0.3 and not page._words:
                for word in ["abandon"] * 11 + ["about"]:
                    page._entry.set_text(word)
                    page._entry.emit("activate")
                page.default.emit("clicked")
                return "a whole seed"
            value = "abandon" if len(page._words) % 12 != 11 else "about" if len(page._words) == 11 else "art"
        elif isinstance(page, words.CheckPage) and self.chance.random() < 0.6:
            for position, field in zip(page._positions, page._entries, strict=True):
                field.set_text(page._words[position])
            page.default.emit("clicked")
            return "the right words"
        for field in fields if self.chance.random() < 0.8 else [self.chance.choice(fields)]:
            field.set_text(value)
        if self.chance.random() < 0.6:
            fields[-1].get_delegate().emit("activate")
        return f"write {value[:40]!r} in {len(fields)}"

    def tick(self) -> str:
        if self.main._shown.finished:
            return ""
        found = [w for w in descendants(self.main._holder) if isinstance(w, (Gtk.CheckButton, Gtk.ToggleButton, Gtk.DropDown, Gtk.Expander)) and w.get_mapped() and w.is_sensitive()]
        found += [w for w in descendants(self.main._bar) if isinstance(w, Gtk.ToggleButton) and w.get_mapped() and w.is_sensitive()]
        if not found:
            return ""
        chosen = self.chance.choice(found)
        if isinstance(chosen, Gtk.DropDown):
            chosen.set_selected(self.chance.randrange(chosen.get_model().get_n_items()))
        elif isinstance(chosen, Gtk.Expander):
            chosen.set_expanded(not chosen.get_expanded())
        else:
            chosen.set_active(not chosen.get_active())
        return f"tick {type(chosen).__name__} « {self.name(chosen)} »"

    def open_file(self) -> str:
        browser = next((w for w in descendants(self.main._holder) if isinstance(w, gallery.Browser)), None)
        if not browser or self.main._shown.finished:
            return ""
        if self.chance.random() < 0.15 or not browser._items.get_n_items():
            folder = self.chance.choice([HOME, HOME / "chiavetta1", HOME / "chiavetta2", "/", "/proc", "/dev", "/etc", HOME / "inesistente"])
            browser.go(str(folder))
            return f"go to {folder}"
        place = self.chance.randrange(browser._items.get_n_items())
        item = browser._items.get_item(place)
        if item.is_folder:
            browser._touched(item)
        else:
            browser._chosen.set_selected(place)
            if self.chance.random() < 0.3:
                browser._activated(item)
        return f"open {item.path}"

    def touch(self) -> str:
        page = self.main._shown
        x, y = self.chance.uniform(-20, 980), self.chance.uniform(-20, 560)
        if isinstance(page, hideout.Design) and self.chance.random() < 0.5:
            x, y = self.chance.choice([(182, 430), (480, 430), (780, 430)])
        if page.finished:
            return ""
        page.moved(x, y)
        page.clicked(x, y, int(time.monotonic() * 1000) % 2**32)
        return f"touch {x:.0f}, {y:.0f}"

    def keys(self) -> str:
        page = self.main._shown
        if page.finished:
            return ""
        chosen = self.chance.choices(KEYS, k=self.chance.choice([1, 3, 40]))
        for value in chosen:
            for kind in (PRESSED, RELEASED):
                if page is self.main._shown and not page.finished:
                    page.key(kind, value, value % 200 + 8, int(time.monotonic() * 1000) % 2**32)
        return f"{len(chosen)} keys"

    def look_around(self) -> str:
        what = self.chance.choice(["theme", "why", "size", "stop"])
        if what == "theme":
            self.main._dress(self.chance.choice(list(themes.THEMES)))
        elif what == "why" and self.main._why.get_mapped():
            self.main._why.emit("clicked")
        elif what == "size":
            self.main.set_default_size(*self.chance.choice([(820, 600), (1010, 700), (1090, 800)]))
        elif self.main._shown.leave == "stop":
            self.press([b for b in descendants(self.main._bar) if isinstance(b, Gtk.Button) and self.name(b) == text("gui.leave.stop") and b.get_mapped()])
        return what

    def outside(self) -> str:
        """What happens around the program, without asking it."""
        what = self.chance.choice(["pull", "plug", "plug", "close", "garbage", "full", "empty", "empty", "network"])
        stick = HOME / self.chance.choice(["chiavetta1", "chiavetta2"])
        if what == "pull" and stick.exists():
            stick.chmod(0o700)
            shutil.rmtree(stick)
        elif what == "plug":
            stick.mkdir(exist_ok=True)
            stick.chmod(0o700)
            if not (HOME / "copertura.png").exists():
                (HOME / "copertura.png").write_bytes(self.cover)
        elif what == "close" and stick.exists():
            stick.chmod(0o500)
        elif what == "garbage":
            found = [path for path in HOME.rglob("*") if path.is_file() and os.access(path, os.W_OK)]
            if found:
                path = self.chance.choice(found)
                data = bytearray(path.read_bytes())
                for _ in range(5 if data else 0):
                    data[self.chance.randrange(len(data))] ^= 1 << self.chance.randrange(8)
                path.write_bytes(data)
        elif what in ("full", "empty"):
            self.full = what == "full"
        elif what == "network":
            window.envcheck.run = lambda: [envcheck.Check(name, self.chance.random() < 0.5, "eth0") for name in ("network", "swap", "disks", "chip-missing")]
        return f"outside: {what} {stick.name}"

    # --- judging --------------------------------------------------------------------------------

    def judge(self) -> None:
        """In the thread of the interface, after every move."""
        labels = " ".join(w.get_label() for w in descendants(self.main) if isinstance(w, Gtk.Label) and w.get_mapped())
        assert text("gui.unexpected", kind="").partition("(")[0] not in labels, labels[:400]
        assert not self.faults, self.faults[0]
        width, height = self.main.get_width(), self.main.get_height()
        assert width <= 1100 and height <= 820, (width, height)
        if isinstance(self.main._shown, HomePage):
            assert not self.main._progress.journey and not self.main._progress.saved

    # --- the run ------------------------------------------------------------------------------------

    def play(self, seconds: float) -> None:
        self.cover = (HOME / "copertura.png").read_bytes()
        writes = outfile._write_and_compare

        def on_a_disk_that_may_be_full(descriptor, data):
            if self.full:
                os.write(descriptor, data[:100])
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            writes(descriptor, data)

        outfile._write_and_compare = on_a_disk_that_may_be_full
        sys.excepthook = lambda kind, error, trace: self.faults.append("".join(traceback.format_exception(kind, error, trace)))
        sys.unraisablehook = lambda given: self.faults.append("".join(traceback.format_exception(given.exc_type, given.exc_value, given.exc_traceback)))
        end, count = time.monotonic() + seconds, 0
        try:
            while time.monotonic() < end:
                if self.chance.random() < 0.004 and not self.main._question:
                    on_screen(lambda: self.main._speak(self.chance.choice(LANGUAGES)) if isinstance(self.main._shown, HomePage) else None)
                self.moves.append(f"{on_screen(lambda: f'{type(self.main._shown).__name__} « {self.main._shown.title} »')}: {on_screen(self.move)}")
                print(self.moves[-1], file=sys.stderr, flush=True)
                time.sleep(self.chance.choice([0, 0.002, 0.01, 0.05]))
                on_screen(self.judge)
                count += 1
        except BaseException:
            print("THE LAST MOVES\n" + "\n".join(self.moves), flush=True)
            raise
        finally:
            speak(LANGUAGES[0])
            sys.excepthook, sys.unraisablehook = sys.__excepthook__, sys.__unraisablehook__
        print("moves", count, "pages", len(self.seen), dict(self.seen.most_common()), flush=True)


def hurry() -> None:
    """Everything that waits for a person, or that is slow on purpose, becomes quick."""
    scenarios.prepare(in_a_hurry=True)
    scenarios.write_backup(scenarios.chain.Container("7z", "gatto.png", PASSWORDS[2]))
    for name in ("foto" + "-molto-lunga" * 18 + ".png", "IMG_20190812_" * 12 + ".jpg", "due\nrighe.png", "\u202e\u0645\u0631\u062d\u0628\u0627.png", " .png", "a" * 250 + ".pdf"):
        (HOME / name).write_bytes((HOME / "copertura.png").read_bytes())
    deep = HOME / "cartella" / ("con-un-nome-lungo" * 12) / "e poi" / "un'altra" / "ancora"
    deep.mkdir(parents=True)
    (deep / "copertura.png").write_bytes((HOME / "copertura.png").read_bytes())
    (HOME / "seed.json").write_bytes(seedfile.build(["abandon"] * 11 + ["about"]))
    for page in (sea.SeaMap, hideout.GroundMap, hideout.ReturnMap):
        page.SECONDS = 0.02
    games.COMPUTER_SECONDS = 0.05
    protection.STRENGTHS[:] = [("argon2id", scenarios.QUICK), ("argon2id", {"memory_kib": 64, "lanes": 1}), ("scrypt", {"log2_n": 5})]
    stego.PARAMS.update(memory_kib=64, passes=1, lanes=1)
    window.envcheck.run = lambda: [envcheck.Check(name, True) for name in ("network", "swap", "disks", "chip-missing")]


if __name__ == "__main__":
    if real := [place for place in REAL if os.path.exists(place)]:
        sys.exit(f"this is a real computer ({', '.join(real)}): run it with dev/recinto.sh, or in the Nix sandbox")
    seed, seconds = int(sys.argv[1]), float(sys.argv[2])
    hurry()
    perform(lambda robot: Monkey(robot, seed).play(seconds))
    print("passed")
