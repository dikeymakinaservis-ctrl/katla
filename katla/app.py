"""Uygulama girisi."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from . import theme
from .error_log import log_error
from .main_window import MainWindow


def _excepthook(exc_type, exc, tb) -> None:
    """Yakalanmayan hatayı günlüğe yazar ve kullanıcıya gösterir."""
    log_error("Beklenmeyen hata", exc)
    if QApplication.instance() is not None:
        QMessageBox.critical(
            None, "Katla hata",
            f"Beklenmeyen bir hata oluştu.\n{exc}\n"
            "Ayrıntılar ~/.katla/katla.log dosyasında.")
    sys.__excepthook__(exc_type, exc, tb)


def app_icon() -> QIcon:
    """Basit gradyanli 'B' ikonu (dosya gerektirmez)."""
    size = 128
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)

    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor(theme.ACCENT))
    grad.setColorAt(1.0, QColor(theme.VIOLET))
    p.setBrush(grad)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(0, 0, size, size, 28, 28)

    p.setPen(QColor("#04121F"))
    f = theme.ui_font(30, 800)
    f.setPixelSize(74)
    p.setFont(f)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "K")
    p.end()
    return QIcon(pix)


def selftest() -> int:
    """Arayuzu ekransiz kurup cizer: paketlemenin saglamligini dogrular."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([sys.argv[0]])
    app.setStyleSheet(theme.qss())
    window = MainWindow()
    window.resize(1200, 800)
    window.show()
    app.processEvents()
    pix = window.grab()
    for index in range(3):
        window._select_tab(index)
        app.processEvents()
    return 0 if pix.width() > 0 else 3


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    app.setApplicationName("Katla")
    app.setApplicationDisplayName("Katla")
    app.setOrganizationName("ozel")
    app.setStyleSheet(theme.qss())
    app.setWindowIcon(app_icon())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
