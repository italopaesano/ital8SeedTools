"""The page where the recipe becomes a sheet of paper: its style, its size, how it looks, the printer (R-RIC-6)."""

from collections.abc import Callable

from gi.repository import Gtk

from ..base.messages import text
from ..layers import recipe
from . import board
from .page import FormPage
from .paper import SHEETS, Paper, Sheet
from .treasure import MAP, STYLES, compose
from .widgets import HORIZONTAL, VERTICAL, box, button, caption, label, switch

SAVE, PDF = "save", "pdf"
PAPERS = {"a4": "iso_a4", "a5": "iso_a5", "a6": "iso_a6", "letter": "na_letter"}  # the names printers know


def when_there_is_a_printer(act: Callable[[], None]) -> None:
    """A real one: what GTK « prints » into a file is what the other button already does."""
    def look(printer: Gtk.Printer, *_: object) -> bool:
        if printer.is_virtual():
            return False
        act()
        return True  # one is enough

    Gtk.enumerate_printers(look, None, False)


class PaperPage(FormPage):
    """Finishes with what to save, or with nothing to go back to the first page. Printing leaves the page where it is.

    `alone` is a recipe saved on another day, with no secret around.
    """

    SMALL, WIDE = (300, 260), (640, 0)  # of the preview

    def __init__(self, value: recipe.Recipe, alone: bool = False, style: str = MAP, sheet: str = "a4", said: str = "") -> None:
        super().__init__(text("gui.treasure.title"))
        self._value, self.style, self.sheet, self._number = value, style, sheet, 0
        if alone:
            self.leave, self.asks = "quit", False
        self._preview = Gtk.DrawingArea(vexpand=True)
        self._preview.set_draw_func(self._draw)
        self._preview.set_cursor_from_name("zoom-in")
        touch = Gtk.GestureClick()
        touch.connect("released", lambda *_: self._look_closer(self._choices.get_visible()))
        self._preview.add_controller(touch)
        self._count = caption("", "note")
        self._turning = box(HORIZONTAL, button("‹", lambda: self._turn(-1), "small"), self._count, button("›", lambda: self._turn(1), "small"), spacing=10)
        self._turning.set_halign(Gtk.Align.CENTER)
        self._details, self._said = caption("", "note"), label("", "good")
        self._printers = label(text("gui.treasure.no-printer"), "note")
        self._intro = label(text("gui.treasure.intro"), "intro")
        choices = box(VERTICAL, self._intro, self._said, spacing=9)
        first = None
        for name in STYLES:
            words = box(VERTICAL, caption(text(f"gui.treasure.{name}"), "strong"), caption(text(f"gui.treasure.{name}-text"), "note"), spacing=0)
            choice = Gtk.CheckButton(child=words, active=name == style, group=first)
            first = first or choice
            choice.connect("toggled", lambda widget, name=name: self._choose(style=name) if widget.get_active() else None)
            choices.append(choice)
        sheets = switch([text(f"gui.treasure.sheet.{name}") for name in SHEETS], list(SHEETS).index(sheet), lambda index: self._choose(sheet=list(SHEETS)[index]))
        choices.append(box(HORIZONTAL, sheets, self._details, spacing=12))
        choices.append(self._printers)
        choices.set_hexpand(True)
        self._choices = choices
        self._closer = caption(text("gui.treasure.closer"), "note")
        self._closer.set_halign(Gtk.Align.CENTER)
        whole = box(VERTICAL, self._preview, self._turning, self._closer, spacing=6)
        self.add(box(HORIZONTAL, whole, choices, spacing=26))

        if alone:
            self.action(text("gui.home.back"), self.finish)
        self._print = self.action(text("gui.treasure.print"), self._ask_the_printer)
        self._print.set_visible(False)
        if alone:
            self.next(lambda: self.finish(PDF), text("gui.treasure.save-pdf"))
        else:
            self.action(text("gui.treasure.only-pdf"), lambda: self.finish(PDF))
            self.default = self.action(text("gui.treasure.save"), lambda: self.finish(SAVE), "main", text("gui.treasure.two-files"))
        self._choose()
        self._say(said)

    def _say(self, value: str) -> None:
        """What has just been done takes the place of the introduction."""
        self._said.set_label(value)
        self._said.set_visible(bool(value))
        self._intro.set_visible(not value)

    # --- the sheet ------------------------------------------------------------

    def _choose(self, style: str = "", sheet: str = "") -> None:
        self.style, self.sheet = style or self.style, sheet or self.sheet
        self.paper = compose(self._value, self.style, SHEETS[self.sheet])
        self._details.set_label(text(f"gui.treasure.size.{self.sheet}"))
        self._turning.set_visible(len(self.paper) > 1)
        self._closer.set_visible(len(self.paper) == 1)
        self._number = 0
        self._look_closer(False)
        self._turn(0)

    def _look_closer(self, closer: bool) -> None:
        """A touch makes the sheet as wide as the page, to read it; another one brings it back."""
        self._choices.set_visible(not closer)
        self._preview.set_hexpand(closer)
        width, height = self.WIDE if closer else self.SMALL
        self._preview.set_size_request(width, round(width * self.paper.sheet.height / self.paper.sheet.width) if closer else height)
        self._preview.set_cursor_from_name("zoom-out" if closer else "zoom-in")
        self._closer.set_label(text("gui.treasure.farther" if closer else "gui.treasure.closer"))

    def _turn(self, step: int) -> None:
        self._number = min(max(self._number + step, 0), len(self.paper) - 1)
        self._count.set_label(text("gui.treasure.page", number=self._number + 1, count=len(self.paper)))
        self._preview.queue_draw()

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        """What will be printed, on a white sheet even when the theme is dark."""
        sheet = self.paper.sheet
        scale = min((width - 12) / sheet.width, (height - 12) / sheet.height)
        w, h = sheet.width * scale, sheet.height * scale
        c.translate((width - w) / 2, (height - h) / 2)
        for spread, strength in ((6, 0.10), (3, 0.14)):
            board.rounded(c, -spread / 2, spread / 2, w + spread, h + spread / 2, 3)
            board.fill(c, (0, 0, 0), strength)
        c.rectangle(0, 0, w, h)
        board.ink(c, "#ffffff")
        c.fill_preserve()
        c.clip()
        c.scale(scale, scale)
        self.paper.draw(c, self._number)

    # --- the printer ----------------------------------------------------------

    def shown(self) -> None:
        super().shown()
        when_there_is_a_printer(self._found_a_printer)

    def _found_a_printer(self) -> None:
        self._print.set_visible(True)
        self._printers.set_label(text("gui.treasure.printer"))

    def _ask_the_printer(self) -> None:
        """The dialog of GTK chooses printer and paper; the sheet is composed again for that paper (R-RIC-8)."""
        setup = Gtk.PageSetup()
        setup.set_paper_size(Gtk.PaperSize.new(PAPERS[self.sheet]))
        operation = Gtk.PrintOperation(job_name=text("gui.treasure.job"), default_page_setup=setup, use_full_page=True, unit=Gtk.Unit.POINTS,
                                       embed_page_setup=True, allow_async=True)
        pages: list[Paper] = []

        def begin(operation: Gtk.PrintOperation, context: Gtk.PrintContext) -> None:
            pages.append(compose(self._value, self.style, Sheet(context.get_width(), context.get_height())))
            operation.set_n_pages(len(pages[-1]))

        operation.connect("begin-print", begin)
        operation.connect("draw-page", lambda _, context, number: pages[-1].draw(context.get_cairo_context(), number))
        operation.connect("done", self._printed)
        operation.run(Gtk.PrintOperationAction.PRINT_DIALOG, self.get_root())
        for window in Gtk.Window.list_toplevels():  # its preview would start another program, and there is one here already
            if isinstance(window, Gtk.PrintUnixDialog):
                window.set_manual_capabilities(window.get_manual_capabilities() & ~Gtk.PrintCapabilities.PREVIEW)

    def _printed(self, operation: Gtk.PrintOperation, result: Gtk.PrintOperationResult) -> None:
        self.problem(text("gui.treasure.not-printed") if result == Gtk.PrintOperationResult.ERROR else "")
        self._say(text("gui.treasure.printed") if result == Gtk.PrintOperationResult.APPLY else "")
