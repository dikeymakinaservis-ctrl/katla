"""Ana pencere: baslik, sekmeler, birim secimi, kaydet/ac."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
    QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from . import theme
from .core import MATERIALS
from .views import BendTab, ConeTab, ProfileTab, CollisionTab, OptimizerTab, CostTab, SimulationTab, TemplatesTab, MaterialTab

APP_NAME = "Katla"
APP_SUB = "Abkant pres açınım ve büküm hesaplayıcı"
APP_VERSION = "3.0"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUB}")
        self.resize(1400, 880)
        self.setMinimumSize(1180, 760)

        self._unit = "mm"
        self._tab_index = 0
        self._tabs: list[QWidget] = []

        self._build()
        self._install_shortcuts()
        self._select_tab(0)

    # ------------------------------------------------------------------
    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 16, 22, 12)
        outer.setSpacing(14)

        outer.addLayout(self._build_header())
        outer.addLayout(self._build_tabs())

        self.stack = QStackedWidget()
        self.bend_tab = BendTab()
        self.profile_tab = ProfileTab()
        self.cone_tab = ConeTab()
        self.collision_tab = CollisionTab()
        self.optimizer_tab = OptimizerTab()
        self.cost_tab = CostTab()
        self.simulation_tab = SimulationTab()
        self.templates_tab = TemplatesTab()
        self.material_tab = MaterialTab()
        self._tabs = [self.bend_tab, self.profile_tab, self.cone_tab,
                      self.collision_tab, self.optimizer_tab, self.cost_tab,
                      self.simulation_tab, self.templates_tab, self.material_tab]
        for tab in self._tabs:
            self.stack.addWidget(tab)
        outer.addWidget(self.stack, 1)

        outer.addLayout(self._build_footer())

    # ------------------------------------------------------------------
    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(14)

        logo = QLabel("K")
        logo.setObjectName("logo")
        logo.setFixedSize(44, 44)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            "QLabel#logo {"
            " background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            f" stop:0 {theme.ACCENT}, stop:1 {theme.VIOLET});"
            " border-radius: 12px; color: #04121F; font-size: 21px; font-weight: 800;"
            "}"
        )
        header.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 19px; font-weight: 800; letter-spacing: 1.6px;")
        sub = QLabel(APP_SUB)
        sub.setObjectName("mute")
        sub.setStyleSheet("font-size: 11.5px;")
        titles.addWidget(name)
        titles.addWidget(sub)
        header.addLayout(titles)
        header.addStretch(1)

        # birim secici
        unit_box = QFrame()
        unit_box.setObjectName("cardHi")
        unit_layout = QHBoxLayout(unit_box)
        unit_layout.setContentsMargins(4, 4, 4, 4)
        unit_layout.setSpacing(2)
        self.mm_btn = QPushButton("mm")
        self.in_btn = QPushButton("inç")
        for btn in (self.mm_btn, self.in_btn):
            btn.setCheckable(True)
            btn.setFixedSize(52, 30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            unit_layout.addWidget(btn)
        self.mm_btn.clicked.connect(lambda: self._set_unit("mm"))
        self.in_btn.clicked.connect(lambda: self._set_unit("inç"))
        header.addWidget(unit_box)

        pdf_btn = QPushButton("PDF")
        pdf_btn.setObjectName("ghost")
        pdf_btn.setToolTip("Etkin sekmeyi iş emri olarak PDF'e aktarır (Ctrl+P)")
        pdf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pdf_btn.clicked.connect(self.export_pdf)
        header.addWidget(pdf_btn)

        esa_btn = QPushButton("ESA föy")
        esa_btn.setObjectName("ghost")
        esa_btn.setToolTip("ESA S640 kurulum föyü (PDF) ve düz açınım (DXF) yazar")
        esa_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        # clicked(bool) gonderir; klasor parametresini bos birakmak icin lambda
        esa_btn.clicked.connect(lambda: self.export_esa())
        header.addWidget(esa_btn)

        learn_btn = QPushButton("Açı öğren")
        learn_btn.setObjectName("ghost")
        learn_btn.setToolTip("Ölçülen büküm açısını kaydeder; düzeltme föyde ve DXF'te görünür")
        learn_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        learn_btn.clicked.connect(lambda: self.learn_angle())
        header.addWidget(learn_btn)

        open_btn = QPushButton("Aç")
        open_btn.setObjectName("ghost")
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.clicked.connect(self.open_project)
        header.addWidget(open_btn)

        save_btn = QPushButton("Kaydet")
        save_btn.setObjectName("primary")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self.save_project)
        header.addWidget(save_btn)

        self._apply_unit_styles()
        return header

    def _build_tabs(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        self.tab_buttons: list[QPushButton] = []
        labels = ["Büküm", "Profil", "Koni", "Çarpışma", "Optimizasyon", "Maliyet", "Simülasyon", "Şablonlar", "Malzemeler"]
        icons = ["◜", "⌐", "◔", "⚠", "⚙", "💰", "▶", "📋", "📦"]
        for i, (label, icon) in enumerate(zip(labels, icons)):
            btn = QPushButton(f"{icon}  {label}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, idx=i: self._select_tab(idx))
            row.addWidget(btn)
            self.tab_buttons.append(btn)
        row.addStretch(1)

        self.hint_label = QLabel("Hava büküm • K faktörü R/t oranından • Çarpışma kontrolü • Sıra optimizasyonu • Maliyet tahmini")
        self.hint_label.setObjectName("mute")
        self.hint_label.setStyleSheet("font-size: 11px;")
        row.addWidget(self.hint_label)
        return row

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        left = QLabel(f"{APP_NAME} {APP_VERSION}  ·  Python + PySide6  ·  veriler yerel, hesap tamamen çevrimdışı")
        left.setObjectName("mute")
        left.setStyleSheet("font-size: 10.5px;")
        right = QLabel("mm · kN · MPa")
        right.setObjectName("mute")
        right.setStyleSheet("font-size: 10.5px;")
        footer.addWidget(left)
        footer.addStretch(1)
        footer.addWidget(right)
        return footer

    # ------------------------------------------------------------------
    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence.StandardKey.Save, self, self.save_project)
        QShortcut(QKeySequence("Ctrl+P"), self, self.export_pdf)
        QShortcut(QKeySequence.StandardKey.Open, self, self.open_project)
        for i in range(9):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self,
                      lambda idx=i: self._select_tab(idx))

    def _select_tab(self, index: int) -> None:
        self._tab_index = index
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.tab_buttons):
            btn.setStyleSheet(theme.tab_button_style(i == index))

    def _set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        self._unit = unit
        self.bend_tab.set_unit(unit)
        self.profile_tab.set_unit(unit)
        self.cone_tab.set_unit(unit)
        self._apply_unit_styles()

    def _apply_unit_styles(self) -> None:
        active = (
            f"QPushButton {{ background: {theme.ACCENT}; color: #04121F; border: none;"
            f" border-radius: 7px; font-weight: 700; }}"
        )
        idle = (
            f"QPushButton {{ background: transparent; color: {theme.TEXT_DIM}; border: none;"
            f" border-radius: 7px; font-weight: 600; }}"
            f"QPushButton:hover {{ color: {theme.TEXT}; }}"
        )
        self.mm_btn.setStyleSheet(active if self._unit == "mm" else idle)
        self.in_btn.setStyleSheet(active if self._unit == "inç" else idle)
        self.mm_btn.setChecked(self._unit == "mm")
        self.in_btn.setChecked(self._unit == "inç")

    # ------------------------------------------------------------------
    def _state(self) -> dict:
        bend = self.bend_tab
        prof = self.profile_tab
        cone = self.cone_tab
        return {
            "app": APP_NAME,
            "version": APP_VERSION,
            "unit": self._unit,
            "tab": self._tab_index,
            "bend": {
                "material": bend.mat.current_text(),
                "thickness": bend.thickness.value(),
                "v_die": bend.v_die.value(),
                "radius": bend.radius.value(),
                "angle": bend.angle.value(),
                "leg_a": bend.leg_a.value(),
                "leg_b": bend.leg_b.value(),
                "length_m": bend.bend_len.value(),
            },
            "profile": {
                "material": prof.mat.current_text(),
                "thickness": prof.thickness.value(),
                "v_die": prof.v_die.value(),
                "radius": prof.radius.value(),
                "segments": [
                    {"length": row.length.value(), "angle": row.angle.value()}
                    for row in prof._rows
                ],
            },
            "cone": {
                "d1": cone.d1.value(),
                "d2": cone.d2.value(),
                "height": cone.h.value(),
                "thickness": cone.t.value(),
                "pieces": int(cone.pieces.value()),
                "ref": cone.ref.current_text(),
            },
        }

    def _restore(self, data: dict) -> None:
        bend = self.bend_tab
        b = data.get("bend", {})
        if b.get("material") in MATERIALS:
            bend.mat.set_current_text(b["material"])
        for key, field in (("thickness", bend.thickness), ("v_die", bend.v_die),
                           ("radius", bend.radius), ("angle", bend.angle),
                           ("leg_a", bend.leg_a), ("leg_b", bend.leg_b),
                           ("length_m", bend.bend_len)):
            if isinstance(b.get(key), (int, float)):
                field.set_value(float(b[key]))

        prof = self.profile_tab
        p = data.get("profile", {})
        if p.get("material") in MATERIALS:
            prof.mat.set_current_text(p["material"])
        for key, field in (("thickness", prof.thickness), ("v_die", prof.v_die),
                           ("radius", prof.radius)):
            if isinstance(p.get(key), (int, float)):
                field.set_value(float(p[key]))

        segments = p.get("segments") or []
        if segments:
            while len(prof._rows) > 1:
                prof._remove_row(prof._rows[-1])
            while len(prof._rows) < len(segments):
                prof._append(40.0, 90.0)
            for row, seg in zip(prof._rows, segments):
                row.length.set_value(float(seg.get("length", 40)))
                row.angle.set_value(float(seg.get("angle", 90)))

        cone = self.cone_tab
        c = data.get("cone", {})
        for key, field in (("d1", cone.d1), ("d2", cone.d2), ("height", cone.h),
                           ("thickness", cone.t), ("pieces", cone.pieces)):
            if isinstance(c.get(key), (int, float)):
                field.set_value(float(c[key]))
        if c.get("ref"):
            cone.ref.set_current_text(c["ref"])

        unit = data.get("unit")
        if unit in ("mm", "inç"):
            self._unit = unit
            self._apply_unit_styles()

        self.bend_tab.refresh()
        self.profile_tab.refresh()
        self.cone_tab.refresh()
        tab = data.get("tab")
        if isinstance(tab, int) and 0 <= tab < len(self._tabs):
            self._select_tab(tab)

    # ------------------------------------------------------------------
    def export_pdf(self) -> None:
        default = str(Path.home() / "katla-is-emri.pdf")
        path, _filter = QFileDialog.getSaveFileName(
            self, "İş emrini PDF olarak kaydet", default, "PDF (*.pdf)")
        if not path:
            return
        try:
            self._tabs[self.stack.currentIndex()].export_pdf(path)
        except Exception as exc:  # noqa: BLE001 - kullaniciya goster
            QMessageBox.warning(self, "PDF oluşturulamadı", str(exc))
            return
        self.hint_label.setText(f"PDF: {Path(path).name}")

    def export_esa(self, folder: str | None = None) -> None:
        """ESA S640 kurulum föyü ve düz açınım DXF'i üretir."""
        if folder is None:
            folder = QFileDialog.getExistingDirectory(
                self, "ESA S640 çıktı klasörü", str(Path.home()))
            if not folder:
                return
        try:
            from .esa_export import export_job
            pdf_path, dxf_path = export_job(self._esa_job(), folder)
        except Exception as exc:  # noqa: BLE001 - kullanıcıya göster
            QMessageBox.warning(self, "ESA çıktısı oluşturulamadı", str(exc))
            return
        self.hint_label.setText(
            f"ESA: {Path(pdf_path).name} + {Path(dxf_path).name} + liste + CSV")

    def learn_angle(self) -> None:
        """Ölçülen büküm açısını öğrenir; düzeltme sonraki föylerde görünür."""
        from .esa_export import record_angle

        job = self._esa_job()
        count = max(1, job.bend_count)
        bend, ok = QInputDialog.getInt(
            self, "Açı öğren", "Hangi büküm ölçüldü?", 1, 1, count)
        if not ok:
            return
        target = next((s.angle for s in job.steps if s.index == bend), 90.0)
        measured, ok = QInputDialog.getDouble(
            self, "Açı öğren",
            f"Ölçülen büküm açısı (°)\nBüküm {bend} · hedef {target:.1f}° · "
            f"{job.material} · t = {job.thickness:.2f} mm · V = {job.v_die:.1f} mm",
            target, 0.0, 180.0, 2)
        if not ok:
            return
        correction = record_angle(job, measured, bend=bend)
        self.hint_label.setText(
            f"Büküm {bend} açı düzeltmesi: {correction:+.2f}° "
            f"(hedef {target:.1f}°, ölçülen {measured:.2f}°)")

    def _esa_job(self):
        """Etkin sekmeye göre ESA isini kurar (öğrenilmiş açı düzeltmesi ile)."""
        from .esa_export import (
            build_job, learned_angle_correction, learned_bend_corrections,
        )

        bend = self.bend_tab
        width_mm = max(1.0, bend.bend_len.value() * 1000.0)
        punch, die = bend.selected_tool_codes()

        if self.stack.currentIndex() == 1:
            prof = self.profile_tab
            segs = [(s.length, s.angle) for s in prof.segments()]
            job = build_job(segs, prof.mat.current_text(), prof.thickness.value(),
                            prof.radius.value(), prof.v_die.value(), width_mm,
                            punch, die, part_name="Profil")
            job.warnings.append(
                f"Parça genişliği Büküm sekmesinden alındı: {width_mm:.0f} mm.")
        else:
            job = build_job([(bend.leg_a.value(), bend.angle.value()),
                             (bend.leg_b.value(), 0.0)],
                            bend.mat.current_text(), bend.thickness.value(),
                            bend.radius.value(), bend.v_die.value(), width_mm,
                            punch, die, part_name="Tek büküm")
        job.angle_correction = learned_angle_correction(job)
        job.bend_corrections = learned_bend_corrections(job)
        return job

    def save_project(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(
            self, "Projeyi kaydet", str(Path.home() / "belge.katla.json"),
            "Katla projesi (*.katla.json);;JSON (*.json)")
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(self._state(), indent=2, ensure_ascii=False),
                                  encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Kaydedilemedi", str(exc))
            return
        self.hint_label.setText(f"Kaydedildi: {Path(path).name}")

    def open_project(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "Proje aç", str(Path.home()),
            "Katla projesi (*.katla.json);;JSON (*.json);;Tüm dosyalar (*.*)")
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Açılamadı", str(exc))
            return
        if not isinstance(data, dict):
            QMessageBox.warning(self, "Açılamadı", "Geçersiz proje dosyası.")
            return
        self._restore(data)
        self.hint_label.setText(f"Açıldı: {Path(path).name}")
