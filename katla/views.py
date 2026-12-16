"""Uc aracin (buku, profil, koni) arayuzleri."""

from __future__ import annotations

import math
import uuid
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QDialog, QListWidget, QListWidgetItem, QTextEdit,
)

from . import theme
from .core import (
    ProfileSegment, SingleBend, compute_cone, compute_profile, fmt,
    material, material_names, min_flange, min_inside_radius, recommend_die, springback,
)
from .machine import Machine, get_machine, list_machines
from .tooling import Tool, ToolType, ToolStyle, get_tool, get_tools_by_type, get_punches, get_dies, get_holders
from .templates import (
    TemplateCategory, TemplateParameter, ProjectTemplate,
    TemplateManager, BatchItem, BatchJob, BatchProcessor,
    create_standard_bend_template, create_u_channel_template,
    create_omega_template, create_cone_template, create_batch_template,
    BUILTIN_TEMPLATES,
    get_template_manager, get_batch_processor,
)
from . import report
from .error_log import log_error
from .preview import (
    Bend3DView, BendPreview, CollisionPreview, ConePreview, MachineSimView, ProfilePreview,
)
from .widgets import Card, ComboField, Field, FieldRow, SectionLabel, StatTile, WarnBox, hline

INCH = 25.4


# Profil tiplerine gore parametre adlari
_PROFILE_PARAMS: dict[str, list[str]] = {
    "u_channel": ["base", "leg", "angle"],
    "z_profile": ["base", "leg", "angle"],
    "omega": ["base", "leg1", "leg2", "leg3", "angle"],
    "corner_bend_l": ["leg_a", "leg_b", "angle"],
    "j_profile": ["base", "leg_long", "leg_short", "angle"],
    "hat_profile": ["base", "leg1", "leg2", "leg3", "angle"],
    "c_profile": ["base", "leg", "flange", "angle"],
}


def _fill_profile_params(container: QVBoxLayout, profile_type: str,
                         unit: str = "mm", values: dict | None = None) -> dict:
    """Profil parametre alanlarini (yeniden) kurar. Açı: derece, 90° varsayilan."""
    while container.count():
        item = container.takeAt(0)
        if item.widget():
            item.widget().deleteLater()

    suffix = "mm" if unit == "mm" else "in"
    varsayilan = 50.0 if unit == "mm" else 50.0 / INCH
    fields = {}
    for name in _PROFILE_PARAMS.get(profile_type, ["base", "leg", "angle"]):
        if name == "angle":
            field = Field("Açı", "°", 90.0, 1)
        else:
            field = Field(name.capitalize(), suffix, varsayilan, 1)
            if unit != "mm":
                field.set_decimals(4)
        if values and name in values:
            field.set_value(float(values[name]))
        fields[name] = field
        container.addWidget(field)
    return fields


def _csv_value(text: str):
    """CSV metnini sayiya/bool'a cevirir; olmazsa metni dondurur."""
    low = text.lower()
    if low in ("true", "evet"):
        return True
    if low in ("false", "hayir", "hayır"):
        return False
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return text


def _card_with_title(title: str, subtitle: str = "") -> tuple[Card, QVBoxLayout, QVBoxLayout]:
    card = Card()
    outer = QVBoxLayout(card)
    outer.setContentsMargins(18, 16, 18, 16)
    outer.setSpacing(12)

    head = QVBoxLayout()
    head.setSpacing(2)
    title_label = QLabel(title)
    title_label.setObjectName("title")
    head.addWidget(title_label)
    if subtitle:
        sub = QLabel(subtitle)
        sub.setObjectName("mute")
        sub.setWordWrap(True)
        sub.setStyleSheet("font-size: 11px;")
        head.addWidget(sub)
    outer.addLayout(head)
    outer.addWidget(hline())

    body = QVBoxLayout()
    body.setSpacing(12)
    outer.addLayout(body)
    return card, outer, body


# ===========================================================================
# Tool Secim Dialogu - Ponson/Kalıp/Tutucu seçimi görsel ve ölçü ile
# ===========================================================================

class ToolSelectorDialog(QDialog):
    """Takım seçme dialogu - görsel ve ölçüler ile."""

    def __init__(self, parent, title, tools, tool_type="punch"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(700, 500)
        self.selected_tool = None
        self.tools = tools
        self.tool_type = tool_type
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)

        left = QVBoxLayout()
        left.addWidget(QLabel("Mevcut Takımlar:"))
        self.list_widget = QListWidget()
        self.list_widget.setMinimumWidth(250)
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        for tool in self.tools:
            item = QListWidgetItem(f"{tool.code} - {tool.name}")
            item.setData(Qt.ItemDataRole.UserRole, tool)
            self.list_widget.addItem(item)
        left.addWidget(self.list_widget)
        layout.addLayout(left, 1)

        splitter_line = QFrame()
        splitter_line.setFrameShape(QFrame.Shape.VLine)
        splitter_line.setFrameShadow(QFrame.Shadow.Sunken)

        right = QVBoxLayout()
        right.addWidget(QLabel("Takım Detayları:"))

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setMinimumHeight(200)
        right.addWidget(self.detail_text)

        self.image_label = QLabel()
        self.image_label.setFixedSize(200, 200)
        self.image_label.setStyleSheet("border: 1px solid #ccc; background: #fafafa;")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.image_label)

        right.addStretch(1)
        layout.addLayout(right, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch(1)
        btn_sec = QPushButton("Seç")
        btn_sec.setObjectName("primary")
        btn_sec.clicked.connect(self.accept)
        btn_iptal = QPushButton("İptal")
        btn_iptal.clicked.connect(self.reject)
        btn_layout.addWidget(btn_sec)
        btn_layout.addWidget(btn_iptal)
        layout.addLayout(btn_layout)

    def _on_item_changed(self, current, previous):
        if current is None:
            return
        tool = current.data(Qt.ItemDataRole.UserRole)
        self.selected_tool = tool
        self._show_detail(tool)
        self._draw_tool(tool)

    def _show_detail(self, tool: Tool):
        lines = [
            f"<b>Kod:</b> {tool.code}",
            f"<b>Ad:</b> {tool.name}",
            f"<b>Tür:</b> {tool.tool_type.value}",
            f"<b>Stil:</b> {tool.style.value}",
            f"<b>Üretici:</b> {tool.manufacturer}",
            "",
        ]
        if tool.tool_type == ToolType.PUNCH:
            lines += [
                f"<b>Yükseklik:</b> {tool.height} mm",
                f"<b>Genişlik:</b> {tool.width} mm",
                f"<b>Uzunluk:</b> {tool.length} mm",
                f"<b>Açı:</b> {tool.angle}°",
                f"<b>Uç Yarıçapı:</b> {tool.tip_r} mm",
                f"<b>Omuz Yarıçapı:</b> {tool.shoulder_r} mm",
                f"<b>Ponson Türü:</b> {tool.punch_type}",
                f"<b>Tip Açısı:</b> {tool.tip_angle}°",
            ]
            if tool.gooseneck_depth > 0:
                lines.append(f"<b>Göz Derinliği:</b> {tool.gooseneck_depth} mm")
                lines.append(f"<b>Göz Yonu:</b> {tool.gooseneck_side}")
            if tool.offset_distance > 0:
                lines.append(f"<b>Ofset:</b> {tool.offset_distance} mm")
        elif tool.tool_type == ToolType.DIE:
            lines += [
                f"<b>Yükseklik:</b> {tool.height} mm",
                f"<b>Genişlik:</b> {tool.width} mm",
                f"<b>Uzunluk:</b> {tool.length} mm",
                f"<b>V Açığı:</b> {tool.v_opening} mm",
                f"<b>Açı:</b> {tool.die_angle}°",
                f"<b>Kalıp Türü:</b> {tool.die_type}",
            ]
            if tool.second_v > 0:
                lines.append(f"<b>İkinci V:</b> {tool.second_v} mm")
        elif tool.tool_type == ToolType.HOLDER:
            lines += [
                f"<b>Yükseklik:</b> {tool.height} mm",
                f"<b>Genişlik:</b> {tool.width} mm",
                f"<b>Uzunluk:</b> {tool.length} mm",
                f"<b>Tutucu Türü:</b> {tool.holder_type}",
                f"<b>Kleme Stili:</b> {tool.clamp_style}",
            ]
        lines += [
            "",
            f"<b>Max Tonaj/m:</b> {tool.max_tonnage_per_m} kN/m" if tool.max_tonnage_per_m > 0 else "",
            f"<b>Min Flans:</b> {tool.min_flange} mm" if tool.min_flange > 0 else "",
            f"<b>Açıklama:</b> {tool.description}" if tool.description else "",
        ]
        self.detail_text.setHtml("<br>".join([l for l in lines if l]))

    def _draw_tool(self, tool: Tool):
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtGui import QPixmap, QPainter
        from PySide6.QtCore import QByteArray, QSize, Qt

        if tool.tool_type == ToolType.PUNCH:
            svg = self._punch_svg(tool)
        elif tool.tool_type == ToolType.DIE:
            svg = self._die_svg(tool)
        else:
            svg = self._holder_svg(tool)

        renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
        pixmap = QPixmap(QSize(200, 200))
        pixmap.fill(Qt.GlobalColor.white)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        self.image_label.setPixmap(pixmap.scaled(self.image_label.size(), Qt.AspectRatioMode.KeepAspectRatio))

    def _punch_svg(self, tool: Tool) -> str:
        h = max(40, min(200, tool.height / 3))
        w = max(20, min(80, tool.width * 4))
        tip_r = max(2, tool.tip_r * 3)
        cx, cy = 100, 100
        return f"""<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
        <rect x="{cx-w/2}" y="{cy-h}" width="{w}" height="{h}" fill="#4EA8FF" stroke="#0F6CBD" stroke-width="2"/>
        <polygon points="{cx-w/2-tip_r},{cy-h} {cx},{cy-h-tip_r*2} {cx+w/2+tip_r},{cy-h}" fill="#0F6CBD" stroke="#0F6CBD"/>
        <text x="{cx}" y="{cy+h+20}" text-anchor="middle" font-size="12" fill="#333">{tool.code}</text>
        <text x="{cx}" y="{cy+h+35}" text-anchor="middle" font-size="10" fill="#666">{tool.angle}°</text>
        </svg>"""

    def _die_svg(self, tool: Tool) -> str:
        h = max(40, min(200, tool.height / 3))
        w = max(40, min(160, tool.v_opening * 5))
        cx, cy = 100, 100
        return f"""<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
        <rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" fill="#A78BFA" stroke="#7A5CF0" stroke-width="2"/>
        <path d="M{cx-w/2},{cy} L{cx},{cy-h/2} L{cx+w/2},{cy} Z" fill="#7A5CF0" opacity="0.3"/>
        <text x="{cx}" y="{cy+h/2+25}" text-anchor="middle" font-size="12" fill="#333">{tool.code}</text>
        <text x="{cx}" y="{cy+h/2+40}" text-anchor="middle" font-size="10" fill="#666">V{tool.v_opening}</text>
        </svg>"""

    def _holder_svg(self, tool: Tool) -> str:
        h = max(40, min(200, tool.height / 3))
        w = max(60, min(200, tool.width / 4))
        cx, cy = 100, 100
        return f"""<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
        <rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" fill="#38E1B0" stroke="#0F6CBD" stroke-width="2"/>
        <text x="{cx}" y="{cy+h/2+25}" text-anchor="middle" font-size="12" fill="#333">{tool.code}</text>
        <text x="{cx}" y="{cy+h/2+40}" text-anchor="middle" font-size="10" fill="#666">{tool.holder_type}</text>
        </svg>"""


# ===========================================================================
# Buku sekmesi
# ===========================================================================

class BendTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._selected_punch = None
        self._selected_die = None
        self._selected_upper_holder = None
        self._selected_lower_holder = None
        self._build()
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # --- sol panel -------------------------------------------------
        left = QVBoxLayout()
        left.setSpacing(14)

        card, _outer, body = _card_with_title(
            "Girdiler", "Malzeme, kalıp ve ölçüleri girin; sonuçlar anında güncellenir.")

        self.mat = ComboField("Malzeme", material_names())
        body.addWidget(self.mat)

        # ----- Takim secimi - Ayrı dialoglar ile -----
        tool_card = Card()
        tool_card.setObjectName("cardHi")
        tool_layout = QVBoxLayout(tool_card)
        tool_layout.setContentsMargins(0, 0, 0, 0)
        tool_layout.setSpacing(8)

        tool_header = QHBoxLayout()
        tool_header.setContentsMargins(0, 0, 0, 0)
        tool_header.setSpacing(4)
        tool_label = QLabel("TAKIM SECIMI")
        tool_label.setObjectName("section")
        tool_header.addWidget(tool_label)
        tool_header.addStretch(1)
        tool_layout.addLayout(tool_header)

        tool_row1 = QHBoxLayout()
        tool_row1.setSpacing(10)

        # Ponson seç butonu
        self.punch_btn = QPushButton("Ponson Seç")
        self.punch_btn.setObjectName("primary")
        self.punch_btn.setMinimumWidth(120)
        self.punch_btn.clicked.connect(lambda: self._select_tool("punch"))
        self.punch_label = QLabel("Seçilmedi")
        self.punch_label.setObjectName("mute")
        self.punch_label.setStyleSheet("font-size: 11px; font-weight: 600;")

        # Kalıp seç butonu
        self.die_btn = QPushButton("Kalıp Seç")
        self.die_btn.setObjectName("primary")
        self.die_btn.setMinimumWidth(120)
        self.die_btn.clicked.connect(lambda: self._select_tool("die"))
        self.die_label = QLabel("Seçilmedi")
        self.die_label.setObjectName("mute")
        self.die_label.setStyleSheet("font-size: 11px; font-weight: 600;")

        tool_row1.addWidget(self.punch_btn, 1)
        tool_row1.addWidget(self.punch_label, 1)
        tool_row1.addWidget(self.die_btn, 1)
        tool_row1.addWidget(self.die_label, 1)
        tool_layout.addLayout(tool_row1)

        tool_row2 = QHBoxLayout()
        tool_row2.setSpacing(10)

        self.upper_holder_btn = QPushButton("Üst Tutucu")
        self.upper_holder_btn.setObjectName("ghost")
        self.upper_holder_btn.clicked.connect(lambda: self._select_tool("upper_holder"))
        self.upper_holder_label = QLabel("Seçilmedi")
        self.upper_holder_label.setObjectName("mute")
        self.upper_holder_label.setStyleSheet("font-size: 11px;")

        self.lower_holder_btn = QPushButton("Alt Tutucu")
        self.lower_holder_btn.setObjectName("ghost")
        self.lower_holder_btn.clicked.connect(lambda: self._select_tool("lower_holder"))
        self.lower_holder_label = QLabel("Seçilmedi")
        self.lower_holder_label.setObjectName("mute")
        self.lower_holder_label.setStyleSheet("font-size: 11px;")

        tool_row2.addWidget(self.upper_holder_btn, 1)
        tool_row2.addWidget(self.upper_holder_label, 1)
        tool_row2.addWidget(self.lower_holder_btn, 1)
        tool_row2.addWidget(self.lower_holder_label, 1)
        tool_layout.addLayout(tool_row2)

        body.addWidget(tool_card)

        self.thickness = Field("Kalınlık (t)", "mm", 3.0, 2)
        self.v_die = Field("V kalıp genişliği", "mm", 24.0, 1)
        body.addWidget(FieldRow(self.thickness, self.v_die))

        self.radius = Field("İç yarıçap (R)", "mm", 3.0, 2)
        self.angle = Field("Büküm açısı", "°", 90.0, 1)
        body.addWidget(FieldRow(self.radius, self.angle))

        self.leg_a = Field("Kenar A", "mm", 50.0, 1)
        self.leg_b = Field("Kenar B", "mm", 50.0, 1)
        body.addWidget(FieldRow(self.leg_a, self.leg_b))

        self.bend_len = Field("Büküm boyu", "m", 1.0, 2)

        hint = QLabel("Kenar ölçüleri dış ölçü (kalıp köşesine kadar) alınır.")
        hint.setObjectName("mute")
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 11px;")
        body.addWidget(self.bend_len)
        body.addWidget(hint)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.suggest_btn = QPushButton("V kalıbı öner")
        self.suggest_btn.setObjectName("primary")
        self.suggest_btn.clicked.connect(self._suggest_die)
        self.reset_btn = QPushButton("Sıfırla")
        self.reset_btn.setObjectName("ghost")
        self.reset_btn.clicked.connect(self._reset)
        actions.addWidget(self.suggest_btn)
        actions.addWidget(self.reset_btn)
        actions.addStretch(1)
        body.addLayout(actions)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        # --- sag panel --------------------------------------------------
        right = QVBoxLayout()
        right.setSpacing(14)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_flat = StatTile("AÇINIM (DÜZ BOY)", "mm", theme.OK)
        self.t_ba = StatTile("BÜKÜM PAYI (BA)", "mm", theme.ACCENT)
        self.t_bd = StatTile("KESİNTİ (BD)", "mm", theme.VIOLET)
        self.t_ton = StatTile("TONAJ", "t/m", theme.WARN)
        stats.addWidget(self.t_flat, 0, 0)
        stats.addWidget(self.t_ba, 0, 1)
        stats.addWidget(self.t_bd, 0, 2)
        stats.addWidget(self.t_ton, 0, 3)

        self.s_k = StatTile("K FAKTÖRÜ", "", theme.TEXT_DIM, big=False)
        self.s_min = StatTile("EN KÜÇÜK KENAR", "mm", theme.TEXT_DIM, big=False)
        self.s_rmin = StatTile("EN KÜÇÜK İÇ R", "mm", theme.TEXT_DIM, big=False)
        self.s_spring = StatTile("YAY GERİ (TAHMİN)", "°", theme.TEXT_DIM, big=False)
        stats.addWidget(self.s_k, 1, 0)
        stats.addWidget(self.s_min, 1, 1)
        stats.addWidget(self.s_rmin, 1, 2)
        stats.addWidget(self.s_spring, 1, 3)
        right.addLayout(stats)

        prev_card = Card()
        prev_layout = QVBoxLayout(prev_card)
        prev_layout.setContentsMargins(14, 12, 14, 12)
        prev_layout.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(SectionLabel("Kesit ve açınım"))
        head.addStretch(1)
        self.die_hint = QLabel("")
        self.die_hint.setObjectName("mute")
        self.die_hint.setStyleSheet("font-size: 11px;")
        head.addWidget(self.die_hint)

        self.view_btns: list[QPushButton] = []
        for i, label in enumerate(("2B", "3B")):
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedSize(38, 26)
            btn.clicked.connect(lambda _c=False, idx=i: self._set_view(idx))
            head.addWidget(btn)
            self.view_btns.append(btn)
        prev_layout.addLayout(head)

        self.preview = BendPreview()
        self.preview3d = Bend3DView()
        self.view_stack = QStackedWidget()
        self.view_stack.addWidget(self.preview)
        self.view_stack.addWidget(self.preview3d)
        prev_layout.addWidget(self.view_stack, 1)
        self._set_view(0)
        right.addWidget(prev_card, 1)

        self.warn_card = Card()
        warn_layout = QVBoxLayout(self.warn_card)
        warn_layout.setContentsMargins(14, 12, 14, 12)
        warn_layout.setSpacing(6)
        warn_layout.addWidget(SectionLabel("Kontroller"))
        self.warns = WarnBox()
        warn_layout.addWidget(self.warns)
        right.addWidget(self.warn_card, 0)

        root.addLayout(right, 1)

        for field in (self.thickness, self.v_die, self.radius, self.angle,
                      self.leg_a, self.leg_b, self.bend_len):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.mat.currentIndexChanged.connect(lambda _i: self.refresh())

    # ------------------------------------------------------------------
    def _set_view(self, index: int) -> None:
        self.view_stack.setCurrentIndex(index)
        active = (
            f"QPushButton {{ background: {theme.ACCENT}; color: #04121F; border: none;"
            f" border-radius: 6px; font-weight: 700; font-size: 10px; }}"
        )
        idle = (
            f"QPushButton {{ background: transparent; color: {theme.TEXT_DIM};"
            f" border: 1px solid {theme.BORDER}; border-radius: 6px; font-size: 10px; }}"
            f"QPushButton:hover {{ color: {theme.TEXT}; }}"
        )
        for i, btn in enumerate(self.view_btns):
            btn.setStyleSheet(active if i == index else idle)

    def _reset(self) -> None:
        self.mat.set_current_text("S235 Yumusak Celik")
        self.thickness.set_value(3.0)
        self.v_die.set_value(24.0)
        self.radius.set_value(3.0)
        self.angle.set_value(90.0)
        self.leg_a.set_value(50.0)
        self.leg_b.set_value(50.0)
        self.bend_len.set_value(1.0)
        self.punch_btn.setText("Ponson Seç")
        self.punch_label.setText("Seçilmedi")
        self.die_btn.setText("Kalıp Seç")
        self.die_label.setText("Seçilmedi")
        self.upper_holder_btn.setText("Üst Tutucu")
        self.upper_holder_label.setText("Seçilmedi")
        self.lower_holder_btn.setText("Alt Tutucu")
        self.lower_holder_label.setText("Seçilmedi")
        self._selected_punch = None
        self._selected_die = None
        self._selected_upper_holder = None
        self._selected_lower_holder = None
        self.refresh()

    def _select_tool(self, tool_type: str):
        """Takım seçme dialogu açar."""
        from .tooling import get_punches, get_dies, get_holders

        if tool_type == "punch":
            tools = get_punches(ToolStyle.PROMECAM)
            dlg = ToolSelectorDialog(self, "Ponson Seç", tools, "punch")
            if dlg.exec():
                self._selected_punch = dlg.selected_tool
                self.punch_btn.setText(f"Ponson: {self._selected_punch.code}")
                self.punch_label.setText(f"{self._selected_punch.name} ({self._selected_punch.length:.0f}mm, {self._selected_punch.angle}°)")
        elif tool_type == "die":
            tools = get_dies(ToolStyle.PROMECAM)
            dlg = ToolSelectorDialog(self, "Kalıp Seç", tools, "die")
            if dlg.exec():
                self._selected_die = dlg.selected_tool
                self.die_btn.setText(f"Kalıp: {self._selected_die.code}")
                self.die_label.setText(f"{self._selected_die.name} (V{self._selected_die.v_opening}, {self._selected_die.length:.0f}mm)")
        elif tool_type == "upper_holder":
            tools = get_holders(ToolStyle.PROMECAM)
            dlg = ToolSelectorDialog(self, "Üst Tutucu Seç", tools, "holder")
            if dlg.exec():
                self._selected_upper_holder = dlg.selected_tool
                self.upper_holder_btn.setText(f"Üst: {self._selected_upper_holder.code}")
                self.upper_holder_label.setText(f"{self._selected_upper_holder.name} ({self._selected_upper_holder.length:.0f}mm)")
        elif tool_type == "lower_holder":
            tools = get_holders(ToolStyle.PROMECAM)
            dlg = ToolSelectorDialog(self, "Alt Tutucu Seç", tools, "holder")
            if dlg.exec():
                self._selected_lower_holder = dlg.selected_tool
                self.lower_holder_btn.setText(f"Alt: {self._selected_lower_holder.code}")
                self.lower_holder_label.setText(f"{self._selected_lower_holder.name} ({self._selected_lower_holder.length:.0f}mm)")

    def selected_tool_codes(self) -> tuple[str, str]:
        """Secili ponsan ve kalip kodlarini dondurur; secili yoksa bos."""
        return (self._selected_punch.code if self._selected_punch else "",
                self._selected_die.code if self._selected_die else "")

    def tool_state(self) -> dict:
        """Secili takimlarin kodlarini dondurur (proje kaydi icin)."""
        return {
            "punch": self._selected_punch.code if self._selected_punch else "",
            "die": self._selected_die.code if self._selected_die else "",
            "upper_holder": self._selected_upper_holder.code if self._selected_upper_holder else "",
            "lower_holder": self._selected_lower_holder.code if self._selected_lower_holder else "",
        }

    def set_tool_codes(self, codes: dict) -> None:
        """Kayitli takim kodlarini secer ve etiketleri gunceller."""
        from .tooling import get_tool

        self._selected_punch = get_tool(codes.get("punch", ""))
        self._selected_die = get_tool(codes.get("die", ""))
        self._selected_upper_holder = get_tool(codes.get("upper_holder", ""))
        self._selected_lower_holder = get_tool(codes.get("lower_holder", ""))

        dugme = ((self.punch_btn, self.punch_label, "Ponson Seç", "Ponson", self._selected_punch),
                 (self.die_btn, self.die_label, "Kalıp Seç", "Kalıp", self._selected_die),
                 (self.upper_holder_btn, self.upper_holder_label, "Üst Tutucu", "Üst", self._selected_upper_holder),
                 (self.lower_holder_btn, self.lower_holder_label, "Alt Tutucu", "Alt", self._selected_lower_holder))
        for btn, etiket, bos_btn, on_ek, tool in dugme:
            if tool is None:
                btn.setText(bos_btn)
                etiket.setText("Seçilmedi")
            else:
                btn.setText(f"{on_ek}: {tool.code}")
                ek = ""
                if tool.tool_type == ToolType.DIE:
                    ek = f"V{tool.v_opening}, {tool.length:.0f}mm"
                elif tool.tool_type == ToolType.PUNCH:
                    ek = f"{tool.length:.0f}mm, {tool.angle}°"
                else:
                    ek = f"{tool.length:.0f}mm"
                etiket.setText(f"{tool.name} ({ek})")

    def _suggest_die(self) -> None:
        t = self.thickness.value()
        uyarilar: list[str] = []
        options = recommend_die(t, uyarilar)
        if options:
            ideal = min(options, key=lambda v: abs(v - 8 * t))
            self.v_die.set_value(ideal)
            self.refresh()
        if uyarilar:
            QMessageBox.information(self, "V kalıbı önerisi", "\n".join(uyarilar))

    # ------------------------------------------------------------------
    def _unit_factor(self) -> float:
        return 1.0 if self._unit == "mm" else 1.0 / INCH

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        # hedef birim mm ise degerler 25.4 ile carpilir, ince ise bolunur
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.v_die, self.radius, self.leg_a, self.leg_b):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self._apply_preview_units()
        self.refresh()

    def _apply_preview_units(self) -> None:
        suffix = "mm" if self._unit == "mm" else "in"
        self.preview.set_units(1.0 / self._to_mm(), suffix)
        self.preview3d.set_units(1.0 / self._to_mm(), suffix)

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def current(self) -> SingleBend:
        """Girdileri mm'ye cevirip hesaplar (tonaj formulu mm ister)."""
        m = self._to_mm()
        # Secilen punch/die kodlarini al
        punch_code, die_code = self.selected_tool_codes()

        return SingleBend(
            material=self.mat.current_text(),
            thickness=max(0.0, self.thickness.value() * m),
            v_die=max(0.0, self.v_die.value() * m),
            radius=max(0.0, self.radius.value() * m),
            angle=max(0.0, min(180.0, self.angle.value())),
            leg_a=max(0.0, self.leg_a.value() * m),
            leg_b=max(0.0, self.leg_b.value() * m),
            length_m=max(0.0, self.bend_len.value()),
            punch_code=punch_code,
            die_code=die_code,
        ).compute()

    def export_pdf(self, path: str) -> None:
        report.export_bend(path, self.current())

    def refresh(self) -> None:
        bend = self.current()
        k = 1.0 / self._to_mm()
        suffix = "mm" if self._unit == "mm" else "in"

        self.t_flat.set_value(fmt(bend.flat * k, 2), suffix)
        self.t_ba.set_value(fmt(bend.allowance * k, 2), suffix)
        self.t_bd.set_value(fmt(bend.deduction * k, 2), suffix)
        self.t_ton.set_value(fmt(bend.tonnage_t * max(1e-9, self.bend_len.value()), 1), "t")

        self.s_k.set_value(fmt(bend.k, 3))
        self.s_min.set_value(fmt(bend.min_flange * k, 1), suffix)
        self.s_rmin.set_value(fmt(bend.r_min * k, 2), suffix)
        self.s_spring.set_value(fmt(bend.springback_deg, 2), "°")

        t_mm = self.thickness.value() * self._to_mm()
        uyarilar: list[str] = []
        options = recommend_die(t_mm, uyarilar)
        if options:
            metin = ("Önerilen V: "
                     + ", ".join(fmt(v * k, 0) for v in options) + f" {suffix}")
            if uyarilar:
                metin += " · " + uyarilar[0]
            self.die_hint.setText(metin)
        elif uyarilar:
            self.die_hint.setText(uyarilar[0])

        self.warns.set_warnings(bend.warnings)
        self.warn_card.setVisible(bool(bend.warnings))
        self.preview.set_bend(bend)
        self.preview3d.set_bend(bend)


# ===========================================================================
# Profil sekmesi
# ===========================================================================

class _SegmentRow(QWidget):
    removed = Signal(object)

    def __init__(self, index: int, length: float, angle: float,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.index = index
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.length = Field(f"Kenar {index + 1}", "mm", length, 1)
        self.angle = Field("Büküm", "°", angle, 1)
        layout.addWidget(self.length, 1)
        layout.addWidget(self.angle, 1)

        self.remove_btn = QPushButton("✕")
        self.remove_btn.setObjectName("danger")
        self.remove_btn.setFixedWidth(28)
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(lambda: self.removed.emit(self))
        layout.addWidget(self.remove_btn, 0, Qt.AlignmentFlag.AlignBottom)


class ProfileTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._rows: list[_SegmentRow] = []
        self._build()
        self._seed()
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # --- sol: kenar listesi ----------------------------------------
        left = QVBoxLayout()
        left.setSpacing(14)

        setup_card, _o, setup_body = _card_with_title(
            "Malzeme ve kalıp", "Tüm kenarlar için ortak değerler.")
        self.mat = ComboField("Malzeme", material_names())
        setup_body.addWidget(self.mat)
        self.thickness = Field("Kalınlık (t)", "mm", 2.0, 2)
        self.v_die = Field("V kalıp", "mm", 16.0, 1)
        self.radius = Field("İç yarıçap (R)", "mm", 2.0, 2)
        setup_body.addWidget(FieldRow(self.thickness, self.v_die))
        setup_body.addWidget(self.radius)
        self.punch = ComboField("Ponsan", [t.code for t in get_tools_by_type(ToolType.PUNCH)])
        self.die = ComboField("Kalıp", [t.code for t in get_tools_by_type(ToolType.DIE)])
        setup_body.addWidget(FieldRow(self.punch, self.die))
        setup_body.addStretch(1)
        left.addWidget(setup_card, 0)

        seg_card, _o2, seg_body = _card_with_title(
            "Kenarlar", "Kenar uzunluğu ve ardından gelen büküm açısı.")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setStyleSheet("background: transparent;")
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        self.rows_layout = QVBoxLayout(holder)
        self.rows_layout.setContentsMargins(0, 0, 4, 0)
        self.rows_layout.setSpacing(10)
        self.rows_layout.addStretch(1)
        scroll.setWidget(holder)
        seg_body.addWidget(scroll, 1)

        row_actions = QHBoxLayout()
        add_btn = QPushButton("+ Kenar ekle")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add_row)
        row_actions.addWidget(add_btn)
        row_actions.addStretch(1)
        seg_body.addLayout(row_actions)
        left.addWidget(seg_card, 1)

        root.addLayout(left, 0)

        # --- sag --------------------------------------------------------
        right = QVBoxLayout()
        right.setSpacing(14)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_flat = StatTile("TOPLAM AÇINIM", "mm", theme.OK)
        self.t_bends = StatTile("BÜKÜM SAYISI", "adet", theme.ACCENT)
        self.t_ded = StatTile("TOPLAM KESİNTİ", "mm", theme.VIOLET)
        stats.addWidget(self.t_flat, 0, 0)
        stats.addWidget(self.t_bends, 0, 1)
        stats.addWidget(self.t_ded, 0, 2)
        right.addLayout(stats)

        prev_card = Card()
        prev_layout = QVBoxLayout(prev_card)
        prev_layout.setContentsMargins(14, 12, 14, 12)
        prev_layout.addWidget(SectionLabel("Katlanmış profil ve açınım"))
        self.preview = ProfilePreview()
        prev_layout.addWidget(self.preview, 1)
        right.addWidget(prev_card, 1)

        self.warn_card = Card()
        warn_layout = QVBoxLayout(self.warn_card)
        warn_layout.setContentsMargins(14, 12, 14, 12)
        warn_layout.setSpacing(6)
        warn_layout.addWidget(SectionLabel("Kontroller"))
        self.warns = WarnBox()
        warn_layout.addWidget(self.warns)
        right.addWidget(self.warn_card, 0)

        root.addLayout(right, 1)

        for field in (self.thickness, self.v_die, self.radius):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.mat.currentIndexChanged.connect(lambda _i: self.refresh())

    # ------------------------------------------------------------------
    def _seed(self) -> None:
        for length, angle in ((60, 90), (40, 90), (60, 0)):
            self._append(length, angle)

    def _append(self, length: float, angle: float) -> None:
        row = _SegmentRow(len(self._rows), length, angle)
        row.removed.connect(self._remove_row)
        row.length.valueChanged.connect(lambda _v: self.refresh())
        row.angle.valueChanged.connect(lambda _v: self.refresh())
        self._rows.append(row)
        self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)

    def _add_row(self) -> None:
        angle = 0.0 if self._rows else 90.0
        self._append(40.0, angle)
        if len(self._rows) > 1:
            self._rows[-2].angle.set_value(90.0)
        self.refresh()

    def _remove_row(self, row: _SegmentRow) -> None:
        if len(self._rows) <= 1:
            return
        self._rows.remove(row)
        self.rows_layout.removeWidget(row)
        row.setParent(None)
        row.deleteLater()
        self._reindex()
        self.refresh()

    def _reindex(self) -> None:
        for i, row in enumerate(self._rows):
            row.index = i
            row.length.set_suffix(f"Kenar {i + 1}")

    def set_segments(self, segments) -> None:
        """Sablondan gelen kenarlari (uzunluk, aci) listeye yazar."""
        m = self._to_mm()
        for row in self._rows:
            self.rows_layout.removeWidget(row)
            row.setParent(None)
            row.deleteLater()
        self._rows.clear()
        for seg in segments:
            self._append(seg.length / m, seg.angle)
        if not self._rows:
            self._append(40.0, 0.0)
        self._reindex()
        self.refresh()

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.v_die, self.radius):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        for row in self._rows:
            value = row.length.value() * factor
            row.length.set_unit(suffix)
            row.length.set_decimals(4 if unit != "mm" else row.length.base_decimals)
            row.length.set_value(value)
        self._unit = unit
        self.refresh()

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def selected_tool_codes(self) -> tuple[str, str]:
        """Profil sekmesinde secili ponsan ve kalip kodlarini dondurur."""
        return self.punch.current_text(), self.die.current_text()

    def tool_state(self) -> dict:
        """Secili takimlarin kodlarini dondurur (proje kaydi icin)."""
        return {
            "punch": self.punch.current_text(),
            "die": self.die.current_text(),
            "upper_holder": "",
            "lower_holder": "",
        }

    def set_tool_codes(self, codes: dict) -> None:
        """Kayitli takim kodlarini combo alanlarina yazar."""
        if not isinstance(codes, dict):
            return
        for anahtar, combo in (("punch", self.punch), ("die", self.die)):
            deger = codes.get(anahtar)
            if deger:
                combo.set_current_text(str(deger))

    def segments(self) -> list[ProfileSegment]:
        """Kenarlari mm'ye cevirip dondurur (hesap her zaman mm)."""
        m = self._to_mm()
        segs: list[ProfileSegment] = []
        for i, row in enumerate(self._rows):
            is_last = i == len(self._rows) - 1
            angle = 0.0 if is_last else max(1.0, min(179.0, row.angle.value()))
            segs.append(ProfileSegment(max(0.0, row.length.value() * m), angle))
        return segs

    def export_pdf(self, path: str) -> None:
        segs = self.segments()
        m = self._to_mm()
        res = compute_profile(
            segs, self.mat.current_text(),
            max(0.01, self.thickness.value() * m),
            max(0.0, self.radius.value() * m),
            max(0.0, self.v_die.value() * m),
        )
        report.export_profile(path, res, segs, self.mat.current_text(),
                              max(0.01, self.thickness.value() * m),
                              max(0.0, self.radius.value() * m),
                              max(0.0, self.v_die.value() * m))

    def refresh(self) -> None:
        segs = self.segments()
        m = self._to_mm()
        k = 1.0 / m
        suffix = "mm" if self._unit == "mm" else "in"
        res = compute_profile(
            segs, self.mat.current_text(),
            max(0.01, self.thickness.value() * m),
            max(0.0, self.radius.value() * m),
            max(0.0, self.v_die.value() * m),
        )
        self.t_flat.set_value(fmt(res.flat * k, 1), suffix)
        self.t_bends.set_value(str(res.bends), "adet")
        self.t_ded.set_value(fmt(sum(res.deductions) * k, 1), suffix)
        self.warns.set_warnings(res.warnings)
        self.warn_card.setVisible(bool(res.warnings))
        self.preview.set_profile(res, segs, max(0.01, self.thickness.value() * m))


# ===========================================================================
# Koni sekmesi
# ===========================================================================

class ConeTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Kesik koni", "Sac kalınlığı nötr çapa göre düşülür.")
        self.d1 = Field("Büyük çap (D1)", "mm", 300.0, 1)
        self.d2 = Field("Küçük çap (D2)", "mm", 150.0, 1)
        body.addWidget(self.d1)
        body.addWidget(self.d2)
        self.h = Field("Yükseklik (H)", "mm", 200.0, 1)
        self.t = Field("Kalınlık (t)", "mm", 1.5, 2)
        body.addWidget(FieldRow(self.h, self.t))
        self.pieces = Field("Parça sayısı", "adet", 1, 0)
        self.ref = ComboField("Ölçü referansı", ["Dış ölçü", "İç ölçü"])
        body.addWidget(FieldRow(self.pieces, self.ref))
        body.addStretch(1)
        left.addWidget(card, 0)

        note = QLabel("Açınım, sacın nötr ekseni üzerinden hesaplanır; "
                      "kesim payı için kenar boşluğu eklemeyi unutmayın.")
        note.setObjectName("mute")
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 11px;")
        left.addWidget(note)
        left.addStretch(1)

        root.addLayout(left, 0)

        right = QVBoxLayout()
        right.setSpacing(14)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_sector = StatTile("AÇINIM AÇISI", "°", theme.OK)
        self.t_rbig = StatTile("BÜYÜK YAY R", "mm", theme.ACCENT)
        self.t_rsmall = StatTile("KÜÇÜK YAY R", "mm", theme.ACCENT)
        self.t_slant = StatTile("HAT UZUNLUĞU", "mm", theme.VIOLET)
        stats.addWidget(self.t_sector, 0, 0)
        stats.addWidget(self.t_rbig, 0, 1)
        stats.addWidget(self.t_rsmall, 0, 2)
        stats.addWidget(self.t_slant, 0, 3)

        self.s_chord_big = StatTile("BÜYÜK KİRİŞ", "mm", theme.TEXT_DIM, big=False)
        self.s_chord_small = StatTile("KÜÇÜK KİRİŞ", "mm", theme.TEXT_DIM, big=False)
        self.s_piece = StatTile("PARÇA BAŞI AÇI", "°", theme.TEXT_DIM, big=False)
        self.s_dm = StatTile("NÖTR ÇAPLAR", "mm", theme.TEXT_DIM, big=False)
        stats.addWidget(self.s_chord_big, 1, 0)
        stats.addWidget(self.s_chord_small, 1, 1)
        stats.addWidget(self.s_piece, 1, 2)
        stats.addWidget(self.s_dm, 1, 3)
        right.addLayout(stats)

        prev_card = Card()
        prev_layout = QVBoxLayout(prev_card)
        prev_layout.setContentsMargins(14, 12, 14, 12)
        prev_layout.addWidget(SectionLabel("Açınım ve ön görünüş"))
        self.preview = ConePreview()
        prev_layout.addWidget(self.preview, 1)
        right.addWidget(prev_card, 1)

        self.warn_card = Card()
        warn_layout = QVBoxLayout(self.warn_card)
        warn_layout.setContentsMargins(14, 12, 14, 12)
        warn_layout.setSpacing(6)
        warn_layout.addWidget(SectionLabel("Kontroller"))
        self.warns = WarnBox()
        warn_layout.addWidget(self.warns)
        right.addWidget(self.warn_card, 0)

        root.addLayout(right, 1)

        for field in (self.d1, self.d2, self.h, self.t, self.pieces):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.ref.currentIndexChanged.connect(lambda _i: self.refresh())

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def _apply_preview_units(self) -> None:
        self.preview.set_units(1.0 / self._to_mm(),
                               "mm" if self._unit == "mm" else "in")

    def _res(self):
        m = self._to_mm()
        return compute_cone(
            self.d1.value() * m, self.d2.value() * m, self.h.value() * m,
            max(0.0, self.t.value() * m), int(max(1, self.pieces.value())),
            inner_ref=self.ref.current_text() == "İç ölçü",
        )

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.d1, self.d2, self.h, self.t):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self._apply_preview_units()
        self.refresh()

    def export_pdf(self, path: str) -> None:
        m = self._to_mm()
        report.export_cone(path, self._res(), self.d1.value() * m, self.d2.value() * m,
                           self.h.value() * m, max(0.0, self.t.value() * m))

    def refresh(self) -> None:
        res = self._res()
        k = 1.0 / self._to_mm()
        suffix = "mm" if self._unit == "mm" else "in"
        self.t_sector.set_value(fmt(res.sector_deg, 1), "°")
        self.t_rbig.set_value(fmt(res.r_big * k, 1), suffix)
        self.t_rsmall.set_value(fmt(res.r_small * k, 1), suffix)
        self.t_slant.set_value(fmt(res.slant * k, 1), suffix)
        self.s_chord_big.set_value(fmt(res.chord_big * k, 1), suffix)
        self.s_chord_small.set_value(fmt(res.chord_small * k, 1), suffix)
        self.s_piece.set_value(fmt(res.sector_per_piece, 1), "°")
        self.s_dm.set_value(
            f"{fmt(res.d_big_neutral * k, 0)} / {fmt(res.d_small_neutral * k, 0)}", suffix)
        self.warns.set_warnings(res.warnings)
        self.warn_card.setVisible(bool(res.warnings))
        self.preview.set_cone(res)


# ===========================================================================
# Carpışma Kontrolü Sekmesi
# ===========================================================================

class CollisionTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Çarpışma Kontrolü", "Ponson, kalıp, tutucu ve makine çarpışmalarını kontrol edin.")

        self.mat = ComboField("Malzeme", material_names())
        body.addWidget(self.mat)

        self.thickness = Field("Kalınlık (t)", "mm", 3.0, 2)
        self.v_die = Field("V kalıp", "mm", 24.0, 1)
        self.radius = Field("İç yarıçap (R)", "mm", 3.0, 2)
        body.addWidget(FieldRow(self.thickness, self.v_die))
        body.addWidget(self.radius)

        self.punch = ComboField("Ponson", [t.code for t in get_tools_by_type(ToolType.PUNCH)])
        self.die = ComboField("Kalıp", [t.code for t in get_tools_by_type(ToolType.DIE)])
        self.upper_holder = ComboField("Üst Tutucu", [""] + [t.code for t in get_tools_by_type(ToolType.HOLDER)])
        self.lower_holder = ComboField("Alt Tutucu", [""] + [t.code for t in get_tools_by_type(ToolType.HOLDER)])
        body.addWidget(FieldRow(self.punch, self.die))
        body.addWidget(FieldRow(self.upper_holder, self.lower_holder))

        self.machine = ComboField("Makine", [""] + [m.name for m in list_machines()])
        body.addWidget(self.machine)

        self.profile_type = ComboField("Profil Tipi", ["u_channel", "z_profile", "omega", "corner_bend_l", "j_profile", "hat_profile", "c_profile"])
        body.addWidget(self.profile_type)

        # Profil parametreleri icin dinamik alanlar
        self.param_fields = {}
        self.params_container = QVBoxLayout()
        body.addLayout(self.params_container)
        self._update_param_fields()

        self.profile_type.currentIndexChanged.connect(self._update_param_fields)

        btn_check = QPushButton("Çarpışma Kontrol Et")
        btn_check.setObjectName("primary")
        btn_check.clicked.connect(self.check_collisions)
        body.addWidget(btn_check)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        # Sag panel - Sonuclar
        right = QVBoxLayout()
        right.setSpacing(14)

        preview_card = Card()
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(14, 12, 14, 12)
        preview_layout.setSpacing(6)
        preview_layout.addWidget(SectionLabel("Çarpışma Görseli"))
        self.preview = CollisionPreview()
        preview_layout.addWidget(self.preview)
        right.addWidget(preview_card, 1)

        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setFont(theme.mono_font(10))
        self.results_text.setMinimumHeight(180)

        result_card = Card()
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(14, 12, 14, 12)
        result_layout.addWidget(SectionLabel("Çarpışma Raporu"))
        result_layout.addWidget(self.results_text)
        right.addWidget(result_card, 1)

        root.addLayout(right, 1)

        for field in (self.thickness, self.v_die, self.radius):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.mat.currentIndexChanged.connect(lambda _i: self.refresh())
        for combo in (self.profile_type, self.punch, self.die, self.machine,
                      self.upper_holder, self.lower_holder):
            combo.currentIndexChanged.connect(lambda _i: self.refresh())

    def _update_param_fields(self) -> None:
        self.param_fields = _fill_profile_params(
            self.params_container, self.profile_type.current_text(), self._unit)
        for field in self.param_fields.values():
            field.valueChanged.connect(lambda _v: self.refresh())

    def refresh(self) -> None:
        self.check_collisions()

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.v_die, self.radius):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        for name, field in self.param_fields.items():
            if name == "angle":
                continue
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self.refresh()

    def check_collisions(self) -> None:
        from .collision import check_sequence_collisions, Severity
        from .profiles import calculate_profile, create_profile_segments

        try:
            # Profil parametrelerini topla
            m = self._to_mm()
            params = {}
            for name, field in self.param_fields.items():
                params[name] = field.value() if name == "angle" else field.value() * m

            ptype = self.profile_type.current_text()
            mat = self.mat.current_text()
            thickness = self.thickness.value() * m
            v_die = self.v_die.value() * m
            radius = self.radius.value() * m
            punch_code = self.punch.current_text()
            die_code = self.die.current_text()
            upper_holder = self.upper_holder.current_text() or None
            lower_holder = self.lower_holder.current_text() or None
            machine_name = self.machine.current_text() or None

            # Profil hesapla
            segs = create_profile_segments(ptype, params)
            calc = calculate_profile(ptype, params, mat, thickness, radius, v_die)

            # Carpışma kontrolu
            report = check_sequence_collisions(
                calc, mat, thickness, radius, v_die,
                punch_code, die_code, machine_name,
                upper_holder, lower_holder
            )
            self.preview.set_scene(self._collision_scene(
                calc, thickness, radius, punch_code, die_code, report,
                machine_name or "", upper_holder or "", lower_holder or ""))

            # Sonucu goster
            lines = [f"Toplam kontrol: {report.total_checked}"]
            if report.has_errors:
                lines.append(f"HATALAR: {len([c for c in report.collisions if c.severity == Severity.ERROR])}")
            if report.has_warnings:
                lines.append(f"UYARILAR: {len([c for c in report.collisions if c.severity == Severity.WARNING])}")

            for c in report.collisions:
                icon = "❌" if c.severity == Severity.ERROR else "⚠️"
                lines.append(f"{icon} [{c.collision_type.value}] {c.description}")
                if c.suggestion:
                    lines.append(f"   Öneri: {c.suggestion}")

            self.results_text.setPlainText("\n".join(lines))

        except Exception as e:
            log_error("Çarpışma", e)
            self.preview.set_scene(None)
            self.results_text.setPlainText(f"Hata: {e}")

    def _collision_scene(self, calc, thickness: float, radius: float,
                         punch_code: str, die_code: str, report,
                         machine_name: str = "", upper_holder_code: str = "",
                         lower_holder_code: str = "") -> dict:
        """Çarpışma raporu için 2B kesit geometrisini hazırlar."""
        from .collision import (
            die_polygon, get_tool, holder_polygon, part_profile_polygons,
            polygon_bbox, punch_polygon,
        )
        from .machine import get_machine

        segments = calc.segments
        parcalar = part_profile_polygons(calc, radius, thickness)
        dis = parcalar[0] if parcalar else []
        ic = parcalar[1] if len(parcalar) > 1 else []
        punch = get_tool(punch_code)
        die = get_tool(die_code)
        ust = get_tool(upper_holder_code) if upper_holder_code else None
        alt = get_tool(lower_holder_code) if lower_holder_code else None
        makine = get_machine(machine_name) if machine_name else None
        bendler = [seg for seg in segments[:-1] if seg.angle > 0]
        bg = [max(0.0, seg.length - 10.0) for seg in bendler]

        px = py = cx = cy = 0.0
        punch_poly: list = []
        upper_poly: list = []
        lower_poly: list = []
        if bendler:
            seg = bendler[0]
            a = math.radians(seg.angle)
            r_mid = max(0.4, radius + thickness / 2.0)
            s = r_mid * math.tan(a / 2.0)
            cx, cy = -s, r_mid
            px, py = cx, cy + r_mid + 50.0
            if punch:
                punch_poly = punch_polygon(punch, px, py, 0.0)
            if ust:
                upper_poly = holder_polygon(ust, px, py + 100.0)
            if alt:
                lower_poly = holder_polygon(alt, 0.0, -50.0)
        die_poly = die_polygon(die, 0.0, 0.0) if die else []
        pbbox = polygon_bbox(dis) if dis else None

        markers = []
        for c in report.collisions:
            tur = c.collision_type.value
            sev = c.severity.value
            if tur in ("punch_part", "punch_die", "punch_holder"):
                x, y = px, py
            elif tur in ("die_part", "die_holder"):
                x, y = 0.0, 0.0
            elif tur == "part_backgauge":
                i = max(0, min(c.step if c.step >= 0 else 0, len(bg) - 1))
                x, y = (bg[i] if bg else 0.0), 0.0
            elif tur == "part_machine" and pbbox is not None:
                x, y = pbbox.max_x, pbbox.max_y
            else:
                x, y = cx, cy
            markers.append((x, y, sev, tur))

        scene = {
            "part_outer": dis,
            "part_inner": ic,
            "die": die_poly,
            "punch": punch_poly,
            "upper_holder": upper_poly,
            "lower_holder": lower_poly,
            "backgauges": bg,
            "markers": markers,
            "punch_code": punch_code,
            "die_code": die_code,
            "errors": sum(1 for c in report.collisions if c.severity.value == "error"),
            "warnings": sum(1 for c in report.collisions if c.severity.value == "warning"),
            "bends": len(bendler),
        }
        if makine is not None:
            scene["machine"] = {
                "throat_depth": makine.frame.throat_depth,
                "daylight": makine.daylight,
            }
        return scene

    def export_pdf(self, path: str) -> None:
        suffix = "mm" if self._unit == "mm" else "in"
        report.export_text(
            path, "Çarpışma raporu",
            f"{self.mat.current_text()} · t = {fmt(self.thickness.value(), 2)} {suffix}"
            f" · V = {fmt(self.v_die.value(), 1)} {suffix}",
            self.results_text.toPlainText().splitlines())


# ===========================================================================
# Büküm Sırası Optimizasyonu Sekmesi
# ===========================================================================

class OptimizerTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Optimizasyon Ayarları", "Büküm sırasını optimize edin: çarpışma, backgauge, takım değişimi.")

        self.mat = ComboField("Malzeme", material_names())
        body.addWidget(self.mat)

        self.thickness = Field("Kalınlık (t)", "mm", 3.0, 2)
        self.v_die = Field("V kalıp", "mm", 24.0, 1)
        self.radius = Field("İç yarıçap (R)", "mm", 3.0, 2)
        body.addWidget(FieldRow(self.thickness, self.v_die))
        body.addWidget(self.radius)

        self.profile_type = ComboField("Profil Tipi", ["u_channel", "z_profile", "omega", "corner_bend_l", "j_profile", "hat_profile", "c_profile"])
        body.addWidget(self.profile_type)

        self.param_fields = {}
        self.params_container = QVBoxLayout()
        body.addLayout(self.params_container)
        self._update_param_fields()
        self.profile_type.currentIndexChanged.connect(self._update_param_fields)

        self.punch = ComboField("Ponson", [t.code for t in get_tools_by_type(ToolType.PUNCH)])
        self.die = ComboField("Kalıp", [t.code for t in get_tools_by_type(ToolType.DIE)])
        body.addWidget(FieldRow(self.punch, self.die))

        self.machine = ComboField("Makine", [""] + [m.name for m in list_machines()])
        body.addWidget(self.machine)

        goal_card = Card()
        goal_layout = QVBoxLayout(goal_card)
        goal_layout.setContentsMargins(14, 12, 14, 12)
        goal_layout.setSpacing(8)
        goal_layout.addWidget(SectionLabel("Optimizasyon Hedefi"))

        from .optimizer import OptimizationGoal
        self.goal = ComboField("Hedef", [g.value for g in OptimizationGoal])
        goal_layout.addWidget(self.goal)

        body.addWidget(goal_card)

        btn_optimize = QPushButton("Optimize Et")
        btn_optimize.setObjectName("primary")
        btn_optimize.clicked.connect(self.optimize)
        body.addWidget(btn_optimize)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        # Sag panel
        right = QVBoxLayout()
        right.setSpacing(14)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_score = StatTile("OPT SKORU", "/100", theme.OK)
        self.t_bg_moves = StatTile("BACKGAUGE HAREKET", "adet", theme.ACCENT)
        self.t_tool_changes = StatTile("TAKIM DEĞİŞİMİ", "adet", theme.VIOLET)
        self.t_time = StatTile("TAHMİNİ SÜRE", "sn", theme.TEXT_DIM)
        stats.addWidget(self.t_score, 0, 0)
        stats.addWidget(self.t_bg_moves, 0, 1)
        stats.addWidget(self.t_tool_changes, 0, 2)
        stats.addWidget(self.t_time, 0, 3)
        right.addLayout(stats)

        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setFont(theme.mono_font(10))
        self.results_text.setMinimumHeight(300)

        result_card = Card()
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(14, 12, 14, 12)
        result_layout.addWidget(SectionLabel("Optimizasyon Detayı"))
        result_layout.addWidget(self.results_text)
        right.addWidget(result_card, 1)

        root.addLayout(right, 1)

        for field in (self.thickness, self.v_die, self.radius):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.mat.currentIndexChanged.connect(lambda _i: self.refresh())

    def _update_param_fields(self) -> None:
        self.param_fields = _fill_profile_params(
            self.params_container, self.profile_type.current_text(), self._unit)

    def refresh(self) -> None:
        self.optimize()

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.v_die, self.radius):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        for name, field in self.param_fields.items():
            if name == "angle":
                continue
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self.refresh()

    def optimize(self) -> None:
        from .optimizer import optimize_bend_sequence, OptimizationGoal, OptimizationConfig
        from .profiles import calculate_profile, create_profile_segments
        from .collision import check_sequence_collisions

        try:
            m = self._to_mm()
            params = {}
            for name, field in self.param_fields.items():
                params[name] = field.value() if name == "angle" else field.value() * m

            ptype = self.profile_type.current_text()
            mat = self.mat.current_text()
            thickness = self.thickness.value() * m
            v_die = self.v_die.value() * m
            radius = self.radius.value() * m
            punch_code = self.punch.current_text()
            die_code = self.die.current_text()
            machine_name = self.machine.current_text() or None

            goal = OptimizationGoal(self.goal.current_text())
            config = OptimizationConfig(goal=goal)

            calc = calculate_profile(ptype, params, mat, thickness, radius, v_die)

            punch_codes = [self.punch.current_text()] * len(calc.segments)
            die_codes = [self.die.current_text()] * len(calc.segments)

            seq = optimize_bend_sequence(calc, punch_codes, die_codes,
                                         machine_name=self.machine.current_text() or "",
                                         config=config)

            self.t_score.set_value(f"{seq.score:.1f}", "/100")
            self.t_bg_moves.set_value(str(seq.backgauge_moves), "adet")
            self.t_tool_changes.set_value(str(seq.tool_changes), "adet")
            self.t_time.set_value(f"{seq.estimated_cycle_time:.1f}", "sn")

            lines = [f"Skor: {seq.score:.1f}/100"]
            lines.append(f"Backgauge hareketleri: {seq.backgauge_moves}")
            lines.append(f"Takım değişimleri: {seq.tool_changes}")
            lines.append(f"Tahmini süre: {seq.estimated_cycle_time:.1f} sn")
            lines.append("")
            k = 1.0 / m
            suffix = "mm" if self._unit == "mm" else "in"
            lines.append(f"Sıralama (birim: {suffix}):")
            for i, step in enumerate(seq.steps):
                lines.append(f"  {i+1}. Segment {step.original_index+1}: "
                             f"{step.length * k:.1f} {suffix}, {step.angle:.1f}°, "
                             f"X={step.backgauge_x * k:.1f} {suffix}")
            lines.append("Not: Dayama X ön değerdir; R/Z ve yönü ESA S640 kendi hesaplar.")

            self.results_text.setPlainText("\n".join(lines))

        except Exception as e:
            log_error("Optimizasyon", e)
            self.results_text.setPlainText(f"Hata: {e}")

    def export_pdf(self, path: str) -> None:
        suffix = "mm" if self._unit == "mm" else "in"
        report.export_text(
            path, "Büküm sırası optimizasyonu",
            f"{self.mat.current_text()} · t = {fmt(self.thickness.value(), 2)} {suffix}"
            f" · hedef: {self.goal.current_text()}",
            self.results_text.toPlainText().splitlines())


# ===========================================================================
# Maliyet Tahmini Sekmesi
# ===========================================================================

class CostTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Maliyet Girdileri", "Malzeme, makine, işçilik ve overhead parametreleri.")

        self.mat = ComboField("Malzeme", material_names())
        body.addWidget(self.mat)

        self.thickness = Field("Kalınlık (mm)", "mm", 3.0, 2)
        self.width = Field("Genişlik (mm)", "mm", 1000.0, 0)
        self.length = Field("Uzunluk (mm)", "mm", 2000.0, 0)
        body.addWidget(FieldRow(self.thickness, self.width))
        body.addWidget(self.length)

        self.machine = ComboField("Makine", [""] + [m.name for m in list_machines()])
        body.addWidget(self.machine)
        self.punch = ComboField("Ponson", [t.code for t in get_tools_by_type(ToolType.PUNCH)])
        self.die = ComboField("Kalıp", [t.code for t in get_tools_by_type(ToolType.DIE)])
        body.addWidget(FieldRow(self.punch, self.die))

        self.bend_count = Field("Büküm Sayısı", "adet", 3, 0)
        self.setup_time = Field("Kurulum (dk)", "dk", 30.0, 1)
        body.addWidget(FieldRow(self.bend_count, self.setup_time))

        self.overhead = Field("Overhead (%)", "%", 15.0, 1)
        self.margin = Field("Kar Marjı (%)", "%", 20.0, 1)
        self.scrap = Field("Hurda (%)", "%", 5.0, 1)
        body.addWidget(FieldRow(self.overhead, self.margin))
        body.addWidget(self.scrap)

        btn_calc = QPushButton("Hesapla")
        btn_calc.setObjectName("primary")
        btn_calc.clicked.connect(self.calculate)
        body.addWidget(btn_calc)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        # Sag panel - Sonuclar
        right = QVBoxLayout()
        right.setSpacing(14)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_total = StatTile("GENEL TOPLAM", "TL", theme.OK)
        self.t_material = StatTile("MALZEME", "TL", theme.ACCENT, big=False)
        self.t_machine = StatTile("MAKİNE", "TL", theme.VIOLET, big=False)
        self.t_labor = StatTile("İŞÇİLİK", "TL", theme.TEXT_DIM, big=False)
        stats.addWidget(self.t_total, 0, 0)
        stats.addWidget(self.t_material, 0, 1)
        stats.addWidget(self.t_machine, 0, 2)
        stats.addWidget(self.t_labor, 0, 3)

        self.t_tool = StatTile("TAKIM AŞINIMI", "TL", theme.TEXT_DIM, big=False)
        self.t_setup = StatTile("KURULUM", "TL", theme.TEXT_DIM, big=False)
        self.t_handling = StatTile("NAKLİYE", "TL", theme.TEXT_DIM, big=False)
        self.t_overhead = StatTile("OVERHEAD", "TL", theme.TEXT_DIM, big=False)
        stats.addWidget(self.t_tool, 1, 0)
        stats.addWidget(self.t_setup, 1, 1)
        stats.addWidget(self.t_handling, 1, 2)
        stats.addWidget(self.t_overhead, 1, 3)
        right.addLayout(stats)

        self.t_profit = StatTile("KAR MARJI", "TL", theme.OK, big=False)
        self.t_per_bend = StatTile("BÜKÜM BAŞINA", "TL", theme.ACCENT, big=False)
        self.t_per_kg = StatTile("KG BAŞINA", "TL", theme.VIOLET, big=False)
        extra_stats = QGridLayout()
        extra_stats.addWidget(self.t_profit, 0, 0)
        extra_stats.addWidget(self.t_per_bend, 0, 1)
        extra_stats.addWidget(self.t_per_kg, 0, 2)
        right.addLayout(extra_stats)

        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setFont(theme.mono_font(10))
        self.results_text.setMinimumHeight(300)

        result_card = Card()
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(14, 12, 14, 12)
        result_layout.addWidget(SectionLabel("Maliyet Detayı"))
        result_layout.addWidget(self.results_text)
        right.addWidget(result_card, 1)

        root.addLayout(right, 1)

        for field in (self.thickness, self.width, self.length, self.bend_count,
                      self.setup_time, self.overhead, self.margin, self.scrap):
            field.valueChanged.connect(lambda _v: self.refresh())
        self.mat.currentIndexChanged.connect(lambda _i: self.refresh())

    def refresh(self) -> None:
        self.calculate()

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.width, self.length):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self.refresh()

    def calculate(self) -> None:
        from .cost_estimation import estimate_total_cost, material_density
        from .profiles import ProfileCalculation
        from .core import k_factor

        try:
            mat = self.mat.current_text()
            thickness = self.thickness.value()
            width = self.width.value()
            length = self.length.value()
            machine = self.machine.current_text() or ""
            bend_count = max(1, int(self.bend_count.value()))
            setup_time = max(0.0, self.setup_time.value())
            overhead = self.overhead.value()
            margin = self.margin.value()
            scrap = self.scrap.value()

            # Kullanici girdilerini mm'ye cevir (profil kosullari mm ister)
            m = self._to_mm()
            t_mm = thickness * m
            w_mm = width * m
            l_mm = length * m

            # Sac uzunlugu l_mm, büküm sayisi kullanicinin girdigi adet.
            # Her büküm ayni aci (90°) kabul edilir; toplam duz boy = l_mm.
            r_mm = max(0.1, t_mm / 2)
            v_mm = max(6.0 * t_mm, 24.0)
            seg_len = l_mm / (bend_count + 1)
            segments = ([ProfileSegment(seg_len, 90.0) for _ in range(bend_count)]
                        + [ProfileSegment(seg_len, 0.0)])
            calc = ProfileCalculation(
                template_key="sheet",
                params={"thickness": t_mm, "radius": r_mm, "v_die": v_mm,
                        "material_name": mat, "length": l_mm},
                segments=segments,
                flat_length=l_mm,
                bend_count=bend_count,
                total_deduction=0.0,
                deductions=[0.0] * bend_count,
                k_factor_used=k_factor(r_mm, t_mm, material(mat)),
                warnings=[],
            )

            est = estimate_total_cost(
                calc,
                material_name=mat,
                machine_name=machine,
                punch_code=self.punch.current_text(),
                die_code=self.die.current_text(),
                width=w_mm,
                overhead_percent=overhead,
                profit_margin_percent=margin,
                scrap_rate=max(0.0, scrap) / 100.0,
                setup_time_min=setup_time,
            )

            self.t_total.set_value(f"{est.total:,.2f}", "TL")
            self.t_material.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'material'):,.2f}", "TL")
            self.t_machine.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'machine_time'):,.2f}", "TL")
            self.t_labor.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'labor'):,.2f}", "TL")
            self.t_tool.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'tool_wear'):,.2f}", "TL")
            self.t_setup.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'setup'):,.2f}", "TL")
            self.t_handling.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'handling'):,.2f}", "TL")
            self.t_overhead.set_value(f"{sum(b.total_cost for b in est.breakdown if b.component.value == 'overhead'):,.2f}", "TL")
            self.t_profit.set_value(f"{est.profit_margin:,.2f}", "TL")
            self.t_per_bend.set_value(f"{est.total / max(1, bend_count):,.2f}", "TL")
            weight_kg = (l_mm / 1000.0) * (w_mm / 1000.0) * (t_mm / 1000.0) * material_density(mat)
            self.t_per_kg.set_value(f"{est.total / max(1e-9, weight_kg):,.2f}", "TL")

            self.results_text.setPlainText(self._ozet(est))

        except Exception as e:
            log_error("Maliyet", e)
            self.results_text.setPlainText(f"Hata: {e}")

    def _ozet(self, est) -> str:
        """Maliyet dokumunu okunur satirlara cevirir."""
        adlar = {
            "material": "Malzeme", "machine_time": "Makine süresi",
            "labor": "İşçilik", "tool_wear": "Takım aşınımı",
            "setup": "Kurulum", "handling": "Yükleme/boşaltma",
            "quality": "Kalite kontrol", "scrap": "Hurda", "overhead": "Genel gider",
        }
        lines = [f"Genel toplam: {fmt(est.total, 2)} TL",
                 f"Kâr marjı: {fmt(est.profit_margin, 2)} TL", ""]
        for b in est.breakdown:
            ad = adlar.get(b.component.value, b.component.value)
            lines.append(f"{ad:<18}: {fmt(b.total_cost, 2)} TL")
        return "\n".join(lines)

    def export_pdf(self, path: str) -> None:
        suffix = "mm" if self._unit == "mm" else "in"
        report.export_text(
            path, "Maliyet tahmini",
            f"{self.mat.current_text()} · t = {fmt(self.thickness.value(), 2)} {suffix}"
            f" · {fmt(self.width.value(), 0)} × {fmt(self.length.value(), 0)} {suffix}",
            self.results_text.toPlainText().splitlines())

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH


# ===========================================================================
# Simülasyon / Animasyon Sekmesi
# ===========================================================================

class SimulationTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()
        self.simulator = None
        self.timer = None
        self._frames = []
        self._frame_index = 0
        self._scene_base: dict = {}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next_frame)
        self._show_idle_scene()
        self._wire_scene_updates()

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.thickness, self.v_die, self.radius, self.leg_a, self.leg_b):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit
        self._refresh_idle()

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Simülasyon Ayarları", "Büküm animasyonu ve kraf dağılımı.")

        self.mat = ComboField("Malzeme", material_names())
        body.addWidget(self.mat)

        self.thickness = Field("Kalınlık (mm)", "mm", 3.0, 2)
        self.v_die = Field("V kalıp (mm)", "mm", 24.0, 1)
        self.radius = Field("İç yarıçap (mm)", "mm", 3.0, 2)
        self.angle = Field("Büküm açısı (°)", "°", 90.0, 1)
        self.leg_a = Field("Kanat A (mm)", "mm", 50.0, 1)
        self.leg_b = Field("Kanat B (mm)", "mm", 50.0, 1)
        body.addWidget(FieldRow(self.thickness, self.v_die))
        body.addWidget(FieldRow(self.radius, self.angle))
        body.addWidget(FieldRow(self.leg_a, self.leg_b))

        self.length_m = Field("Büküm boyu (m)", "m", 1.0, 2)
        self.punch = ComboField("Ponson", [t.code for t in get_tools_by_type(ToolType.PUNCH)])
        self.die = ComboField("Kalıp", [t.code for t in get_tools_by_type(ToolType.DIE)])
        self.machine = ComboField("Makine", [""] + [m.name for m in list_machines()])
        body.addWidget(FieldRow(self.length_m, self.punch))
        body.addWidget(FieldRow(self.die, self.machine))

        self.fps = Field("FPS", "kare/sn", 30, 0)
        self.speed = Field("Hız Çarpanı", "x", 1.0, 1)
        body.addWidget(FieldRow(self.fps, self.speed))

        btn_start = QPushButton("Başlat")
        btn_start.setObjectName("primary")
        btn_start.clicked.connect(self.start_simulation)
        body.addWidget(btn_start)

        btn_pause = QPushButton("Duraklat")
        btn_pause.setObjectName("ghost")
        btn_pause.clicked.connect(self.pause_simulation)
        body.addWidget(btn_pause)

        btn_resume = QPushButton("Devam Et")
        btn_resume.setObjectName("ghost")
        btn_resume.clicked.connect(self.resume_simulation)
        body.addWidget(btn_resume)

        btn_export = QPushButton("Kareleri Kaydet (JSON)")
        btn_export.setObjectName("ghost")
        btn_export.clicked.connect(self.export_frames)
        body.addWidget(btn_export)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        # Sag panel - 3D Onizleme
        right = QVBoxLayout()
        right.setSpacing(14)

        prev_card = Card()
        prev_layout = QVBoxLayout(prev_card)
        prev_layout.setContentsMargins(14, 12, 14, 12)
        prev_layout.addWidget(SectionLabel("Simülasyon Önizleme"))
        self.preview = MachineSimView()
        prev_layout.addWidget(self.preview, 1)
        right.addWidget(prev_card, 1)

        # Bilgi paneli
        info_card = Card()
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(8)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.t_frame = StatTile("KARE", "", theme.OK, big=False)
        self.t_time = StatTile("GEÇEN SÜRE", "sn", theme.ACCENT, big=False)
        self.t_bend = StatTile("BÜKÜM", "", theme.VIOLET, big=False)
        self.t_progress = StatTile("İLERLEME", "%", theme.TEXT_DIM, big=False)
        stats.addWidget(self.t_frame, 0, 0)
        stats.addWidget(self.t_time, 0, 1)
        stats.addWidget(self.t_bend, 0, 2)
        stats.addWidget(self.t_progress, 0, 3)

        self.t_force = StatTile("KRAF", "kN", theme.WARN, big=False)
        self.t_stress = StatTile("GERİLİM", "MPa", theme.TEXT_DIM, big=False)
        self.t_angle = StatTile("AÇI", "°", theme.TEXT_DIM, big=False)
        stats.addWidget(self.t_force, 1, 0)
        stats.addWidget(self.t_stress, 1, 1)
        stats.addWidget(self.t_angle, 1, 2)
        info_layout.addLayout(stats)

        right.addWidget(info_card, 0)
        root.addLayout(right, 1)

    def start_simulation(self) -> None:
        from .simulation import BendingSimulator, SimulationConfig
        from .core import SingleBend
        from .profiles import calculate_profile

        try:
            self._stop_timer()
            m = self._to_mm()
            bend = SingleBend(
                material=self.mat.current_text(),
                thickness=self.thickness.value() * m,
                v_die=self.v_die.value() * m,
                radius=self.radius.value() * m,
                angle=self.angle.value(),
                leg_a=self.leg_a.value() * m,
                leg_b=self.leg_b.value() * m,
                length_m=self.length_m.value(),
                punch_code=self.punch.current_text(),
                die_code=self.die.current_text(),
            ).compute()

            # Profili olustur - tek büküm icin tek segment
            t_mm = self.thickness.value() * m
            params = {
                "leg_a": self.leg_a.value() * m,
                "leg_b": self.leg_b.value() * m,
                "angle": self.angle.value(),
            }
            calc = calculate_profile(
                "corner_bend_l", params,
                self.mat.current_text(),
                t_mm,
                self.radius.value() * m,
                self.v_die.value() * m,
            )

            config = SimulationConfig(
                fps=int(self.fps.value()),
                speed_multiplier=self.speed.value(),
            )

            self.simulator = BendingSimulator(config)
            self.simulator.load_sequence(
                calc, calc.segments,
                self.punch.current_text(), self.die.current_text(),
                self.machine.current_text() or "",
                self.mat.current_text(),
                self.thickness.value() * m,
                self.radius.value() * m,
                self.v_die.value() * m,
                self.length_m.value() * 1000.0,
            )

            result = self.simulator.run()
            self._frames = result.frames
            if not self._frames:
                self.t_frame.set_value("0", "")
                self._stop_timer()
                return

            # Tezgah sahnesi: kaliip, dayama, ponson ve sac
            self._scene_base = self._machine_scene()
            self._scene_base["backgauge_x"] = float(self._frames[0].backgauge_x)

            # Kareleri zamanlayici ile sirayla oynat
            self._frame_index = 0
            self._show_frame(0)
            interval = max(10, int(round(1000.0 / max(1, int(self.fps.value())))))
            self.timer.start(interval)

        except Exception as e:
            log_error("Simülasyon", e)
            self.t_frame.set_value("Hata", "")
            self.t_time.set_value("-", "")
            QMessageBox.warning(self, "Simülasyon başlatılamadı", str(e))

    def _show_frame(self, index: int) -> None:
        """Tek kareyi onizlemede ve istatistiklerde goster."""
        frame = self._frames[index]
        total = len(self._frames)
        total_bends = self._frames[-1].bend_index + 1
        self.t_frame.set_value(f"{index + 1}/{total}", "")
        self.t_time.set_value(f"{frame.time_elapsed:.1f}", "sn")
        self.t_bend.set_value(str(frame.bend_index + 1), f"/{total_bends}")
        self.t_progress.set_value(f"{frame.bend_progress * 100:.0f}", "%")
        self.t_force.set_value(f"{frame.force_kn:.1f}", "kN")
        self.t_stress.set_value(f"{frame.max_stress_mpa:.1f}", "MPa")
        self.t_angle.set_value(f"{frame.bend_angle_current:.1f}", "°")
        scene = dict(self._scene_base)
        scene["angle"] = frame.bend_angle_current
        scene["backgauge_x"] = float(frame.backgauge_x)
        self.preview.set_scene(**scene)

    def _next_frame(self) -> None:
        if not self._frames:
            self._stop_timer()
            return
        if self._frame_index >= len(self._frames) - 1:
            self._stop_timer()
            return
        self._frame_index += 1
        self._show_frame(self._frame_index)

    def _machine_scene(self) -> dict:
        """Secilen takim ve girdilerden cizim sahnesi kurar (mm)."""
        die = get_tool(self.die.current_text())
        punch = get_tool(self.punch.current_text())
        v_die = self.v_die.value() * self._to_mm()
        if die is not None and die.v_openings:
            # Cok V'li kalip: alandaki degere en yakin yuvayi kullan
            v_die = min(die.v_openings, key=lambda w: abs(w - v_die))
        elif die is not None and die.v_opening > 0:
            v_die = die.v_opening
        return {
            "thickness": self.thickness.value() * self._to_mm(),
            "radius": self.radius.value() * self._to_mm(),
            "leg_a": self.leg_a.value() * self._to_mm(),
            "leg_b": self.leg_b.value() * self._to_mm(),
            "v_die": v_die,
            "die_angle": die.die_angle if die is not None else 85.0,
            "die_height": (die.height if die is not None else 60.0) or 60.0,
            "die_width": (die.width if die is not None else 60.0) or 60.0,
            "v_openings": list(die.v_openings) if die is not None else [],
            "die_code": die.name if die is not None else "V kalıp",
            "punch_width": (punch.width if punch is not None else 12.0) or 12.0,
            "punch_tip_r": (punch.tip_r if punch is not None else 0.5) or 0.5,
            "punch_code": punch.name if punch is not None else "",
            "backgauge_x": max(0.0, self.leg_a.value() * self._to_mm() - 10.0),
            "angle": 0.0,
        }

    def _show_idle_scene(self) -> None:
        """Baslat'tan once kalip ve dayama gorunsun."""
        self._scene_base = self._machine_scene()
        self.preview.set_scene(**self._scene_base)

    def _wire_scene_updates(self) -> None:
        """Takim/olcu degisince (oynatma yokken) cizimi tazele."""
        self.die.currentIndexChanged.connect(lambda _i: self._refresh_idle())
        self.punch.currentIndexChanged.connect(lambda _i: self._refresh_idle())
        for field in (self.thickness, self.v_die, self.radius, self.leg_a, self.leg_b):
            field.valueChanged.connect(lambda _v: self._refresh_idle())

    def _refresh_idle(self) -> None:
        if self.timer is not None and self.timer.isActive():
            return
        self._show_idle_scene()

    def _stop_timer(self) -> None:
        if self.timer is not None and self.timer.isActive():
            self.timer.stop()

    def pause_simulation(self) -> None:
        """Oynatmayi duraklatir; mevcut kare ekranda kalir."""
        self._stop_timer()
        if self.simulator:
            self.simulator.pause()

    def resume_simulation(self) -> None:
        """Duraklatilan oynatmayi kaldigi kareden surdurur."""
        if not self._frames or self._frame_index >= len(self._frames) - 1:
            return
        if self.simulator:
            self.simulator.resume()
        interval = max(10, int(round(1000.0 / max(1, int(self.fps.value())))))
        self.timer.start(interval)

    def stop_simulation(self) -> None:
        """Oynatmayi durdurur."""
        self._stop_timer()
        self._frames = []
        self._frame_index = 0

    def export_frames(self) -> None:
        if not self.simulator or not self._frames:
            QMessageBox.information(self, "Kareleri kaydet",
                                    "Önce simülasyonu başlatın.")
            return
        path, _filter = QFileDialog.getSaveFileName(
            self, "Simülasyon karelerini kaydet",
            str(Path.home() / "katla_simulation_frames.json"),
            "JSON (*.json)")
        if not path:
            return
        if not self.simulator.export_frames_json(path):
            QMessageBox.warning(self, "Kareler kaydedilemedi",
                                "Dosya yazılamadı: " + path)
            return
        QMessageBox.information(self, "Kareler kaydedildi", path)

    def export_pdf(self, path: str) -> None:
        suffix = "mm" if self._unit == "mm" else "in"
        rows = [
            ("Malzeme", self.mat.current_text()),
            ("Kalınlık", f"{fmt(self.thickness.value(), 2)} {suffix}"),
            ("V kalıp", f"{fmt(self.v_die.value(), 1)} {suffix}"),
            ("İç yarıçap", f"{fmt(self.radius.value(), 2)} {suffix}"),
            ("Büküm açısı", f"{fmt(self.angle.value(), 1)}°"),
            ("Kenar A / B", f"{fmt(self.leg_a.value(), 1)} / {fmt(self.leg_b.value(), 1)} {suffix}"),
            ("Büküm boyu", f"{fmt(self.length_m.value(), 2)} m"),
            ("Ponsan / Kalıp", f"{self.punch.current_text()} / {self.die.current_text()}"),
        ]
        lines = []
        if self._frames:
            frame = self._frames[self._frame_index]
            lines = [
                f"Kare: {self._frame_index + 1}/{len(self._frames)}",
                f"Açı: {fmt(frame.bend_angle_current, 1)}°",
                f"Kuvvet: {fmt(frame.force_kn, 1)} kN",
                f"Gerilim: {fmt(frame.max_stress_mpa, 1)} MPa",
                f"İlerleme: {frame.bend_progress * 100:.0f}%",
            ]
        report.export_text(path, "Simülasyon özeti",
                           "Büküm animasyonu ve kuvvet", lines, rows)


# ===========================================================================
# Sablonlar & Batch Processing Sekmesi
# ===========================================================================

class TemplatesTab(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()

    def set_unit(self, unit: str) -> None:
        """Şablon diyaloglarındaki mm alanlarını seçili birimde gösterir."""
        if unit in ("mm", "inç"):
            self._unit = unit

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Proje Şablonları", "Hazır sablonlardan proje oluşturun veya kendi şablonunuzu kaydedin.")

        self.template_list = QListWidget()
        for key, tmpl in BUILTIN_TEMPLATES.items():
            item = QListWidgetItem(f"{tmpl.name} ({tmpl.category.value})")
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.template_list.addItem(item)
        body.addWidget(self.template_list)

        btn_new = QPushButton("Yeni Proje Oluştur")
        btn_new.setObjectName("primary")
        btn_new.clicked.connect(self.new_project_from_template)
        body.addWidget(btn_new)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        right = QVBoxLayout()
        right.setSpacing(14)

        # Batch isleme
        batch_card = Card()
        batch_layout = QVBoxLayout(batch_card)
        batch_layout.setContentsMargins(14, 12, 14, 12)
        batch_layout.setSpacing(10)
        batch_layout.addWidget(SectionLabel("Toplu İşleme"))

        self.batch_template = ComboField("Şablon", [t.name for t in BUILTIN_TEMPLATES.values()])
        batch_layout.addWidget(self.batch_template)

        self.csv_input = QTextEdit()
        self.csv_input.setPlaceholderText("CSV formatında veri girin (örn: parça1,malzeme=S235,kalınlik=3; parça2,malzeme=S355,kalınlik=4)")
        self.csv_input.setMaximumHeight(80)
        batch_layout.addWidget(self.csv_input)

        btn_batch = QPushButton("Toplu İşlemi Başlat")
        btn_batch.setObjectName("primary")
        btn_batch.clicked.connect(self.run_batch)
        batch_layout.addWidget(btn_batch)

        right.addWidget(batch_card, 0)

        # Cikti log
        self.batch_log = QTextEdit()
        self.batch_log.setReadOnly(True)
        self.batch_log.setFont(theme.mono_font(10))
        self.batch_log.setMinimumHeight(200)

        log_card = Card()
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(14, 12, 14, 12)
        log_layout.addWidget(SectionLabel("İşlem Günlüğü"))
        log_layout.addWidget(self.batch_log)
        right.addWidget(log_card, 1)

        root.addLayout(right, 1)

    def new_project_from_template(self) -> None:
        item = self.template_list.currentItem()
        if not item:
            self.batch_log.append("Önce bir şablon seçin.")
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        tmpl = BUILTIN_TEMPLATES.get(key)
        if not tmpl:
            return
        degerler = self._parametre_dialog(tmpl)
        if degerler is None:
            return
        hatalar = tmpl.validate(degerler)
        if hatalar:
            QMessageBox.warning(self, "Şablon", "\n".join(hatalar))
            return
        hedef = self._sablona_uygula(tmpl, degerler)
        self.batch_log.append(f"Yeni proje: {tmpl.name} → {hedef}")

    def _parametre_dialog(self, tmpl: ProjectTemplate):
        """Sablon parametrelerini soran basit bir dialog."""
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Yeni proje · {tmpl.name}")
        dlg.setMinimumWidth(360)
        layout = QVBoxLayout(dlg)
        baslik = QLabel(tmpl.description or tmpl.name)
        baslik.setWordWrap(True)
        layout.addWidget(baslik)
        alanlar = {}
        for param in tmpl.parameters:
            if param.type == "choice":
                secenekler = material_names() if param.name == "material" else param.choices
                w = ComboField(param.label, secenekler)
                w.set_current_text(str(param.default))
            elif param.type == "bool":
                w = ComboField(param.label, ["Hayır", "Evet"])
                w.set_current_text("Evet" if param.default else "Hayır")
            elif param.type == "str":
                w = QLineEdit(str(param.default))
                layout.addWidget(QLabel(param.label))
            else:
                ondalik = 0 if param.type == "int" else 2
                etiket = param.label
                birim = ""
                deger = float(param.default)
                if "(mm)" in etiket.lower():
                    if self._unit == "mm":
                        birim = "mm"
                    else:
                        etiket = etiket.replace("(mm)", "(in)").replace("(MM)", "(in)")
                        birim = "in"
                        deger = deger / INCH
                        ondalik = 4
                w = Field(etiket, birim, deger, ondalik)
            alanlar[param.name] = (param, w)
            layout.addWidget(w)
        dugmeler = QHBoxLayout()
        dugmeler.addStretch(1)
        iptal = QPushButton("İptal")
        iptal.setObjectName("ghost")
        iptal.clicked.connect(dlg.reject)
        olustur = QPushButton("Oluştur")
        olustur.setObjectName("primary")
        olustur.clicked.connect(dlg.accept)
        dugmeler.addWidget(iptal)
        dugmeler.addWidget(olustur)
        layout.addLayout(dugmeler)
        if not dlg.exec():
            return None
        degerler = {}
        for name, (param, w) in alanlar.items():
            if param.type in ("choice", "bool"):
                degerler[name] = w.current_text()
            elif param.type == "str":
                degerler[name] = w.text()
            elif param.type == "int":
                degerler[name] = int(w.value())
            else:
                deger = float(w.value())
                if "(mm)" in param.label.lower() and self._unit != "mm":
                    deger *= INCH
                degerler[name] = deger
        return degerler

    def _sablona_uygula(self, tmpl: ProjectTemplate, degerler: dict) -> str:
        """Sablon degerlerini ilgili sekmenin alanlarina yazar."""
        from .profiles import create_profile_segments

        pencere = self.window()
        birim = getattr(pencere, "_unit", "mm")

        def mm_deger(v: float) -> float:
            """Sablon degeri mm'dir; pencere inç modundaysa ince cevirir."""
            return v if birim == "mm" else v / INCH

        if tmpl.category == TemplateCategory.SINGLE_BEND and hasattr(pencere, "bend_tab"):
            tab = pencere.bend_tab
            if degerler.get("material") in material_names():
                tab.mat.set_current_text(degerler["material"])
            for anahtar, alan in (("thickness", tab.thickness), ("v_die", tab.v_die),
                                  ("radius", tab.radius)):
                if isinstance(degerler.get(anahtar), (int, float)):
                    alan.set_value(mm_deger(float(degerler[anahtar])))
            for anahtar, alan in (("leg_a", tab.leg_a), ("leg_b", tab.leg_b)):
                if isinstance(degerler.get(anahtar), (int, float)):
                    alan.set_value(mm_deger(float(degerler[anahtar])))
            if isinstance(degerler.get("angle"), (int, float)):
                tab.angle.set_value(float(degerler["angle"]))
            if isinstance(degerler.get("length_m"), (int, float)):
                tab.bend_len.set_value(float(degerler["length_m"]))
            if degerler.get("punch_code") or degerler.get("die_code"):
                tab.set_tool_codes({"punch": degerler.get("punch_code") or "",
                                    "die": degerler.get("die_code") or "",
                                    "upper_holder": "", "lower_holder": ""})
            pencere._select_tab(0)
            tab.refresh()
            return "Büküm sekmesine yazıldı"
        if tmpl.category == TemplateCategory.PROFILE and hasattr(pencere, "profile_tab"):
            tab = pencere.profile_tab
            if degerler.get("material") in material_names():
                tab.mat.set_current_text(degerler["material"])
            for anahtar, alan in (("thickness", tab.thickness), ("v_die", tab.v_die),
                                  ("radius", tab.radius)):
                if isinstance(degerler.get(anahtar), (int, float)):
                    alan.set_value(mm_deger(float(degerler[anahtar])))
            params = {k: v for k, v in degerler.items()
                      if isinstance(v, (int, float)) and k not in ("thickness", "v_die", "radius")}
            if degerler.get("punch_code") or degerler.get("die_code"):
                tab.set_tool_codes({"punch": degerler.get("punch_code") or "",
                                    "die": degerler.get("die_code") or ""})
            segs = create_profile_segments(
                tmpl.defaults.get("profile_type", "u_channel"), params)
            if segs:
                tab.set_segments(segs)
            pencere._select_tab(1)
            return "Profil sekmesine yazıldı"
        if tmpl.category == TemplateCategory.CONE and hasattr(pencere, "cone_tab"):
            tab = pencere.cone_tab
            for anahtar, alan in (("d1", tab.d1), ("d2", tab.d2), ("height", tab.h),
                                  ("thickness", tab.t)):
                if isinstance(degerler.get(anahtar), (int, float)):
                    alan.set_value(mm_deger(float(degerler[anahtar])))
            if isinstance(degerler.get("pieces"), (int, float)):
                tab.pieces.set_value(float(degerler["pieces"]))
            ic = degerler.get("inner_ref") == "Evet"
            tab.ref.set_current_text("İç ölçü" if ic else "Dış ölçü")
            pencere._select_tab(2)
            tab.refresh()
            return "Koni sekmesine yazıldı"
        return "toplu işlem ayarları"

    def secili_sablon(self) -> str:
        item = self.template_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def sablon_sec(self, key: str) -> None:
        for i in range(self.template_list.count()):
            item = self.template_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == key:
                self.template_list.setCurrentItem(item)
                return

    def export_pdf(self, path: str) -> None:
        tmpl = BUILTIN_TEMPLATES.get(self.secili_sablon())
        rows = []
        if tmpl:
            rows = [("Şablon", tmpl.name), ("Kategori", tmpl.category.value),
                    ("Açıklama", tmpl.description[:120])]
        lines = ["Toplu işlem günlüğü:", ""] + self.batch_log.toPlainText().splitlines()
        report.export_text(path, "Şablonlar ve toplu işlem",
                           "Proje şablonları", lines, rows)

    def run_batch(self) -> None:
        import uuid

        csv_text = self.csv_input.toPlainText().strip()
        if not csv_text:
            self.batch_log.append("CSV verisi girin.")
            return

        tmpl_name = self.batch_template.current_text()
        tmpl = next((t for t in BUILTIN_TEMPLATES.values() if t.name == tmpl_name), None)
        if not tmpl:
            self.batch_log.append("Şablon bulunamadı.")
            return

        batch = BatchJob(
            id=str(uuid.uuid4())[:8],
            name=f"Batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            template_id=tmpl.id,
        )

        # CSV parse et (basit)
        lines = csv_text.split('\n')
        for line in lines:
            if not line.strip() or line.strip().startswith('#'):
                continue
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 2:
                name = parts[0]
                params = {}
                for p in parts[1:]:
                    if '=' in p:
                        k, v = p.split('=', 1)
                        params[k.strip()] = _csv_value(v.strip())
                batch.add_item(name, params)

        if not batch.items:
            self.batch_log.append("Geçerli satır yok. Örnek: Parça1,malzeme=S235,thickness=3")
            return

        processor = BatchProcessor()
        processor.process(batch, progress_callback=self._batch_progress)

        done = sum(1 for item in batch.items if item.status == "done")
        self.batch_log.append(f"Batch tamamlandı: {batch.id} — {done}/{len(batch.items)} parça hazır")
        for item in batch.items:
            if item.status != "done":
                self.batch_log.append(f"  ! {item.name}: {item.error}")

    def _batch_progress(self, current: int, total: int, name: str) -> None:
        self.batch_log.append(f"[{current}/{total}] {name}")
        QApplication.processEvents()


# ===========================================================================
# Malzeme Veritabanı Sekmesi
# ===========================================================================

class MaterialTab(QWidget):
    materials_changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._unit = "mm"
        self._build()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(14)

        card, _o, body = _card_with_title(
            "Malzeme Nuansları", "Standart malzeme kütüphanesi ve fiyatlar.")

        self.material_table = QTableWidget()
        self.material_table.setColumnCount(8)
        self.material_table.setHorizontalHeaderLabels(
            ["Kod", "Ad", "Kategori", "σb (MPa)", "σy (MPa)", "E (GPa)", "Yogunluk", "Fiyat (TL/kg)"]
        )
        self.material_table.horizontalHeader().setStretchLastSection(True)
        self.material_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.material_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        body.addWidget(self.material_table)

        self._populate_material_table()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_add = QPushButton("Yeni Malzeme Ekle")
        btn_add.setObjectName("ghost")
        btn_add.clicked.connect(self.add_material)
        btn_edit = QPushButton("Düzenle")
        btn_edit.setObjectName("ghost")
        btn_edit.clicked.connect(self.edit_material)
        btn_delete = QPushButton("Sil")
        btn_delete.setObjectName("ghost")
        btn_delete.clicked.connect(self.delete_material)
        btn_price = QPushButton("Fiyat Gir")
        btn_price.setObjectName("ghost")
        btn_price.clicked.connect(self.edit_price)
        for btn in (btn_add, btn_edit, btn_delete, btn_price):
            btn_row.addWidget(btn)
        btn_row.addStretch(1)
        body.addLayout(btn_row)

        body.addStretch(1)
        left.addWidget(card, 1)
        root.addLayout(left, 0)

        right = QVBoxLayout()
        right.setSpacing(14)

        # Fiyat karsilastirma
        price_card = Card()
        price_layout = QVBoxLayout(price_card)
        price_layout.setContentsMargins(14, 12, 14, 12)
        price_layout.setSpacing(10)
        price_layout.addWidget(SectionLabel("Maliyet Karşılaştırma"))

        self.comp_thickness = Field("Kalinlik (mm)", "mm", 3.0, 2)
        self.comp_width = Field("Genislik (mm)", "mm", 1000.0, 0)
        self.comp_length = Field("Uzunluk (mm)", "mm", 1000.0, 0)
        price_layout.addWidget(FieldRow(self.comp_thickness, self.comp_width))
        price_layout.addWidget(self.comp_length)

        self.comp_grades = QListWidget()
        self.comp_grades.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        price_layout.addWidget(self.comp_grades)
        self._refresh_comp_grades()

        btn_compare = QPushButton("Karşılaştır")
        btn_compare.setObjectName("primary")
        btn_compare.clicked.connect(self.compare_materials)
        price_layout.addWidget(btn_compare)

        right.addWidget(price_card, 0)

        # Sonuc alani
        self.compare_text = QTextEdit()
        self.compare_text.setReadOnly(True)
        self.compare_text.setFont(theme.mono_font(10))
        self.compare_text.setMinimumHeight(300)

        result_card = Card()
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(14, 12, 14, 12)
        result_layout.addWidget(SectionLabel("Karşılaştırma Sonucu"))
        result_layout.addWidget(self.compare_text)
        right.addWidget(result_card, 1)

        root.addLayout(right, 1)

    def _populate_material_table(self) -> None:
        from .material_db import get_material_database
        db = get_material_database()
        grades = db.get_all_grades()

        self.material_table.setRowCount(len(grades))
        for row, grade in enumerate(grades):
            price = db.get_best_price(grade.code)
            price_str = f"{price.price:,.2f}" if price else "—"
            self.material_table.setItem(row, 0, QTableWidgetItem(grade.code))
            self.material_table.setItem(row, 1, QTableWidgetItem(grade.name))
            self.material_table.setItem(row, 2, QTableWidgetItem(grade.category.value))
            self.material_table.setItem(row, 3, QTableWidgetItem(str(int(grade.tensile_strength))))
            self.material_table.setItem(row, 4, QTableWidgetItem(str(int(grade.yield_strength))))
            self.material_table.setItem(row, 5, QTableWidgetItem(str(int(grade.elastic_modulus))))
            self.material_table.setItem(row, 6, QTableWidgetItem(str(int(grade.density))))
            self.material_table.setItem(row, 7, QTableWidgetItem(price_str))

        self.material_table.resizeColumnsToContents()
        self._refresh_comp_grades([g.code for g in grades])

    def _refresh_comp_grades(self, codes: list[str] | None = None) -> None:
        """Karşılaştırma listesini veritabanındaki tüm malzemelerle tazeler."""
        if not hasattr(self, "comp_grades"):
            return
        from .material_db import get_material_database
        if codes is None:
            codes = [g.code for g in get_material_database().get_all_grades()]
        secili = set(self.selected_grades())
        self.comp_grades.blockSignals(True)
        self.comp_grades.clear()
        for code in codes:
            self.comp_grades.addItem(code)
        for i in range(self.comp_grades.count()):
            item = self.comp_grades.item(i)
            item.setSelected(item.text() in secili)
        self.comp_grades.blockSignals(False)

    def _to_mm(self) -> float:
        return 1.0 if self._unit == "mm" else INCH

    def set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        factor = INCH if unit == "mm" else 1.0 / INCH
        suffix = "mm" if unit == "mm" else "in"
        for field in (self.comp_thickness, self.comp_width, self.comp_length):
            value = field.value() * factor
            field.set_unit(suffix)
            field.set_decimals(4 if unit != "mm" else field.base_decimals)
            field.set_value(value)
        self._unit = unit

    def selected_grades(self) -> list[str]:
        """Karşılaştırma listesinde seçili malzeme kodlarını döndürür."""
        return [self.comp_grades.item(i).text() for i in range(self.comp_grades.count())
                if self.comp_grades.item(i).isSelected()]

    def set_selected_grades(self, grades: list[str]) -> None:
        """Kayıtlı malzeme seçimini geri yükler."""
        secili = set(str(g) for g in (grades or []))
        for i in range(self.comp_grades.count()):
            item = self.comp_grades.item(i)
            item.setSelected(item.text() in secili)

    def compare_materials(self) -> None:
        from .material_db import get_material_database
        db = get_material_database()

        selected = [self.comp_grades.item(i).text() for i in range(self.comp_grades.count())
                    if self.comp_grades.item(i).isSelected()]
        if not selected:
            self.compare_text.setPlainText("En az bir malzeme seçin.")
            return

        m = self._to_mm()
        suffix = "mm" if self._unit == "mm" else "in"
        t = self.comp_thickness.value() * m
        w = self.comp_width.value() * m
        l = self.comp_length.value() * m

        results = db.material_cost_comparison(selected, t, w, l)

        lines = [f"Kalinlik: {fmt(self.comp_thickness.value(), 2)} {suffix}, "
                 f"Genislik: {fmt(self.comp_width.value(), 1)} {suffix}, "
                 f"Uzunluk: {fmt(self.comp_length.value(), 1)} {suffix}", ""]
        for r in results:
            lines.append(f"{r['grade']} ({r['name']})")
            ek = " (varsayılan)" if r.get("fallback_price") else ""
            lines.append(f"  Fiyat: {r['price_per_kg']:,.2f} TL/kg{ek}")
            lines.append(f"  Ağırlık: {r['weight_kg']:.2f} kg")
            lines.append(f"  Maliyet: {r['total_cost']:,.2f} {r['currency']}")
            lines.append("")

        self.compare_text.setPlainText("\n".join(lines))

    def _selected_material_code(self) -> str:
        row = self.material_table.currentRow()
        if row < 0:
            secili = self.material_table.selectedItems()
            row = secili[0].row() if secili else -1
        if row < 0:
            QMessageBox.warning(self, "Malzeme", "Önce tablodan bir malzeme seçin.")
            return ""
        item = self.material_table.item(row, 0)
        return item.text() if item is not None else ""

    def _grade_form(self, title: str, accept_text: str, grade=None):
        """Malzeme ekleme/düzenleme diyaloğunu gösterir; alanları döndürür."""
        from .material_db import MaterialCategory
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.setMinimumWidth(360)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel("Kod"))
        kod = QLineEdit()
        kod.setPlaceholderText("ör. S460")
        if grade is not None:
            kod.setText(grade.code)
            kod.setReadOnly(True)
        layout.addWidget(kod)
        layout.addWidget(QLabel("Ad"))
        ad = QLineEdit()
        ad.setPlaceholderText("ör. S460 Yapı Çeliği")
        if grade is not None:
            ad.setText(grade.name)
        layout.addWidget(ad)
        kategori = ComboField("Kategori", [c.value for c in MaterialCategory])
        cekme = Field("Çekme dayanımı σb", "MPa", 500.0, 0)
        akma = Field("Akma dayanımı σy", "MPa", 355.0, 0)
        elastisite = Field("Elastisite modülü E", "GPa", 210.0, 0)
        yogunluk = Field("Yoğunluk", "kg/m³", 7850.0, 0)
        if grade is not None:
            kategori.set_current_text(grade.category.value)
            cekme.set_value(grade.tensile_strength)
            akma.set_value(grade.yield_strength)
            elastisite.set_value(grade.elastic_modulus)
            yogunluk.set_value(grade.density)
        for w in (kategori, cekme, akma, elastisite, yogunluk):
            layout.addWidget(w)
        dugmeler = QHBoxLayout()
        dugmeler.addStretch(1)
        iptal = QPushButton("İptal")
        iptal.setObjectName("ghost")
        iptal.clicked.connect(dlg.reject)
        onay = QPushButton(accept_text)
        onay.setObjectName("primary")
        onay.clicked.connect(dlg.accept)
        dugmeler.addWidget(iptal)
        dugmeler.addWidget(onay)
        layout.addLayout(dugmeler)
        if not dlg.exec():
            return None
        return {
            "code": kod.text().strip(),
            "name": ad.text().strip(),
            "category": kategori.current_text(),
            "tensile": cekme.value(), "yield": akma.value(),
            "elastic": elastisite.value(), "density": yogunluk.value(),
        }

    def add_material(self) -> None:
        """Yeni malzeme nuansini kaydeder ve tabloyu tazeler."""
        from .material_db import (
            MaterialCategory, MaterialGrade, default_k_offset, get_material_database,
        )
        db = get_material_database()
        veri = self._grade_form("Yeni malzeme ekle", "Ekle")
        if veri is None:
            return
        k = veri["code"]
        a = veri["name"] or k
        if not k:
            QMessageBox.warning(self, "Yeni malzeme", "Malzeme kodu boş olamaz.")
            return
        if db.get_grade(k) is not None:
            QMessageBox.warning(self, "Yeni malzeme", f"'{k}' kodu zaten var.")
            return
        kategori = MaterialCategory(veri["category"])
        db.add_grade(MaterialGrade(
            code=k, name=a, category=kategori,
            tensile_strength=veri["tensile"], yield_strength=veri["yield"],
            elastic_modulus=veri["elastic"], k_offset=default_k_offset(kategori),
            density=veri["density"]))
        self._populate_material_table()
        self.materials_changed.emit()
        self.compare_text.setPlainText(f"Malzeme eklendi: {k} — {a}")

    def edit_material(self) -> None:
        """Seçili malzeme nuansinin ad ve özelliklerini günceller."""
        from .material_db import MaterialCategory, MaterialGrade, get_material_database
        code = self._selected_material_code()
        if not code:
            return
        db = get_material_database()
        eski = db.get_grade(code)
        if eski is None:
            QMessageBox.warning(self, "Malzeme", f"'{code}' bulunamadı.")
            return
        veri = self._grade_form("Malzemeyi düzenle", "Kaydet", eski)
        if veri is None:
            return
        ad = veri["name"] or code
        yeni = MaterialGrade(
            code=code, name=ad,
            category=MaterialCategory(veri["category"]),
            standards=list(eski.standards), equivalents=list(eski.equivalents),
            density=veri["density"], tensile_strength=veri["tensile"],
            yield_strength=veri["yield"], elastic_modulus=veri["elastic"],
            k_offset=eski.k_offset,
            elongation=eski.elongation, hardness_brinell=eski.hardness_brinell,
            thermal_conductivity=eski.thermal_conductivity,
            thermal_expansion=eski.thermal_expansion,
            composition=dict(eski.composition),
        )
        db.update_grade(code, yeni)
        self._populate_material_table()
        self.materials_changed.emit()
        self.compare_text.setPlainText(f"Malzeme güncellendi: {code} — {ad}")

    def delete_material(self) -> None:
        """Seçili malzeme nuansini siler."""
        from .material_db import get_material_database
        code = self._selected_material_code()
        if not code:
            return
        cevap = QMessageBox.question(
            self, "Malzeme sil",
            f"'{code}' malzemesini silmek istediğinize emin misiniz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if cevap != QMessageBox.StandardButton.Yes:
            return
        db = get_material_database()
        if not db.remove_grade(code):
            QMessageBox.warning(self, "Malzeme", f"'{code}' bulunamadı.")
            return
        self._populate_material_table()
        self.materials_changed.emit()
        self.compare_text.setPlainText(f"Malzeme silindi: {code}")

    def edit_price(self) -> None:
        """Seçili malzemenin TL/kg fiyatını günceller."""
        from .material_db import get_material_database
        code = self._selected_material_code()
        if not code:
            return
        db = get_material_database()
        if db.get_grade(code) is None:
            QMessageBox.warning(self, "Malzeme", f"'{code}' bulunamadı.")
            return
        mevcut = db.get_best_price(code)
        baslangic = mevcut.price if mevcut else 85.0
        fiyat, ok = QInputDialog.getDouble(
            self, "Malzeme fiyatı", f"{code} için fiyat (TL/kg):",
            baslangic, 0.0, 1000000.0, 2)
        if not ok:
            return
        db.set_material_price(code, fiyat)
        self._populate_material_table()
        self.materials_changed.emit()
        self.compare_text.setPlainText(
            f"Fiyat güncellendi: {code} — {fiyat:,.2f} TL/kg")

    def export_pdf(self, path: str) -> None:
        lines = []
        for row in range(self.material_table.rowCount()):
            d = [self.material_table.item(row, col) for col in range(8)]
            if any(h is None for h in d):
                continue
            t = [h.text() for h in d]
            lines.append(f"{t[0]} | {t[1]} | σb={t[3]} | σy={t[4]} | E={t[5]} | ρ={t[6]} | {t[7]} TL/kg")
        karsilastirma = self.compare_text.toPlainText().strip()
        if karsilastirma:
            lines += ["", "Karşılaştırma:"] + karsilastirma.splitlines()
        report.export_text(path, "Malzeme listesi",
                           "Standart malzeme kütüphanesi ve fiyatlar", lines)
