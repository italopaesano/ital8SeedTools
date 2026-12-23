"""The only window: header, current page, state of the environment (R-GUI-1, R-AMB-2)."""

from collections.abc import Callable
from importlib.resources import files

from gi.repository import Gdk, Gio, GLib, Gtk

from .. import envcheck
from ..messages import text
from . import flows
from .flow import Path, Runner
from .page import ChoicePage, Page
from .widgets import HORIZONTAL, VERTICAL, box, button, caption, check, label, sentence
from .words import WordsPage

CHECK_SECONDS = 5
CONFIRM_SECONDS = 4


def load_style() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_string(files(__package__).joinpath("style.css").read_text("utf-8"))
    display = Gdk.Display.get_default()
    Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    # Selected text must not be pasted elsewhere with the middle button.
    Gtk.Settings.get_for_display(display).set_property("gtk-enable-primary-paste", False)


class EnvironmentPage(Page):
    """Result of the checks; each failure needs an explicit confirmation (R-AMB-2)."""

    can_cancel = False

    def __init__(self, checks: list[envcheck.Check]) -> None:
        super().__init__(text("gui.env.title"), text("gui.env.intro"))
        for item in checks:
            state = text(f"gui.env.{item.name}") if item.ok else text(f"env.{item.name}", detail=item.detail)
            self.add(label(sentence(state), "good" if item.ok else "warning"))
        proceed = self.next(self.finish)
        if envcheck.failed(checks):
            self.add(label(text("env.explanation"), "note"))
            accept = check(text("gui.accept"))
            accept.connect("toggled", lambda widget: proceed.set_sensitive(widget.get_active()))
            proceed.set_sensitive(False)
            self.add(accept)


class Window(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, single_path: Callable[[], Path] | None = None) -> None:
        super().__init__(application=application, title="Ital8SeedTools", default_width=1100, default_height=820)
        self.result: object = None
        self._single_path, self._runner = single_path, None
        self._words: list[str] | None = None
        self._page: Page | None = None
        self._checks: list[envcheck.Check] = []
        self._step = caption("", "step")
        self._recall = button(text("gui.recall"), self._show_words_again)
        self._cancel = button(text("gui.cancel"), self._cancel_pressed)
        self._armed = 0
        spacer = Gtk.Box(hexpand=True)
        header = box(HORIZONTAL, caption("Ital8SeedTools", "name"), self._step, spacer, self._recall, self._cancel,
                     spacing=20, classes=("header",))
        self._holder = Gtk.Box(halign=Gtk.Align.CENTER, width_request=900)
        self._scroll = Gtk.ScrolledWindow(child=self._holder, vexpand=True)
        self._footer = label("", "footer")
        self._footer.set_max_width_chars(-1)
        self.set_child(box(VERTICAL, header, self._scroll, self._footer, spacing=0))
        self._update_environment()
        GLib.timeout_add_seconds(CHECK_SECONDS, self._update_environment)
        self.connect("close-request", lambda _: self._stop() or False)
        self._run(self._welcome())

    # --- environment -------------------------------------------------------

    def _update_environment(self) -> bool:
        """Checked again during the session: a cable can be plugged in, or out, at any time."""
        previous, self._checks = self._checks, envcheck.run()
        if self._checks != previous and isinstance(self._page, EnvironmentPage):
            self._stop()
            self._run(self._welcome())
        failed = envcheck.failed(self._checks)
        if failed:
            details = " · ".join(text(f"gui.env.short.{item.name}") for item in failed)
            self._footer.set_label(text("gui.env.failed", details=details))
            self._footer.add_css_class("failed")
        else:
            self._footer.set_label(text("gui.env.passed"))
            self._footer.remove_css_class("failed")
        return True

    # --- paths -------------------------------------------------------------

    def _welcome(self) -> Path:
        yield EnvironmentPage(self._checks)

    def _home(self, problem: str = "") -> Path:
        page = ChoicePage(text("gui.home.title"), text("gui.home.intro"), [
            (key, text(f"gui.home.{key}"), text(f"gui.home.{key}-text")) for key in ("generate", "protect", "recover")])
        page.problem(problem)
        page.can_cancel = False
        return (yield page)

    def _run(self, path: Path) -> None:
        self._runner = Runner(path, self._show, self._ended)
        self._runner.start()

    def _ended(self, problem: str | None, result: object) -> None:
        self._remember(None)
        paths = {"generate": flows.generate, "protect": flows.protect_existing, "recover": flows.recover}
        if self._single_path:
            if problem or not isinstance(self._page, EnvironmentPage):
                self.result, self.problem = result, problem
                self.close()
            else:
                self._run(self._single_path())
        elif result in paths:
            self._run(paths[result](self._remember))
        elif result == "quit":
            self.close()
        elif result == "power-off":
            self._power_off()
        else:
            self._run(self._home(problem or ""))

    def _stop(self) -> None:
        if self._runner:
            self._runner.cancel()

    # --- header ------------------------------------------------------------

    def _show(self, page: Page) -> None:
        self._disarm()
        if self._page:
            self._holder.remove(self._page)
        self._page = page
        page.set_hexpand(True)
        self._holder.append(page)
        self._step.set_label(page.title)
        self._cancel.set_visible(page.can_cancel)
        self._recall.set_visible(bool(self._words) and page.allows_recall)
        self._scroll.get_vadjustment().set_value(0)
        self.set_default_widget(page.default)
        page.shown()

    def _remember(self, words: list[str] | None) -> None:
        """Words that can be shown again while the session is open (R-EST-1)."""
        self._words = words

    def _show_words_again(self) -> None:
        current = self._page
        overlay = WordsPage(text("gui.words.seed-title"), text("gui.words.recall-intro"), self._words,
                            text("gui.words.back"), with_qr=True)

        def back(_: object) -> None:
            self._holder.remove(overlay)
            self._holder.append(current)
            self._recall.set_visible(True)
            self._cancel.set_visible(True)
            current.shown()

        overlay.on_done = back
        self._holder.remove(current)
        self._holder.append(overlay)
        self._recall.set_visible(False)
        self._cancel.set_visible(False)

    def _cancel_pressed(self) -> None:
        """The first press asks, the second one within a few seconds cancels for good (D34)."""
        if self._armed:
            self._disarm()
            self._stop()
            self._ended(None, None) if not self._single_path else self.close()
        else:
            self._cancel.set_label(text("gui.cancel-confirm"))
            self._armed = GLib.timeout_add_seconds(CONFIRM_SECONDS, self._disarm)

    def _disarm(self) -> bool:
        if self._armed:
            GLib.source_remove(self._armed)
            self._armed = 0
        self._cancel.set_label(text("gui.cancel"))
        return False

    # --- end ---------------------------------------------------------------

    def _power_off(self) -> None:
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                          "PowerOff", GLib.Variant("(b)", (False,)), None, Gio.DBusCallFlags.NONE, 10_000, None)
        except GLib.Error:
            self._run(self._home(text("gui.finish.power-off-failed")))
