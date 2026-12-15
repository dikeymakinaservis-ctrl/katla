"""PDF is emri ciktisi (harici bagimlilik yok, Qt'nin QPdfWriter'i ile)."""

from __future__ import annotations

import math
from datetime import datetime

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QPageLayout, QPageSize, QPainter, QPainterPath, QPen, QPdfWriter,
    QPolygonF,
)

from .core import ConeResult, ProfileResult, SingleBend, fmt

INK = QColor("#101820")
MUTED = QColor("#5C6B7A")
LINE = QColor("#D7DEE6")
ACCENT = QColor("#0F6CBD")
SOFT = QColor("#F3F7FB")
WARN = QColor("#B26B00")

MARGIN = 54


class _Page:
    """A4 sayfasi uzerinde basit yerlesim yardimcisi (96 dpi)."""

    def __init__(self, path: str):
        self.writer = QPdfWriter(path)
        self.writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        self.writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter)
        self.writer.setResolution(96)
        self.writer.setTitle("Katla - is emri")
        self.writer.setCreator("Katla (Python)")

        self.p = QPainter(self.writer)
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        self.width = self.writer.width()
        self.height = self.writer.height()
        self.y = MARGIN

    # ------------------------------------------------------------------
    def font(self, size: float, bold: bool = False) -> QFont:
        f = QFont("Segoe UI")
        f.setPointSizeF(size)
        f.setBold(bold)
        return f

    def text(self, x: float, y: float, w: float, text: str, size: float = 9.5,
             bold: bool = False, color: QColor = INK,
             align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft) -> None:
        self.p.setFont(self.font(size, bold))
        self.p.setPen(color)
        self.p.drawText(QRectF(x, y, w, size * 2.0), int(align | Qt.AlignmentFlag.AlignVCenter), text)

    def rule(self, y: float, color: QColor = LINE, width: float = 1.0) -> None:
        pen = QPen(color)
        pen.setWidthF(width)
        self.p.setPen(pen)
        self.p.drawLine(QPointF(MARGIN, y), QPointF(self.width - MARGIN, y))

    def end(self) -> None:
        self.p.end()


def _header(page: _Page, title: str, subtitle: str) -> None:
    p = page.p
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0F6CBD"))
    p.drawRoundedRect(QRectF(MARGIN, MARGIN, 34, 34), 8, 8)
    p.setPen(QColor("white"))
    page.text(MARGIN, MARGIN + 4, 34, "B", size=15, bold=True,
              color=QColor("white"), align=Qt.AlignmentFlag.AlignHCenter)

    page.text(MARGIN + 46, MARGIN - 4, 320, "Katla", size=15, bold=True)
    page.text(MARGIN + 46, MARGIN + 22, 420, "Abkant pres açınım ve büküm hesaplayıcı",
              size=8.5, color=MUTED)

    stamp = datetime.now().strftime("%d.%m.%Y  %H:%M")
    page.text(page.width - MARGIN - 200, MARGIN + 2, 200, stamp, size=8.5,
              color=MUTED, align=Qt.AlignmentFlag.AlignRight)

    page.y = MARGIN + 58
    page.text(MARGIN, page.y, page.width - 2 * MARGIN, title, size=13, bold=True)
    page.y += 22
    page.text(MARGIN, page.y, page.width - 2 * MARGIN, subtitle, size=8.5, color=MUTED)
    page.y += 16
    page.rule(page.y)
    page.y += 14


def _kv_grid(page: _Page, rows: list[tuple[str, str]], columns: int = 2,
             row_h: float = 20) -> None:
    """Etiket/deger ciftlerini izgara halinde yazar."""
    col_w = (page.width - 2 * MARGIN) / columns
    for i, (label, value) in enumerate(rows):
        col = i % columns
        line = i // columns
        x = MARGIN + col * col_w
        y = page.y + line * row_h
        page.text(x, y, col_w * 0.50, label, size=8.5, color=MUTED)
        page.text(x + col_w * 0.52, y, col_w * 0.42, value, size=9.5, bold=True,
                  align=Qt.AlignmentFlag.AlignRight)
    lines = math.ceil(len(rows) / columns)
    page.y += lines * row_h + 8


def _table(page: _Page, headers: list[str], rows: list[list[str]],
           widths: list[float] | None = None) -> None:
    total_w = page.width - 2 * MARGIN
    if widths is None:
        widths = [1.0 / len(headers)] * len(headers)
    col_ws = [total_w * w for w in widths]

    # baslik bandi
    p = page.p
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(SOFT)
    p.drawRoundedRect(QRectF(MARGIN, page.y, total_w, 22), 4, 4)

    x = MARGIN
    for head, cw in zip(headers, col_ws):
        page.text(x + 8, page.y + 3, cw - 12, head, size=8, bold=True, color=MUTED)
        x += cw
    page.y += 22

    for i, row in enumerate(rows):
        if i % 2 == 1:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FAFCFE"))
            p.drawRect(QRectF(MARGIN, page.y, total_w, 20))
        x = MARGIN
        for cell, cw in zip(row, col_ws):
            page.text(x + 8, page.y + 2, cw - 12, cell, size=9)
            x += cw
        page.y += 20

    page.y += 12


def _warnings(page: _Page, warnings: list[str]) -> None:
    if not warnings:
        return
    p = page.p
    box_h = 18 + 13 * len(warnings)
    p.setPen(QPen(QColor("#F0D9B5")))
    p.setBrush(QColor("#FFF8EC"))
    p.drawRoundedRect(QRectF(MARGIN, page.y, page.width - 2 * MARGIN, box_h), 5, 5)
    page.y += 6
    for w in warnings:
        page.text(MARGIN + 12, page.y, page.width - 2 * MARGIN - 24, "- " + w,
                  size=8.5, color=WARN)
        page.y += 13
    page.y += 10


def _notes(page: _Page, height: float = 84) -> None:
    """Elle doldurulacak notlar kutusu."""
    page.y += 6
    rect = QRectF(MARGIN, page.y, page.width - 2 * MARGIN, height)
    p = page.p
    p.setPen(QPen(LINE, 1))
    p.setBrush(QColor("#FCFDFE"))
    p.drawRoundedRect(rect, 6, 6)
    page.text(MARGIN + 12, rect.y() + 6, rect.width() - 24, "Notlar",
              size=8, bold=True, color=MUTED)
    page.text(MARGIN + 56, rect.y() + 6, 260, "(elle doldurun)",
              size=7.5, color=MUTED)
    pen = QPen(QColor("#E8EEF5"))
    pen.setWidthF(0.8)
    p.setPen(pen)
    for i in range(1, 4):
        y = rect.y() + 20 + i * 17
        if y < rect.bottom() - 6:
            p.drawLine(QPointF(MARGIN + 12, y), QPointF(rect.right() - 12, y))
    page.y = rect.bottom() + 16


def _signatures(page: _Page) -> None:
    """Sayfanin altina imza alanlari."""
    y = page.height - MARGIN - 56
    width = (page.width - 2 * MARGIN) / 3
    p = page.p
    p.setPen(QPen(QColor("#B9C6D4"), 1))
    for i, label in enumerate(("Hazırlayan", "Kontrol eden", "Onaylayan")):
        x = MARGIN + i * width
        p.drawLine(QPointF(x, y), QPointF(x + width - 46, y))
        page.text(x, y + 5, width - 46, label, size=8, color=MUTED)


def _footer(page: _Page) -> None:
    page.y = page.height - MARGIN - 18
    page.rule(page.y, LINE, 0.8)
    page.text(MARGIN, page.y + 5, page.width - 2 * MARGIN,
              "Hesaplar hava büküm (air bending) içindir. Kritik parçalarda ilk parçayı ölçüp kalibre edin.",
              size=7.5, color=MUTED)


# ---------------------------------------------------------------------------
# Sema cizimleri (beyaz zemin, baski dostu)
# ---------------------------------------------------------------------------

def _fit(points: list[tuple[float, float]], rect: QRectF, pad: float = 62.0):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    span_x = max(1e-6, max_x - min_x)
    span_y = max(1e-6, max_y - min_y)
    scale = min((rect.width() - 2 * pad) / span_x, (rect.height() - 2 * pad) / span_y)
    ox = rect.center().x() - (min_x + max_x) / 2 * scale
    oy = rect.center().y() + (min_y + max_y) / 2 * scale
    return scale, ox, oy


def _draw_bend(page: _Page, rect: QRectF, b: SingleBend) -> None:
    theta = math.radians(max(1.0, min(179.0, b.angle)))
    turn = math.pi - theta
    r_mid = max(0.4, b.radius + b.thickness / 2.0)
    s = r_mid * math.tan(theta / 2.0)

    d_a = (-1.0, 0.0)
    d_b = (-math.cos(turn), math.sin(turn))

    pts: list[tuple[float, float]] = [(d_a[0] * b.leg_a, d_a[1] * b.leg_a), (-s, 0.0)]
    cx, cy = -s, r_mid
    a0 = math.atan2(0.0 - cy, -s - cx)
    a1 = a0 + turn
    for i in range(1, 25):
        ang = a0 + (a1 - a0) * i / 24
        pts.append((cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang)))
    end = (cx + r_mid * math.cos(a1), cy + r_mid * math.sin(a1))
    pts.append((end[0] + d_b[0] * (b.leg_b - s), end[1] + d_b[1] * (b.leg_b - s)))

    scale, ox, oy = _fit(pts, rect)

    def to_screen(q):
        return QPointF(ox + q[0] * scale, oy - q[1] * scale)

    poly = QPolygonF([to_screen(q) for q in pts])
    width = max(6.0, b.thickness * scale)

    p = page.p
    p.save()
    p.setClipRect(rect.adjusted(1, 1, -1, -1))
    pen = QPen(QColor("#8FA3B5"))
    pen.setWidthF(width + 2.5)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    p.drawPolyline(poly)

    pen = QPen(QColor("#4EA8FF"))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    p.drawPolyline(poly)

    # olcu etiketleri
    p.setPen(QPen(MUTED))
    p.setFont(page.font(8))
    left = to_screen(pts[0])
    corner = to_screen((-s, 0.0))
    p.drawLine(left, QPointF(left.x(), left.y() + 18))
    p.drawLine(corner, QPointF(corner.x(), corner.y() + 18))
    p.drawLine(QPointF(left.x(), left.y() + 18), QPointF(corner.x(), corner.y() + 18))
    p.drawText(QRectF((left.x() + corner.x()) / 2 - 40, left.y() + 20, 80, 14),
               int(Qt.AlignmentFlag.AlignCenter), f"A {fmt(b.leg_a, 1)}")

    top = to_screen(pts[-1])
    p.drawLine(corner, QPointF(corner.x() + 20, corner.y()))
    p.drawLine(top, QPointF(top.x() + 20, top.y()))
    p.drawLine(QPointF(corner.x() + 20, corner.y()), QPointF(top.x() + 20, top.y()))
    p.drawText(QRectF(top.x() + 24, (corner.y() + top.y()) / 2 - 7, 80, 14),
               int(Qt.AlignmentFlag.AlignLeft), f"B {fmt(b.leg_b, 1)}")
    p.restore()

    page.text(rect.x(), rect.bottom() - 20, rect.width(),
              f"Açınım {fmt(b.flat, 1)} mm   ·   BA {fmt(b.allowance, 2)}   ·   BD {fmt(b.deduction, 2)}",
              size=8.5, color=MUTED, align=Qt.AlignmentFlag.AlignHCenter)


def _draw_profile(page: _Page, rect: QRectF, res: ProfileResult, thickness: float) -> None:
    p = page.p
    p.save()
    p.setClipRect(rect.adjusted(1, 1, -1, -1))
    pts = res.points
    scale, ox, oy = _fit(pts, rect)

    def to_screen(q):
        return QPointF(ox + q[0] * scale, oy - q[1] * scale)

    poly = QPolygonF([to_screen(q) for q in pts])
    width = max(5.0, thickness * scale)

    pen = QPen(QColor("#8FA3B5"))
    pen.setWidthF(width + 2.5)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPolyline(poly)

    pen = QPen(QColor("#4EA8FF"))
    pen.setWidthF(width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPolyline(poly)
    p.restore()


def _draw_cone(page: _Page, rect: QRectF, res: ConeResult) -> None:
    r_big = res.r_big
    if r_big <= 0 or res.sector_deg <= 0:
        return
    small = max(0.0, res.r_small)
    ang = math.radians(min(359.0, res.sector_deg))

    left = QRectF(rect.x(), rect.y(), rect.width() * 0.62, rect.height())
    scale = min((left.width() - 40) / (2 * r_big), (left.height() - 40) / (2 * r_big))
    cx, cy = left.center().x(), left.center().y()
    a0 = -math.pi / 2 - ang / 2
    a1 = -math.pi / 2 + ang / 2

    path = QPainterPath()
    path.moveTo(cx + r_big * scale * math.cos(a0), cy + r_big * scale * math.sin(a0))
    for i in range(1, 41):
        a = a0 + (a1 - a0) * i / 40
        path.lineTo(cx + r_big * scale * math.cos(a), cy + r_big * scale * math.sin(a))
    for i in range(0, 41):
        a = a1 + (a0 - a1) * i / 40
        path.lineTo(cx + small * scale * math.cos(a), cy + small * scale * math.sin(a))
    path.closeSubpath()

    p = page.p
    fill = QColor("#E8F2FD")
    p.setBrush(fill)
    p.setPen(QPen(ACCENT, 1.4))
    p.drawPath(path)

    page.text(left.x(), left.bottom() - 18, left.width(),
              f"Açınım açısı {fmt(res.sector_deg, 1)}°   ·   R {fmt(res.r_big, 1)} / {fmt(res.r_small, 1)} mm",
              size=8.5, color=MUTED, align=Qt.AlignmentFlag.AlignHCenter)

    # on gorunus
    right = QRectF(rect.x() + rect.width() * 0.68, rect.y() + 10,
                   rect.width() * 0.28, rect.height() - 40)
    ratio = (res.d_small_neutral / res.d_big_neutral) if res.d_big_neutral else 0.3
    w_big = min(right.width() - 10, 120)
    w_small = max(10.0, w_big * ratio)
    top = right.y() + 12
    bottom = right.bottom()
    cx2 = right.center().x()

    poly = QPolygonF([
        QPointF(cx2 - w_big / 2, bottom), QPointF(cx2 + w_big / 2, bottom),
        QPointF(cx2 + w_small / 2, top), QPointF(cx2 - w_small / 2, top),
    ])
    p.setBrush(QColor("#F3F7FB"))
    p.setPen(QPen(MUTED, 1.0))
    p.drawPolygon(poly)
    page.text(cx2 - 40, bottom + 4, 80, f"Ø{fmt(res.d_big_neutral, 0)}", size=8,
              color=MUTED, align=Qt.AlignmentFlag.AlignHCenter)
    page.text(cx2 - 40, top - 14, 80, f"Ø{fmt(res.d_small_neutral, 0)}", size=8,
              color=MUTED, align=Qt.AlignmentFlag.AlignHCenter)


# ---------------------------------------------------------------------------
# Genel giris noktalari
# ---------------------------------------------------------------------------

def _drawing_box(page: _Page, height: float = 300) -> QRectF:
    rect = QRectF(MARGIN, page.y, page.width - 2 * MARGIN, height)
    p = page.p
    p.setPen(QPen(LINE, 1))
    p.setBrush(QColor("#FCFDFE"))
    p.drawRoundedRect(rect, 6, 6)
    page.y = rect.bottom() + 18
    return rect


def export_text(path: str, title: str, subtitle: str = "",
                lines: list[str] | None = None,
                rows: list[tuple[str, str]] | None = None) -> None:
    """Serbest metin ve etiket/deger satirlarindan tek sayfalik PDF."""
    page = _Page(path)
    _header(page, title, subtitle)
    if rows:
        _kv_grid(page, rows, columns=2)
    for line in lines or []:
        if page.y > page.height - MARGIN - 110:
            page.text(MARGIN, page.y, page.width - 2 * MARGIN,
                      "... (devami baska sekmede)", size=8.5, color=MUTED)
            break
        page.text(MARGIN, page.y, page.width - 2 * MARGIN, line[:115], size=9.5)
        page.y += 15
    _notes(page, height=60)
    _footer(page)
    page.end()


def export_bend(path: str, bend: SingleBend) -> None:
    page = _Page(path)
    _header(page, "Büküm iş emri",
            f"{bend.material}  ·  t = {fmt(bend.thickness, 2)} mm  ·  "
            f"V = {fmt(bend.v_die, 1)} mm  ·  {fmt(bend.angle, 1)}°")

    rect = _drawing_box(page)
    _draw_bend(page, rect, bend)

    _kv_grid(page, [
        ("Açınım (düz boy)", f"{fmt(bend.flat, 2)} mm"),
        ("Büküm payı (BA)", f"{fmt(bend.allowance, 2)} mm"),
        ("Kesinti (BD)", f"{fmt(bend.deduction, 2)} mm"),
        ("Setback (OSSB)", f"{fmt(bend.deduction / 2 + bend.allowance / 2, 2)} mm"),
        ("K faktörü", fmt(bend.k, 3)),
        ("Tonaj", f"{fmt(bend.tonnage_t, 1)} t/m"),
        ("Büküm boyu", f"{fmt(bend.length_m, 2)} m"),
        ("Toplam tonaj", f"{fmt(bend.tonnage_total_t, 1)} t"),
        ("En küçük kenar", f"{fmt(bend.min_flange, 1)} mm"),
        ("En küçük iç R", f"{fmt(bend.r_min, 2)} mm"),
        ("Yay geri (tahmin)", f"{fmt(bend.springback_deg, 2)}°"),
        ("Kenarlar", f"A {fmt(bend.leg_a, 1)} / B {fmt(bend.leg_b, 1)} mm"),
    ], columns=2)

    page.text(MARGIN, page.y, page.width - 2 * MARGIN, "Kontroller", size=9.5, bold=True)
    page.y += 18
    _warnings(page, bend.warnings or ["Kural dışı girdi yok."])
    _notes(page)
    _signatures(page)
    _footer(page)
    page.end()


def export_profile(path: str, res: ProfileResult, segments, material: str,
                   thickness: float, radius: float, v_die: float) -> None:
    page = _Page(path)
    heavy = f"{material}  ·  t = {fmt(thickness, 2)} mm  ·  R = {fmt(radius, 2)} mm"
    _header(page, "Profil açınım iş emri", heavy)

    rect = _drawing_box(page, 290)
    _draw_profile(page, rect, res, thickness)

    _kv_grid(page, [
        ("Toplam açınım", f"{fmt(res.flat, 2)} mm"),
        ("Büküm sayısı", str(res.bends)),
        ("Toplam kesinti", f"{fmt(sum(res.deductions), 2)} mm"),
        ("V kalıp", f"{fmt(v_die, 1)} mm"),
    ], columns=2)

    rows = []
    pos = 0.0
    for i, seg in enumerate(segments):
        bd = res.deductions[i] if i < len(res.deductions) else 0.0
        pos += seg.length - bd
        rows.append([
            str(i + 1),
            f"{fmt(seg.length, 1)} mm",
            f"{fmt(seg.angle, 1)}°" if i < len(segments) - 1 else "—",
            f"{fmt(bd, 2)} mm",
            f"{fmt(pos, 1)} mm",
        ])
    _table(page, ["#", "Kenar", "Büküm", "Kesinti", "Açınım konumu"], rows,
           [0.10, 0.25, 0.20, 0.22, 0.23])

    page.text(MARGIN, page.y, page.width - 2 * MARGIN, "Kontroller", size=9.5, bold=True)
    page.y += 18
    _warnings(page, res.warnings or ["Kural dışı girdi yok."])
    _notes(page)
    _signatures(page)
    _footer(page)
    page.end()


def export_cone(path: str, res: ConeResult, d1: float, d2: float, height: float,
                thickness: float) -> None:
    page = _Page(path)
    _header(page, "Koni açınım iş emri",
            f"D1 {fmt(d1, 1)} / D2 {fmt(d2, 1)} mm  ·  H {fmt(height, 1)} mm  ·  "
            f"t {fmt(thickness, 2)} mm")

    rect = _drawing_box(page, 320)
    _draw_cone(page, rect, res)

    _kv_grid(page, [
        ("Nötr çaplar", f"Ø{fmt(res.d_big_neutral, 1)} / Ø{fmt(res.d_small_neutral, 1)}"),
        ("Açınım açısı", f"{fmt(res.sector_deg, 2)}°"),
        ("Büyük yay R", f"{fmt(res.r_big, 1)} mm"),
        ("Küçük yay R", f"{fmt(res.r_small, 1)} mm"),
        ("Hat uzunluğu", f"{fmt(res.slant, 1)} mm"),
        ("Büyük kiriş", f"{fmt(res.chord_big, 1)} mm"),
        ("Küçük kiriş", f"{fmt(res.chord_small, 1)} mm"),
        ("Parça sayısı", f"{res.pieces} × {fmt(res.sector_per_piece, 2)}°"),
    ], columns=2)

    page.text(MARGIN, page.y, page.width - 2 * MARGIN, "Kontroller", size=9.5, bold=True)
    page.y += 18
    _warnings(page, res.warnings or ["Kural dışı girdi yok."])
    _notes(page)
    _signatures(page)
    _footer(page)
    page.end()
