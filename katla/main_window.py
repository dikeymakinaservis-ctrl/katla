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

from . import __version__, theme
from .core import material_names
from .views import BendTab, ConeTab, ProfileTab, CollisionTab, OptimizerTab, CostTab, SimulationTab, TemplatesTab, MaterialTab
from .widgets import ElidedLabel

APP_NAME = "Katla"
APP_SUB = "Abkant pres açınım ve büküm hesaplayıcı"
APP_VERSION = __version__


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
        self.material_tab.materials_changed.connect(self._refresh_materials)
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
        sub = ElidedLabel(APP_SUB, color=theme.TEXT_MUTE)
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

        dxf_btn = QPushButton("DXF")
        dxf_btn.setObjectName("ghost")
        dxf_btn.setToolTip("Etkin parçanın düz açınımını DXF olarak yazar")
        dxf_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        dxf_btn.clicked.connect(self.export_dxf)
        header.addWidget(dxf_btn)

        cnc_btn = QPushButton("CNC")
        cnc_btn.setObjectName("ghost")
        cnc_btn.setToolTip("Etkin parçanın büküm sırasını CNC programı olarak yazar")
        cnc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cnc_btn.clicked.connect(self.export_cnc)
        header.addWidget(cnc_btn)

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
        row.setSpacing(6)
        self.tab_buttons: list[QPushButton] = []
        labels = ["Büküm", "Profil", "Koni", "Çarpışma", "Optimize", "Maliyet", "Animasyon", "Şablon", "Malzeme"]
        icons = ["◜", "⌐", "◔", "⚠", "⚙", "💰", "▶", "📋", "📦"]
        for i, (label, icon) in enumerate(zip(labels, icons)):
            btn = QPushButton(f"{icon} {label}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, idx=i: self._select_tab(idx))
            row.addWidget(btn)
            self.tab_buttons.append(btn)
        row.addStretch(1)

        self.hint_label = ElidedLabel(
            "Hava büküm • K faktörü R/t oranından • Çarpışma kontrolü • Sıra optimizasyonu • Maliyet tahmini",
            color=theme.TEXT_MUTE, parent=self)
        self.hint_label.setObjectName("mute")
        self.hint_label.setStyleSheet("font-size: 11px;")
        self.hint_label.setToolTip(self.hint_label.text())
        self.hint_label.hide()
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

    def _refresh_materials(self) -> None:
        """Malzeme listesi ve hesaplari tum sekmelerde tazeler."""
        adlar = material_names()
        for tab in self._tabs:
            mat = getattr(tab, "mat", None)
            if mat is not None and hasattr(mat, "set_items"):
                mat.set_items(adlar)
            if hasattr(tab, "refresh"):
                tab.refresh()
            elif hasattr(tab, "_refresh_idle"):
                tab._refresh_idle()

    def _set_unit(self, unit: str) -> None:
        if unit == self._unit:
            return
        self._unit = unit
        for tab in self._tabs:
            if hasattr(tab, "set_unit"):
                tab.set_unit(unit)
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
        cost = self.cost_tab
        sim = self.simulation_tab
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
                "tools": bend.tool_state(),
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
                "tools": prof.tool_state(),
            },
            "cone": {
                "d1": cone.d1.value(),
                "d2": cone.d2.value(),
                "height": cone.h.value(),
                "thickness": cone.t.value(),
                "pieces": int(cone.pieces.value()),
                "ref": cone.ref.current_text(),
            },
            "collision": self._tab_state(self.collision_tab),
            "optimizer": {**self._tab_state(self.optimizer_tab),
                          "goal": self.optimizer_tab.goal.current_text()},
            "cost": {
                "material": cost.mat.current_text(),
                "thickness": cost.thickness.value(),
                "width": cost.width.value(),
                "length": cost.length.value(),
                "machine": cost.machine.current_text(),
                "punch": cost.punch.current_text(),
                "die": cost.die.current_text(),
                "bend_count": cost.bend_count.value(),
                "setup_time": cost.setup_time.value(),
                "overhead": cost.overhead.value(),
                "margin": cost.margin.value(),
                "scrap": cost.scrap.value(),
            },
            "simulation": {
                "material": sim.mat.current_text(),
                "thickness": sim.thickness.value(),
                "v_die": sim.v_die.value(),
                "radius": sim.radius.value(),
                "angle": sim.angle.value(),
                "leg_a": sim.leg_a.value(),
                "leg_b": sim.leg_b.value(),
                "length_m": sim.length_m.value(),
                "punch": sim.punch.current_text(),
                "die": sim.die.current_text(),
                "machine": sim.machine.current_text(),
                "fps": sim.fps.value(),
                "speed": sim.speed.value(),
            },
            "templates": {
                "template": self.templates_tab.secili_sablon(),
                "batch_template": self.templates_tab.batch_template.current_text(),
                "csv_input": self.templates_tab.csv_input.toPlainText(),
                "batch_log": self.templates_tab.batch_log.toPlainText(),
            },
            "materials": {
                "thickness": self.material_tab.comp_thickness.value(),
                "width": self.material_tab.comp_width.value(),
                "length": self.material_tab.comp_length.value(),
                "selected_grades": self.material_tab.selected_grades(),
            },
        }

    @staticmethod
    def _tab_state(tab) -> dict:
        """Profil tabanli sekmenin (carpisma/optimizasyon) alanlarini toplar."""
        veri = {
            "material": tab.mat.current_text(),
            "thickness": tab.thickness.value(),
            "v_die": tab.v_die.value(),
            "radius": tab.radius.value(),
            "punch": tab.punch.current_text(),
            "die": tab.die.current_text(),
            "machine": tab.machine.current_text(),
            "profile_type": tab.profile_type.current_text(),
            "params": {ad: alan.value() for ad, alan in tab.param_fields.items()},
        }
        if hasattr(tab, "upper_holder"):
            veri["upper_holder"] = tab.upper_holder.current_text()
            veri["lower_holder"] = tab.lower_holder.current_text()
        return veri

    def _restore(self, data: dict) -> None:
        unit = data.get("unit")
        if unit in ("mm", "inç"):
            self._set_unit(unit)

        malzemeler = material_names()
        bend = self.bend_tab
        b = data.get("bend", {})
        if b.get("material") in malzemeler:
            bend.mat.set_current_text(b["material"])
        for key, field in (("thickness", bend.thickness), ("v_die", bend.v_die),
                           ("radius", bend.radius), ("angle", bend.angle),
                           ("leg_a", bend.leg_a), ("leg_b", bend.leg_b),
                           ("length_m", bend.bend_len)):
            if isinstance(b.get(key), (int, float)):
                field.set_value(float(b[key]))
        bend.set_tool_codes(b.get("tools") or {})

        prof = self.profile_tab
        p = data.get("profile", {})
        if p.get("material") in malzemeler:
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
        prof.set_tool_codes(p.get("tools") or {})

        cone = self.cone_tab
        c = data.get("cone", {})
        for key, field in (("d1", cone.d1), ("d2", cone.d2), ("height", cone.h),
                           ("thickness", cone.t), ("pieces", cone.pieces)):
            if isinstance(c.get(key), (int, float)):
                field.set_value(float(c[key]))
        if c.get("ref"):
            cone.ref.set_current_text(c["ref"])

        for anahtar, tab in (("collision", self.collision_tab),
                             ("optimizer", self.optimizer_tab)):
            veri = data.get(anahtar) or {}
            if not veri:
                continue
            if veri.get("material") in malzemeler:
                tab.mat.set_current_text(veri["material"])
            for alan_adi, field in (("thickness", tab.thickness), ("v_die", tab.v_die),
                                    ("radius", tab.radius)):
                if isinstance(veri.get(alan_adi), (int, float)):
                    field.set_value(float(veri[alan_adi]))
            combolar = [("punch", tab.punch), ("die", tab.die), ("machine", tab.machine)]
            if hasattr(tab, "upper_holder"):
                combolar += [("upper_holder", tab.upper_holder),
                             ("lower_holder", tab.lower_holder)]
            for alan_adi, combo in combolar:
                if veri.get(alan_adi) is not None:
                    combo.set_current_text(str(veri[alan_adi]))
            if veri.get("profile_type"):
                tab.profile_type.set_current_text(veri["profile_type"])
                tab._update_param_fields()
            for ad, deger in (veri.get("params") or {}).items():
                if ad in tab.param_fields and isinstance(deger, (int, float)):
                    tab.param_fields[ad].set_value(float(deger))
            if anahtar == "optimizer" and veri.get("goal"):
                tab.goal.set_current_text(veri["goal"])

        cost = self.cost_tab
        k = data.get("cost") or {}
        if k:
            if k.get("material") in malzemeler:
                cost.mat.set_current_text(k["material"])
            for alan_adi, field in (("thickness", cost.thickness),
                                    ("width", cost.width), ("length", cost.length),
                                    ("bend_count", cost.bend_count),
                                    ("setup_time", cost.setup_time),
                                    ("overhead", cost.overhead),
                                    ("margin", cost.margin), ("scrap", cost.scrap)):
                if isinstance(k.get(alan_adi), (int, float)):
                    field.set_value(float(k[alan_adi]))
            for alan_adi, combo in (("machine", cost.machine),
                                    ("punch", cost.punch), ("die", cost.die)):
                if k.get(alan_adi) is not None:
                    combo.set_current_text(str(k[alan_adi]))

        sim = self.simulation_tab
        s = data.get("simulation") or {}
        if s:
            if s.get("material") in malzemeler:
                sim.mat.set_current_text(s["material"])
            for alan_adi, field in (("thickness", sim.thickness), ("v_die", sim.v_die),
                                    ("radius", sim.radius), ("angle", sim.angle),
                                    ("leg_a", sim.leg_a), ("leg_b", sim.leg_b),
                                    ("length_m", sim.length_m), ("fps", sim.fps),
                                    ("speed", sim.speed)):
                if isinstance(s.get(alan_adi), (int, float)):
                    field.set_value(float(s[alan_adi]))
            for alan_adi, combo in (("punch", sim.punch), ("die", sim.die),
                                    ("machine", sim.machine)):
                if s.get(alan_adi) is not None:
                    combo.set_current_text(str(s[alan_adi]))

        t_data = data.get("templates") or {}
        if t_data.get("template"):
            self.templates_tab.sablon_sec(t_data["template"])
        if t_data.get("batch_template"):
            self.templates_tab.batch_template.set_current_text(
                str(t_data["batch_template"]))
        if "csv_input" in t_data:
            self.templates_tab.csv_input.setPlainText(str(t_data.get("csv_input") or ""))
        if "batch_log" in t_data:
            self.templates_tab.batch_log.setPlainText(str(t_data.get("batch_log") or ""))

        m_data = data.get("materials") or {}
        for alan_adi, field in (("thickness", self.material_tab.comp_thickness),
                                ("width", self.material_tab.comp_width),
                                ("length", self.material_tab.comp_length)):
            if isinstance(m_data.get(alan_adi), (int, float)):
                field.set_value(float(m_data[alan_adi]))
        if m_data.get("selected_grades") is not None:
            self.material_tab.set_selected_grades(
                [str(g) for g in m_data.get("selected_grades") or []])

        for tab in self._tabs:
            if hasattr(tab, "refresh"):
                tab.refresh()
        tab = data.get("tab")
        if isinstance(tab, int) and 0 <= tab < len(self._tabs):
            self._select_tab(tab)

    # ------------------------------------------------------------------
    def _etkin_parca(self):
        """DXF/CNC icin etkin sekmenin kenarlarini (mm) dondurur."""
        from .core import ProfileSegment
        if self.stack.currentIndex() == 1:
            prof = self.profile_tab
            m = prof._to_mm()
            return (prof.segments(), prof.mat.current_text(),
                    max(0.01, prof.thickness.value() * m),
                    max(0.0, prof.radius.value() * m),
                    max(0.0, prof.v_die.value() * m))
        bend = self.bend_tab
        m = bend._to_mm()
        segs = [ProfileSegment(max(0.0, bend.leg_a.value() * m), bend.angle.value()),
                ProfileSegment(max(0.0, bend.leg_b.value() * m), 0.0)]
        return (segs, bend.mat.current_text(),
                max(0.01, bend.thickness.value() * m),
                max(0.0, bend.radius.value() * m),
                max(0.0, bend.v_die.value() * m))

    @staticmethod
    def _profil_hesabi(segs, mat_adi: str, thickness: float, radius: float, v_die: float):
        """Kenar listesinden ProfileCalculation kurar (core hesabiyla)."""
        from .core import bend_deduction, compute_profile, k_factor, material
        from .profiles import ProfileCalculation
        res = compute_profile(segs, mat_adi, thickness, radius, v_die)
        k = k_factor(radius, thickness, material(mat_adi))
        return ProfileCalculation(
            template_key="custom",
            params={"thickness": thickness, "radius": radius,
                    "v_die": v_die, "material_name": mat_adi},
            segments=segs, flat_length=res.flat, bend_count=res.bends,
            total_deduction=sum(res.deductions), deductions=res.deductions,
            k_factor_used=k, warnings=res.warnings)

    @staticmethod
    def _log(context: str, exc: BaseException) -> None:
        from .error_log import log_error
        log_error(context, exc)

    def export_dxf(self) -> None:
        """Etkin parcayi duz acinim DXF olarak yazar."""
        from .dxf_export import (
            export_cone_dxf, export_flat_pattern_dxf, save_dxf_file,
        )
        path, _filter = QFileDialog.getSaveFileName(
            self, "DXF olarak kaydet", str(Path.home() / "katla-acinim.dxf"),
            "DXF (*.dxf)")
        if not path:
            return
        try:
            if self.stack.currentIndex() == 2:
                cone = self.cone_tab
                res = cone._res()
                icerik = export_cone_dxf(
                    res, material_name="", thickness=cone.t.value() * cone._to_mm(),
                    title="Koni acinimi")
            else:
                segs, mat, t, r, v = self._etkin_parca()
                calc = self._profil_hesabi(segs, mat, t, r, v)
                icerik = export_flat_pattern_dxf(calc, mat, t, r, v)
            if not save_dxf_file(icerik, path):
                raise OSError("Dosya yazılamadı: " + path)
        except Exception as exc:  # noqa: BLE001 - kullaniciya goster
            self._log("DXF", exc)
            QMessageBox.warning(self, "DXF yazılamadı", str(exc))
            return
        self.hint_label.setText(f"DXF: {Path(path).name}")

    def export_cnc(self) -> None:
        """Etkin parcayi secilen bicimde CNC programi olarak yazar."""
        from .cnc_export import CNCFormat, export_cnc
        from .optimizer import optimize_bend_sequence
        if self.stack.currentIndex() == 2:
            QMessageBox.information(
                self, "CNC aktar",
                "Koni açınımı için CNC büküm programı üretilmez.\n"
                "PDF veya DXF çıktısını kullanın.")
            return
        formatlar = [f.value for f in CNCFormat]
        secim, ok = QInputDialog.getItem(self, "CNC aktar", "Biçim:", formatlar, 0, False)
        if not ok:
            return
        path, _filter = QFileDialog.getSaveFileName(
            self, "CNC programını kaydet", str(Path.home() / "katla-program.txt"),
            "CNC (*.txt *.cnc *.nc);;Tüm dosyalar (*.*)")
        if not path:
            return
        try:
            segs, mat, t, r, v = self._etkin_parca()
            calc = self._profil_hesabi(segs, mat, t, r, v)
            if self.stack.currentIndex() == 1:
                punch, die = self.profile_tab.selected_tool_codes()
            else:
                punch, die = self.bend_tab.selected_tool_codes()
            adet = max(1, len(calc.segments))
            seq = optimize_bend_sequence(calc, [punch] * adet, [die] * adet)
            program = export_cnc(seq.steps, calc, CNCFormat(secim), punch, die)
            if not program.save(path):
                raise OSError("Dosya yazılamadı: " + path)
        except Exception as exc:  # noqa: BLE001 - kullaniciya goster
            self._log("CNC", exc)
            QMessageBox.warning(self, "CNC yazılamadı", str(exc))
            return
        self.hint_label.setText(f"CNC: {Path(path).name}")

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
            self._log("PDF", exc)
            QMessageBox.warning(self, "PDF oluşturulamadı", str(exc))
            return
        self.hint_label.setText(f"PDF: {Path(path).name}")

    def export_esa(self, folder: str | None = None) -> None:
        """ESA S640 kurulum föyü ve düz açınım DXF'i üretir."""
        if self.stack.currentIndex() == 2:
            QMessageBox.information(
                self, "ESA föy",
                "ESA S640 kurulum föyü büküm işleri içindir.\n"
                "Koni açınımı için PDF veya DXF çıktısını kullanın.")
            return
        if folder is None:
            folder = QFileDialog.getExistingDirectory(
                self, "ESA S640 çıktı klasörü", str(Path.home()))
            if not folder:
                return
        try:
            from .esa_export import export_job
            pdf_path, dxf_path = export_job(self._esa_job(), folder)
        except Exception as exc:  # noqa: BLE001 - kullanıcıya göster
            self._log("ESA", exc)
            QMessageBox.warning(self, "ESA çıktısı oluşturulamadı", str(exc))
            return
        self.hint_label.setText(
            f"ESA: {Path(pdf_path).name} + {Path(dxf_path).name} + liste + CSV")

    def learn_angle(self) -> None:
        """Ölçülen büküm açısını öğrenir; düzeltme sonraki föylerde görünür."""
        from .esa_export import record_angle

        if self.stack.currentIndex() == 2:
            QMessageBox.information(
                self, "Açı öğren",
                "Koni açınımı için büküm açısı öğrenilmez.")
            return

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
        bm = bend._to_mm()
        width_mm = max(1.0, bend.bend_len.value() * 1000.0)
        punch, die = bend.selected_tool_codes()

        if self.stack.currentIndex() == 1:
            prof = self.profile_tab
            pm = prof._to_mm()
            punch, die = prof.selected_tool_codes()
            segs = [(s.length, s.angle) for s in prof.segments()]
            job = build_job(segs, prof.mat.current_text(),
                            prof.thickness.value() * pm,
                            prof.radius.value() * pm, prof.v_die.value() * pm,
                            width_mm, punch, die, part_name="Profil")
            job.warnings.append(
                f"Parça genişliği Büküm sekmesinden alındı: {width_mm:.0f} mm.")
        else:
            job = build_job([(bend.leg_a.value() * bm, bend.angle.value()),
                             (bend.leg_b.value() * bm, 0.0)],
                            bend.mat.current_text(),
                            bend.thickness.value() * bm,
                            bend.radius.value() * bm,
                            bend.v_die.value() * bm, width_mm,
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
            self._log("Proje kaydet", exc)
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
            self._log("Proje aç", exc)
            QMessageBox.warning(self, "Açılamadı", str(exc))
            return
        if not isinstance(data, dict):
            QMessageBox.warning(self, "Açılamadı", "Geçersiz proje dosyası.")
            return
        self._restore(data)
        self.hint_label.setText(f"Açıldı: {Path(path).name}")
