"""P1 denetim duzeltmeleri: carpisma tekrari, birim destegi, kaydet/ac, profil CNC."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ".")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox, QPushButton,
)

from katla import theme  # noqa: E402
from katla.main_window import MainWindow  # noqa: E402
from katla.widgets import Field  # noqa: E402


class TestCollisionP1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_report_has_no_duplicates_and_checks_backgauge(self):
        from katla.collision import CollisionType, check_sequence_collisions
        from katla.profiles import calculate_profile

        calc = calculate_profile(
            "u_channel", {"base": 100, "leg": 50, "angle": 90},
            "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        report = check_sequence_collisions(
            calc, "S235 Yumusak Celik", 3.0, 3.0, 24.0,
            "PR-01", "PR-D04", backgauge_positions=[10.0, 40.0])
        imzalar = [(c.collision_type, c.severity, c.description)
                   for c in report.collisions]
        self.assertEqual(len(imzalar), len(set(imzalar)), imzalar)
        self.assertTrue(
            any(c.collision_type == CollisionType.PART_BACKGAUGE
                for c in report.collisions),
            [(c.collision_type, c.description) for c in report.collisions])

    def test_inputs_refresh_collision_report(self):
        win = MainWindow()
        col = win.collision_tab
        col.results_text.setPlainText("eski")
        col.profile_type.combo.setCurrentIndex(
            col.profile_type.combo.findText("omega"))
        self.assertNotEqual(col.results_text.toPlainText(), "eski")
        self.assertIn("base", col.param_fields)

        col.results_text.setPlainText("eski2")
        col.param_fields["base"].valueChanged.emit(120.0)
        self.assertNotEqual(col.results_text.toPlainText(), "eski2")

        if col.punch.combo.count() > 1:
            col.results_text.setPlainText("eski3")
            col.punch.combo.setCurrentIndex(1)
            self.assertNotEqual(col.results_text.toPlainText(), "eski3")


class TestUnitsP1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_template_dialog_uses_inch_values_and_returns_mm(self):
        win = MainWindow()
        tab = win.templates_tab
        win._set_unit("inç")
        self.assertEqual(tab._unit, "inç")
        for i in range(tab.template_list.count()):
            item = tab.template_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == "std_bend":
                tab.template_list.setCurrentItem(item)
                break
        gorulen = {}

        def onayla(dlg):
            for field in dlg.findChildren(Field):
                if field.caption.text() == "Kalinlik (in)":
                    gorulen["deger"] = field.value()
                    gorulen["birim"] = field.unit.text()
            for btn in dlg.findChildren(QPushButton):
                if btn.text() == "Oluştur":
                    btn.click()
                    break
            else:
                dlg.accept()
            return dlg.result()

        with mock.patch.object(QDialog, "exec", new=onayla):
            tab.new_project_from_template()

        self.assertIn("deger", gorulen, "inç başlıklı kalınlık alanı yok")
        self.assertEqual(gorulen["birim"], "in")
        self.assertAlmostEqual(gorulen["deger"], 3.0 / 25.4, delta=1e-3)
        self.assertAlmostEqual(win.bend_tab.thickness.value(), 3.0 / 25.4, delta=1e-3)
        self.assertAlmostEqual(win._esa_job().thickness, 3.0, delta=0.01)


class TestSaveOpenP1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_save_open_keeps_material_grades_template_input_and_profile_tools(self):
        win = MainWindow()
        win.profile_tab.set_tool_codes({"punch": "PR-01-415", "die": "PR-D16"})
        win.material_tab.set_selected_grades(["1.4301", "6061"])
        tab = win.templates_tab
        tab.batch_template.combo.setCurrentIndex(
            max(0, tab.batch_template.combo.count() - 1))
        hedef_sablon = tab.batch_template.current_text()
        csv_metin = "P1,malzeme=S235,kalinlik=3\nP2,malzeme=S355,kalinlik=4"
        log_metin = "[1/2] P1\nBatch tamamlandı"
        tab.csv_input.setPlainText(csv_metin)
        tab.batch_log.setPlainText(log_metin)

        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "proje.katla.json")
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.save_project()
            self.assertEqual(uyari.call_count, 0)
            yeni = MainWindow()
            with mock.patch.object(QFileDialog, "getOpenFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                yeni.open_project()
            self.assertEqual(uyari.call_count, 0)

        self.assertEqual(yeni.profile_tab.selected_tool_codes(),
                         ("PR-01-415", "PR-D16"))
        self.assertEqual(sorted(yeni.material_tab.selected_grades()),
                         ["1.4301", "6061"])
        self.assertEqual(yeni.templates_tab.batch_template.current_text(),
                         hedef_sablon)
        self.assertEqual(yeni.templates_tab.csv_input.toPlainText(), csv_metin)
        self.assertIn("Batch tamamlandı",
                      yeni.templates_tab.batch_log.toPlainText())


class TestProfileCncToolsP1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_profile_cnc_uses_profile_tool_codes(self):
        win = MainWindow()
        prof = win.profile_tab
        prof.set_tool_codes({"punch": "PR-01-415", "die": "PR-D16"})
        self.assertEqual(win.bend_tab.selected_tool_codes(), ("", ""))
        win._select_tab(1)
        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "profil.cnc")
            with mock.patch.object(QInputDialog, "getItem",
                                   return_value=("trumpf", True)), \
                    mock.patch.object(QFileDialog, "getSaveFileName",
                                      return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.export_cnc()
            self.assertEqual(uyari.call_count, 0)
            metin = Path(yol).read_text(encoding="utf-8", errors="ignore")
        self.assertIn("PR-01-415", metin)
        self.assertIn("PR-D16", metin)
        self.assertIn("$TOOL_PUNCH=PR-01-415", metin)
        self.assertIn("$TOOL_DIE=PR-D16", metin)


if __name__ == "__main__":
    unittest.main()
