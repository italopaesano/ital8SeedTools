"""The three paths of the interface, each readable from top to bottom (§9)."""

import os
from collections.abc import Generator

from .. import (archive, assurance, chain, detect, extract, generation, outfile, password, png, recipe,
                seedfile, settings, stego)
from ..archive import Entry
from ..chain import Builder, Container, Hiding, Inner
from ..errors import CorruptError, I8stError, UsageError
from ..messages import text
from . import removable
from .dice import DicePage
from .files import OpenPage, SavePage, human_size
from .flow import Background, Path, Progress
from .games import GridPage, KeysPage, Match, WhyPage
from .page import ChoicePage, ConfirmPage
from .protection import (FULL, INNER, SHOW_AGAIN, SKIP, ContainerPage, FinishPage, LayerPasswordPage,
                         NewPasswordPage, OptionsPage, RecipePage, RecoveryTestPage)
from .words import CheckPage, EnterWordsPage, Note, SeedPage, WordsPage

Step = Generator[object, object, object]


def finish(rows: list[tuple[str, str]], notes: list[str]) -> FinishPage:
    removable.unmount_own()
    return FinishPage(rows, notes)


def read_file(path: str) -> bytes:
    with open(path, "rb") as file:
        data = file.read(archive.MAX_CONTENT + 1)
    archive.check_size(data)
    return data


def generate(progress: Progress) -> Path:
    """The games, the words, then an encrypted backup if wanted."""
    match = Match()
    session = yield from games(progress, match)
    notes: list[str] = []
    try:
        words = yield from choose_words(session, match)
        progress.words = words
        entry = Entry(seedfile.NAME, seedfile.build(words))
        rows = [(text("gui.finish.fingerprint"), seedfile.parse(entry.content).fingerprint)]
        rows += yield from protect(entry, session.password_words(), notes, progress)
    finally:
        session.wipe()
        progress.words = None
    return (yield finish(rows, notes))


def games(progress: Progress, match: Match) -> Step:
    """Three games alternated with three generators; each can be skipped. Shared with `i8st-gen`."""
    session = generation.Generation()
    progress.played = session.played
    reading = text("gui.reading")
    try:
        if (yield WhyPage(match)) == "skip":
            session.add_keys()
            session.add_grid(generation.new_grid())
            yield Background(session.add_dice, reading)
        else:
            keys = yield KeysPage(match)
            yield Background(lambda: session.add_keys(*keys), reading)
            grid = yield GridPage(match)
            yield Background(lambda: session.add_grid(*grid), reading)
            yield from throw_dice(session, match)
    except BaseException:
        session.wipe()
        raise
    return session


def throw_dice(session: generation.Generation, match: Match) -> Step:
    dice = yield DicePage(match)
    yield Background(lambda: session.add_dice(*dice), text("gui.reading"))


def choose_words(session: generation.Generation, match: Match) -> Step:
    """12 or 24 words; until they have been seen, more dice can still change them (R-GEN-1, R-F3-3)."""
    count, outcome = min(extract.WORD_COUNTS), None
    while True:
        page = SeedPage(session, count, outcome)
        answer = yield page
        count, outcome = page.count, None
        if answer is None:
            return session.words(count)
        if answer == "dice":
            session.back_to_dice()
            yield from throw_dice(session, match)
        else:
            wrong = yield CheckPage(session.words(count), answer)
            if wrong is not None:
                outcome = check_outcome(wrong)


def length_page(session: generation.Generation) -> ChoicePage:
    """For `i8st-gen`, that passes the words to another command without showing them."""
    page = ChoicePage(text("gui.length.title"), text("gui.length.intro"), [
        (str(count), text(f"gui.lanes.{count}"), f"{text(f'gui.length.{count}')} {session.trust(count).explain()[0]}")
        for count in extract.WORD_COUNTS])
    page.step = "words"
    return page


def check_outcome(wrong: list[int]) -> tuple[str, str]:
    """What to say about the transcription, and in which colour."""
    if not wrong:
        return text("gui.check.right"), "good"
    numbers = ", ".join(str(position + 1) for position in wrong)
    return text("gui.check.wrong" if len(wrong) == 1 else "gui.check.many-wrong", numbers=numbers), "stop"


def protect_existing(progress: Progress) -> Path:
    kind = yield ChoicePage(text("gui.content.title"), "", [
        ("words", text("gui.content.words"), text("gui.content.words-text")),
        ("file", text("gui.content.file"), text("gui.content.file-text"))])
    rows: list[tuple[str, str]] = []
    notes: list[str] = []
    try:
        if kind == "words":
            words = yield EnterWordsPage()
            progress.words = words
            entry = Entry(seedfile.NAME, seedfile.build(words))
            rows.append((text("gui.finish.fingerprint"), seedfile.parse(entry.content).fingerprint))
        else:
            entry = yield OpenPage(text("gui.content.choose"), "", existing_entry)
        rows += yield from protect(entry, None, notes, progress)
    finally:
        progress.words = None
    return (yield finish(rows, notes))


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


def protect(entry: Entry, password_words: list[str] | None, notes: list[str], progress: Progress) -> Step:
    """Build the chain in memory, test it with the written passwords, then write the files."""
    builder, problem = Builder(entry), ""
    hideable = detect.layer_of(entry.content) is not None
    while True:
        options = yield OptionsPage(offer_dice=password_words is None, hideable=hideable, problem=problem)
        if not options.inner:
            break
        if password_words is None:
            password_words = yield from new_inner_password(options.dice)
        yield inner_password_page(password_words)
        inner = Inner(password.join(password_words), options.kdf_name, options.params)
        try:
            yield Background(lambda: builder.add_inner(inner), text("gui.encrypting"))
            break
        except I8stError as error:  # usually too little memory: a lighter choice is one page away
            problem = str(error)
    if options.hide:
        yield from hide(builder, notes)
    if options.container:
        kind, name = yield ContainerPage(suggested_name(builder.data, "contenuto"))
        chosen = yield NewPasswordPage(text("gui.container.password-title"), text("gui.container.password-intro"))
        yield Background(lambda: builder.add_container(Container(kind, name, chosen)), text("gui.packing"))
    yield from recovery_test(builder, password_words)
    return (yield from write_files(builder, progress))


def inner_password_page(words: list[str]) -> WordsPage:
    note = Note(text("gui.words.password-note"), text("gui.words.password-detail"))
    return WordsPage(text("gui.words.password-title"), lambda: words, len(words), note, text("gui.words.written"))


def new_inner_password(with_dice: bool) -> Step:
    rolls = []
    if with_dice:
        rolls, *_ = yield DicePage(Match(), enough=assurance.ENOUGH_ROLLS[password.WORDS])
    return (yield Background(lambda: password.generate(rolls), text("gui.reading"))).words


def hide(builder: Builder, notes: list[str]) -> Step:
    preferences, warnings = settings.load()
    notes += warnings
    needed = stego.min_pixels(len(builder.data), preferences.min_pixels)

    def usable_cover(path: str) -> bytes:
        cover = read_file(path)
        picture = png.read(cover)
        png.check_cover(picture)
        if picture.width * picture.height < needed:
            raise UsageError("image-too-small", pixels=needed)
        return cover

    side = int(needed**0.5) + 1
    cover = yield OpenPage(text("gui.cover.title"), text("gui.cover.intro", pixels=f"{needed:,}".replace(",", "."), side=side),
                           usable_cover, suffixes=(".png",))
    chosen = yield NewPasswordPage(text("gui.cover.password-title"), text("gui.cover.password-intro"))
    yield Background(lambda: builder.add_hiding(Hiding(cover, chosen, preferences.min_pixels)), text("gui.hiding"))
    if builder.lost_metadata:
        notes.append(text("cli.lost-metadata", names=", ".join(builder.lost_metadata)))


def recovery_test(builder: Builder, password_words: list[str] | None) -> Step:
    """Whether the passwords were written down correctly; the chain itself has already been read back (R-PROVA-1)."""
    kinds = {value: key for key, value in chain.RECIPE_TYPE.items()}
    layers = [kinds[item["type"]] for item in builder.layers if item["type"] in kinds]
    problem, mode = "", FULL
    while True:
        answer = yield RecoveryTestPage(layers, problem, mode)
        if answer is SHOW_AGAIN:
            yield inner_password_page(password_words)
            problem = ""
            continue
        mode, typed = answer
        if mode == SKIP or mode == INNER and password.normalize(typed[detect.ENVELOPE]) == password.join(password_words):
            return
        if mode == INNER:
            problem = text("gui.test.different")
            continue
        try:
            yield Background(lambda: check_chain(builder, typed), text("gui.testing"))
            return
        except CorruptError as error:
            problem = str(error)


class LayerError(CorruptError):
    """A recovery test that failed at a known layer (R-REC-2)."""

    def __init__(self, kind: str, error: CorruptError) -> None:
        Exception.__init__(self, f"{text(f'layer.{kind}')}: {error}")
        self.key = error.key


def check_chain(builder: Builder, passwords: dict[str, str]) -> None:
    def answer(kind: str, error: CorruptError | None) -> str:
        if error:
            raise LayerError(kind, error)
        typed = passwords[kind]
        return password.normalize(typed) if kind == detect.ENVELOPE else typed

    opened = chain.open_chain(builder.data, answer, recipe.Recipe(builder.layers) if builder.layers else None)
    if opened.content != builder.entry.content:
        raise CorruptError("read-back")


def suggested_name(data: bytes, stem: str) -> str:
    extension = {detect.SEVEN_ZIP: ".7z", detect.ZIP: ".zip", detect.PNG: ".png", detect.ENVELOPE: ".i8st"}
    stem = "immagine" if detect.layer_of(data) == detect.PNG else stem
    return stem + extension.get(detect.layer_of(data), "")


def write_files(builder: Builder, progress: Progress) -> Step:
    """First the backup, then the recipe, on different devices if possible (R-RIC-1)."""
    backup = yield from save(builder.data, text("gui.save.backup-title"), text("gui.save.backup-intro"),
                             suggested_name(builder.data, "backup"))
    progress.saved = True
    builder.name_outermost(os.path.basename(backup))
    is_seed = builder.entry.name == seedfile.NAME
    with_fingerprint, location = yield RecipePage(is_seed)
    fingerprint = seedfile.parse(builder.entry.content).fingerprint if is_seed and with_fingerprint else None
    value = recipe.Recipe(builder.layers, fingerprint=fingerprint, location=location)
    written = yield from save(value.to_markdown(), text("gui.save.recipe-title"), text("gui.save.recipe-intro"),
                              "ricetta.md", backup)
    return [(text("gui.finish.backup"), backup), (text("gui.finish.recipe"), written)]


def save(data: bytes, title: str, intro: str, name: str, other: str | None = None, problem: str = "") -> Step:
    """Ask where, warn about unsafe places, write and read back (R-PROVA-2)."""
    folder = None
    while True:
        path = yield SavePage(title, intro, name, problem, folder)
        folder, name = os.path.split(path)
        warnings = []
        if outfile.is_volatile(path):
            warnings.append(text("gui.save.volatile"))
        if other and outfile.same_device(path, other):
            warnings.append(text("gui.save.same-device"))
        if warnings and not (yield ConfirmPage(text("gui.save.warning"), warnings, text("gui.save.anyway"), text("gui.save.change"))):
            problem = ""
            continue
        try:
            yield Background(lambda: outfile.create(path, data), text("gui.save.writing"))
            return path
        except I8stError as error:
            problem = str(error)


def recover(progress: Progress) -> Path:
    data = yield OpenPage(text("gui.recover.title"), text("gui.recover.intro"), read_file)
    known = yield OpenPage(text("gui.recover.recipe-title"), text("gui.recover.recipe-intro"),
                           lambda path: recipe.parse(read_file(path)), skip=text("gui.recover.no-recipe"))
    opened = yield from open_layers(data, known)
    rows: list[tuple[str, str]] = []
    if opened.seed:
        words = opened.seed.words
        note = Note(text("gui.words.recovered-note"), text("gui.words.recovered-detail"), "good")
        if opened.problem:
            note = Note(text("gui.words.damaged-note", problem=str(opened.problem)), text("gui.words.damaged-detail"), "stop")
        yield WordsPage(text("gui.words.seed-title"), lambda: words, len(words), note, text("gui.words.done"),
                        with_qr=not opened.problem)
        rows.append((text("gui.finish.fingerprint"), opened.seed.fingerprint))
        rows.append((text("gui.finish.created"), opened.seed.created))
    else:
        size = human_size(len(opened.content))
        path = yield from save(opened.content, text("gui.save.file-title"), text("gui.save.file-intro", size=size),
                               safe_name(opened.name), problem=str(opened.problem or ""))
        progress.saved = True
        rows.append((text("gui.finish.file"), path))
    return (yield finish(rows, []))


def safe_name(name: str | None) -> str:
    """The name in the archive is only a suggestion (R-REC-5)."""
    try:
        return archive.check_name(os.path.basename((name or "").replace("\\", "/")))
    except I8stError:
        return "recuperato"


def open_layers(data: bytes, known: recipe.Recipe | None) -> Step:
    steps = chain.opening(data, known)

    def advance(answer: str | None) -> chain.Question | chain.Opened:
        try:
            return steps.send(answer)
        except StopIteration as end:
            return end.value

    outcome = yield Background(lambda: advance(None), text("gui.opening"))
    while isinstance(outcome, chain.Question):
        kind, problem = outcome.kind, str(outcome.error or "")
        answer = None
        if kind != detect.PNG or known or problem or (yield ConfirmPage(
                text("gui.open.image-title"), [text("gui.open.image-text")], text("gui.open.image-yes"), text("gui.open.image-no"))):
            answer = yield LayerPasswordPage(kind, problem)
        if answer and kind == detect.ENVELOPE:
            answer = password.normalize(answer)
        outcome = yield Background(lambda: advance(answer), text("gui.opening"))
    return outcome

