"""The only window: header, page, bar with the buttons, state of the environment (R-GUI-1, R-AMB-2)."""

from collections.abc import Callable

from gi.repository import Gdk, GLib, Gtk

from .. import envcheck, settings
from ..accumulator import PRESSED, RELEASED
from ..generation import USER
from ..messages import text
from . import flows, home
from .flow import Path, Progress, Runner
from .games import Match, WhyPage
from .page import Page, modifiers
from .themes import THEMES, css
from .widgets import HORIZONTAL, VERTICAL, bar_button, box, button, caption, clear, label, menu
from .words import Note, WordsPage

CHECK_SECONDS = 5
STEPS = {"keys": ("keys",), "grid": ("grid",), "dice": ("dice", "virtual-dice"), "words": ()}  # step -> its games

Answer = tuple[str, Callable[[], None], str]  # what the button says, what it does, its kind


class Window(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, single_path: Callable[[Progress], Path] | None = None) -> None:
        super().__init__(application=application, title="Ital8SeedTools", default_width=1010, default_height=700)
        self.set_size_request(820, 600)
        preferences, self._warnings = settings.load()
        self.theme = THEMES[preferences.theme]
        self.problem: str | None = None
        self._single_path, self._runner = single_path, None
        self._progress = Progress()
        self._page: Page | None = None  # the one of the path
        self._shown: Page | None = None  # the same, or another one above it
        self._question: Gtk.Widget | None = None
        self._leaving = False
        self._environment_accepted = False
        self._checks: list[envcheck.Check] = []

        self._style = Gtk.CssProvider()
        display = Gdk.Display.get_default()
        Gtk.StyleContext.add_provider_for_display(display, self._style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # Selected text must not be pasted elsewhere with the middle button.
        Gtk.Settings.get_for_display(display).set_property("gtk-enable-primary-paste", False)
        self._build()
        self._dress(preferences.theme)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key, PRESSED)
        keys.connect("key-released", self._key, RELEASED)
        self.add_controller(keys)
        self.connect("close-request", self._close_requested)
        self._update_environment()
        self._timer = GLib.timeout_add_seconds(CHECK_SECONDS, self._update_environment)
        if single_path:
            self._start(single_path)
            self._check_environment(self._fill_bar, self._leave)
        else:
            self._run(self._home())

    def _build(self) -> None:
        self._chips = {step: (Gtk.Box(spacing=7), Gtk.Label(css_classes=["number"], valign=Gtk.Align.CENTER)) for step in STEPS}
        for step, (chip, number) in self._chips.items():
            chip.append(number)
            chip.append(Gtk.Label(label=text(f"gui.steps.{step}")))
            chip.set_valign(Gtk.Align.CENTER)
        self._steps = box(HORIZONTAL, *(chip for chip, _ in self._chips.values()), spacing=2)
        self._why = button(text("gui.why.ask"), self._explain, "round")
        self._recall = button(text("gui.words.recall"), self._show_words_again, "round")
        looks = menu(text("gui.theme.title"), [(text(f"gui.theme.{name}"), lambda name=name: self._dress(name)) for name in THEMES])
        header = Gtk.HeaderBar(title_widget=self._steps)
        header.pack_start(caption("Ital8SeedTools", "name", shrinks=True))
        for widget in (looks, self._why, self._recall):
            widget.set_valign(Gtk.Align.CENTER)
            header.pack_end(widget)
        self.set_titlebar(header)
        self._holder = Gtk.Box(hexpand=True, vexpand=True)
        self._bar = box(HORIZONTAL)
        self._bar.set_margin_start(30)
        self._bar.set_margin_end(30)
        self._bar.set_margin_bottom(12)
        self._bar.set_size_request(-1, 52)
        self._environment = caption("", "environment", shrinks=True)
        self.set_child(box(VERTICAL, self._holder, self._bar, self._environment, spacing=0))

    def _dress(self, name: str) -> None:
        """The choice lasts until the program closes: the settings are never written (R-SET-1)."""
        self.theme = THEMES[name]
        self._style.load_from_string(css(self.theme))
        self._holder.queue_draw()

    def _key(self, controller: Gtk.EventControllerKey, value: int, code: int, state: Gdk.ModifierType, kind: int) -> bool:
        if self._question or self._shown.finished or modifiers(state):
            return False
        return self._shown.key(kind, value, code, controller.get_current_event_time())

    # --- environment -------------------------------------------------------

    def _update_environment(self) -> bool:
        """Checked again during the session: a cable can be plugged in, or out, at any time."""
        self._checks = envcheck.run()
        failed = self._failed()
        self._environment.set_label(text("gui.env.failed", details=failed) if failed else text("gui.env.passed"))
        self._environment.set_css_classes(["environment"] + ["failed"] * bool(failed))
        return True

    def _failed(self) -> str:
        return " · ".join(text(f"gui.env.short.{item.name}") for item in envcheck.failed(self._checks))

    def _check_environment(self, proceed: Callable[[], None], refuse: Callable[[], None]) -> None:
        """One confirmation, at the first action (R-AMB-2, D6)."""
        def accept() -> None:
            self._environment_accepted = True
            proceed()

        if self._environment_accepted or not self._failed():
            proceed()
        else:
            back = text("gui.leave.quit" if self._single_path else "gui.env.back")
            self._ask(text("gui.env.question"), text("gui.env.explanation"),
                      (back, refuse, "quiet"), (text("gui.env.accept"), accept, "main"))

    # --- paths -------------------------------------------------------------

    def _home(self, problem: str = "") -> Path:
        return (yield home.HomePage(problem or " ".join(self._warnings)))

    def _start(self, path: Callable[[Progress], Path]) -> None:
        self._progress = Progress()
        self._run(path(self._progress))

    def _run(self, path: Path) -> None:
        self._runner = Runner(path, self._show, self._ended)
        self._runner.start()

    def _ended(self, problem: str | None, result: object) -> None:
        paths = {"generate": flows.generate, "protect": flows.protect_existing, "recover": flows.recover}
        if self._single_path:
            self.problem = problem
            self._leave()
        elif result in paths:
            self._check_environment(lambda: self._start(paths[result]), lambda: self._run(self._home()))
        else:
            self._run(self._home(problem or ""))

    # --- page and bar ------------------------------------------------------

    def _show(self, page: Page) -> None:
        self._page = page
        self._place(page)

    def _place(self, page: Page) -> None:
        """Shows a page of the path, or one that covers it for a while."""
        clear(self._holder)
        self._shown = page
        self._holder.append(page)
        self._steps.set_visible(page.step is not None)
        if page.step:
            self._mark_steps(page.step)
        self._why.set_visible(page.explains)
        self._recall.set_visible(bool(self._progress.words) and page.allows_recall)
        if not self._question:
            self._fill_bar()

    def _mark_steps(self, current: str) -> None:
        reached = list(STEPS).index(current)
        for index, (step, (chip, number)) in enumerate(self._chips.items()):
            won = USER in (self._progress.played.get(game) for game in STEPS[step])
            done = index < reached
            chip.set_css_classes(["step"] + ["now"] * (index == reached) + ["done"] * (done and won))
            number.set_label(("✓" if won else "–") if done else str(index + 1))

    def _fill_bar(self) -> None:
        clear(self._bar)
        page = self._shown
        if page.leave:
            self._bar.append(bar_button(text(f"gui.leave.{page.leave}"), self.close, "stop"))
        self._bar.append(Gtk.Box(hexpand=True))
        self._bar.append(page.actions)
        self.set_default_widget(page.default)
        page.shown()

    def _ask(self, question: str, detail: str, *answers: Answer) -> None:
        """A question takes the place of the buttons: nothing covers the page, nothing else can be pressed."""
        def answer(act: Callable[[], None]) -> None:
            self._question = None
            act()

        clear(self._bar)
        explanation = label(detail)
        explanation.set_max_width_chars(-1)
        words = box(VERTICAL, label(question, "question"), explanation, spacing=1)
        words.set_hexpand(True)
        words.set_valign(Gtk.Align.CENTER)
        self._question = words
        self._bar.append(words)
        buttons = [bar_button(name, lambda act=act: answer(act), kind) for name, act, kind in answers]
        for item in buttons:
            self._bar.append(item)
        self.set_default_widget(None)
        buttons[0].grab_focus()

    def _cover(self, page: Page) -> None:
        """Another page above the current one, which stays as it is."""
        self._page.pause()
        page.leave, page.step = None, self._page.step
        page.on_done = lambda _: self._place(self._page)
        self._place(page)

    def _explain(self) -> None:
        self._cover(WhyPage(self._page.match, again=True))

    def _show_words_again(self) -> None:
        words = self._progress.words
        page = WordsPage(text("gui.words.seed-title"), lambda: words, len(words),
                         Note(text("gui.words.recall-note"), text("gui.words.private")), text("gui.words.back"), with_qr=True)
        page.default.set_sensitive(True)
        self._cover(page)

    # --- leaving -----------------------------------------------------------

    def _close_requested(self, _: object) -> bool:
        """The same answer to the button in the bar and to the X of the window (R-GUI-2)."""
        if self._leaving or not self._page.asks:
            GLib.source_remove(self._timer)
            self._runner.cancel()
            return False
        self._page.pause()
        saved = text("gui.leave.saved" if self._progress.saved else "gui.leave.unsaved")
        self._ask(text(f"gui.leave.{self._page.leave}-question"), saved,
                  (text("gui.leave.stay"), self._fill_bar, "quiet"), (text("gui.leave.erase"), self._leave, "stop"))
        return True

    def _leave(self) -> None:
        self._leaving = True
        self.close()
