"""Bozzetto interattivo dello stile « gioco da tavolo ». Nessun segreto vero: serve solo a vedere e provare."""
import math, os, sys, time
import ital8_seed_tools.gui
os.environ["XDG_DATA_HOME"] = os.environ.get("I8ST_FONTS", "/dev/null")
from gi.repository import Gdk, Gio, GLib, Gtk
from ital8_seed_tools import extract, sources
from ital8_seed_tools.gui import board as b

STEPS = ["Tasti", "Caselle", "Dadi", "Parole"]
CSS = """
window { font-family: Rubik; font-size: 15px; }
window.night { background: linear-gradient(#2b2766, #171437); color: #fdf7ea; }
window.day { background: linear-gradient(#fdeecd, #f6d9a4); color: #2a2150; }
headerbar { background: transparent; box-shadow: none; border: none; min-height: 58px; padding: 0 14px; color: inherit; }
headerbar .title { font-weight: 800; }
windowcontrols button { color: inherit; opacity: 0.9; }
window.night windowcontrols button { color: #fdf7ea; }
windowcontrols button image { background: alpha(currentColor, 0.14); border-radius: 999px; }
windowcontrols button.close image { background: #ff6f61; color: #ffffff; }
.step { border-radius: 999px; padding: 6px 14px 6px 8px; font-weight: 600; opacity: 0.55; }
.step .number { border-radius: 999px; min-width: 24px; min-height: 24px; font-weight: 800; background: alpha(currentColor, 0.18); }
.step.now { opacity: 1; background: alpha(currentColor, 0.10); }
.step.now .number { background: #ffc53d; color: #2a2150; }
.step.done { opacity: 0.9; }
.step.done .number { background: #2ccf9f; color: #14342b; }
button.piece { border: none; box-shadow: none; background-image: none; border-radius: 14px; font-weight: 700; font-size: 16px; padding: 11px 24px; margin-bottom: 5px; }
button.piece.main { background: #ffc53d; color: #2a2150; box-shadow: 0 5px 0 #cb9010; }
button.piece.main:hover { background: #ffd263; }
button.piece.main:active { margin-top: 4px; margin-bottom: 1px; box-shadow: 0 1px 0 #cb9010; }
button.piece.main:disabled { background: alpha(currentColor, 0.14); color: alpha(currentColor, 0.4); box-shadow: 0 5px 0 alpha(currentColor, 0.08); }
button.piece.quiet { background: alpha(currentColor, 0.10); color: inherit; box-shadow: 0 5px 0 alpha(currentColor, 0.10); }
button.piece.quiet:hover { background: alpha(currentColor, 0.17); }
button.piece.stop { background: #ff6f61; color: #ffffff; box-shadow: 0 5px 0 #c6473c; }
button.piece.stop:hover { background: #ff857a; }
.switch { background: alpha(currentColor, 0.10); border-radius: 16px; padding: 4px; }
.switch button { border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 12px; padding: 7px 18px; font-weight: 700; }
.switch button:checked { background: #fff3dc; color: #2a2150; box-shadow: 0 3px 0 #d8c193; }
.look { border-radius: 999px; padding: 6px 12px; background: alpha(currentColor, 0.10); box-shadow: none; border: none; color: inherit; }
"""

def ease(t):  # little bounce at the end, as a piece that lands
    t = max(0, min(1, t)); s = 1.9
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


class Table(Gtk.DrawingArea):
    """The whole board of a step; redrawn only while something moves."""
    def __init__(self, app):
        super().__init__(hexpand=True, vexpand=True, focusable=True)
        self.app, self.until = app, 0
        self.set_draw_func(self._draw)
        self.add_tick_callback(self._tick)
        click = Gtk.GestureClick(); click.connect("pressed", lambda g, n, x, y: self._click(x, y)); self.add_controller(click)
        move = Gtk.EventControllerMotion(); move.connect("motion", lambda g, x, y: self._move(x, y)); self.add_controller(move)

    def animate(self, seconds=0.6): self.until = max(self.until, time.monotonic() + seconds); self.queue_draw()
    def _tick(self, *_):
        if time.monotonic() < self.until: self.queue_draw()
        return True
    def _local(self, x, y): return (x - self.ox) / self.scale, (y - self.oy) / self.scale
    def _click(self, x, y): self.grab_focus(); self.app.scene.click(*self._local(x, y)); self.animate()
    def _move(self, x, y): self.app.scene.move(*self._local(x, y)); self.animate(0.1)

    def _draw(self, _, c, width, height):
        look, W, H = self.app.look, 960, 540
        self.scale = min(width / W, height / H); self.ox, self.oy = (width - W * self.scale) / 2, (height - H * self.scale) / 2
        c.translate(self.ox, self.oy); c.scale(self.scale, self.scale)
        c.set_source_rgb(*look.edge); b.rounded(c, 14, 14, W - 28, H - 24, 30); c.fill()
        c.set_source_rgb(*look.board); b.rounded(c, 14, 8, W - 28, H - 24, 30); c.fill()
        scene = self.app.scene
        b.write(c, scene.title, 48, 52, 28, look.text, heavy=True, align=0)
        b.write(c, scene.hint, 48, 84, 15.5, look.muted, align=0)
        scene.draw(c, look)
        if scene.shows_track:
            b.track(c, 48, 432, 864, self.app.estimated, self.app.counted, look)
            y = 497
            b._stripes(c, 48, y - 8, 16, 16, 4, b.LILAC[0]); w = b.write(c, f"stima {self.app.estimated:.0f} bit: tasti, clic, movimenti", 72, y, 13.5, look.muted, align=0)
            x = 72 + w + 28
            c.set_source_rgb(*b.SUN[0]); b.rounded(c, x, y - 8, 16, 16, 4); c.fill(); b.write(c, f"contati {self.app.counted:.0f} bit: dadi veri", x + 24, y, 13.5, look.muted, align=0)
            b.write(c, "12 parole", 48 + 864 * 11.5 / 24, 419, 12.5, b.MINT[0], align=0.5); b.write(c, "24 parole", 912, 419, 12.5, b.MINT[0], align=1)


class Scene:
    shows_track, title, hint = True, "", ""
    def __init__(self, app): self.app = app
    def click(self, x, y): ...
    def move(self, x, y): ...
    def key(self, value, code): ...
    def ready(self): return True


class Keys(Scene):
    title = "Batti i tasti a caso"
    hint = "Parole, frasi o tasti qualsiasi: a caso è ancora meglio. Più a lungo vai avanti, meglio è."
    def __init__(self, app): super().__init__(app); self.tiles, self.last, self.count = [], None, 0
    def ready(self): return self.count >= 20
    def key(self, value, code):
        self.count += 1
        if code != self.last: self.app.estimated += 2  # the same key again adds nothing to the estimate
        self.last = code
        rnd = lambda n: sources.below(200) * n / 200
        colour = b.IVORY if sources.below(5) else b.COLOURS[sources.below(5)]
        self.tiles.append((value.upper(), 70 + rnd(790), 128 + rnd(225), rnd(0.62) - 0.31, colour, time.monotonic())); self.tiles = self.tiles[-90:]
    def draw(self, c, look):
        c.set_source_rgb(*look.hollow); b.rounded(c, 40, 108, 880, 288, 22); c.fill()
        if not self.tiles:
            word = "BATTI I TASTI"
            for i, letter in enumerate(word):
                if letter != " ":
                    c.set_source_rgba(*look.muted, 0.55); c.set_line_width(2.5); c.set_dash([7, 6]); b.rounded(c, 170 + i * 48, 226, 44, 48, 10); c.stroke(); c.set_dash([])
                    b.write(c, letter, 192 + i * 48, 251, 24, look.muted, heavy=True, alpha=0.7)
        c.save(); b.rounded(c, 40, 108, 880, 288, 22); c.clip()
        now, n = time.monotonic(), len(self.tiles)
        for i, (letter, x, y, angle, colour, born) in enumerate(self.tiles):
            t = ease((now - born) / 0.35); alpha = min(1, 0.25 + (i + 12) / max(n, 1) * 1.1)
            c.save(); c.translate(x + 22, y + 22 - (1 - t) * 90); c.rotate(angle * t); size = 46
            b.tile(c, -size / 2, -size / 2, size, size, colour, depth=6, radius=10, alpha=alpha)
            b.write(c, letter, 0, -1, 25, b.INK if colour is b.IVORY else (1, 1, 1), heavy=True, alpha=alpha); c.restore()
        c.restore()


class Grid(Scene):
    title = "Tocca le caselle"
    hint = "Dove vuoi, nell'ordine che vuoi. Più clic e più movimenti fai, meglio è."
    def __init__(self, app):
        super().__init__(app); numbers, colours = list(range(1, 26)), [i % 5 for i in range(25)]
        sources.shuffle(numbers); sources.shuffle(colours); self.cells = list(zip(numbers, colours)); self.hits, self.clicks, self.trail, self.moves = {}, [0] * 25, [], 0
    def ready(self): return sum(self.clicks) >= 12
    X, Y, STEP, SIZE = 62, 112, 57.5, 50
    def click(self, x, y):
        col, row = int((x - self.X) // self.STEP), int((y - self.Y) // self.STEP)
        if 0 <= col < 5 and 0 <= row < 5:
            i = row * 5 + col; self.app.estimated += 4; self.clicks[i] += 1; self.hits[i] = time.monotonic(); self.app.refresh()
    def move(self, x, y):
        self.moves += 1; self.app.estimated += 0.02; self.trail.append((x, y, time.monotonic())); self.trail = self.trail[-160:]
    def draw(self, c, look):
        c.set_source_rgb(*look.hollow); b.rounded(c, 46, 100, 314, 306, 22); c.fill(); now = time.monotonic()
        for i, (number, colour) in enumerate(self.cells):
            x, y = self.X + i % 5 * self.STEP, self.Y + i // 5 * self.STEP
            down = b.tile(c, x, y, self.SIZE, self.SIZE, b.COLOURS[colour], depth=6, radius=12, pressed=max(0, 1 - (now - self.hits.get(i, 0)) / 0.25), shadow=False)
            b.write(c, str(number), x + self.SIZE / 2, y + self.SIZE / 2 + down, 21, (1, 1, 1) if colour != 1 else b.INK, heavy=True)
            for k in range(min(self.clicks[i], 5)):
                c.new_path(); c.set_source_rgba(1, 1, 1, 0.95); c.arc(x + 9 + k * 8, y + self.SIZE - 6 + down, 2.6, 0, 7); c.fill()
        c.set_source_rgb(*look.hollow); b.rounded(c, 384, 100, 530, 306, 22); c.fill()
        b.write(c, str(sum(self.clicks)), 430, 160, 54, look.text, heavy=True, align=0); b.write(c, "clic", 430, 200, 16, look.muted, align=0)
        b.write(c, f"{self.moves}", 590, 160, 54, look.text, heavy=True, align=0); b.write(c, "movimenti", 590, 200, 16, look.muted, align=0)
        text = "Bene, puoi andare avanti… o continuare" if self.ready() else f"Ancora {12 - sum(self.clicks)} clic per andare avanti"
        b.write(c, text, 430, 245, 16, b.MINT[0] if self.ready() else look.muted, align=0)
        b.write(c, "Muovi il puntatore dove vuoi: conta tutto.", 430, 274, 14.5, look.muted, align=0)
        for (x0, y0, t0), (x1, y1, t1) in zip(self.trail, self.trail[1:]):
            fade = max(0, 1 - (now - t1) / 2.5)
            if fade: c.set_source_rgba(*b.SUN[0], fade * 0.8); c.set_line_width(5); c.set_line_cap(0); c.move_to(x0, y0); c.line_to(x1, y1); c.stroke()
        if self.trail and now - self.trail[-1][2] < 2.5: self.app.table.animate(0.2)


class Dice(Scene):
    title = "Lancia i dadi"
    def __init__(self, app): super().__init__(app); self.real, self.rolled, self.rolling = True, [], None; self.pressed = {}
    hint = property(lambda s: "Un dado vero, lanciato in un bicchiere: premi la faccia uscita. È l'unica fonte fuori dal computer." if s.real
                    else "Fino a 99 lanci. Il valore viene dal computer: conta solo il momento in cui premi.")
    def add(self, value):
        self.rolled.append((value, self.real, time.monotonic()))
        if self.real: self.app.counted += math.log2(6)
        else: self.app.estimated += 1
        self.app.refresh()
    def key(self, value, code):
        if self.real and value in "123456" and value: self.pressed[int(value)] = time.monotonic(); self.add(int(value))
    def click(self, x, y):
        if self.real:
            i = int((x - 66) // 104)
            if 0 <= i < 6 and 118 < y < 222: self.pressed[i + 1] = time.monotonic(); self.add(i + 1)
        elif 60 < x < 240 and 105 < y < 245 and not self.rolling and sum(not r[1] for r in self.rolled) < 99:
            self.rolling = (time.monotonic(), sources.virtual_die()); self.app.table.animate(0.8); GLib.timeout_add(620, self._land)
    def _land(self): self.add(self.rolling[1]); self.rolling = None; self.app.table.animate(); return False
    def draw(self, c, look):
        now = time.monotonic()
        if self.real:
            for v in range(1, 7): b.die(c, 112 + (v - 1) * 104, 166, 78, v, b.COLOURS[(v - 1) % 5] if v < 6 else b.IVORY, dots=(1, 1, 1) if v not in (2, 6) else b.INK, pressed=max(0, 1 - (now - self.pressed.get(v, 0)) / 0.2))
        else:
            if self.rolling:
                t = (now - self.rolling[0]) / 0.6; hop = abs(math.sin(t * math.pi * 2)) * 46 * (1 - t)
                b.die(c, 150, 172 - hop, 104, 1 + int(t * 17) % 6 if t < 0.85 else self.rolling[1], b.CORAL, angle=(1 - ease(t)) * 7, dots=(1, 1, 1))
            else: b.die(c, 150, 172, 104, next((r[0] for r in reversed(self.rolled) if not r[1]), 5), b.CORAL, angle=-0.12, dots=(1, 1, 1))
            b.write(c, "Tocca il dado", 236, 158, 22, look.text, heavy=True, align=0); b.write(c, "quando vuoi, quante volte vuoi", 236, 186, 15, look.muted, align=0)
        n = sum(r[1] == self.real for r in self.rolled)
        b.write(c, str(n), 820, 152, 58, look.text, heavy=True); b.write(c, "lanci veri" if self.real else "virtuali su 99", 820, 198, 16, look.muted)
        c.set_source_rgb(*look.hollow); b.rounded(c, 46, 240, 868, 160, 22); c.fill()
        if not self.rolled: b.write(c, "I dadi lanciati finiscono qui", 480, 320, 16, look.muted, alpha=0.7)
        for i, (value, real, born) in enumerate(self.rolled[-112:]):
            t = ease((now - born) / 0.3); b.die(c, 76 + i % 28 * 30, 268 + i // 28 * 33 - (1 - t) * 60, 23, value, b.IVORY if real else b.CORAL, dots=b.INK if real else (1, 1, 1))


class Words(Scene):
    title, shows_track = "Le tue parole", False
    def __init__(self, app): super().__init__(app); self.count, self.open, self.turned = 12, False, 0; self.words = {n: extract.words_from_entropy(os.urandom(x)) for n, x in ((12, 16), (24, 32))}
    def missing(self): return max(0, math.ceil(({12: 128, 24: 256}[self.count] - self.app.counted) / math.log2(6)))
    @property
    def hint(self): return "Garanzia completa: i tuoi dadi bastano." if not self.missing() else f"Funzionano già. Per la garanzia completa mancano {self.missing()} lanci di dado vero: puoi tornare ai dadi."
    def draw(self, c, look):
        cols, w, h, size = (4, 204, 74, 23) if self.count == 12 else (6, 133, 66, 16.5)
        gap = 12 if self.count == 12 else 10; rows = self.count // cols; now = time.monotonic(); top = 150 if self.count == 24 else 164
        for i, word in enumerate(self.words[self.count]):
            col, row = i // rows, i % rows
            x, y = 54 + col * (w + gap), top + row * (h + 16)
            t = max(0, min(1, (now - self.turned - i * 0.025) / 0.28)); front = self.open if t > 0.5 else not self.open
            squeeze = max(0.02, abs(math.cos(t * math.pi))) if t < 1 else 1
            c.save(); c.translate(x + w / 2, 0); c.scale(squeeze, 1)
            if front:
                b.tile(c, -w / 2, y, w, h, b.IVORY, depth=6, radius=14)
                piece = b.COLOURS[i // rows % 5]; c.set_source_rgb(*piece[0]); b.rounded(c, -w / 2 + 9, y + h / 2 - 13, 30, 26, 8); c.fill()
                b.write(c, str(i + 1), -w / 2 + 24, y + h / 2, 14, (1, 1, 1) if piece is not b.SUN else b.INK, heavy=True)
                b.write(c, word, 18, y + h / 2, size, b.INK)
            else:
                b.tile(c, -w / 2, y, w, h, b.LILAC, depth=6, radius=14)
                c.set_source_rgba(1, 1, 1, 0.35); c.set_line_width(2.5); b.rounded(c, -w / 2 + 8, y + 8, w - 16, h - 16, 9); c.stroke()
                b.write(c, str(i + 1), 0, y + h / 2, 22, (1, 1, 1), heavy=True, alpha=0.9)
            c.restore()
        if now - self.turned < 1.2: self.app.table.animate(0.2)
    def flip(self): self.open = not self.open; self.turned = time.monotonic(); self.app.table.animate(1.5); self.app.refresh()


class Sketch(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Ital8SeedTools", default_width=1010, default_height=720)
        self.estimated = self.counted = 0.0; self.look = b.NIGHT; self.step = 0
        self.scenes = [Keys(self), Grid(self), Dice(self), Words(self)]
        header = Gtk.HeaderBar(); self.set_titlebar(header); self.chips = []; row = Gtk.Box(spacing=4)
        for i, name in enumerate(STEPS):
            number = Gtk.Label(label=str(i + 1), css_classes=["number"], valign=Gtk.Align.CENTER); chip = Gtk.Box(spacing=8, css_classes=["step"], valign=Gtk.Align.CENTER)
            chip.append(number); chip.append(Gtk.Label(label=name)); self.chips.append((chip, number)); row.append(chip)
        header.set_title_widget(row); header.pack_start(Gtk.Label(label="Ital8SeedTools", css_classes=["title"]))
        self.toggle = Gtk.Button(label="Giorno", css_classes=["look"], valign=Gtk.Align.CENTER); self.toggle.connect("clicked", lambda _: self.switch_look()); header.pack_end(self.toggle)
        self.table = Table(self); self.bar = Gtk.Box(spacing=12, margin_start=34, margin_end=34, margin_bottom=20, margin_top=2)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); body.append(self.table); body.append(self.bar); self.set_child(body)
        self.connect("close-request", self.ask_to_leave); self.sure = False
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE); keys.connect("key-pressed", self.key); self.add_controller(keys)
        self.go(0); self.paint()
    scene = property(lambda s: s.scenes[s.step])
    def ask_to_leave(self, _):
        if self.sure or not (self.estimated or self.counted): return False
        dialog = Gtk.AlertDialog(message="Interrompere?", detail="Quello che hai fatto finora si cancella. Nessun file è stato scritto.", buttons=["Continua a giocare", "Interrompi ed esci"], cancel_button=0, default_button=0)
        def answered(d, result):
            if d.choose_finish(result) == 1: self.sure = True; self.close()
        dialog.choose(self, None, answered); return True
    def switch_look(self): self.look = b.DAY if self.look is b.NIGHT else b.NIGHT; self.paint()
    def paint(self): self.set_css_classes(["night" if self.look is b.NIGHT else "day"]); self.toggle.set_label("Giorno" if self.look is b.NIGHT else "Notte"); self.table.queue_draw()
    def key(self, _, value, code, state):
        if self.step in (0, 2) and not state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            letter = chr(Gdk.keyval_to_unicode(value) or 32); self.scene.key(letter if letter.isprintable() else " ", code); self.table.animate(); self.refresh(); return True
        return False
    def piece(self, label, act, kind):
        result = Gtk.Button(label=label, css_classes=["piece", kind]); result.connect("clicked", lambda _: act()); return result
    def choice(self, names, current, act):
        box = Gtk.Box(css_classes=["switch"], spacing=2, valign=Gtk.Align.CENTER); first = None
        for i, name in enumerate(names):
            item = Gtk.ToggleButton(label=name, active=i == current, group=first); first = first or item; item.connect("toggled", lambda w, i=i: w.get_active() and act(i)); box.append(item)
        return box
    def go(self, step):
        self.step = step
        for i, (chip, number) in enumerate(self.chips):
            chip.set_css_classes(["step"] + (["now"] if i == step else ["done"] if i < step else [])); number.set_label("✓" if i < step else str(i + 1))
        self.rebuild()
    def rebuild(self):
        while child := self.bar.get_first_child(): self.bar.remove(child)
        self.next = None; self.bar.append(self.piece("Interrompi" if self.step < 3 else "Esci", self.close, "stop")); self.bar.append(Gtk.Box(hexpand=True))
        if self.step == 2: self.bar.append(self.choice(["Dadi veri", "Dadi virtuali"], 0 if self.scene.real else 1, lambda i: (setattr(self.scene, "real", i == 0), self.table.animate())))
        if self.step == 3:
            s = self.scene; self.bar.append(self.choice(["12 parole", "24 parole"], 0 if s.count == 12 else 1, lambda i: (setattr(s, "count", 12 if i == 0 else 24), setattr(s, "turned", 0), self.table.animate())))
            self.bar.append(self.piece("Copri" if s.open else "Scopri", s.flip, "quiet")); self.bar.append(self.piece("Controlla", lambda: None, "quiet")); self.bar.append(self.piece("Proteggi", lambda: None, "main"))
        else: self.next = self.piece("Avanti", lambda: self.go(self.step + 1), "main"); self.bar.append(self.next)
        self.refresh()
    def refresh(self):
        if self.next: self.next.set_sensitive(self.scene.ready())
        elif self.step == 3 and getattr(self, "_open", None) != self.scene.open: self._open = self.scene.open; self.rebuild()

def activate(app):
    provider = Gtk.CssProvider(); provider.load_from_string(CSS); Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, 700)
    window = Sketch(app); window.present(); window.table.grab_focus(); globals()["WINDOW"] = window

if __name__ == "__main__":
    app = Gtk.Application(application_id="it.ital8.Bozzetto", flags=Gio.ApplicationFlags.NON_UNIQUE); app.connect("activate", activate); app.run([])
