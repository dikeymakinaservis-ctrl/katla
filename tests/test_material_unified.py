"""Malzeme veritabani ile hesap motoru birlesik testleri."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ".")

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

from katla import theme  # noqa: E402
from katla.core import material, material_names  # noqa: E402
from katla.cost_estimation import (  # noqa: E402
    estimate_material_cost, material_density, material_price,
)
from katla.main_window import MainWindow  # noqa: E402


class TestMaterialUnified(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def _tabs(self, win):
        return [win.bend_tab, win.profile_tab, win.collision_tab,
                win.optimizer_tab, win.cost_tab, win.simulation_tab]

    def _select_row(self, tab, code):
        row = next(r for r in range(tab.material_table.rowCount())
                   if tab.material_table.item(r, 0).text() == code)
        tab.material_table.selectRow(row)

    def test_added_material_available_in_all_tabs(self):
        from katla.material_db import MaterialCategory, MaterialDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "materials.json")
            with mock.patch("katla.material_db.get_material_database",
                            return_value=db):
                win = MainWindow()
                for tab in self._tabs(win):
                    self.assertNotIn("T700", tab.mat.items())
                tab = win.material_tab
                veri = {
                    "code": "T700", "name": "T700 Deneme",
                    "category": MaterialCategory.STEEL_HIGH.value,
                    "tensile": 700.0, "yield": 550.0,
                    "elastic": 210.0, "density": 7850.0,
                }
                with mock.patch.object(type(tab), "_grade_form",
                                       return_value=veri):
                    tab.add_material()
                self.assertIsNotNone(db.get_grade("T700"))
                for t in self._tabs(win):
                    self.assertIn("T700", t.mat.items())
                self.assertEqual(material("T700")["sigma_b"], 700.0)
                self.assertEqual(material("T700")["sigma_y"], 550.0)
                # Yeni malzeme sablonda da gecerli.
                from katla.templates import BUILTIN_TEMPLATES
                tmpl = BUILTIN_TEMPLATES["std_bend"]
                degerler = {p.name: p.default for p in tmpl.parameters}
                degerler["material"] = "T700"
                self.assertEqual(tmpl.validate(degerler), [])
                # Bukum sekmesi yeni malzemeyle hesap yapar.
                win.bend_tab.mat.set_current_text("T700")
                win.bend_tab.thickness.set_value(3.0)
                win.bend_tab.v_die.set_value(24.0)
                win.bend_tab.refresh()
                self.assertNotIn("Hata", win.bend_tab.die_hint.text())
                self.assertEqual(win.bend_tab.mat.current_text(), "T700")

    def test_edited_material_changes_bend_and_density(self):
        from katla.material_db import MaterialCategory, MaterialDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "materials.json")
            with mock.patch("katla.material_db.get_material_database",
                            return_value=db):
                win = MainWindow()
                onceki_ton = win.bend_tab.t_ton.value.text()
                tab = win.material_tab
                self._select_row(tab, "S235JR")
                veri = {
                    "code": "S235JR", "name": "S235 Düzenlendi",
                    "category": MaterialCategory.STEEL_MILD.value,
                    "tensile": 600.0, "yield": 300.0,
                    "elastic": 210.0, "density": 8000.0,
                }
                with mock.patch.object(type(tab), "_grade_form",
                                       return_value=veri):
                    tab.edit_material()
                self.assertEqual(material("S235 Yumusak Celik")["sigma_b"], 600.0)
                self.assertEqual(material("S235JR")["sigma_b"], 600.0)
                self.assertAlmostEqual(
                    material_density("S235 Yumusak Celik"), 8000.0)
                sonraki_ton = win.bend_tab.t_ton.value.text()
                self.assertNotEqual(onceki_ton, sonraki_ton)
                # Tonaj cekme dayanimina gore artar (600 / 360).
                eski = float(onceki_ton.replace(",", "."))
                yeni = float(sonraki_ton.replace(",", "."))
                self.assertAlmostEqual(yeni / eski, 600.0 / 360.0, places=1)

    def test_price_edit_updates_cost_tab_and_estimate(self):
        from katla.material_db import MaterialDatabase
        from katla.profiles import ProfileCalculation, ProfileSegment

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "materials.json")
            with mock.patch("katla.material_db.get_material_database",
                            return_value=db):
                win = MainWindow()
                onceki = win.cost_tab.t_material.value.text()
                tab = win.material_tab
                self._select_row(tab, "S235JR")
                with mock.patch.object(QInputDialog, "getDouble",
                                       return_value=(150.0, True)):
                    tab.edit_price()
                self.assertAlmostEqual(
                    material_price("S235 Yumusak Celik", 3.0, 1000.0), 150.0)
                self.assertNotEqual(onceki, win.cost_tab.t_material.value.text())
                # Duz maliyet hesabi da ayni fiyati ve yogunlugu kullanir.
                calc = ProfileCalculation(
                    template_key="sheet",
                    params={"thickness": 3.0, "radius": 1.5, "v_die": 18.0,
                            "material_name": "S235 Yumusak Celik",
                            "length": 1000.0},
                    segments=[ProfileSegment(1000.0, 0.0)],
                    flat_length=1000.0, bend_count=0, total_deduction=0.0,
                    deductions=[], k_factor_used=0.4, warnings=[])
                b = estimate_material_cost(calc, "S235 Yumusak Celik",
                                           width=1000.0)
                self.assertEqual(b.unit_cost, 150.0)
                beklenen_kg = 1.0 * 1.0 * 0.003 * material_density(
                    "S235 Yumusak Celik")
                self.assertAlmostEqual(b.quantity, beklenen_kg, places=4)
                self.assertAlmostEqual(b.total_cost, beklenen_kg * 150.0,
                                       places=2)

    def test_deleted_material_removed_and_library_recovers(self):
        from katla.material_db import MaterialCategory, MaterialGrade, MaterialDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "materials.json")
            db.add_grade(MaterialGrade(
                code="T700", name="T700", category=MaterialCategory.STEEL_HIGH,
                density=7850.0, tensile_strength=700, yield_strength=550,
                elastic_modulus=210))
            with mock.patch("katla.material_db.get_material_database",
                            return_value=db):
                win = MainWindow()
                for t in self._tabs(win):
                    self.assertIn("T700", t.mat.items())
                tab = win.material_tab
                for kod in ("T700", "S235JR"):
                    self._select_row(tab, kod)
                    with mock.patch.object(
                            QMessageBox, "question",
                            return_value=QMessageBox.StandardButton.Yes):
                        tab.delete_material()
                    kodlar = [tab.material_table.item(r, 0).text()
                              for r in range(tab.material_table.rowCount())]
                    self.assertNotIn(kod, kodlar)
                for t in self._tabs(win):
                    self.assertNotIn("T700", t.mat.items())
                    self.assertNotIn("S235 Yumusak Celik", t.mat.items())
                # Silinen malzeme icin hesap cokmez, yedek malzemeye duser.
                self.assertEqual(material("T700")["sigma_b"], 470.0)
                self.assertEqual(material("S235 Yumusak Celik")["sigma_b"], 470.0)
            # Gecici veritabani kapanince kutuphane varsayilanlara doner.
            self.assertIn("S235 Yumusak Celik", material_names())
            self.assertNotIn("T700", material_names())


if __name__ == "__main__":
    unittest.main()
