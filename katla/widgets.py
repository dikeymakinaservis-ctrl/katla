"""Arayuz icin kucuk, yeniden kullanilabilir bilesenler."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIntValidator, QPainter
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QVBoxLayout, QWidget,
)

from . import theme
from .core import fmt


def parse_number(text: str) -> float | None:
    """'12,5' veya '12.5' -> 12.5 ; gecersizse None."""
    if text is None:
        return None
    cleaned = text.strip().replace(" ", "").replace("\u00a0", "")
    cleaned = cleaned.replace(",", ".")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, high: bool = False):
        super().__init__(parent)
        self.setObjectName("cardHi" if high else "card")


class ElidedLabel(QLabel):
    """Uzun metni genislige gore "..." ile keser; tam metin ipucunda durur."""

    def __init__(self, text: str = "", color: str | None = None,
                 parent: QWidget | None = None):
        super().__init__(text, parent)
        self._tam_metin = text
        self._renk = QColor(color) if color else None
        self.setToolTip(text)

    def setText(self, text: str) -> None:
        self._tam_metin = text
        self.setToolTip(text)
        super().setText(text)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setFont(self.font())
        renk = self._renk or self.palette().color(self.foregroundRole())
        p.setPen(renk)
        metin = self.fontMetrics().elidedText(
            self._tam_metin, Qt.TextElideMode.ElideRight, max(0, self.width()))
        p.drawText(self.rect(), int(self.alignment()), metin)
        p.end()


class SectionLabel(QLabel):
    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(text.upper(), parent)
        self.setObjectName("section")


class Field(QWidget):
    """Baslik + sayisal giris + birim etiketi."""

    valueChanged = Signal(float)

    def __init__(self, caption: str, unit: str = "mm", value: float = 0.0,
                 decimals: int = 2, parent: QWidget | None = None):
        super().__init__(parent)
        self._decimals = decimals
        self.base_decimals = decimals
        self._last: float = value

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.caption = QLabel(caption)
        self.caption.setObjectName("caption")
        layout.addWidget(self.caption)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        self.edit = QLineEdit()
        self.edit.setFont(theme.mono_font(11, 600))
        self.edit.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.edit.setMinimumHeight(34)
        self.edit.setText(self._format(value))
        self.edit.textEdited.connect(self._on_edit)

        self.unit = QLabel(unit)
        self.unit.setObjectName("mute")
        self.unit.setMinimumWidth(34)
        self.unit.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.unit.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.unit.setFont(theme.ui_font(9))

        row.addWidget(self.edit, 1)
        row.addWidget(self.unit, 0)
        layout.addLayout(row)

    # ------------------------------------------------------------------
    def _format(self, value: float) -> str:
        if value is None:
            return ""
        text = f"{value:.{self._decimals}f}"
        if "." in text:                      # sadece ondalik kismi kısalt
            text = text.rstrip("0").rstrip(".")
        return text.replace(".", ",")

    def _on_edit(self, _text: str) -> None:
        value = parse_number(self.edit.text())
        valid = value is not None
        self.edit.setProperty("invalid", "false" if valid else "true")
        self.edit.style().unpolish(self.edit)
        self.edit.style().polish(self.edit)
        if valid:
            self._last = value
            self.valueChanged.emit(value)

    def value(self) -> float:
        parsed = parse_number(self.edit.text())
        return self._last if parsed is None else parsed

    def set_value(self, value: float) -> None:
        self._last = value
        self.edit.blockSignals(True)
        self.edit.setText(self._format(value))
        self.edit.blockSignals(False)

    def set_unit(self, unit: str) -> None:
        self.unit.setText(unit)

    def set_decimals(self, decimals: int) -> None:
        self._decimals = decimals
        value = self.value()
        self.edit.setText(self._format(value))

    def set_suffix(self, text: str) -> None:
        self.caption.setText(text)


class ComboField(QWidget):
    """Baslik + acilir liste."""

    currentIndexChanged = Signal(int)

    def __init__(self, caption: str, items: list[str], parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(caption)
        label.setObjectName("caption")
        layout.addWidget(label)

        from PySide6.QtWidgets import QComboBox
        self.combo = QComboBox()
        self.combo.addItems(items)
        self.combo.setMinimumHeight(34)
        self.combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.combo.currentIndexChanged.connect(self.currentIndexChanged.emit)
        layout.addWidget(self.combo)

    def current_text(self) -> str:
        return self.combo.currentText()

    def set_current_text(self, text: str) -> None:
        index = self.combo.findText(text)
        if index >= 0:
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(index)
            self.combo.blockSignals(False)

    def set_items(self, items: list[str]) -> None:
        """Listeyi tazeler; secili metin yoksa ilk ogeye gecer."""
        mevcut = self.current_text()
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItems(items)
        if items:
            index = self.combo.findText(mevcut)
            self.combo.setCurrentIndex(index if index >= 0 else 0)
        self.combo.blockSignals(False)

    def items(self) -> list[str]:
        return [self.combo.itemText(i) for i in range(self.combo.count())]


class StatTile(QFrame):
    """Buyuk rakam + birim gosteren sonuc kutusu.

    Birim baslik satirinda yazilir; dar pencerede baslik kirlar, deger yazi
    boyutu kutuya sigacak sekilde kucultulur. Boylece metin tasmaz.
    """

    def __init__(self, title: str, unit: str = "", accent: str = theme.ACCENT,
                 big: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("cardHi")
        self._accent = accent
        self._big = big
        self._base_px = 26 if big else 17
        self._baslik = title
        self._birim = unit

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel(self._tam_baslik())
        self.title.setObjectName("caption")
        self.title.setWordWrap(True)
        self.title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top.addWidget(self.title, 1)
        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color: {accent}; font-size: 9px;")
        self.dot.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        top.addWidget(self.dot, 0)
        layout.addLayout(top, 0)

        self.value = QLabel("–")
        self.value.setObjectName("stat" if big else "statDim")
        self.value.setFont(theme.mono_font(19 if big else 13, 700))
        self.value.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.value, 1)
        # Geriye uyumluluk icin birim etiketi nesnesi korunur; gorunmez.
        self.unit = QLabel(unit)
        self.unit.setObjectName("mute")
        self.unit.setFont(theme.ui_font(9))
        self.unit.hide()

    def _tam_baslik(self) -> str:
        return f"{self._baslik} · {self._birim}" if self._birim else self._baslik

    def _fit_value(self) -> None:
        """Deger etiketini mevcut genislige sigacak sekilde olcekler."""
        if not hasattr(self, "value"):
            return
        genislik = max(10, self.width() - 34)
        font = QFont(self.value.font())
        font.setPixelSize(self._base_px)
        gerekli = max(1, QFontMetrics(font).horizontalAdvance(self.value.text()))
        px = self._base_px
        if gerekli > genislik:
            px = max(9, int(self._base_px * genislik / gerekli))
        self.value.setStyleSheet(f"font-size: {px}px;")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_value()

    def set_value(self, text: str, unit: str | None = None) -> None:
        self.value.setText(text)
        if unit is not None:
            self._birim = unit
            self.unit.setText(unit)
            self.title.setText(self._tam_baslik())
        self._fit_value()


class WarnBox(QWidget):
    """Uyari listesi."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)

    def set_warnings(self, warnings: list[str], level: str = "warn") -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not warnings:
            return

        color = theme.WARN if level == "warn" else theme.DANGER
        glyph = "!" if level == "warn" else "×"
        for text in warnings:
            row = QHBoxLayout()
            row.setSpacing(8)
            icon = QLabel(glyph)
            icon.setFixedWidth(14)
            icon.setStyleSheet(
                f"color: {color}; background: rgba(255,176,32,0.10);"
                f"border-radius: 7px; font-weight: 700; font-size: 10px;"
            )
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label = QLabel(text)
            label.setWordWrap(True)
            label.setStyleSheet(f"color: {color}; font-size: 11px;")
            row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label, 1)
            holder = QWidget()
            holder.setLayout(row)
            self._layout.addWidget(holder)


class FieldRow(QWidget):
    """Iki alani yan yana gosterir."""

    def __init__(self, left: QWidget, right: QWidget, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(left, 1)
        layout.addWidget(right, 1)


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {theme.BORDER_SOFT}; border: none;")
    return line
