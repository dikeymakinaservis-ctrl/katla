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

    def test_render(self):
        self.win.resize(1400, 880)
        self.win.show()
        self.app.processEvents()
        pix = self.win.grab()
        self.assertEqual(pix.width(), 1400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
