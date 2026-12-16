"""P2 denetim duzeltmeleri: ekran tasmalari, hata gunlugu ve hesap uyarilari."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ".")

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QFileDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QWidget,
)

from katla import theme  # noqa: E402
from katla.main_window import MainWindow  # noqa: E402
from katla.widgets import ElidedLabel  # noqa: E402


class TestLayoutP2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def _check_page(self, page: QWidget) -> None:
        r = page.rect()
        for w in page.findChildren(QWidget):
            if not w.isVisible() or not isinstance(w, (QLabel, QPushButton, QLineEdit)):
                continue
            p = w.mapTo(page, QPoint(0, 0))
            msg = f"{type(w).__name__} {getattr(w, 'text', lambda: '')()[:30]!r}"
            self.assertGreaterEqual(p.x(), -1, msg)
            self.assertGreaterEqual(p.y(), -1, msg)
            self.assertLessEqual(p.x() + w.width(), r.width() + 1, msg)
            self.assertLessEqual(p.y() + w.height(), r.height() + 1, msg)
            if isinstance(w, ElidedLabel):
                continue
            if isinstance(w, QLabel):
                text = w.text()
                if w.wordWrap():
                    for parca in text.split():
                        self.assertLessEqual(
                            w.fontMetrics().horizontalAdvance(parca), w.width() + 1,
                            f"{msg} kelime taşıyor")
                    gerekli_h = w.fontMetrics().boundingRect(
                        QRect(0, 0, w.width(), 10000),
                        Qt.TextFlag.TextWordWrap, text).height()
                    self.assertLessEqual(gerekli_h, w.height() + 2,
                                         f"{msg} yükseklik taşıyor")
                else:
                    self.assertLessEqual(
                        w.fontMetrics().horizontalAdvance(text), w.width() + 1,
                        f"{msg} metin taşıyor")
            elif isinstance(w, QPushButton):
                self.assertLessEqual(
                    w.fontMetrics().horizontalAdvance(w.text()), w.width() + 1,
                    f"{msg} düğme metni taşıyor")

    def test_min_window_all_tabs_no_clipping(self):
        win = MainWindow()
        win.resize(1180, 760)
        win.show()
        self.app.processEvents()
        for i in range(len(win._tabs)):
            win._select_tab(i)
            self.app.processEvents()
            page = win.stack.currentWidget()
            with self.subTest(sekme=type(page).__name__):
                self._check_page(page)

        # Pencere icindeki gorunur dugmeler ve etiketler de tasmamali.
        for cls in (QPushButton, QLabel):
            for w in win.findChildren(cls):
                if not w.isVisible():
                    continue
                p = w.mapTo(win, QPoint(0, 0))
                msg = f"{cls.__name__} {w.text()[:30]!r}"
                self.assertGreaterEqual(p.x(), -1, msg)
                self.assertGreaterEqual(p.y(), -1, msg)
                self.assertLessEqual(p.x() + w.width(), win.width() + 1, msg)
                self.assertLessEqual(p.y() + w.height(), win.height() + 1, msg)
                if isinstance(w, QPushButton):
                    self.assertLessEqual(
                        w.fontMetrics().horizontalAdvance(w.text()), w.width() + 1,
                        msg)
        win.close()


class TestErrorLogP2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_log_error_writes_context_and_traceback(self):
        from katla.error_log import log_error
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "katla.log"
            with mock.patch.dict(os.environ, {"KATLA_LOG_PATH": str(yol)}):
                try:
                    raise ValueError("deneme hatası")
                except ValueError as exc:
                    sonuc = log_error("Deneme", exc)
            self.assertEqual(sonuc, yol)
            metin = yol.read_text(encoding="utf-8")
            self.assertIn("Deneme: deneme hatası", metin)
            self.assertIn("ValueError", metin)
            self.assertIn("Traceback", metin)

    def test_collision_error_logged_and_shown(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "katla.log"
            win = MainWindow()
            win.collision_tab._scene = None
            with mock.patch.dict(os.environ, {"KATLA_LOG_PATH": str(yol)}), \
                    mock.patch("katla.collision.check_sequence_collisions",
                               side_effect=RuntimeError("çarpışma denemesi")):
                win.collision_tab.check_collisions()
            metin = yol.read_text(encoding="utf-8")
            self.assertIn("Çarpışma: çarpışma denemesi", metin)
            self.assertIn("RuntimeError", metin)
            self.assertIn("Hata: çarpışma denemesi",
                          win.collision_tab.results_text.toPlainText())
            self.assertIsNone(win.collision_tab.preview._scene)

    def test_pdf_error_logged_and_warned(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "katla.log"
            win = MainWindow()
            with mock.patch.dict(os.environ, {"KATLA_LOG_PATH": str(yol)}), \
                    mock.patch.object(QFileDialog, "getSaveFileName",
                                      return_value=(str(Path(tmp) / "x.pdf"), "")), \
                    mock.patch.object(win.bend_tab, "export_pdf",
                                      side_effect=RuntimeError("pdf denemesi")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.export_pdf()
            self.assertEqual(uyari.call_count, 1)
            self.assertIn("PDF", uyari.call_args[0][1])
            metin = yol.read_text(encoding="utf-8")
            self.assertIn("PDF: pdf denemesi", metin)


class TestCalculationP2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_recommend_die_warns_out_of_range_and_zero(self):
        from katla.core import recommend_die
        uyarilar: list[str] = []
        oneri = recommend_die(30.0, uyarilar)
        self.assertEqual(oneri, [160])
        self.assertTrue(any("standart V yok" in w for w in uyarilar))
        uyarilar2: list[str] = []
        self.assertEqual(recommend_die(0.0, uyarilar2), [])
        self.assertTrue(any("Kalınlık" in w for w in uyarilar2))

    def test_single_bend_zero_v_warns(self):
        from katla.core import SingleBend
        b = SingleBend("S235 Yumusak Celik", 3.0, 0.0, 3.0, 90.0, 40.0, 40.0).compute()
        self.assertTrue(any("V kalıp sıfırdan büyük" in w for w in b.warnings))
        self.assertFalse(any("V kalıp çok dar" in w for w in b.warnings))
        self.assertEqual(b.tonnage_t, 0.0)

    def test_springback_depends_on_e_modulus_and_angle(self):
        from katla.core import MATERIALS, springback
        celik = MATERIALS["S235 Yumusak Celik"]
        aluminyum = MATERIALS["Aluminyum 5754"]
        s90 = springback(90.0, 3.0, 3.0, celik)
        s180 = springback(180.0, 3.0, 3.0, celik)
        self.assertGreater(s90, 0.0)
        self.assertAlmostEqual(s180, 2.0 * s90, places=6)
        self.assertGreater(springback(90.0, 3.0, 3.0, aluminyum), s90)
        self.assertLess(springback(90.0, 3.0, 6.0, celik), s90)

    def test_ui_shows_die_range_warning(self):
        win = MainWindow()
        win.bend_tab.thickness.set_value(30.0)
        win.bend_tab.refresh()
        self.assertIn("standart V yok", win.bend_tab.die_hint.text())
        self.assertIn("160", win.bend_tab.die_hint.text())


if __name__ == "__main__":
    unittest.main()
