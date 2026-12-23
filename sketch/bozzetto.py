"""Bozzetto interattivo dell'interfaccia. Non protegge nulla: serve a vedere e provare."""

import math
import os
import time

import ital8_seed_tools.gui  # prepara GTK

os.environ["XDG_DATA_HOME"] = os.environ.get("I8ST_FONTS", "/dev/null")

from gi.repository import Gdk, Gio, GLib, Gtk

from ital8_seed_tools import extract, sources
from ital8_seed_tools.gui import board as b

STEPS = ["Tasti", "Caselle", "Dadi", "Parole"]
WHY = [
    ("Il computer ha già pescato la tua chiave, con la massima forza possibile: 256 bit. Se il suo generatore è sano, basta così.", 19.5, True),
    ("Ma è già successo che un generatore fosse difettoso senza che nessuno se ne accorgesse. I tuoi tasti, i clic e i dadi si "
     "mescolano alla sua scelta: non possono indebolirla, e aiutano a coprire quel rischio.", 16, False),
    ("I giochi sono facoltativi. I dadi veri sono i più preziosi: abbastanza lanci bastano da soli.", 16, False),
]
MACHINE, YOU, SKIPPED = "il computer", "tu", "saltati"


def ease(t):
    """Arriva con un piccolo rimbalzo, come un pezzo posato sul tavolo."""
    t = max(0, min(1, t))
    return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2


class Table(Gtk.DrawingArea):
    """Il piano di gioco: si ridisegna solo finché qualcosa si muove."""

    WIDTH, HEIGHT = 960, 540

    def __init__(self, window):
        super().__init__(hexpand=True, vexpand=True, focusable=True)
        self.window, self.until, self.origin, self.scale = window, 0, (0, 0), 1
        self.set_draw_func(self._draw)
        self.add_tick_callback(lambda *_: (time.monotonic() < self.until and self.queue_draw()) or True)
        click = Gtk.GestureClick()
        click.connect("pressed", lambda _, n, x, y: (self.grab_focus(), window.scene.click(*self._local(x, y)), self.animate(), window.refresh()))
        move = Gtk.EventControllerMotion()
        move.connect("motion", lambda _, x, y: (window.scene.move(*self._local(x, y)), self.animate(0.1)))
        self.add_controller(click)
        self.add_controller(move)

    def animate(self, seconds=0.6):
        self.until = max(self.until, time.monotonic() + seconds)
        self.queue_draw()

    def _local(self, x, y):
        return (x - self.origin[0]) / self.scale, (y - self.origin[1]) / self.scale

    def _draw(self, _, c, width, height):
        theme = self.window.theme
        b.wood(c, width, height, theme)
        self.scale = min(width / self.WIDTH, height / self.HEIGHT)
        self.origin = ((width - self.WIDTH * self.scale) / 2, (height - self.HEIGHT * self.scale) / 2)
        c.translate(*self.origin)
        c.scale(self.scale, self.scale)
        b.panel(c, 14, 13, self.WIDTH - 28, self.HEIGHT - 24, theme.edge, 24)
        b.panel(c, 14, 8, self.WIDTH - 28, self.HEIGHT - 24, theme.board, 24)
        scene = self.window.shown
        b.write(c, scene.title, 48, 50, 27 if theme.title_font.startswith("Rubik") else 24, theme.text, theme.title_font, theme.title_bold, 0)
        if scene.hint:
            b.write(c, scene.hint, 48, 82, 15, theme.muted, align=0)
        scene.draw(c, theme)
        if scene.lanes:
            w = self.window
            b.lanes(c, 48, 421, 864, w.estimated, w.counted, theme)
            b.stripes(c, 166, 493, 14, 14, 3, theme.accent[0])
            x = 188 + b.write(c, f"stima: {w.estimated:.0f} bit da tasti, clic e movimenti", 188, 500, 13, theme.muted, align=0) + 26
            b.panel(c, x, 493, 14, 14, theme.accent[0], 3)
            b.write(c, f"contati: {w.counted:.0f} bit da dadi veri", x + 22, 500, 13, theme.muted, align=0)


class Scene:
    lanes, title, hint = True, "", ""

    def __init__(self, window):
        self.window, self.by = window, SKIPPED

    def click(self, x, y): ...
    def move(self, x, y): ...
    def key(self, value, code): ...
    def machine_move(self, i): ...
    machine_moves = 24


class Why(Scene):
    title = "Come nasce la tua chiave"

    def draw(self, c, theme):
        y = 116
        for value, size, bold in WHY:
            y = b.paragraph(c, value, 48, y, 850, size, theme.text if bold else theme.muted, bold) + 16


class Keys(Scene):
    title = "Batti i tasti a caso"
    hint = "Parole, frasi o tasti qualsiasi: a caso è ancora meglio. Più a lungo vai avanti, meglio è."

    def __init__(self, window):
        super().__init__(window)
        self.tiles, self.last = [], None

    def _drop(self, letter, kind, light):
        r = lambda n: sources.below(200) * n / 200
        self.tiles = [*self.tiles, (letter, 74 + r(780), 124 + r(212), (r(2) - 1), kind, light, time.monotonic())][-70:]

    def key(self, value, code):
        self.by = YOU
        if code != self.last:  # lo stesso tasto due volte di fila non aggiunge nulla alla stima
            self.window.estimated += 2
        self.last = code
        i = sources.below(5)
        self._drop(value.upper(), None if sources.below(6) else i, i)

    def machine_move(self, i):
        self._drop(chr(65 + sources.below(26)), "machine", 0)

    def draw(self, c, theme):
        b.panel(c, 40, 104, 880, 270, theme.hollow)
        if not self.tiles:
            b.write(c, "Comincia a battere sulla tastiera", 480, 239, 20, theme.muted, bold=True, alpha=0.75)
        c.save()
        b.rounded(c, 40, 104, 880, 270, 20)
        c.clip()
        now, n = time.monotonic(), len(self.tiles)
        for i, (letter, x, y, lean, kind, _, born) in enumerate(self.tiles):
            t, alpha = ease((now - born) / 0.3), min(1, 0.3 + (i + 14) / max(n, 1))
            c.save()
            c.translate(x + 21, y + 21 - (1 - t) * 70)
            c.rotate(lean * theme.tilt * t)
            face = b.piece(*theme.machine) if kind == "machine" else theme.ivory if kind is None else theme.colours[kind]
            b.tile(c, -21, -21, 42, 42, face, theme, depth=6, radius=8, alpha=alpha)
            b.write(c, letter, 0, 0, 22, theme.ink if kind is None or kind in theme.light else "#ffffff", bold=True, alpha=alpha)
            c.restore()
        c.restore()


class Grid(Scene):
    title = "Tocca le caselle"
    hint = "Dove vuoi, nell'ordine che vuoi. Più clic e più movimenti fai, meglio è."
    X, Y, STEP, SIZE = 60, 112, 51.5, 45

    def __init__(self, window):
        super().__init__(window)
        numbers, colours = list(range(1, 26)), [i % 5 for i in range(25)]
        sources.shuffle(numbers)
        sources.shuffle(colours)
        self.cells, self.hits, self.clicks, self.trail, self.moves = list(zip(numbers, colours)), {}, [0] * 25, [], 0

    def _touch(self, i):
        self.clicks[i] += 1
        self.hits[i] = time.monotonic()

    def click(self, x, y):
        column, row = int((x - self.X) // self.STEP), int((y - self.Y) // self.STEP)
        if 0 <= column < 5 and 0 <= row < 5:
            self.by = YOU
            self.window.estimated += 4
            self._touch(row * 5 + column)

    def move(self, x, y):
        self.moves += 1
        self.window.estimated += 0.02
        self.trail = [*self.trail, (x, y, time.monotonic())][-160:]

    def machine_move(self, i):
        self._touch(sources.below(25))

    def draw(self, c, theme):
        now = time.monotonic()
        b.panel(c, 46, 101, 279, 279, theme.hollow)
        for i, (number, colour) in enumerate(self.cells):
            x, y = self.X + i % 5 * self.STEP, self.Y + i // 5 * self.STEP
            pressed = max(0, 1 - (now - self.hits.get(i, 0)) / 0.25)
            down = b.tile(c, x, y, self.SIZE, self.SIZE, theme.colours[colour], theme, depth=6, radius=9, pressed=pressed, shadow=False)
            text = theme.ink if colour in theme.light else "#ffffff"
            b.write(c, str(number), x + self.SIZE / 2, y + self.SIZE / 2 - 1 + down, 18, text, bold=True)
            for k in range(min(self.clicks[i], 5)):
                c.new_path()
                c.arc(x + 9 + k * 7, y + self.SIZE - 6 + down, 2, 0, 7)
                b.fill(c, text, 0.85)
        b.panel(c, 346, 101, 568, 279, theme.hollow)
        for value, name, x in ((sum(self.clicks), "clic", 384), (self.moves, "movimenti", 520)):
            b.write(c, str(value), x, 152, 44, theme.text, theme.title_font, theme.title_bold, 0)
            b.write(c, name, x, 188, 15, theme.muted, align=0)
        b.write(c, "Muovi il puntatore dove vuoi: conta tutto.", 384, 226, 14.5, theme.muted, align=0)
        for (x0, y0, _), (x1, y1, t) in zip(self.trail, self.trail[1:]):
            if (fade := 1 - (now - t) / 2.5) > 0:
                c.set_source_rgba(*b.rgb(theme.accent[0]), fade * 0.8)
                c.set_line_width(3.5)
                c.move_to(x0, y0)
                c.line_to(x1, y1)
                c.stroke()
        if self.trail and now - self.trail[-1][2] < 2.5:
            self.window.table.animate(0.2)


class Dice(Scene):
    title = "Lancia i dadi"
    machine_moves = 12

    def __init__(self, window):
        super().__init__(window)
        self.real, self.rolled, self.rolling, self.pressed = True, [], None, {}

    @property
    def hint(self):
        if self.real:
            return "Un dado vero, lanciato in un bicchiere: premi la faccia uscita. È l'unica fonte fuori dal computer."
        return "Fino a 99 lanci. Il valore viene dal computer: di tuo c'è il momento in cui premi."

    def _add(self, value, real, by=YOU):
        self.rolled.append((value, real, by, time.monotonic()))
        self.by = YOU if YOU in (by, self.by) else by
        if real:
            self.window.counted += math.log2(6)
        elif by == YOU:
            self.window.estimated += 1
        self.window.refresh()

    def key(self, value, code):
        if self.real and value and value in "123456":
            self.pressed[int(value)] = time.monotonic()
            self._add(int(value), True)

    def click(self, x, y):
        if self.real:
            i = int((x - 60) // 96)
            if 0 <= i < 6 and 112 < y < 208:
                self.key(str(i + 1), 0)
        elif 56 < x < 210 and 100 < y < 230 and not self.rolling and sum(not r[1] for r in self.rolled) < 99:
            self.rolling = (time.monotonic(), sources.virtual_die())
            self.window.table.animate(0.8)
            GLib.timeout_add(560, self._land)

    def _land(self):
        self._add(self.rolling[1], False)
        self.rolling = None
        self.window.table.animate()
        return False

    def machine_move(self, i):
        self._add(sources.virtual_die(), False, MACHINE)

    def draw(self, c, theme):
        now, accent = time.monotonic(), b.piece(*theme.accent)
        if self.real:
            for v in range(1, 7):
                b.die(c, 104 + (v - 1) * 96, 158, 70, v, theme.ivory, theme.ink, theme, pressed=max(0, 1 - (now - self.pressed.get(v, 0)) / 0.2))
        else:
            if self.rolling:
                t = (now - self.rolling[0]) / 0.55
                hop, turn = abs(math.sin(t * math.pi * 2)) * 34 * max(0, 1 - t), (1 - ease(t)) * 6
                b.die(c, 134, 162 - hop, 88, 1 + int(t * 15) % 6 if t < 0.85 else self.rolling[1], accent, theme.ink, theme, angle=turn)
            else:
                b.die(c, 134, 162, 88, next((r[0] for r in reversed(self.rolled) if not r[1]), 5), accent, theme.ink, theme)
            b.write(c, "Tocca il dado", 206, 150, 19, theme.text, bold=True, align=0)
            b.write(c, "quando vuoi, quante volte vuoi", 206, 176, 14.5, theme.muted, align=0)
        count = sum(r[1] == self.real for r in self.rolled)
        b.write(c, str(count), 820, 146, 46, theme.text, theme.title_font, theme.title_bold)
        b.write(c, "lanci veri" if self.real else "virtuali su 99", 820, 184, 14.5, theme.muted)
        b.panel(c, 46, 226, 868, 150, theme.hollow)
        if not self.rolled:
            b.write(c, "I lanci finiscono qui", 480, 301, 15, theme.muted, alpha=0.75)
        for i, (value, real, by, born) in enumerate(self.rolled[-112:]):
            kind = theme.ivory if real else b.piece(*(theme.accent if by == YOU else theme.machine))
            t = ease((now - born) / 0.28)
            b.die(c, 76 + i % 28 * 30, 252 + i // 28 * 32 - (1 - t) * 40, 21, value, kind, theme.ink, theme)


class Words(Scene):
    """Qui non si gioca più: niente animazioni, niente colori vivaci."""

    title, lanes = "Le tue parole", False

    def __init__(self, window):
        super().__init__(window)
        self.count, self.open, self.seen = 12, False, False
        self.words = {n: extract.words_from_entropy(os.urandom(size)) for n, size in ((12, 16), (24, 32))}

    @property
    def missing(self):
        return max(0, math.ceil(({12: 128, 24: 256}[self.count] - self.window.counted) / math.log2(6)))

    def trust(self):
        if not self.missing:
            return "Bastano i tuoi dadi.", "La chiave resterebbe forte anche con un generatore difettoso."
        if sources.detect() != "kernel":
            return "Ti fidi di due generatori.", "Quello del sistema e quello del chip: dovrebbero sbagliare tutti e due."
        return "Ti fidi del generatore del computer.", f"Per non dipenderne servono {self.missing} lanci di dado vero" + (" in più." if self.window.counted else ".")

    def draw(self, c, theme):
        title, detail = self.trust()
        b.panel(c, 48, 76, 864, 62, theme.hollow, 14)
        b.panel(c, 48, 76, 6, 62, theme.good if not self.missing else theme.accent[0], 3)
        b.write(c, title, 72, 96, 16.5, theme.text, bold=True, align=0)
        b.write(c, detail, 72, 119, 14.5, theme.muted, align=0)
        played = " · ".join(f"{name}: {scene.by}" for name, scene in zip(STEPS, self.window.scenes[1:4]))
        b.write(c, played, 892, 96, 13, theme.muted, align=1)
        columns, w, h, size = (3, 278, 62, 23) if self.count == 12 else (4, 206, 47, 18.5)
        rows, gap = self.count // columns, 14
        for i, word in enumerate(self.words[self.count]):
            x, y = 48 + i // rows * (w + gap), 162 + i % rows * (h + (18 if self.count == 12 else 11))
            b.rounded(c, x, y, w, h, 10)
            b.fill(c, theme.hollow)
            b.write(c, f"{i + 1}", x + 22, y + h / 2, size * 0.68, theme.muted, bold=True)
            if self.open:
                b.write(c, word, x + 48, y + h / 2, size, theme.text, bold=True, align=0)
            else:
                b.panel(c, x + 48, y + h / 2 - 4, w - 72, 8, theme.edge, 4)

    def turn(self):
        self.open, self.seen = not self.open, True
        self.window.rebuild()


class Sketch(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Ital8SeedTools", default_width=1010, default_height=730)
        self.style = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.style, 700)
        self.theme, self.estimated, self.counted, self.step, self.why, self.sure, self.playing = b.TABLE, 0.0, 0.0, 0, False, False, False
        self.scenes = [Why(self), Keys(self), Grid(self), Dice(self), Words(self)]
        header, steps = Gtk.HeaderBar(), Gtk.Box(spacing=2)
        self.set_titlebar(header)
        self.chips = []
        for i, name in enumerate(STEPS):
            number = Gtk.Label(label=str(i + 1), css_classes=["number"], valign=Gtk.Align.CENTER)
            chip = Gtk.Box(spacing=8, css_classes=["step"], valign=Gtk.Align.CENTER)
            chip.append(number)
            chip.append(Gtk.Label(label=name))
            self.chips.append((chip, number))
            steps.append(chip)
        header.set_title_widget(steps)
        header.pack_start(Gtk.Label(label="Ital8SeedTools", css_classes=["title"]))
        header.pack_end(self.menu("Tema", [(t.name, lambda t=t: self.dress(t)) for t in b.THEMES]))
        self.ask = Gtk.Button(label="Perché?", css_classes=["round"], valign=Gtk.Align.CENTER)
        self.ask.connect("clicked", lambda _: self.explain(not self.why))
        header.pack_end(self.ask)
        self.table = Table(self)
        self.bar = Gtk.Box(spacing=12, margin_start=34, margin_end=34, margin_bottom=18, margin_top=4)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(self.table)
        body.append(self.bar)
        self.set_child(body)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("close-request", self._leaving)
        self.dress(b.TABLE)
        self.go(0)

    scene = property(lambda self: self.scenes[self.step])
    shown = property(lambda self: self.scenes[0] if self.why else self.scene)

    def dress(self, theme):
        self.theme = theme
        self.style.load_from_string(b.css(theme))
        self.table.queue_draw()

    def menu(self, name, items, *classes):
        box, popover = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), Gtk.Popover()
        for label, act in items:
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda _, act=act: (popover.popdown(), act()))
            box.append(button)
        popover.set_child(box)
        return Gtk.MenuButton(label=name, popover=popover, valign=Gtk.Align.CENTER, css_classes=list(classes))

    def button(self, name, act, kind, small=""):
        label = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label.append(Gtk.Label(label=name))
        if small:
            label.append(Gtk.Label(label=small, css_classes=["small"]))
        result = Gtk.Button(child=label, css_classes=["piece", kind], valign=Gtk.Align.CENTER)
        result.connect("clicked", lambda _: act())
        return result

    def switch(self, names, current, act):
        box, first = Gtk.Box(css_classes=["switch"], valign=Gtk.Align.CENTER), None
        for i, name in enumerate(names):
            item = Gtk.ToggleButton(label=name, active=i == current, group=first)
            first = first or item
            item.connect("toggled", lambda w, i=i: w.get_active() and act(i))
            box.append(item)
        return box

    def explain(self, on):
        self.why = on
        self.rebuild()

    def go(self, step):
        self.step, self.why, self.playing = step, False, False
        for i, (chip, number) in enumerate(self.chips, 1):
            done = i < step
            chip.set_css_classes(["step"] + (["now"] if i == step else ["done"] if done and self.scenes[i].by == YOU else []))
            number.set_label("✓" if done and self.scenes[i].by == YOU else "–" if done else str(i))
        self.rebuild()

    def rebuild(self):
        while child := self.bar.get_first_child():
            self.bar.remove(child)
        add = self.bar.append
        self.ask.set_visible(0 < self.step < 4 and not self.why)
        if self.why:
            add(Gtk.Box(hexpand=True))
            add(self.button("Torna al gioco", lambda: self.explain(False), "main"))
        elif self.step == 0:
            add(self.button("Esci", self.close, "stop"))
            add(Gtk.Box(hexpand=True))
            add(self.button("Dammi subito le parole", lambda: self.go(4), "quiet"))
            add(self.button("Comincia", lambda: self.go(1), "main"))
        elif self.step < 4:
            add(self.button("Interrompi", self.close, "stop"))
            add(Gtk.Box(hexpand=True))
            if self.step == 3:
                add(self.switch(["Dadi veri", "Dadi virtuali"], 0 if self.scene.real else 1, lambda i: (setattr(self.scene, "real", i == 0), self.table.animate())))
            add(self.button("Fallo tu", self.play_alone, "quiet", "meglio se giochi tu"))
            add(self.button("Avanti", lambda: self.go(self.step + 1), "main"))
        else:
            s = self.scene
            add(self.button("Esci", self.close, "stop"))
            add(Gtk.Box(hexpand=True))
            if not s.seen:
                add(self.button("Torna ai dadi", lambda: self.go(3), "quiet"))
            add(self.switch(["12 parole", "24 parole"], 0 if s.count == 12 else 1, lambda i: (setattr(s, "count", 12 if i == 0 else 24), self.table.queue_draw())))
            add(self.button("Copri" if s.open else "Scopri", s.turn, "quiet"))
            add(self.menu("Controlla", [("Tre parole a caso", lambda: None), ("Tutte le parole", lambda: None)], "piece"))
            add(self.button("Proteggi", lambda: None, "main"))
        self.table.grab_focus()
        self.table.animate()

    def refresh(self):
        self.table.queue_draw()

    def play_alone(self):
        """Il computer fa una mossa ogni tanto, per circa due secondi, poi si va avanti."""
        if self.playing:
            return
        scene, self.playing, done = self.scene, True, [0]
        if scene.by == SKIPPED:
            scene.by = MACHINE

        def step():
            if self.scene is not scene or not self.playing:
                return False
            if done[0] == scene.machine_moves:
                GLib.timeout_add(500, lambda: (self.scene is scene and self.playing and self.go(self.step + 1)) and False)
                return False
            scene.machine_move(done[0])
            done[0] += 1
            self.table.animate()
            return True

        GLib.timeout_add(1500 // scene.machine_moves, step)

    def _key(self, _, value, code, state):
        if self.why or self.step not in (1, 3) or state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            return False
        letter = chr(Gdk.keyval_to_unicode(value) or 32)
        self.scene.key(letter if letter.isprintable() else " ", code)
        self.table.animate()
        return True

    def _leaving(self, _):
        """La stessa domanda da « Interrompi » e dalla X, dentro la finestra."""
        if self.sure or self.step == 0:
            return False
        self.playing, self.why = False, False
        while child := self.bar.get_first_child():
            self.bar.remove(child)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        text.append(Gtk.Label(label="Vuoi uscire?" if self.step == 4 else "Interrompere?", xalign=0, css_classes=["question"]))
        text.append(Gtk.Label(label="Quello che hai fatto finora si cancella. Nessun file è stato scritto.", xalign=0))
        self.bar.append(text)
        self.bar.append(self.button("Resta qui", self.rebuild, "quiet"))
        self.bar.append(self.button("Esci e cancella", self._leave, "stop"))
        self.table.queue_draw()
        return True

    def _leave(self):
        self.sure = True
        self.close()


def activate(app):
    window = Sketch(app)
    window.present()
    window.table.grab_focus()
    globals()["WINDOW"] = window


if __name__ == "__main__":
    application = Gtk.Application(application_id="it.ital8.Bozzetto", flags=Gio.ApplicationFlags.NON_UNIQUE)
    application.connect("activate", activate)
    application.run([])
