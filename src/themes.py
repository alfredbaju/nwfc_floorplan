"""Colour themes for the Streamlit app and the floor-plan figures.

Every colour comes from Sanzo Wada's "A Dictionary of Color Combinations" (the HexPot HEX conversion), or is a
light/dark tint of one of its swatches where a surface needs a slightly different value. Five themes: three dark
(the default is "Midnight Indigo") and two light.

A theme has two halves that must stay consistent:
  * the page colours (``bg``, ``panel``, ``text``, ...), turned into CSS by ``theme_css``;
  * the figure colours (``rooms``, ``wall``, ``door``, ...), used by ``visualize.render_floor_plan`` through
    ``Theme.figure_palette()``.

Nothing here imports Streamlit or matplotlib, so it is cheap to test.
"""

from dataclasses import dataclass, field


def _lum(hex_colour: str) -> float:
    """WCAG relative luminance of '#rrggbb'."""
    h = hex_colour.lstrip("#")
    out = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255
        out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two '#rrggbb' colours (1 to 21)."""
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def readable_on(background: str, light: str = "#ffffff", dark: str = "#10131c") -> str:
    """Whichever of ``light`` / ``dark`` reads better on ``background``."""
    return light if contrast(background, light) >= contrast(background, dark) else dark


ROOM_TYPES = ("BED", "BATH", "KIT", "LIV", "COR", "ENT", "EXT", "STAIR", "BALC")


@dataclass(frozen=True)
class Theme:
    name: str
    mode: str                     # "dark" or "light"
    blurb: str                    # which Wada swatches it is built from (shown under the picker)
    bg: str                       # page background
    panel: str                    # sidebar, cards, inputs
    panel_alt: str                # hovered / nested surfaces
    border: str
    text: str
    muted: str                    # secondary text (must still pass 4.5:1 on ``bg`` and ``panel``)
    accent: str                   # primary buttons, links, active tab
    accent_text: str              # text on ``accent``
    accent2: str                  # highlights (metrics, door colour)
    good: str
    warn: str
    bad: str
    rooms: dict = field(default_factory=dict)   # room type -> fill colour in the floor-plan figure
    plot_bg: str = ""             # figure background (the page colour of the surface it sits on)
    wall: str = ""
    door: str = ""
    soft_line: str = ""           # open archways / corridor dashes

    def figure_palette(self) -> dict:
        """Everything ``render_floor_plan`` needs, with a readable label colour chosen per room fill."""
        return {
            "rooms": dict(self.rooms),
            "plot_bg": self.plot_bg or self.panel,
            "wall": self.wall,
            "door": self.door,
            "soft_line": self.soft_line,
            "text": self.text,
            "muted": self.muted,
            "label_on": {rt: readable_on(c) for rt, c in self.rooms.items()},
            "entrance_star": self.accent2,
        }


# --- Dark themes -------------------------------------------------------------------------------------------

MIDNIGHT_INDIGO = Theme(
    name="Midnight Indigo", mode="dark",
    blurb="Deep Indigo, Dark Tyrian Blue, Sulpher Yellow, Grenadine Pink, Cream Yellow",
    bg="#000831", panel="#0d2b52", panel_alt="#14396b", border="#202d85",
    text="#f5f5b8", muted="#b5d1cc",
    accent="#ff616b", accent_text="#000831", accent2="#ffb852",
    good="#6bffb3", warn="#ffb852", bad="#ff7a85",
    rooms={"BED": "#a7374b", "BATH": "#008aa1", "KIT": "#b68400", "LIV": "#417777", "COR": "#202d85",
           "ENT": "#ffb852", "EXT": "#0d2b52", "STAIR": "#7e3075", "BALC": "#56aa69"},
    plot_bg="#0d2b52", wall="#f5f5b8", door="#ffb852", soft_line="#96bfe6",
)

DEEP_FOREST = Theme(
    name="Deep Forest", mode="dark",
    blurb="Deep Slate Green, Slate Color, Nile Blue, Calamine Blue, Yellow Ocher",
    bg="#0f261f", panel="#1b3644", panel_alt="#244759", border="#417777",
    text="#bfffe6", muted="#9fc2b2",
    accent="#80ffcc", accent_text="#0f261f", accent2="#e0b81f",
    good="#80ffcc", warn="#e0b81f", bad="#ff8f8f",
    rooms={"BED": "#9b5348", "BATH": "#29bdad", "KIT": "#d1bd19", "LIV": "#58771e", "COR": "#417777",
           "ENT": "#ffb852", "EXT": "#1b3644", "STAIR": "#6b2e63", "BALC": "#66ab56"},
    plot_bg="#1b3644", wall="#bfffe6", door="#e0b81f", soft_line="#9fc2b2",
)

PLUM_EMBER = Theme(
    name="Plum Ember", mode="dark",
    blurb="Dusky Madder Violet, Violet Red, Ivory Buff, Yellow Orange, Eosine Pink",
    bg="#2d0060", panel="#3d0079", panel_alt="#53225c", border="#6e66d4",
    text="#ebd999", muted="#e6adcf",
    accent="#ff8c00", accent_text="#2d0060", accent2="#ff5ec4",
    good="#94ff94", warn="#ffe600", bad="#ff8f8f",
    rooms={"BED": "#d94d99", "BATH": "#4f8fe6", "KIT": "#e0b81f", "LIV": "#66ab56", "COR": "#6e66d4",
           "ENT": "#ff8c00", "EXT": "#3d0079", "STAIR": "#b875eb", "BALC": "#2dbc94"},
    plot_bg="#3d0079", wall="#ebd999", door="#ff8c00", soft_line="#b8b8ff",
)

# --- Light themes ------------------------------------------------------------------------------------------

IVORY_SAGE = Theme(
    name="Ivory Sage", mode="light",
    blurb="Sulpher Yellow (tinted), Mineral Gray, Slate Color, Dusky Green, Orange Rufous",
    bg="#f9f9d6", panel="#ffffff", panel_alt="#eef0cf", border="#9fc2b2",
    text="#1b3644", muted="#46606e",
    accent="#00592e", accent_text="#ffffff", accent2="#c05200",
    good="#00592e", warn="#8c6510", bad="#a10b2b",
    rooms={"BED": "#f59994", "BATH": "#96bfe6", "KIT": "#faed8f", "LIV": "#b3d9a3", "COR": "#e6e8c8",
           "ENT": "#ffb852", "EXT": "#ffffff", "STAIR": "#cc85d1", "BALC": "#a6e6db"},
    plot_bg="#ffffff", wall="#1b3644", door="#c05200", soft_line="#5c7287",
)

SEASHELL_ROSE = Theme(
    name="Seashell Rose", mode="light",
    blurb="Seashell Pink (tinted), Dark Tyrian Blue, Carmine Red, Antwarp Blue, Cameo Pink",
    bg="#fff1ee", panel="#ffffff", panel_alt="#ffe2dc", border="#e6adcf",
    text="#0d2b52", muted="#4a5f7e",
    accent="#a10b2b", accent_text="#ffffff", accent2="#006f84",
    good="#00592e", warn="#8c6510", bad="#a10b2b",
    rooms={"BED": "#ffa6d9", "BATH": "#a6e6db", "KIT": "#ffe600", "LIV": "#bcd382", "COR": "#ede4e6",
           "ENT": "#ff8c00", "EXT": "#ffffff", "STAIR": "#bfabcc", "BALC": "#b5ffc2"},
    plot_bg="#ffffff", wall="#0d2b52", door="#a10b2b", soft_line="#5c7287",
)

THEMES = {t.name: t for t in (MIDNIGHT_INDIGO, DEEP_FOREST, PLUM_EMBER, IVORY_SAGE, SEASHELL_ROSE)}
DEFAULT_THEME = MIDNIGHT_INDIGO.name


def get_theme(name: str) -> Theme:
    """The theme called ``name``; the default one if the name is unknown."""
    return THEMES.get(name, THEMES[DEFAULT_THEME])


def theme_names(mode: str = None) -> list:
    """Theme names in display order, optionally only the 'dark' or 'light' ones."""
    return [n for n, t in THEMES.items() if mode is None or t.mode == mode]


def contrast_report(theme: Theme) -> dict:
    """Contrast ratios of the text pairs the CSS actually uses (name -> ratio)."""
    pairs = {
        "text on bg": (theme.text, theme.bg),
        "text on panel": (theme.text, theme.panel),
        "muted on bg": (theme.muted, theme.bg),
        "muted on panel": (theme.muted, theme.panel),
        "button text on accent": (theme.accent_text, theme.accent),
        "accent on bg": (theme.accent, theme.bg),
        "accent2 on panel": (theme.accent2, theme.panel),
        "wall on plot": (theme.wall, theme.plot_bg),
        "door on plot": (theme.door, theme.plot_bg),
    }
    return {k: round(contrast(a, b), 2) for k, (a, b) in pairs.items()}


def theme_css(theme: Theme) -> str:
    """A <style> block that recolours the whole Streamlit page for ``theme``.

    Streamlit takes its theme from config at page load and cannot switch it at runtime, so this overrides the
    parts of the page we use. Tables are drawn with ``st.table`` (HTML), not ``st.dataframe`` (a canvas that CSS
    cannot reach), for the same reason.
    """
    t = theme
    return f"""
<style>
:root {{ color-scheme: {t.mode}; }}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
  background: {t.bg} !important; color: {t.text} !important;
}}
[data-testid="stHeader"] {{ background: {t.bg} !important; }}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {{
  background: {t.panel} !important; border-right: 1px solid {t.border};
}}
.stApp p, .stApp li, .stApp label, .stApp span, .stApp div[data-testid="stMarkdownContainer"],
.stApp [data-testid="stWidgetLabel"] p, .stApp [data-testid="stCaptionContainer"] {{ color: {t.text}; }}
.stApp [data-testid="stCaptionContainer"], .stApp small, .stApp [data-testid="stMetricLabel"] p {{ color: {t.muted} !important; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ color: {t.text} !important; letter-spacing: -0.01em; }}
.stApp h1 {{ font-weight: 800; border-bottom: 3px solid {t.accent}; padding-bottom: .25em; display: inline-block; }}
.stApp a {{ color: {t.accent2} !important; }}
.stApp hr {{ border-color: {t.border} !important; }}

/* inputs (Streamlit 1.4x+ uses react-aria widgets, so these target data-testid, not baseweb) */
.stApp input, .stApp textarea {{ background: {t.bg} !important; color: {t.text} !important; border-color: {t.border} !important; caret-color: {t.accent}; }}
.stApp [data-testid="stNumberInputContainer"], .stApp [data-testid="stSelectbox"] [role="group"],
.stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextArea"] > div {{
  background: {t.bg} !important; border-color: {t.border} !important; color: {t.text} !important;
}}
.stApp [data-testid="stNumberInputContainer"] button {{ background: {t.panel_alt} !important; color: {t.text} !important; }}
.stApp [data-testid="stSelectbox"] svg, .stApp [data-testid="stNumberInputContainer"] svg {{ color: {t.muted} !important; fill: {t.muted} !important; }}
[data-testid="stSelectboxVirtualDropdown"], [data-testid="stSelectboxVirtualDropdown"] [role="listbox"] {{
  background: {t.panel} !important; border: 1px solid {t.border}; border-radius: 10px; color: {t.text} !important;
}}
[data-testid="stSelectboxVirtualDropdown"] [role="option"] {{ background: transparent !important; color: {t.text} !important; }}
[data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover, [data-testid="stSelectboxVirtualDropdown"] [role="option"][data-focused="true"],
[data-testid="stSelectboxVirtualDropdown"] [role="option"][aria-selected="true"] {{ background: {t.panel_alt} !important; }}
[data-testid="stTooltipContent"], [data-testid="stTooltipContent"] * {{ background: {t.panel_alt} !important; color: {t.text} !important; }}
.stApp [data-testid="stTooltipIcon"] button, .stApp [data-testid="stTooltipIcon"] svg {{ color: {t.muted} !important; }}
.stApp [data-testid="stTooltipIcon"] svg, .stApp [data-testid="stTooltipIcon"] svg * {{ stroke: {t.muted} !important; }}
.stApp [data-testid="stCheckbox"] label > div:first-of-type {{ background: {t.bg} !important; border-color: {t.muted} !important; }}
.stApp [data-testid="stCheckbox"] label[data-selected="true"] > div:first-of-type {{ background: {t.accent} !important; border-color: {t.accent} !important; }}
.stApp [data-testid="stCheckbox"] svg polyline {{ stroke: {t.accent_text} !important; }}
.stApp [data-testid="stRadioOption"] div:has(> div:empty) {{ background: {t.bg} !important; border-color: {t.muted} !important; }}
.stApp [data-testid="stRadioOption"][data-selected="true"] div:has(> div:empty) {{ background: {t.accent} !important; border-color: {t.accent} !important; }}
.stApp [data-testid="stRadioOption"] div:empty {{ background: transparent !important; }}
.stApp [data-testid="stRadioOption"][data-selected="true"] div:empty {{ background: {t.accent_text} !important; }}
.stApp [data-testid="stSlider"] div[data-rac][style*="position: absolute"] {{ background: {t.accent} !important; box-shadow: 0 0 0 3px {t.bg}; }}
.stApp [data-testid="stSlider"] [data-orientation="horizontal"][style*="position: relative"] > div:first-child {{ background: {t.border} !important; border-radius: 4px; }}
.stApp [data-testid="stSliderThumbValue"], .stApp [data-testid="stSliderThumbValue"] p, .stApp [data-testid="stSliderTickBar"], .stApp [data-testid="stSliderTickBar"] p {{ color: {t.muted} !important; background: transparent !important; }}

/* buttons */
.stApp .stButton > button, .stApp .stDownloadButton > button {{
  background: {t.panel_alt} !important; color: {t.text} !important; border: 1px solid {t.border} !important;
  border-radius: 10px; font-weight: 600; transition: transform .08s ease, box-shadow .12s ease;
}}
.stApp .stButton > button:hover, .stApp .stDownloadButton > button:hover {{ border-color: {t.accent} !important; transform: translateY(-1px); }}
.stApp .stButton > button[kind="primary"] {{
  background: {t.accent} !important; color: {t.accent_text} !important; border: none !important;
  box-shadow: 0 2px 0 {t.accent2};
}}
.stApp .stButton > button[kind="primary"] p {{ color: {t.accent_text} !important; }}
.stApp .stButton > button:disabled {{ opacity: .45; }}

/* alerts, metrics, expanders, tabs, progress */
.stApp [data-testid="stAlertContainer"] {{ background: {t.panel} !important; border: 1px solid {t.border}; border-left: 4px solid {t.accent2}; border-radius: 10px; }}
.stApp [data-testid="stAlertContainer"] * {{ color: {t.text} !important; }}
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ border-left-color: {t.good}; }}
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ border-left-color: {t.warn}; }}
.stApp [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ border-left-color: {t.bad}; }}
.stApp [data-testid="stMetric"] {{ background: {t.panel}; border: 1px solid {t.border}; border-radius: 12px; padding: .55rem .8rem; }}
.stApp [data-testid="stMetricValue"] {{ color: {t.accent2} !important; }}
.stApp [data-testid="stExpander"] {{ background: {t.panel}; border: 1px solid {t.border} !important; border-radius: 10px; }}
.stApp [data-testid="stExpander"] summary {{ color: {t.text} !important; }}
.stApp [data-baseweb="tab-list"] {{ border-bottom: 1px solid {t.border}; gap: .25rem; }}
.stApp [data-baseweb="tab"] {{ color: {t.muted} !important; background: transparent !important; }}
.stApp [data-baseweb="tab"][aria-selected="true"] {{ color: {t.accent} !important; font-weight: 700; }}
.stApp [data-baseweb="tab-highlight"] {{ background: {t.accent} !important; }}
.stApp [data-testid="stProgressBarTrack"] {{ background: {t.panel_alt} !important; border-radius: 6px; }}
.stApp [data-testid="stProgressBarTrack"] > div {{ background: {t.accent} !important; border-radius: 6px; }}
.stApp [data-testid="stSpinner"] * {{ color: {t.text} !important; }}

/* tables (HTML tables from st.table) */
.stApp [data-testid="stTable"] table {{ background: {t.panel}; color: {t.text}; border: 1px solid {t.border}; border-radius: 10px; border-collapse: separate; border-spacing: 0; overflow: hidden; }}
.stApp [data-testid="stTable"] th {{ background: {t.panel_alt}; color: {t.accent2}; border-bottom: 1px solid {t.border}; }}
.stApp [data-testid="stTable"] td {{ border-bottom: 1px solid {t.border}; color: {t.text}; }}

/* the floor-plan figure sits on a card */
.stApp [data-testid="stImage"] img, .stApp [data-testid="stPyplotRootElement"] img {{ border-radius: 12px; border: 1px solid {t.border}; }}
.stApp code {{ background: {t.panel_alt}; color: {t.text}; }}
[data-testid="stCode"], [data-testid="stCode"] pre, [data-testid="stCode"] code {{
  background: {t.panel_alt} !important; color: {t.text} !important; }}
[data-testid="stCode"] {{ border: 1px solid {t.border}; border-radius: 8px; }}
[data-testid="stCode"] div {{ background: transparent !important; }}
[data-testid="stCode"] button, [data-testid="stCode"] svg {{ color: {t.muted} !important; }}
.nwfc-swatches {{ display: flex; gap: 6px; margin: .2rem 0 .6rem 0; }}
.nwfc-swatches span {{ width: 22px; height: 22px; border-radius: 6px; border: 1px solid {t.border}; display: inline-block; }}
</style>
"""


def swatch_html(theme: Theme) -> str:
    """A row of small colour chips (page + room colours) previewing a theme under the picker."""
    chips = [theme.bg, theme.panel, theme.accent, theme.accent2, theme.text] + \
            [theme.rooms[r] for r in ("BED", "BATH", "KIT", "LIV")]
    return '<div class="nwfc-swatches">' + "".join(f'<span style="background:{c}"></span>' for c in chips) + "</div>"
