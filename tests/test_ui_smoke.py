"""Arayuz duman testi (ekransiz calisir).

QT_QPA_PLATFORM=offscreen python -m tests.test_ui_smoke
"""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, ".")

from PySide6.QtWidgets import QApplication  # noqa: E402

from katla import theme  # noqa: E402
from katla.main_window import MainWindow  # noqa: E402


class TestUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())
        cls.win = MainWindow()

    def test_tabs_switch(self):
        for i in range(len(self.win._tabs)):
            self.win._select_tab(i)
            self.assertEqual(self.win.stack.currentIndex(), i)

    def test_unit_switch_roundtrip(self):
        tab = self.win.bend_tab
        self.win._set_unit("inç")
        self.assertAlmostEqual(tab.thickness.value(), 3.0 / 25.4, delta=1e-3)
        self.win._set_unit("mm")
        self.assertAlmostEqual(tab.thickness.value(), 3.0, delta=1e-3)

    def test_project_roundtrip(self):
        self.win.bend_tab.leg_a.set_value(77.0)
        self.win.bend_tab.refresh()
        state = self.win._state()
        self.win.bend_tab.leg_a.set_value(10.0)
        self.win._restore(state)
        self.assertAlmostEqual(self.win.bend_tab.leg_a.value(), 77.0, places=3)

    def test_profile_add_remove(self):
        prof = self.win.profile_tab
        before = len(prof._rows)
        prof._add_row()
        self.assertEqual(len(prof._rows), before + 1)
        prof._remove_row(prof._rows[-1])
        self.assertEqual(len(prof._rows), before)
        prof.refresh()

    def test_pdf_export(self):
        import tempfile
        path = os.path.join(tempfile.gettempdir(), "katla-test.pdf")
        # Sadece export_pdf metoduna sahip sekmeleri test et
        for tab in self.win._tabs:
            if hasattr(tab, 'export_pdf'):
                tab.export_pdf(path)
                self.assertGreater(os.path.getsize(path), 6000, "PDF cok kucuk")

                from PySide6.QtPdf import QPdfDocument
                doc = QPdfDocument()
                doc.load(path)
                self.assertEqual(doc.pageCount(), 1)

    def test_esa_button_writes_both_files(self):
        """ESA föy düğmesi klasör sorar ve iki dosyayı da yazar."""
        import tempfile
        from pathlib import Path
        from unittest import mock

        from PySide6.QtWidgets import QFileDialog, QMessageBox, QPushButton

        out = tempfile.mkdtemp(prefix="katla-esa-")
        buttons = [b for b in self.win.findChildren(QPushButton)
                   if b.text() == "ESA föy"]
        self.assertEqual(len(buttons), 1, "ESA föy düğmesi bulunamadı")

        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               return_value=out) as pick, \
                mock.patch.object(QMessageBox, "warning", return_value=None):
            buttons[0].click()

        # Klasör parametresine checked giderse dialog hiç açılmaz.
        self.assertEqual(pick.call_count, 1)
        pdf = os.path.join(out, "esa-s640-foy.pdf")
        dxf = os.path.join(out, "esa-s640-duz-acinim.dxf")
        self.assertTrue(os.path.isfile(pdf), "PDF yazılmadı")
        self.assertTrue(os.path.isfile(dxf), "DXF yazılmadı")
        self.assertGreater(os.path.getsize(pdf), 6000)
        self.assertIn("Ponsan:", Path(dxf).read_text(encoding="utf-8", errors="ignore"))
        self.assertIn("esa-s640-foy.pdf", self.win.hint_label.text())

    def test_unit_switch_all_tabs(self):
        """Birim degisimi tum sekmelere gider ve geri doner."""
        win = MainWindow()
        alanlar = []
        birim_sekmeleri = [tab for tab in win._tabs if hasattr(tab, "set_unit")]
        self.assertEqual(len(birim_sekmeleri), 9)
        for tab in birim_sekmeleri:
            alan = (getattr(tab, "thickness", None) or getattr(tab, "t", None)
                    or getattr(tab, "comp_thickness", None))
            if alan is not None:
                alanlar.append((tab, alan))
        self.assertEqual(len(alanlar), 8)
        baslangic = {id(field): field.value() for _, field in alanlar}

        win._set_unit("inç")
        for tab, field in alanlar:
            ad = type(tab).__name__
            self.assertAlmostEqual(field.value(), baslangic[id(field)] / 25.4,
                                   delta=1e-3, msg=ad)
            self.assertEqual(field.unit.text(), "in", ad)
        self.assertAlmostEqual(win.collision_tab.param_fields["base"].value(),
                               50.0 / 25.4, delta=1e-3)
        self.assertEqual(win.collision_tab.param_fields["base"].unit.text(), "in")
        self.assertAlmostEqual(win.optimizer_tab.param_fields["base"].value(),
                               50.0 / 25.4, delta=1e-3)

        win._set_unit("mm")
        for tab, field in alanlar:
            ad = type(tab).__name__
            self.assertAlmostEqual(field.value(), baslangic[id(field)],
                                   delta=1e-3, msg=ad)
            self.assertEqual(field.unit.text(), "mm", ad)
        self.assertAlmostEqual(win.collision_tab.param_fields["base"].value(),
                               50.0, delta=1e-3)
        self.assertAlmostEqual(win.optimizer_tab.param_fields["base"].value(),
                               50.0, delta=1e-3)

    def _std_bend_sec(self, tab):
        from PySide6.QtCore import Qt
        for i in range(tab.template_list.count()):
            item = tab.template_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == "std_bend":
                tab.template_list.setCurrentItem(item)
                return
        self.fail("std_bend sablonu listede yok")

    def test_template_dialog_accept_applies_values(self):
        """Sablon diyalogunu onaylamak degerleri Bukum sekmesine yazar."""
        from unittest import mock
        from PySide6.QtWidgets import QDialog, QPushButton
        from katla.widgets import Field

        win = MainWindow()
        tab = win.templates_tab
        self._std_bend_sec(tab)
        win.bend_tab.thickness.set_value(3.0)

        cagrilar = []

        def onayla(dlg):
            cagrilar.append(dlg)
            for field in dlg.findChildren(Field):
                if field.caption.text() == "Kalinlik (mm)":
                    field.set_value(4.0)
            for btn in dlg.findChildren(QPushButton):
                if btn.text() == "Oluştur":
                    btn.click()
                    break
            else:
                dlg.accept()
            return dlg.result()

        with mock.patch.object(QDialog, "exec", new=onayla):
            tab.new_project_from_template()

        self.assertEqual(len(cagrilar), 1)
        self.assertAlmostEqual(win.bend_tab.thickness.value(), 4.0, places=3)
        self.assertIn("Yeni proje", tab.batch_log.toPlainText())
        self.assertIn("Büküm sekmesine", tab.batch_log.toPlainText())

    def test_template_dialog_cancel_changes_nothing(self):
        """Sablon diyalogunu iptal etmek hicbir alani degistirmez."""
        from unittest import mock
        from PySide6.QtWidgets import QDialog

        win = MainWindow()
        tab = win.templates_tab
        self._std_bend_sec(tab)
        win.bend_tab.thickness.set_value(3.0)

        with mock.patch.object(QDialog, "exec", return_value=0):
            tab.new_project_from_template()

        self.assertAlmostEqual(win.bend_tab.thickness.value(), 3.0, places=3)
        self.assertNotIn("Yeni proje", tab.batch_log.toPlainText())

    def test_material_dialog_accept_adds_grade(self):
        """Gecerli kod eklenir; bos veya var olan kod uyari verir."""
        import tempfile
        from pathlib import Path
        from unittest import mock
        from PySide6.QtWidgets import QDialog, QLineEdit, QMessageBox, QPushButton
        from katla.material_db import MaterialDatabase

        win = MainWindow()
        tab = win.material_tab
        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "material_db.json")
            durum = {"kod": "T600", "ad": "T600 Deneme"}

            def onayla(dlg):
                for edit in dlg.findChildren(QLineEdit):
                    if edit.placeholderText().startswith("ör. S460 Yapı"):
                        edit.setText(durum["ad"])
                    elif edit.placeholderText() == "ör. S460":
                        edit.setText(durum["kod"])
                for btn in dlg.findChildren(QPushButton):
                    if btn.text() == "Ekle":
                        btn.click()
                        break
                else:
                    dlg.accept()
                return dlg.result()

            def dene():
                with mock.patch("katla.material_db.get_material_database",
                                return_value=db), \
                        mock.patch.object(QDialog, "exec", new=onayla), \
                        mock.patch.object(QMessageBox, "warning") as uyari:
                    tab.add_material()
                return uyari

            # 1) Gecerli yeni kod: eklenir, tablo tazelenir.
            uyari = dene()
            self.assertEqual(uyari.call_count, 0)
            eklenen = db.get_grade("T600")
            self.assertIsNotNone(eklenen)
            self.assertEqual(eklenen.name, "T600 Deneme")
            kodlar = [tab.material_table.item(r, 0).text()
                      for r in range(tab.material_table.rowCount())]
            self.assertIn("T600", kodlar)
            self.assertEqual(len(kodlar), len(db.get_all_grades()))
            karsilastirma = [tab.comp_grades.item(i).text()
                             for i in range(tab.comp_grades.count())]
            self.assertIn("T600", karsilastirma)

            # 2) Bos kod: uyari cikar, yeni kayit olmaz.
            onceki = len(db.get_all_grades())
            durum.update({"kod": "   ", "ad": "Bos Kod"})
            uyari = dene()
            self.assertEqual(uyari.call_count, 1)
            self.assertIn("boş", uyari.call_args[0][2].lower())
            self.assertEqual(len(db.get_all_grades()), onceki)

            # 3) Var olan kod: uyari cikar, kayit ezilmez.
            durum.update({"kod": "T600", "ad": "Yeni Ad"})
            uyari = dene()
            self.assertEqual(uyari.call_count, 1)
            self.assertIn("zaten var", uyari.call_args[0][2])
            self.assertEqual(db.get_grade("T600").name, "T600 Deneme")
            self.assertEqual(len(db.get_all_grades()), onceki)
            kodlar = [tab.material_table.item(r, 0).text()
                      for r in range(tab.material_table.rowCount())]
            self.assertEqual(len(kodlar), len(db.get_all_grades()))
        self.assertIn("T600", tab.compare_text.toPlainText())

    def test_material_dialog_cancel_adds_nothing(self):
        """Yeni malzeme diyalogunu iptal etmek kayit eklemez."""
        import tempfile
        from pathlib import Path
        from unittest import mock
        from PySide6.QtWidgets import QDialog
        from katla.material_db import MaterialDatabase

        win = MainWindow()
        tab = win.material_tab
        onceki = tab.material_table.rowCount()
        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "material_db.json")
            with mock.patch("katla.material_db.get_material_database",
                            return_value=db), \
                    mock.patch.object(QDialog, "exec", return_value=0):
                tab.add_material()
            self.assertIsNone(db.get_grade("T600"))
        self.assertEqual(tab.material_table.rowCount(), onceki)

    def test_project_save_open_all_tabs(self):
        """Tum sekmelerin girdileri Kaydet/Ac turunda korunur."""
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        win = MainWindow()
        win.bend_tab.thickness.set_value(4.5)
        win.bend_tab.set_tool_codes({"punch": "PR-01", "die": "PR-D25",
                                     "upper_holder": "", "lower_holder": ""})
        win.profile_tab.thickness.set_value(2.5)
        win.profile_tab._rows[0].length.set_value(71.0)
        win.cone_tab.d1.set_value(420.0)
        win.cone_tab.pieces.set_value(3)
        win.collision_tab.profile_type.set_current_text("omega")
        win.collision_tab._update_param_fields()
        win.collision_tab.param_fields["base"].set_value(123.0)
        win.collision_tab.thickness.set_value(5.0)
        win.optimizer_tab.goal.set_current_text("min_cycle_time")
        win.optimizer_tab.thickness.set_value(6.0)
        win.cost_tab.width.set_value(1500.0)
        win.cost_tab.bend_count.set_value(7)
        win.simulation_tab.leg_a.set_value(88.0)
        win.simulation_tab.fps.set_value(24)
        win.templates_tab.sablon_sec("cone")
        win.material_tab.comp_width.set_value(700.0)

        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "proje.katla.json")
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.save_project()
            self.assertEqual(uyari.call_count, 0)
            self.assertTrue(os.path.isfile(yol))
            veri = json.loads(Path(yol).read_text(encoding="utf-8"))
            for anahtar in ("bend", "profile", "cone", "collision", "optimizer",
                            "cost", "simulation", "templates", "materials"):
                self.assertIn(anahtar, veri)
            self.assertIn("Kaydedildi", win.hint_label.text())

            yeni = MainWindow()
            with mock.patch.object(QFileDialog, "getOpenFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                yeni.open_project()
            self.assertEqual(uyari.call_count, 0)
            self.assertIn("Açıldı", yeni.hint_label.text())

        self.assertAlmostEqual(yeni.bend_tab.thickness.value(), 4.5, places=2)
        self.assertEqual(yeni.bend_tab.selected_tool_codes(), ("PR-01", "PR-D25"))
        self.assertAlmostEqual(yeni.profile_tab.thickness.value(), 2.5, places=2)
        self.assertAlmostEqual(yeni.profile_tab._rows[0].length.value(), 71.0, places=1)
        self.assertAlmostEqual(yeni.cone_tab.d1.value(), 420.0, places=1)
        self.assertEqual(int(yeni.cone_tab.pieces.value()), 3)
        self.assertEqual(yeni.collision_tab.profile_type.current_text(), "omega")
        self.assertAlmostEqual(yeni.collision_tab.param_fields["base"].value(),
                               123.0, places=1)
        self.assertAlmostEqual(yeni.collision_tab.thickness.value(), 5.0, places=2)
        self.assertEqual(yeni.optimizer_tab.goal.current_text(), "min_cycle_time")
        self.assertAlmostEqual(yeni.optimizer_tab.thickness.value(), 6.0, places=2)
        self.assertAlmostEqual(yeni.cost_tab.width.value(), 1500.0, places=0)
        self.assertEqual(int(yeni.cost_tab.bend_count.value()), 7)
        self.assertAlmostEqual(yeni.simulation_tab.leg_a.value(), 88.0, places=1)
        self.assertEqual(int(yeni.simulation_tab.fps.value()), 24)
        self.assertEqual(yeni.templates_tab.secili_sablon(), "cone")
        self.assertAlmostEqual(yeni.material_tab.comp_width.value(), 700.0, places=0)

    def test_pdf_export_dialog_all_tabs(self):
        """PDF dugmesi her sekmede dosya penceresiyle kaydeder."""
        import tempfile
        from unittest import mock
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from PySide6.QtPdf import QPdfDocument

        win = MainWindow()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            for i, tab in enumerate(win._tabs):
                win._select_tab(i)
                yol = os.path.join(tmp, f"sekme{i}.pdf")
                with mock.patch.object(QFileDialog, "getSaveFileName",
                                       return_value=(yol, "")), \
                        mock.patch.object(QMessageBox, "warning") as uyari:
                    win.export_pdf()
                ad = type(tab).__name__
                self.assertEqual(uyari.call_count, 0, ad)
                self.assertTrue(os.path.isfile(yol), ad)
                self.assertGreater(os.path.getsize(yol), 6000, ad)
                doc = QPdfDocument()
                doc.load(yol)
                self.assertEqual(doc.pageCount(), 1, ad)
                doc.close()  # Windows'ta gecici klasor silinebilsin
                del doc
                self.assertIn(os.path.basename(yol), win.hint_label.text())

            # Iptal: dosya yazilmaz, ipucu degismez.
            onceki = win.hint_label.text()
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=("", "")):
                win.export_pdf()
            self.assertEqual(win.hint_label.text(), onceki)

    def test_dxf_and_cnc_buttons_write_files(self):
        """DXF ve CNC dugmeleri dosya penceresiyle dosya yazar."""
        import tempfile
        from unittest import mock
        from PySide6.QtWidgets import (
            QInputDialog, QFileDialog, QMessageBox, QPushButton,
        )

        win = MainWindow()
        dxf_btn = next(b for b in win.findChildren(QPushButton) if b.text() == "DXF")
        cnc_btn = next(b for b in win.findChildren(QPushButton) if b.text() == "CNC")
        with tempfile.TemporaryDirectory() as tmp:
            dxf_yol = os.path.join(tmp, "parca.dxf")
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(dxf_yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                dxf_btn.click()
            self.assertEqual(uyari.call_count, 0)
            self.assertTrue(os.path.isfile(dxf_yol))
            with open(dxf_yol, encoding="utf-8") as f:
                self.assertIn("SECTION", f.read())

            cnc_yol = os.path.join(tmp, "program.txt")
            with mock.patch.object(QInputDialog, "getItem",
                                   return_value=("generic", True)), \
                    mock.patch.object(QFileDialog, "getSaveFileName",
                                      return_value=(cnc_yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                cnc_btn.click()
            self.assertEqual(uyari.call_count, 0)
            self.assertTrue(os.path.isfile(cnc_yol))
            with open(cnc_yol, encoding="utf-8") as f:
                self.assertIn("G00", f.read())

    def test_open_invalid_project_warns(self):
        """Bozuk proje dosyasi uyari verir, program cokmez."""
        import tempfile
        from unittest import mock
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        win = MainWindow()
        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "bozuk.katla.json")
            with open(yol, "w", encoding="utf-8") as f:
                f.write("{bozuk json")
            with mock.patch.object(QFileDialog, "getOpenFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.open_project()
            self.assertEqual(uyari.call_count, 1)
        self.assertNotIn("Açıldı", win.hint_label.text())

    def test_render(self):
        self.win.resize(1400, 880)
        self.win.show()
        self.app.processEvents()
        pix = self.win.grab()
        self.assertEqual(pix.width(), 1400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
