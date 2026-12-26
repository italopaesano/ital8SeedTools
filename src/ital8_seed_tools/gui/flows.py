"""The paths of the interface, each readable from top to bottom (§9)."""

import os
from collections.abc import Callable, Generator
from dataclasses import dataclass, field

from ..base.errors import I8stError, UsageError
from ..base.messages import text
from ..layers import archive, chain, cover, detect, fingerprint, opening, recipe, seedfile, stego
from ..layers.archive import Entry
from ..layers.chain import Builder, Container, Inner
from ..seed import assurance, extract, password
from ..seed.generation import COMPUTER, SKIPPED, USER, Generation
from ..system import outfile, settings
from . import removable
from .crossroads import Crossroads
from .dice import DicePage
from .files import OVERWRITE, LookPage, OpenPage, SavePage, TakenPage
from .flow import Background, Path, Progress
from .gallery import human_size
from .games import KeysPage, Match
from .ground import CRYPT, FILE, HATCH, WALL, Site
from .hideout import Back, Design, Dig, GroundMap, ReturnMap
from .intro import Intro
from .page import ChoicePage, ConfirmPage, FormPage, Page
from .printing import PDF, PaperPage
from .protection import (COPY, NEW, OLD, BuriedPage, ContainerPage, DoorPage, FinishPage, KindPage, NewPasswordPage, OwnPasswordPage,
                         RecipePage)
from .sea import CHEST, DICE, KEYS, MACHINE, SeaMap, Trip
from .words import CheckPage, EnterWordsPage, Note, RetypePage, SecretPage, SeedPage

Step = Generator[object, object, object]
ROOMS = {detect.SEVEN_ZIP: HATCH, detect.ZIP: HATCH, detect.PNG: WALL, detect.ENVELOPE: CRYPT}


@dataclass(frozen=True)
class Hidden:
    """All that the program still knows after hiding something: where the two files are."""

    backup: str
    recipe: str
    notes: list[str] = field(default_factory=list)

    @property
    def rows(self) -> list[tuple[str, str]]:
        """What has been written, file by file, with its real name: it may not be the one that was proposed."""
        return [(text("gui.finish.backup"), self.backup), (text("gui.finish.recipe"), self.recipe), (text("gui.finish.sheet"), sheet_of(self.recipe))]


def finish(rows: list[tuple[str, str]], notes: list[str]) -> FinishPage:
    removable.unmount_own()
    return FinishPage(rows, notes)


def first(page: Page) -> Page:
    """Nothing has been done yet: from here one can go back, or leave, without being asked anything."""
    page.leave, page.asks = "quit", False
    back = page.action(text("gui.home.back"), page.finish)
    page.actions.reorder_child_after(back, None)
    return page


def read_file(path: str) -> bytes:
    with open(path, "rb") as file:
        data = file.read(archive.MAX_CONTENT + 1)
    archive.check_size(data)
    return data


def read_recipe(path: str) -> recipe.Recipe:
    return recipe.parse(read_file(path))


# --- a new seed --------------------------------------------------------------------------

def generate(progress: Progress) -> Path:
    """By sea to make the key; then, at the crossroads, either it ends there or the key is hidden."""
    session = yield from sail(progress)
    trip = progress.journey
    try:
        hidden, rows = yield from crossroads(progress, session)
    finally:
        session.wipe()
        trip.forget()
    if hidden:
        return (yield from after_hiding(progress, hidden, NEW))
    return (yield finish(rows, [text("gui.finish.on-paper")]))


def sail(progress: Progress) -> Step:
    """The first journey: the computer draws, then its chip at a click, then keyboard and dice, if wanted. Shared with `i8st-gen`."""
    yield Intro()
    reading = text("gui.reading")
    session = yield Background(Generation, reading)
    try:
        trip = progress.journey = Trip(bool(session.chip))
        road = yield SeaMap(trip, MACHINE)
        yield Background(session.add_chip, reading)
        if trip.chip:
            trip.meet_chip(bool(session.chip))
            road = yield SeaMap(trip, KEYS)
        if road == "go":
            trip.current = KEYS
            keys = yield KeysPage(trip)
            yield Background(lambda: session.add_keys(*keys), reading)
        else:
            session.add_keys()
        trip.finish(KEYS, session.played["keys"])
        if road == "go" and (yield SeaMap(trip, DICE)) == "go":
            yield from throw_dice(session, trip)
            yield SeaMap(trip, CHEST)
        else:
            yield Background(session.add_dice, reading)
            trip.finish(DICE, SKIPPED)
        trip.place = trip.current = CHEST
    except BaseException:
        session.wipe()
        raise
    return session


def throw_dice(session: Generation, trip: Trip) -> Step:
    trip.current = DICE
    dice = yield DicePage(trip)
    yield Background(lambda: session.add_dice(*dice), text("gui.reading"))
    by = session.played["dice"], session.played["virtual-dice"]
    trip.finish(DICE, USER if USER in by else COMPUTER if COMPUTER in by else SKIPPED)


def crossroads(progress: Progress, session: Generation) -> Step:
    """Nothing is final until a file has been written. Returns what was hidden, or the rows for the last page."""
    trip, count = progress.journey, max(extract.WORD_COUNTS)
    while True:
        progress.journey, trip.current = trip, CHEST
        page = Crossroads(session, trip, count)
        road = yield page
        count = page.count
        if road == "dice":
            yield from throw_dice(session, trip)
        elif road == "stay":
            seed = session.words(count)
            note = Note(text("gui.words.mine-note"), text("gui.words.mine-detail"))
            answer, seen = yield from show_seed(text("gui.words.title"), seed, note, can_go_back=True)
            trip.seen |= seen
            if answer != "back":
                return None, [(text("gui.finish.fingerprint"), fingerprint.of_words(seed))]
        elif hidden := (yield from hide(progress, lambda: Entry(seedfile.NAME, seedfile.build(session.words(count))), session)):
            return hidden, []


def show_seed(title: str, seed: list[str], note: Note, can_go_back: bool = False, damaged: bool = False) -> Step:
    """The words, and the check of the copy if wanted; tells whether they have been looked at (R-EST-2, R-EST-3)."""
    seen, outcome = False, None
    while True:
        page = SeedPage(title, seed, note, can_go_back, damaged, seen, outcome)
        answer = yield page
        seen, outcome = page.seen, None
        if not isinstance(answer, int):
            return answer, seen
        wrong = yield CheckPage(seed, answer)
        if wrong is not None:
            outcome = check_outcome(wrong)


def check_outcome(wrong: list[int]) -> Note:
    if not wrong:
        return Note(text("gui.check.right"), text("gui.check.right-detail"), "good")
    numbers = ", ".join(str(position + 1) for position in wrong)
    return Note(text("gui.check.wrong" if len(wrong) == 1 else "gui.check.many-wrong", numbers=numbers), text("gui.check.wrong-detail"), "stop")


def length_page(session: Generation) -> ChoicePage:
    """For `i8st-gen`, that passes the words to another command without showing them."""
    return ChoicePage(text("gui.length.title"), text("gui.length.intro"), [
        (str(count), text(f"gui.lanes.{count}"), f"{text(f'gui.length.{count}')} {session.trust(count).explain()[0]}")
        for count in sorted(extract.WORD_COUNTS, reverse=True)])


# --- hiding ----------------------------------------------------------------------------------

def protect_existing(progress: Progress) -> Path:
    kind = yield first(ChoicePage(text("gui.content.title"), "", [
        ("words", text("gui.content.words"), text("gui.content.words-text")),
        ("file", text("gui.content.file"), text("gui.content.file-text"))]))
    if kind is None:
        return None
    if kind == "words":
        entry = Entry(seedfile.NAME, seedfile.build((yield EnterWordsPage())))
    else:
        entry = yield OpenPage(text("gui.content.choose"), "", existing_entry)
    made: dict[str, str] = {}
    while not (hidden := (yield from hide(progress, lambda: entry, None, made))):
        pass  # there is no crossroads: from half way one goes back to the plan
    entry = None  # what was protected has nothing more to do here (R-AMB-5)
    return (yield from after_hiding(progress, hidden, COPY))


def existing_entry(path: str) -> Entry:
    """A file to protect. A valid seed is always stored as `seed.json`."""
    content = read_file(path)
    try:
        seedfile.parse(content)
        return Entry(seedfile.NAME, content)
    except I8stError:
        name = archive.check_name(os.path.basename(path))
        if name == seedfile.NAME:
            raise UsageError("reserved-name", name=name) from None
        return Entry(name, content)


def hide(progress: Progress, content: Callable[[], Entry], session: Generation | None, made: dict[str, str] | None = None) -> Step:
    """The second journey, from the bottom up: all the doors are there, until one takes them away (R-GUI-12).

    Returns nothing to go back to the crossroads, or to a new plan if there was none. `made` keeps the passwords that,
    in the meantime, may already be on paper.
    """
    made = {} if made is None else made
    dig = progress.journey = Dig()
    while True:
        if not (yield Design(dig, session is not None)):
            return None
        if not dig.site.bare or not (yield without_crypt()):
            break
        dig.plan(Site({CRYPT, *dig.site.rooms}))
    builder, notes, backup, drawn = Builder(content()), [], "", ""
    if dig.site.bare:
        yield Background(builder.carry, text("gui.carrying"))
        notes.append(text("gui.finish.bare"))
    for stage in dig.site.order:
        if (yield GroundMap(dig, stage, session is not None)) == "back":
            return None
        dig.current = dig.site.index(stage)
        if stage == CRYPT:
            dig.kind = yield from close_crypt(builder, session, made)
        elif stage == WALL:
            while not (yield from paint_wall(builder, notes, dig.site.bare)):  # without an image, the map again
                dig.place = dig.site.index(WALL) - 1
                if (yield GroundMap(dig, WALL, session is not None)) == "back":
                    return None
                dig.current = dig.site.index(WALL)
        elif stage == HATCH:
            yield from close_hatch(builder, dig.site.bare)
        elif stage == FILE:
            backup = yield from save(text("gui.save.backup-title"), text("gui.save.backup-intro"), suggested_name(builder.data, text("gui.names.backup")),
                                     lambda path: {path: builder.data})
            progress.saved = True
            builder.name_outermost(os.path.basename(backup))
            made.clear()  # nobody can go back any more: what could give the passwords again is not needed
            if session:
                session.wipe()
        else:
            drawn = yield from draw_map(builder, backup)
        dig.finish(dig.current)
    if dig.site.image_alone:
        notes.append(text("gui.finish.image-alone"))
    return Hidden(backup, drawn, notes)


def without_crypt() -> ConfirmPage:
    """Allowed, but never by distraction: the main button puts it back (D64)."""
    return ConfirmPage(text("gui.bare.title"), [text("gui.bare.risk"), text("gui.bare.advice")], text("gui.bare.back"), text("gui.bare.go"))


def close_crypt(builder: Builder, session: Generation | None, known: dict[str, str]) -> Step:
    """The only door that really protects. Returns the kind of its password."""
    made, problem = {}, ""
    while True:
        page = KindPage(offer_dice=session is None, problem=problem)
        kind = yield page
        if kind not in made:  # after a failure it is the same one: it may already be on paper
            made[kind] = yield from new_secret(kind, session, page.dice, known)
        inner = Inner(made[kind], *page.strength, kind)
        try:
            yield Background(lambda: builder.add_inner(inner), text("gui.encrypting"))
            return kind
        except I8stError as error:  # usually too little memory: a lighter choice is one page away
            problem = str(error)


def new_secret(kind: str, session: Generation | None, with_dice: bool, known: dict[str, str]) -> Step:
    """Made by the program, and shown until it is on paper; or chosen by the user (R-PWD-1, R-PWD-4).

    Whoever has gone back to the plan finds the same one, unless dice are asked for.
    """
    if kind == password.OWN:
        return (yield OwnPasswordPage())
    if session:
        secret = session.inner_password(kind)
    elif kind in known and not with_dice:
        secret = known[kind]
    else:
        match = Match()
        if with_dice:
            yield DicePage(match, enough=assurance.ENOUGH_ROLLS[password.WORD_COUNT])
        secret = (yield Background(lambda: password.generate(kind, match.real), text("gui.reading"))).value
        match.forget()
        known[kind] = secret
    seen, outcome = False, None
    while (yield SecretPage(kind, secret, seen, outcome)) == "check":
        seen, typed = True, (yield RetypePage())
        if typed is None:
            outcome = None
        elif secret in password.readings(typed):
            outcome = Note(text("gui.retype.right"), text("gui.retype.right-detail"), "good")
        else:
            outcome = Note(text("gui.retype.wrong"), text("gui.retype.wrong-detail"), "stop")
    return secret


def paint_wall(builder: Builder, notes: list[str], bare: bool) -> Step:
    """Without the crypt the passwords of the other doors are all there is: the program says so when it asks for them.

    Returns whether it has been done: who has no image can go back.
    """
    preferences, warnings = settings.load()
    try:
        needed = stego.min_pixels(len(builder.data), preferences.min_pixels)
    except UsageError as error:
        return (yield from no_wall(error))

    def what_it_is(path: str) -> str:
        width, height = cover.look(read_file(path), needed)
        return text("gui.cover.good", width=width, height=height)

    canvas, problem, folder = None, "", None
    while canvas is None:
        path = yield LookPage(text("gui.cover.title"), text("gui.cover.intro", pixels=f"{needed:,}".replace(",", text("gui.thousands"))), what_it_is, problem, folder, text("gui.intro.back"))
        if path is None:
            return False
        folder = os.path.dirname(path)
        try:  # only now it is really decoded: a large photograph takes a moment
            canvas = yield Background(lambda: stego.prepare(read_file(path), len(builder.data)), text("gui.cover.preparing"))
        except (I8stError, OSError) as error:
            problem = str(error) if isinstance(error, I8stError) else text("gui.files.unreadable", reason=error.strerror)
    chosen = yield from another_password(builder, text("gui.cover.password-title"), text("gui.cover.password-bare" if bare else "gui.cover.password-intro"))
    try:
        yield Background(lambda: builder.add_hiding(canvas, chosen), text("gui.hiding"))
    except I8stError as error:  # usually too little memory
        return (yield from no_wall(error))
    notes += [*warnings, text("cli.cover-copy")]
    return True


def no_wall(error: I8stError) -> Step:
    """What is being hidden is still there: one goes back to the map, and from there to the plan."""
    page = FormPage(text("gui.cover.impossible"), text("gui.cover.go-back"), str(error))
    page.next(lambda: page.finish(None), text("gui.intro.back"))
    yield page
    return False


def another_password(builder: Builder, title: str, intro: str) -> Step:
    """If it is the one of a door that is already closed the program says so, without having kept that one (R-PWD-6)."""
    while True:
        chosen = yield NewPasswordPage(title, intro)
        opened = yield Background(lambda: opening.opened_by(chosen, builder.doors), text("gui.same-password.checking"))
        if not opened:
            return chosen
        risk = [text(f"gui.same-password.{kind}") for kind in opened]
        if not (yield ConfirmPage(text("gui.same-password.title"), [*risk, text("gui.same-password.how")], text("gui.same-password.change"), text("gui.same-password.keep"))):
            return chosen
        chosen = ""


def close_hatch(builder: Builder, bare: bool) -> Step:
    kind, name = yield ContainerPage(suggested_name(builder.data, text("gui.names.content")))
    chosen = yield from another_password(builder, text("gui.container.password-title"), text("gui.container.password-bare" if bare else "gui.container.password-intro"))
    yield Background(lambda: builder.add_container(Container(kind, name, chosen)), text("gui.packing"))


def suggested_name(data: bytes, stem: str) -> str:
    extension = {detect.SEVEN_ZIP: ".7z", detect.ZIP: ".zip", detect.OPEN_ZIP: ".zip", detect.PNG: ".png", detect.ENVELOPE: ".i8st"}
    stem = text("gui.names.image") if detect.layer_of(data) == detect.PNG else stem
    return stem + extension.get(detect.layer_of(data), "")


def draw_map(builder: Builder, backup: str) -> Step:
    """The recipe, for the program and for people, on another device if possible (R-RIC-1)."""
    is_seed = builder.entry.name == seedfile.NAME
    with_fingerprint, location = yield RecipePage(is_seed)
    known = seedfile.parse(builder.entry.content).fingerprint if is_seed and with_fingerprint else None
    return (yield from put_on_paper(recipe.Recipe(builder.layers, fingerprint=known, location=location), backup))


def put_on_paper(value: recipe.Recipe, backup: str | None = None) -> Step:
    """The sheet can be printed, or saved, in as many ways as one likes (R-RIC-6–8). Returns where the recipe is.

    Without a `backup` the recipe is already on a device: there is only the sheet to make.
    """
    page, name = PaperPage(value, alone=backup is None), text("gui.names.recipe")
    while (what := (yield page)) is not None:
        pdf = page.paper.pdf(text("gui.paper.title"), value.created)
        if what == PDF:
            wanted = f"{name}-{text(f'gui.treasure.file-name.{page.style}')}-{page.sheet}.pdf"
            path = yield from save(text("gui.save.pdf-title"), text("gui.save.pdf-intro"), wanted, lambda path: {path: pdf}, backup, can_go_back=True)
        else:
            path = yield from save(text("gui.save.recipe-title"), text("gui.save.recipe-intro"), name + ".md", lambda path: both(path, value, pdf), backup,
                                   can_go_back=True)
            if path:
                return path
        page = PaperPage(value, backup is None, page.style, page.sheet, text("gui.treasure.saved", path=path) if path else "")


def both(path: str, value: recipe.Recipe, pdf: bytes) -> dict[str, bytes]:
    """The recipe for the program, and beside it the sheet for people (R-RIC-7)."""
    if path.lower().endswith(".pdf"):
        raise UsageError("recipe-name")
    return {path: value.to_markdown(), sheet_of(path): pdf}


def sheet_of(path: str) -> str:
    """Where the page to print is: beside the recipe, with the same name."""
    return os.path.splitext(path)[0] + ".pdf"


def print_again(progress: Progress) -> Path:
    """A recipe saved on another day becomes a sheet of paper: nothing here is secret (R-RIC-9)."""
    value = yield first(OpenPage(text("gui.treasure.choose"), text("gui.treasure.choose-intro"), read_recipe))
    try:
        if value:
            yield from put_on_paper(value)
    finally:
        removable.unmount_own()


def save(title: str, intro: str, name: str, contents: Callable[[str], dict[str, bytes]], other: str | None = None, problem: str = "",
         can_go_back: bool = False) -> Step:
    """Ask where, and what to do if the name is taken; warn about unsafe places, write and read back (R-PROVA-2).

    `contents` gives the files that go with a path. Returns the path, or nothing if one goes back.
    """
    folder, ending = None, os.path.splitext(name)[1]
    while True:
        path = yield SavePage(title, intro, name, problem, folder, can_go_back)
        if path is None:
            return None
        if not os.path.splitext(path)[1]:  # or nobody would know, one day, what this file is
            path += ending
        (folder, name), problem, overwrite = os.path.split(path), "", False
        try:
            files = contents(path)
            if other in files:
                raise UsageError("just-saved", path=other)
        except I8stError as error:
            problem = str(error)
            continue
        if taken := [file for file in files if os.path.lexists(file)]:
            free = outfile.free_name(folder, name, contents)
            answer = yield TakenPage(taken, free)
            if answer is None:
                continue
            overwrite = answer == OVERWRITE
            if not overwrite:
                path = os.path.join(folder, free)
                files = contents(path)
        warnings = []
        if outfile.is_volatile(path):
            warnings.append(text("gui.save.volatile"))
        if other and outfile.same_device(path, other):
            warnings.append(text("gui.save.same-device"))
        if warnings and not (yield ConfirmPage(text("gui.save.warning"), warnings, text("gui.save.anyway"), text("gui.save.change"))):
            continue
        try:
            yield Background(lambda: outfile.create_together(files, overwrite), text("gui.save.writing"))
            return path
        except I8stError as error:
            problem = str(error)


# --- coming back ---------------------------------------------------------------------------------

def after_hiding(progress: Progress, hidden: Hidden, losing: str) -> Path:
    """Nothing secret is left in the program: the way back is also the test of the hideout (R-PROVA-1)."""
    rows, notes = [], hidden.notes
    if (yield BuriedPage(hidden.rows)) == "now":
        data = yield from read_again(hidden.backup, read_file, text("gui.recover.title"), text("gui.recover.intro"))
        known = yield from read_again(hidden.recipe, read_recipe, text("gui.recover.recipe-title"), text("gui.recover.recipe-intro"))
        rows = yield from come_back(progress, data, known, losing)
        if rows is None:
            return None  # the paper was wrong: from the first page again
    else:
        notes = [*notes, text("gui.finish.not-tried")]
    return (yield finish([*rows, *hidden.rows], notes))


def read_again(path: str, read: Callable[[str], object], title: str, intro: str) -> Step:
    """From the device, not from memory: otherwise the way back would prove nothing."""
    try:
        return read(path)
    except (I8stError, OSError) as error:
        return (yield OpenPage(title, intro, read, problem=str(error) if isinstance(error, I8stError) else text("gui.files.unreadable", reason=error.strerror)))


def recover(progress: Progress) -> Path:
    data = yield first(OpenPage(text("gui.recover.title"), text("gui.recover.intro"), read_file))
    if data is None:
        return None
    known = yield OpenPage(text("gui.recover.recipe-title"), text("gui.recover.recipe-intro"), read_recipe, skip=text("gui.recover.no-recipe"))
    return (yield finish((yield from come_back(progress, data, known, OLD)), []))


def come_back(progress: Progress, data: bytes, known: recipe.Recipe | None, losing: str) -> Step:
    """Every door, then the treasure. Returns the rows for the last page, or nothing to start again."""
    doors = {chain.RECIPE_TYPE[kind]: room for kind, room in ROOMS.items()}
    rooms = [doors[item["type"]] for item in known.layers if item["type"] in doors] if known else None
    secret = next((item.get("password", "") for item in known.layers if item["type"] == recipe.ENVELOPE), "") if known else ""
    secret = secret if secret in password.KINDS else ""
    # An unusual chain, made with the commands, has no map: its doors are opened all the same.
    back = progress.journey = Back(rooms, secret) if rooms is None or Back.can_draw(rooms) else None
    opened = yield from open_doors(progress, data, known, back, losing, secret)
    if opened is None:
        return None
    back = progress.journey
    if back and back.rooms and back.opened == {*back.rooms}:  # nobody stopped in front of a closed door
        back.complete = True
        yield ReturnMap(back, len(back.rooms) + 1)
        back.current = len(back.rooms) + 1
    return (yield from take_treasure(progress, opened, bool(known)))


def open_doors(progress: Progress, data: bytes, known: recipe.Recipe | None, back: Back | None, losing: str, secret: str) -> Step:
    """One layer at a time, from the outside in (R-REC-1). Returns what was found, or nothing to start again."""
    layers = opening.steps(data, known)

    def advance(answer: str | None) -> opening.Question | opening.Opened:
        try:
            return layers.send(answer)
        except StopIteration as end:
            return end.value

    number, outcome = 0, (yield Background(lambda: advance(None), text("gui.opening")))
    while isinstance(outcome, opening.Question):
        room, answer, wanted = ROOMS[outcome.kind], None, True
        if outcome.error is None:  # another door
            if outcome.kind == detect.PNG and not known:  # nothing in an image tells that it hides something
                wanted = yield ConfirmPage(text("gui.open.image-title"), [text("gui.open.image-text")], text("gui.open.image-yes"), text("gui.open.image-no"))
            if wanted:
                number += 1
                if back and not back.known:
                    if Back.can_draw([*back.rooms, room]):
                        back.discover(room)
                    else:
                        back = progress.journey = None
                if back:
                    yield ReturnMap(back, number)
                    back.current = number
        if wanted:
            answer = yield DoorPage(room, outcome.kind, str(outcome.error or ""), losing, secret)
            if answer is None and losing != OLD:
                return None
        outcome = yield Background(lambda: advance(answer), text("gui.opening"))
        if back and answer and not (isinstance(outcome, opening.Question) and outcome.error):
            back.finish(number)
    return outcome


def take_treasure(progress: Progress, opened: opening.Opened, with_map: bool) -> Step:
    """The words of a seed, or a file to save. Returns the rows for the last page."""
    if opened.seed:
        note = Note(text("gui.words.found-note"), text("gui.words.found-detail" if with_map else "gui.words.found-dark"), "good")
        if opened.problem:
            note = Note(text("gui.words.damaged-note", problem=str(opened.problem)), text("gui.words.damaged-detail"), "stop")
        yield from show_seed(text("gui.words.found"), opened.seed.words, note, damaged=bool(opened.problem))
        return [(text("gui.finish.fingerprint"), opened.seed.fingerprint), (text("gui.finish.created"), opened.seed.created)]
    path = yield from save(text("gui.save.file-title"), text("gui.save.file-intro", size=human_size(len(opened.content))), safe_name(opened.name),
                           lambda path: {path: opened.content}, problem=str(opened.problem or ""))
    progress.saved = True
    return [(text("gui.finish.file"), path)]


def safe_name(name: str | None) -> str:
    """The name in the archive is only a suggestion (R-REC-5)."""
    try:
        return archive.check_name(os.path.basename((name or "").replace("\\", "/")))
    except I8stError:
        return text("gui.names.recovered")
