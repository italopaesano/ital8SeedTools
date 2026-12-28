"""The only window: header, page, bar with the buttons, state of the environment (R-GUI-1, R-AMB-2)."""

from collections.abc import Callable

from gi.repository import Gdk, GLib, Gtk

from ..base.messages import LANGUAGES, speak, text
from ..seed import sources
from ..seed.records import PRESSED, RELEASED
from ..system import envcheck, settings
from . import clipboard, flows, home
from .flow import Path, Progress, Runner
from .intro import Intro
from .journey import Strip
from .page import Page, modifiers
from .question import Answer, Question
from .themes import THEMES, css
from .widgets import HORIZONTAL, VERTICAL, bar_button, box, button, caption, clear, menu

CHECK_SECONDS = 5


class Window(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, single_path: Callable[[Progress], Path] | None = None) -> None:
        super().__init__(application=application, title="Ital8SeedTools", default_width=1010, default_height=700)
        self.set_size_request(820, 600)
        preferences, self._warnings = settings.load()
        speak(preferences.language)
        self.theme = THEMES[preferences.theme]
        self.problem: str | None = None
        self._single_path, self._runner = single_path, None
        self._progress = Progress()
        self._page: Page | None = None  # the one of the path
        self._shown: Page | None = None  # the same, or another one above it
        self._question: Question | None = None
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
        self.connect("realize", self._notice_what_changes)
        self._update_environment()
        self._timer = GLib.timeout_add_seconds(CHECK_SECONDS, self._update_environment)
        if single_path:
            self._start(single_path)
            self._check_environment(self._fill_bar, self._leave)
        else:
            self._run(self._home())

    def _notice_what_changes(self, _: object) -> None:
        """A button that appears under a mouse that does not move must work at the first click.

        GTK knows that it has to look again at what is under the mouse, but it waits for the next event: when that is the click,
        it comes too late, and only the second one works. Here it looks as soon as it has finished drawing.
        """
        drawn = False

        def painted(_: Gdk.FrameClock) -> None:
            nonlocal drawn
            drawn = True

        def look(clock: Gdk.FrameClock) -> None:
            nonlocal drawn
            if drawn:  # once for each drawing, or it would go on for ever
                drawn = False
                clock.request_phase(Gdk.FrameClockPhase.FLUSH_EVENTS)

        clock = self.get_surface().get_frame_clock()
        clock.connect("paint", painted)
        clock.connect("after-paint", look)
        # GTK 4.24 leaves open the rounds with nothing to draw, ours and its own at every move of the mouse; if the window then leaves
        # the screen and comes back, it complains on the terminal. Each round goes to its end, and there is nothing to complain about.
        clock.connect("flush-events", lambda clock: clock.request_phase(Gdk.FrameClockPhase.AFTER_PAINT))

    def _build(self) -> None:
        self._strip = Strip()
        self._why = button(text("gui.intro.ask"), self._explain, "round")
        looks = menu(text("gui.theme.title"), [(text(f"gui.theme.{name}"), lambda name=name: self._dress(name)) for name in THEMES])
        header = Gtk.HeaderBar(title_widget=self._strip)
        header.pack_start(caption("Ital8SeedTools", "name", shrinks=True))
        for widget in (looks, self._why):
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
        self._below = box(VERTICAL, self._holder, self._bar, spacing=0)
        self._layers = Gtk.Overlay(child=box(VERTICAL, self._below, self._environment, spacing=0))
        self.set_child(self._layers)

    def _dress(self, name: str) -> None:
        """The choice lasts until the program closes: the settings are never written (R-SET-1)."""
        self._look, self.theme = name, THEMES[name]
        # What GTK draws by itself, such as the dialog of the printers, must have the same background as the texts expect.
        scheme = Gtk.InterfaceColorScheme.DARK if self.theme.dark else Gtk.InterfaceColorScheme.LIGHT
        Gtk.Settings.get_for_display(self.get_display()).set_property("gtk-interface-color-scheme", scheme)
        self._style.load_from_string(css(self.theme))
        self._strip.theme = self.theme
        self._strip.queue_draw()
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
        if self._question:
            self._question.because(self._reason())
        return True

    def _reason(self) -> str:
        return self._failed() or text("gui.env.passed")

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
            explanation = text("gui.env.explanation")
            if any(item.name == sources.DENIED for item in self._checks):
                explanation += " " + text("gui.env.unlock")
            self._ask(text("gui.env.question"), explanation, self._reason(),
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
        elif result in LANGUAGES:
            self._speak(result)
        elif result == "print":  # nothing secret: any computer will do
            self._start(flows.print_again)
        else:
            self._progress = Progress()
            self._run(self._home(problem or ""))

    def _speak(self, language: str) -> None:
        """Everything that is written is made again; like the theme, it lasts until the program closes."""
        speak(language)
        self._build()
        self._dress(self._look)
        self._update_environment()
        self._run(self._home())

    # --- page and bar ------------------------------------------------------

    def _show(self, page: Page) -> None:
        self._page = page
        self._place(page)

    def _place(self, page: Page) -> None:
        """Shows a page of the path, or one that covers it for a while."""
        clear(self._holder)
        self._shown = page
        self._holder.append(page)
        self._strip.follow(self._progress.journey)
        self._why.set_visible(page.explains)
        if not self._question:
            self._fill_bar()

    def _fill_bar(self) -> None:
        clear(self._bar)
        page = self._shown
        if page.leave:
            self._bar.append(bar_button(text(f"gui.leave.{page.leave}"), self.close, "stop"))
        self._bar.append(Gtk.Box(hexpand=True))
        self._bar.append(page.actions)
        self.set_default_widget(page.default)
        page.shown()

    def _ask(self, question: str, detail: str, reason: str, *answers: Answer) -> None:
        """In the middle of the window: the page and its buttons fade, and answer neither to the mouse nor to the keyboard."""
        def answer(act: Callable[[], None]) -> None:
            self._layers.remove_overlay(self._question)
            self._question = None
            self._sleep(False)
            act()

        self._sleep(True)
        self._question = Question(question, detail, reason, [(name, lambda act=act: answer(act), kind) for name, act, kind in answers])
        self._layers.add_overlay(self._question)
        self.set_default_widget(None)
        self._question.focus()

    def _sleep(self, asleep: bool) -> None:
        self._below.set_can_focus(not asleep)
        self._why.set_sensitive(not asleep)
        self._below.set_css_classes(["asleep"] * asleep)

    def _explain(self) -> None:
        """The explanation covers the current page, which stays as it is."""
        self._page.pause()
        page = Intro(again=True)
        page.on_done = lambda _: self._place(self._page)
        self._place(page)

    # --- leaving -----------------------------------------------------------

    def _close_requested(self, _: object) -> bool:
        """The same answer to the button in the bar and to the X of the window (R-GUI-2)."""
        if self._leaving or not self._page.asks:
            GLib.source_remove(self._timer)
            self._runner.cancel()
            clipboard.take_back()
            return False
        if self._question:  # already asked
            self._question.alarm()
            return True
        self._page.pause()
        saved = text("gui.leave.saved" if self._progress.saved else "gui.leave.unsaved")
        self._ask(text(f"gui.leave.{self._page.leave}-question"), saved, "",
                  (text("gui.leave.stay"), self._fill_bar, "quiet"), (text("gui.leave.erase"), self._leave, "stop"))
        return True

    def _leave(self) -> None:
        self._leaving = True
        self.close()
