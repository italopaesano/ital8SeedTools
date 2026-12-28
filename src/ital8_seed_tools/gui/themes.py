"""The four looks of the interface: colours, materials and type (R-GUI-7).

Shapes and rules are the same in every theme: a theme is only a set of values.
"""

from dataclasses import dataclass, replace

from ..base.messages import text
from ..system import settings

Colour = tuple[float, float, float]
Piece = tuple[Colour, Colour]  # face, and the darker side that gives thickness


def rgb(value: str) -> Colour:
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


def piece(face: str, side: str) -> Piece:
    return rgb(face), rgb(side)


@dataclass(frozen=True)
class Theme:
    name: str
    dark: bool
    table: tuple[str, str]  # background, top and bottom
    board: str
    edge: str
    hollow: str  # trays and empty squares
    text: str
    muted: str
    ink: str  # on light pieces
    ivory: Piece
    colours: tuple[Piece, ...]  # five, as the grid requires (R-F2-1)
    light: tuple[int, ...]  # which of the five need dark text
    accent: tuple[str, str]  # what comes from the user, and the main button
    stop: tuple[str, str]
    machine: tuple[str, str]  # what comes from the computer
    good: str
    title_serif: bool
    title_bold: bool
    gloss: float  # light on the pieces
    tilt: float  # how untidy the pieces fall, in radians
    depth: float
    grain: bool = False  # wood

    @property
    def title_font(self) -> str:
        return text("gui.font.serif") if self.title_serif else "Rubik Black"


TABLE = Theme(
    "Tavolo", True, ("#1d2538", "#10141f"), "#273149", "#354262", "#1a2132", "#f5f0e6", "#aeb7cc", "#1c2333",
    piece("#f3ead7", "#c9bb9b"),
    (piece("#c8614f", "#94402f"), piece("#dba745", "#a27424"), piece("#5f9e7c", "#3d7254"),
     piece("#5a89b8", "#385f88"), piece("#8f78aa", "#665180")), (1,),
    ("#e2ad48", "#a67a26"), ("#bb5543", "#8a3a2a"), ("#8fa3c4", "#5f7397"), "#7cc29b", False, False, 0.10, 0.12, 0.8,
)
TABLE_LIGHT = replace(
    TABLE, name="Tavolo chiaro", dark=False, table=("#eef1f6", "#d9e0ea"), board="#ffffff", edge="#c6cfde", hollow="#e8ecf3",
    text="#1f2738", muted="#56617a", ivory=piece("#fffaf0", "#d6c9ad"), accent=("#e2ad48", "#8f6819"),
    machine=("#7189b0", "#4e648a"), good="#27704d",
)
CHESS = Theme(
    "Scacchi", True, ("#2b1d14", "#150e09"), "#3b291c", "#5e4430", "#23180f", "#f6ecd9", "#c6ae8d", "#2a1c12",
    piece("#f1e4cb", "#bfa980"),
    (piece("#e6d3ae", "#b39c70"), piece("#c0925a", "#8b6336"), piece("#7b5334", "#53351e"),
     piece("#4f7058", "#334c3b"), piece("#8a4640", "#5f2b27")), (0, 1),
    ("#cda650", "#8f6d29"), ("#8a4640", "#5f2b27"), ("#a99b87", "#776a58"), "#9dbf8f", True, True, 0.05, 0.03, 0.65, True,
)
CHESS_LIGHT = replace(
    CHESS, name="Scacchi chiaro", dark=False, table=("#efe4d1", "#d8c4a1"), board="#fbf5e9", edge="#c9b088", hollow="#ebdfc8",
    text="#33241a", muted="#6d573f", ivory=piece("#fffaf0", "#cbb68b"), accent=("#b88f3c", "#7c5d20"),
    machine=("#8d7f6b", "#645845"), good="#446736",
)
THEMES = dict(zip(settings.THEMES, (CHESS_LIGHT, TABLE_LIGHT, CHESS, TABLE)))


def alarm(theme: Theme) -> tuple[str, str]:
    """Edge and background of a question that nobody has seen: a dark red, or a light one where everything is dark."""
    return ("#f07a68", "#4a1f1b") if theme.dark else ("#8f1414", "#f7ddd8")


def css(theme: Theme) -> str:
    """The same colours for the ordinary controls: buttons, fields, lists."""
    shaking = "0% { transform: none; } 20% { transform: translateX(-9px); } 40% { transform: translateX(8px); } 60% { transform: translateX(-5px); } 80% { transform: translateX(3px); } 100% { transform: none; }"
    red = alarm(theme)
    shade = "255,255,255" if theme.dark else "0,0,0"
    veil = lambda strength: f"rgba({shade},{strength})"
    button = lambda face, side, text: f"background: {face}; color: {text}; box-shadow: 0 4px 0 {side};"
    weight = 700 if theme.title_bold else 400
    size = 24 if theme.title_serif else 27
    return f"""
window {{ font-family: Rubik, sans-serif; font-size: 15px; background: linear-gradient({theme.table[0]}, {theme.table[1]}); color: {theme.text}; }}
headerbar {{ background: transparent; box-shadow: none; border: none; min-height: 52px; padding: 0 12px; color: inherit; }}
headerbar .name {{ font-weight: 700; }}
windowcontrols button {{ color: {theme.text}; }}
windowcontrols button image {{ background: {veil(0.12)}; border-radius: 999px; }}
windowcontrols button.close image {{ background: {theme.stop[0]}; color: #ffffff; }}

button.piece {{ border: none; background-image: none; border-radius: 11px; font-weight: 600; font-size: 15.5px; padding: 9px 18px; margin-bottom: 4px; }}
button.piece.main {{ {button(*theme.accent, theme.ink)} }}
button.piece.stop {{ {button(*theme.stop, '#ffffff')} }}
button.piece.quiet {{ {button(veil(0.09), veil(0.09), 'inherit')} }}
button.piece:hover {{ filter: brightness(1.08); }}
button.piece:active {{ margin-top: 3px; margin-bottom: 1px; box-shadow: none; }}
button.piece:disabled {{ {button(veil(0.06), veil(0.05), veil(0.35))} }}
box.crowded button.piece, box.crowded menubutton.piece > button {{ padding-left: 9px; padding-right: 9px; }}
button.piece .small {{ font-size: 11.5px; font-weight: 400; opacity: 0.8; }}
button.round, menubutton > button {{ border: none; box-shadow: none; background: {veil(0.09)}; color: inherit; border-radius: 999px; padding: 5px 13px; font-weight: 500; }}
menubutton.small > button {{ font-size: 14px; padding: 3px 11px; }}
menubutton.piece > button {{ border-radius: 11px; font-weight: 600; font-size: 15.5px; padding: 9px 16px; margin-bottom: 4px; box-shadow: 0 4px 0 {veil(0.09)}; }}
button.small {{ border: none; box-shadow: none; background: {veil(0.12)}; color: inherit; border-radius: 8px; padding: 2px 10px; font-size: 13px; }}
button:focus-visible, menubutton > button:focus-visible, checkbutton:focus-visible, .field:focus-within {{ outline: 2px solid {theme.accent[0]}; outline-offset: 2px; }}

popover > contents {{ background: {theme.board}; color: {theme.text}; border-radius: 14px; border: 1px solid {theme.edge}; padding: 8px; }}
popover {{ font-family: Rubik, sans-serif; font-size: 15px; }}
popover button {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 9px; padding: 8px 14px; font-weight: 500; }}
popover button:hover, popover row:hover {{ background: {veil(0.09)}; }}
popover listview, popover row {{ background: transparent; color: inherit; }}
.switch {{ background: {veil(0.08)}; border-radius: 13px; padding: 4px; }}
.switch button {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 10px; padding: 6px 13px; font-weight: 600; }}
.switch button:checked {{ background: {veil(0.17)}; }}

.asleep {{ opacity: 0.4; filter: grayscale(0.6); }}
.asked {{ background: {theme.board}; border: 3px solid {theme.accent[0]}; border-radius: 18px; padding: 22px 26px 18px 26px; margin: 24px; box-shadow: 0 10px 40px rgba(0,0,0,0.45); }}
.asked.alarm {{ background: {red[1]}; border-color: {red[0]}; }}
.asked.shake-0 {{ animation: shake-0 420ms ease-in-out; }}
.asked.shake-1 {{ animation: shake-1 420ms ease-in-out; }}
@keyframes shake-0 {{ {shaking} }}
@keyframes shake-1 {{ {shaking} }}
.question {{ font-family: "{theme.title_font}", sans-serif; font-size: {size - 4}px; font-weight: {weight}; }}
.reason {{ font-weight: 600; color: {theme.accent[0] if theme.dark else theme.stop[1]}; }}
.environment {{ font-size: 12.5px; color: {theme.muted if theme.dark else theme.text}; padding: 0 30px 9px 30px; }}
.environment.failed {{ color: {theme.accent[0] if theme.dark else theme.stop[1]}; }}

.board {{ background: {theme.board}; border-radius: 22px; box-shadow: 0 5px 0 {theme.edge}; margin: 8px 28px 14px 28px; padding: 26px 32px 22px 32px; }}
.title {{ font-family: "{theme.title_font}", sans-serif; font-size: {size}px; font-weight: {weight}; }}
.intro, .note, .choice-text {{ color: {theme.muted}; }}
.problem {{ background: {theme.hollow}; border-left: 5px solid {theme.stop[0]}; border-radius: 6px; padding: 10px 14px; }}
.warning {{ background: {theme.hollow}; border-left: 5px solid {theme.accent[0]}; border-radius: 6px; padding: 10px 14px; }}
.good {{ background: {theme.hollow}; border-left: 5px solid {theme.good}; border-radius: 6px; padding: 10px 14px; }}
.card {{ background: {theme.hollow}; border-radius: 14px; padding: 16px 20px; }}
.strong {{ font-weight: 700; }}
button.choice {{ border: none; background-image: none; background: {theme.hollow}; color: inherit; border-radius: 14px; box-shadow: 0 4px 0 {veil(0.07)}; padding: 13px 18px; margin-bottom: 4px; font-weight: 400; }}
button.choice.close {{ padding: 8px 18px; }}
button.choice:hover {{ background: {theme.edge}; }}
.choice-name {{ font-size: 18px; font-weight: 700; }}
entry, passwordentry {{ background: {theme.hollow}; color: {theme.text}; border: 1px solid {theme.edge}; border-radius: 9px; padding: 6px 12px; font-size: 16px; box-shadow: none; outline: none; caret-color: {theme.accent[0]}; }}
entry:focus-within, passwordentry:focus-within {{ border-color: {theme.accent[0]}; }}
entry > text > placeholder {{ color: {theme.muted}; opacity: 0.8; }}
checkbutton {{ padding: 3px 0; }}
checkbutton check, checkbutton radio {{ min-width: 20px; min-height: 20px; margin-right: 10px; -gtk-icon-size: 16px; background: {theme.hollow}; color: {theme.text}; border: 1px solid {theme.muted}; box-shadow: none; }}
checkbutton check:checked, checkbutton radio:checked {{ background: {theme.accent[0]}; color: {theme.ink}; border-color: {theme.accent[0]}; }}
checkbutton:disabled {{ opacity: 0.45; }}
dropdown > button {{ border: none; box-shadow: none; background: {theme.hollow}; color: inherit; border-radius: 9px; padding: 6px 12px; font-weight: 500; }}
expander-widget title {{ font-weight: 600; margin-bottom: 8px; }}
expander-widget title > expander {{ margin-right: 8px; }}
.folder {{ padding: 8px; }}
gridview.gallery {{ background: transparent; color: inherit; }}
gridview.gallery > child {{ border-radius: 10px; padding: 4px; }}
gridview.gallery > child:hover {{ background: {veil(0.07)}; }}
gridview.gallery > child:selected {{ background: {theme.accent[0]}; color: {theme.ink}; }}
.tile label {{ font-size: 14.5px; }}
button.stick {{ font-weight: 700; font-size: 15px; padding: 3px 14px; border-bottom: 3px solid {theme.accent[0]}; }}
button.step {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 7px; padding: 2px 6px; font-size: 14px; font-weight: 600; min-height: 0; }}
button.step:hover {{ background: {veil(0.09)}; }}
button.language {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 11px; padding: 5px 9px; font-weight: 600; font-size: 12.5px; }}
button.language:hover {{ background: {veil(0.09)}; }}
button.language.current {{ background: {veil(0.14)}; }}
.list {{ background: transparent; color: inherit; }}
.list.card {{ background: {theme.hollow}; padding: 8px; }}
.list row {{ border-radius: 8px; padding: 7px 12px; color: inherit; }}
.list row:hover {{ background: {veil(0.05)}; }}
.list row:selected {{ background: {theme.accent[0]}; color: {theme.ink}; }}
.list row:selected .note {{ color: inherit; }}
scrollbar {{ background: transparent; border: none; }}
scrollbar slider {{ background: {veil(0.25)}; min-width: 6px; }}
spinner {{ color: {theme.accent[0]}; }}
"""
