"""Renk paleti ve QSS stil dosyasi (koyu muhendislik temasi)."""

from PySide6.QtGui import QColor, QFont, QFontDatabase

# ---------------------------------------------------------------------------
# Palet
# ---------------------------------------------------------------------------
BG = "#070C12"
BG_ALT = "#0A111A"
CARD = "#0E161F"
CARD_HI = "#121C28"
BORDER = "#1C2836"
BORDER_SOFT = "#16202C"
TEXT = "#E9EFF7"
TEXT_DIM = "#96A4B8"
TEXT_MUTE = "#64748B"

ACCENT = "#4EA8FF"
ACCENT_DIM = "#1E4D7A"
OK = "#38E1B0"
WARN = "#FFB020"
DANGER = "#FF5C5C"
VIOLET = "#A78BFA"


def _font_family() -> str:
    families = set(QFontDatabase.families())
    for name in ("Segoe UI Variable Text", "Segoe UI", "Inter", "Arial"):
        if name in families:
            return name
    return "Arial"


def _mono_family() -> str:
    families = set(QFontDatabase.families())
    for name in ("Cascadia Mono", "Cascadia Code", "Consolas", "Courier New"):
        if name in families:
            return name
    return "Courier New"


def ui_font(size: int = 10, weight: int = 400) -> QFont:
    f = QFont(_font_family(), size)
    f.setWeight(QFont.Weight(weight))
    return f


def mono_font(size: int = 11, weight: int = 600) -> QFont:
    f = QFont(_mono_family(), size)
    f.setWeight(QFont.Weight(weight))
    return f


def color(hex_str: str) -> QColor:
    return QColor(hex_str)


_QSS_TEMPLATE = f"""
* {{
    font-family: "__FONT__";
    outline: none;
}}

QWidget#root {{
    background: {BG};
}}

QFrame#card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

QFrame#cardHi {{
    background: {CARD_HI};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

QLabel {{
    color: {TEXT};
    background: transparent;
}}

QLabel#muted  {{ color: {TEXT_DIM}; }}
QLabel#mute   {{ color: {TEXT_MUTE}; }}
QLabel#caption {{
    color: {TEXT_DIM};
    font-size: 11px;
    letter-spacing: 0.4px;
}}
QLabel#section {{
    color: {TEXT_MUTE};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.4px;
}}
QLabel#title   {{ color: {TEXT}; font-size: 15px; font-weight: 600; }}
QLabel#h1      {{ color: {TEXT}; font-size: 24px; font-weight: 700; }}
QLabel#stat    {{ color: {TEXT}; font-size: 26px; font-weight: 700; }}
QLabel#statDim {{ color: {TEXT}; font-size: 17px; font-weight: 600; }}

QLineEdit {{
    background: {BG_ALT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 8px 10px;
    color: {TEXT};
    selection-background-color: {ACCENT_DIM};
}}
QLineEdit:hover {{ border-color: #26384B; }}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
    background: #0C1520;
}}
QLineEdit[invalid="true"] {{ border: 1px solid {DANGER}; }}

QComboBox {{
    background: {BG_ALT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 8px 10px;
    color: {TEXT};
    min-height: 18px;
}}
QComboBox:hover {{ border-color: #26384B; }}
QComboBox:focus {{ border: 1px solid {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {TEXT_DIM};
    margin-right: 10px;
}}
QComboBox QAbstractItemView {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    color: {TEXT};
    selection-background-color: {ACCENT_DIM};
    selection-color: {TEXT};
    padding: 4px;
    outline: none;
}}

QPushButton {{
    background: {CARD_HI};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 8px 14px;
    color: {TEXT};
    font-weight: 600;
}}
QPushButton:hover {{ background: #172333; border-color: #2A3B4F; }}
QPushButton:pressed {{ background: #0F1722; }}
QPushButton#primary {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
    color: #04121F;
}}
QPushButton#primary:hover {{ background: #66B6FF; }}
QPushButton#ghost {{
    background: transparent;
    border: 1px solid {BORDER};
    color: {TEXT_DIM};
}}
QPushButton#ghost:hover {{ color: {TEXT}; border-color: #2A3B4F; }}
QPushButton#danger {{
    background: transparent;
    border: 1px solid transparent;
    color: {TEXT_MUTE};
    padding: 4px 8px;
}}
QPushButton#danger:hover {{ color: {DANGER}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #22303F; border-radius: 4px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #2E4054; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QToolTip {{
    background: {CARD};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 6px 8px;
    border-radius: 6px;
}}
"""


def tab_button_style(active: bool) -> str:
    if active:
        return (
            f"QPushButton {{ background: {CARD_HI}; color: {TEXT}; border: 1px solid {BORDER};"
            f" border-bottom: 2px solid {ACCENT}; border-radius: 9px; padding: 8px 10px;"
            f" font-size: 12px; font-weight: 600; }}"
        )
    return (
        f"QPushButton {{ background: transparent; color: {TEXT_DIM}; border: 1px solid transparent;"
        f" border-bottom: 2px solid transparent; border-radius: 9px; padding: 8px 10px;"
        f" font-size: 12px; font-weight: 500; }}"
        f"QPushButton:hover {{ color: {TEXT}; background: {CARD}; }}"
    )


_qss_cache: str | None = None


def qss() -> str:
    """QSS'i uygulama olustuktan sonra (font veritabani hazirken) uretir."""
    global _qss_cache
    if _qss_cache is None:
        _qss_cache = _QSS_TEMPLATE.replace("__FONT__", _font_family())
    return _qss_cache
