"""Cizim alanlari: buku kesiti, katlanmis profil ve koni acinimi."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme
from .core import ConeResult, ProfileResult, ProfileSegment, SingleBend, fmt


class _Canvas(QWidget):
    """Orta noktadan olcekleyen basit cizim tabani."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._unit_factor = 1.0
        self._unit_suffix = "mm"

    def set_units(self, factor: float, suffix: str) -> None:
        """Cizimdeki olcu etiketleri icin birim donusumu."""
        self._unit_factor = factor
        self._unit_suffix = suffix
        self.update()

    def _len(self, value: float, decimals: int = 1) -> str:
        return f"{fmt(value * self._unit_factor, decimals)} {self._unit_suffix}"

    # ------------------------------------------------------------------
    def _begin(self) -> QPainter:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        return p

    def _grid(self, p: QPainter) -> None:
        p.fillRect(self.rect(), QColor("#0A121B"))
        pen = QPen(QColor("#101B27"))
        pen.setWidth(1)
        p.setPen(pen)
        step = 24
        for x in range(0, self.width(), step):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), step):
            p.drawLine(0, y, self.width(), y)

    def _empty(self, p: QPainter, text: str) -> None:
        p.setPen(QColor(theme.TEXT_MUTE))
        p.setFont(theme.ui_font(10))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, text)

    def _dim(self, p: QPainter, a: QPointF, b: QPointF, text: str,
             offset: float = 0.0, color: str = theme.TEXT_DIM) -> None:
        """Iki nokta arasina olcu cizgisi ve etiket koyar (etiket disari)."""
        pen = QPen(QColor(color))
        pen.setWidthF(1.0)
        p.setPen(pen)

        dx, dy = b.x() - a.x(), b.y() - a.y()
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        a2 = QPointF(a.x() + nx * offset, a.y() + ny * offset)
        b2 = QPointF(b.x() + nx * offset, b.y() + ny * offset)

        p.drawLine(a, a2)
        p.drawLine(b, b2)
        p.drawLine(a2, b2)

        for pt in (a2, b2):
            p.drawLine(QPointF(pt.x() - 4, pt.y() - 4), QPointF(pt.x() + 4, pt.y() + 4))

        # etiket: olcu cizgisinin dis tarafinda, metne tam oturan zemin
        mid = QPointF((a2.x() + b2.x()) / 2, (a2.y() + b2.y()) / 2)
        p.setFont(theme.mono_font(8, 600))
        metrics = p.fontMetrics()
        tw = metrics.horizontalAdvance(text) + 14
        th = metrics.height() + 2

        if abs(nx) > abs(ny):          # dikey olcu cizgisi
            x = mid.x() + (8 if nx > 0 else -tw - 8)
            y = mid.y() - th / 2
        else:                          # yatay olcu cizgisi
            x = mid.x() - tw / 2
            y = mid.y() + (7 if ny > 0 else -th - 7)
        rect = QRectF(x, y, tw, th)
        p.setPen(QColor(theme.TEXT))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


class BendPreview(_Canvas):
    """90° (veya verilen aci) buku kesiti + duz acinim seridi."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._bend: SingleBend | None = None

    def set_bend(self, bend: SingleBend | None) -> None:
        self._bend = bend
        self.update()

    # ------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)

        b = self._bend
        if b is None or b.thickness <= 0 or b.leg_a <= 0 or b.leg_b <= 0:
            self._empty(p, "Ölçüleri girin — kesit burada görünecek")
            p.end()
            return

        theta = math.radians(max(1.0, min(179.0, b.angle)))
        turn = math.pi - theta
        r_mid = max(0.4, b.radius + b.thickness / 2.0)
        s = r_mid * math.tan(theta / 2.0)

        # Dis kose noktasi orijinde; A kenari -X, B kenari dB yonunde
        d_a = (-1.0, 0.0)
        dB = (-math.cos(turn), math.sin(turn))

        pts: list[tuple[float, float]] = []
        pts.append((d_a[0] * b.leg_a, d_a[1] * b.leg_a))
        start = (-s, 0.0)
        pts.append(start)

        # Yay merkezi: TA + r_mid * normal
        normal = (0.0, 1.0) if turn >= 0 else (0.0, -1.0)
        cx, cy = start[0] + normal[0] * r_mid, start[1] + normal[1] * r_mid
        a0 = math.atan2(start[1] - cy, start[0] - cx)
        a1 = a0 + turn
        steps = 28
        for i in range(1, steps + 1):
            ang = a0 + (a1 - a0) * i / steps
            pts.append((cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang)))

        end_tangent = (cx + r_mid * math.cos(a1), cy + r_mid * math.sin(a1))
        pts.append((end_tangent[0] + dB[0] * (b.leg_b - s), end_tangent[1] + dB[1] * (b.leg_b - s)))

        # ---- olcekleme
        xs = [q[0] for q in pts]
        ys = [q[1] for q in pts]
        min_x, max_x = min(xs) - b.thickness, max(xs) + b.thickness
        min_y, max_y = min(ys) - b.thickness, max(ys) + b.thickness
        area_w = max(1e-6, max_x - min_x)
        area_h = max(1e-6, max_y - min_y)

        top_h = self.height() * 0.72
        scale = min((self.width() - 90) / area_w, (top_h - 70) / area_h)
        scale = max(0.4, scale)

        ox = (self.width() - area_w * scale) / 2 - min_x * scale
        oy = 40 + (top_h - area_h * scale) / 2 + max_y * scale

        def to_screen(pt: tuple[float, float]) -> QPointF:
            return QPointF(ox + pt[0] * scale, oy - pt[1] * scale)

        poly = QPolygonF([to_screen(q) for q in pts])

        # metal serit
        width_px = max(3.0, b.thickness * scale)
        pen = QPen(QColor(theme.BORDER), width_px + 2.0)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(poly)

        pen = QPen(QColor(theme.ACCENT), width_px)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(poly)

        # olculer
        start_pt = to_screen((d_a[0] * b.leg_a, 0.0))
        corner = QPointF(ox, oy)
        self._dim(p, start_pt, corner, f"A {fmt(b.leg_a * self._unit_factor, 1)}", offset=34)
        end_pt = to_screen(pts[-1])
        self._dim(p, corner, end_pt, f"B {fmt(b.leg_b * self._unit_factor, 1)}", offset=34)

        # aci etiketi: acinin dis tarafinda
        bis = (d_a[0] + dB[0], d_a[1] + dB[1])
        blen = math.hypot(*bis) or 1.0
        ox_dir, oy_dir = -bis[0] / blen, -bis[1] / blen
        p.setFont(theme.mono_font(8, 700))
        p.setPen(QColor(theme.OK))
        p.drawText(QRectF(corner.x() + ox_dir * 34 - 26,
                          corner.y() - oy_dir * 34 - 9, 52, 18),
                   Qt.AlignmentFlag.AlignCenter, f"{fmt(b.angle, 0)}°")

        # ---- duz acinim seridi
        strip_y = self.height() - 46
        strip_h = max(8.0, min(16.0, b.thickness * scale * 0.6 + 7))
        margin = 40
        flat_len = max(1.0, b.flat)
        sx = margin
        sw = self.width() - margin * 2

        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QBrush(QColor("#15202C")))
        p.drawRoundedRect(QRectF(sx, strip_y, sw, strip_h), 3, 3)

        # buku bolgesi
        bd_half = 0.0
        zone_w = min(sw * 0.4, max(10.0, (b.allowance / flat_len) * sw))
        zone_x = sx + ((b.leg_a - b.allowance / 2.0) / flat_len) * sw * 0.98
        zone_x = max(sx, min(sx + sw - zone_w, zone_x))
        grad = QColor(theme.ACCENT)
        grad.setAlpha(70)
        p.setBrush(QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(zone_x, strip_y, zone_w, strip_h))

        p.setPen(QPen(QColor(theme.ACCENT), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(zone_x, strip_y - 6), QPointF(zone_x, strip_y + strip_h + 6))

        p.setFont(theme.mono_font(8, 700))
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(0, strip_y + strip_h + 6, self.width(), 16),
                   Qt.AlignmentFlag.AlignCenter,
                   f"AÇINIM  {self._len(b.flat)}")

        p.end()


class Bend3DView(_Canvas):
    """Buku parcasinin izometrik (3B) gorunumu; fare ile dondurulebilir."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._bend: SingleBend | None = None
        self._yaw = math.radians(-32.0)
        self._elev = 0.55
        self._drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_bend(self, bend: SingleBend | None) -> None:
        self._bend = bend
        self.update()

    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        self._drag = (event.position().x(), self._yaw)
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._drag is None:
            return
        dx = event.position().x() - self._drag[0]
        self._yaw = self._drag[1] - dx * 0.01
        self.update()

    def mouseReleaseEvent(self, _event) -> None:
        self._drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    # ------------------------------------------------------------------
    def _centerline(self) -> list[tuple[float, float]]:
        b = self._bend
        assert b is not None
        theta = math.radians(max(1.0, min(179.0, b.angle)))
        turn = math.pi - theta
        r_mid = max(0.4, b.radius + b.thickness / 2.0)
        s = r_mid * math.tan(theta / 2.0)

        d_a = (-1.0, 0.0)
        d_b = (-math.cos(turn), math.sin(turn))

        pts = [(d_a[0] * b.leg_a, d_a[1] * b.leg_a), (-s, 0.0)]
        cx, cy = -s, r_mid
        a0 = math.atan2(-cy, 0.0)
        a1 = a0 + turn
        for i in range(1, 25):
            ang = a0 + (a1 - a0) * i / 24
            pts.append((cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang)))
        end = (cx + r_mid * math.cos(a1), cy + r_mid * math.sin(a1))
        pts.append((end[0] + d_b[0] * (b.leg_b - s), end[1] + d_b[1] * (b.leg_b - s)))
        return pts

    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)

        b = self._bend
        if b is None or b.thickness <= 0 or b.leg_a <= 0 or b.leg_b <= 0:
            self._empty(p, "Ölçüleri girin — 3B görünüm burada oluşacak")
            p.end()
            return

        pts = self._centerline()
        width = max(20.0, min(b.leg_a, b.leg_b) * 0.85)   # parca genisligi (mm)

        # izometrik projeksiyon
        cy_, sy_ = math.cos(self._yaw), math.sin(self._yaw)

        raw = []
        for x, y in pts:
            for z in (0.0, width):
                xr = x * cy_ - z * sy_
                zr = x * sy_ + z * cy_
                raw.append((xr, y - zr * self._elev, zr))

        xs = [q[0] for q in raw]
        ys = [q[1] for q in raw]
        scale = min((self.width() - 90) / max(1e-6, max(xs) - min(xs)),
                    (self.height() - 110) / max(1e-6, max(ys) - min(ys)))
        scale = max(0.1, scale)
        ox = (self.width() - (max(xs) - min(xs)) * scale) / 2 - min(xs) * scale
        oy = (self.height() - (max(ys) - min(ys)) * scale) / 2 + max(ys) * scale + 10

        def proj(x, y, z):
            xr = x * cy_ - z * sy_
            zr = x * sy_ + z * cy_
            return QPointF(ox + xr * scale, oy - (y - zr * self._elev) * scale)

        # tek parca yuzey: on profil + arka profil (ters) -> tek yol
        front_pts = [proj(x, y, 0.0) for x, y in pts]
        back_pts = [proj(x, y, width) for x, y in pts]

        path = QPainterPath()
        path.moveTo(front_pts[0])
        for q in front_pts[1:]:
            path.lineTo(q)
        for q in reversed(back_pts):
            path.lineTo(q)
        path.closeSubpath()

        grad = QLinearGradient(front_pts[0], back_pts[-1])
        grad.setColorAt(0.0, QColor("#7FC3FF"))
        grad.setColorAt(1.0, QColor("#3D8EDC"))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor("#0B1420"), 1.0))
        p.drawPath(path)

        # on ve arka kenar cizgileri
        front = QPolygonF([proj(x, y, 0.0) for x, y in pts])
        back = QPolygonF([proj(x, y, width) for x, y in pts])

        pen = QPen(QColor("#D6ECFF"), 1.6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(pen)
        p.drawPolyline(front)
        pen = QPen(QColor("#9CCBF0"), 1.2)
        p.setPen(pen)
        p.drawPolyline(back)

        # uc kenarlari
        pen = QPen(QColor("#9FD2FA"), 1.2)
        p.setPen(pen)
        for x, y in (pts[0], pts[-1]):
            p.drawLine(proj(x, y, 0.0), proj(x, y, width))

        p.setFont(theme.mono_font(7, 600))
        p.setPen(QColor(theme.TEXT_MUTE))
        p.drawText(QRectF(0, self.height() - 18, self.width(), 14),
                   Qt.AlignmentFlag.AlignCenter,
                   "döndürmek için sürükleyin")
        p.end()


class MachineSimView(_Canvas):
    """Tezgah kesiti: V kaliip, dayama, ponson ve bükülen sac.

    Büküm ilerledikçe sac V yuvasına iner; kollar (kanatlar) yukari kalkar.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scene: dict | None = None
        self.setMinimumHeight(300)

    def set_scene(self, **scene) -> None:
        """Sahneyi günceller (tüm ölçüler mm)."""
        self._scene = scene
        self.update()

    # ------------------------------------------------------------------
    def _groove_layout(self, openings: list[float], used_v: float,
                       die_angle: float, die_h: float, width: float):
        """Yuvalari yerlestirir; kullanilan V x=0'da olacak sekilde kaydirir.

        Doner: (yuvalar, sol kenar, sag kenar, kullanilan indeks).
        Yuva: (aciklik, merkez_x, derinlik).
        """
        half_ang = math.radians((die_angle or 85.0) / 2.0)

        def groove_depth(w: float) -> float:
            return min((w / 2.0) / math.tan(half_ang), die_h * 0.55)

        if len(openings) <= 1:
            w = openings[0] if openings else max(1.0, used_v)
            half_w = max(width, w * 2.6, 60.0) / 2.0
            return [(w, 0.0, groove_depth(w))], -half_w, half_w, 0

        centers: list[float] = []
        cursor = 0.0
        for w in openings:
            centers.append(cursor + w / 2.0)
            cursor += w + 6.0                     # yuvalar arasi 6 mm duvar

        used_i = min(range(len(openings)), key=lambda i: abs(openings[i] - used_v))
        shift = centers[used_i]
        grooves = [(w, c - shift, groove_depth(w)) for w, c in zip(openings, centers)]

        left = grooves[0][1] - grooves[0][0] / 2.0 - 8.0
        right = grooves[-1][1] + grooves[-1][0] / 2.0 + 8.0
        return grooves, left, right, used_i

    def _die_points(self, grooves: list[tuple[float, float, float]],
                    left: float, right: float, height: float):
        """Tum V yuvalari ile kalip kesiti."""
        pts: list[tuple[float, float]] = [(left, 0.0)]
        for w, c, d in grooves:
            pts += [(c - w / 2.0, 0.0), (c, -d), (c + w / 2.0, 0.0)]
        pts += [(right, 0.0), (right, -height), (left, -height)]
        return pts

    def _sheet_points(self, r_mid: float, depth: float, leg_a: float, leg_b: float,
                      half_turn: float):
        """Orta hat: sol kanat, gercek büküm yayi, sag kanat."""
        ca, sa = math.cos(half_turn), math.sin(half_turn)
        cy = -depth + r_mid
        left_leg = max(0.0, leg_a - r_mid * half_turn)
        right_leg = max(0.0, leg_b - r_mid * half_turn)

        steps = 14
        arc: list[tuple[float, float]] = []
        for i in range(steps + 1):
            u = -half_turn + (2.0 * half_turn) * i / steps
            arc.append((r_mid * math.sin(u), cy - r_mid * math.cos(u)))

        pts: list[tuple[float, float]] = [
            (arc[0][0] - ca * left_leg, arc[0][1] + sa * left_leg),
        ]
        pts.extend(arc)
        pts.append((arc[-1][0] + ca * right_leg, arc[-1][1] + sa * right_leg))
        return pts

    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)

        s = self._scene
        if not s:
            self._empty(p, "Başlat'a basın — kalıp, dayama, ponson ve sac burada görünecek")
            p.end()
            return

        t = max(0.1, float(s.get("thickness", 3.0)))
        v = max(1.0, float(s.get("v_die", 16.0)))
        # "angle" = büküm miktari (0 = düz sac, 90 = 90° parça)
        bend_amount = max(0.0, min(179.0, float(s.get("angle", 0.0))))
        theta = max(0.5, min(179.9, 180.0 - bend_amount))
        half_turn = math.radians(180.0 - theta) / 2.0
        die_angle = float(s.get("die_angle", 85.0)) or 85.0
        die_h = float(s.get("die_height", 60.0)) or 60.0

        openings = [float(w) for w in (s.get("v_openings") or []) if float(w) > 0] or [v]
        grooves, die_l, die_r, used_i = self._groove_layout(
            openings, v, die_angle, die_h, float(s.get("die_width", 0.0) or 0.0))
        used_v, _, groove_d = grooves[used_i]

        leg_a = max(float(s.get("leg_a", 50.0)), used_v)
        leg_b = max(float(s.get("leg_b", 50.0)), used_v)
        bg_x = float(s.get("backgauge_x", 0.0) or 0.0)
        pw = max(4.0, float(s.get("punch_width", 12.0)) or 12.0)
        tip_r = max(0.2, float(s.get("punch_tip_r", 0.5)) or 0.5)

        # Sacin tepe noktasi yuvanin icine iner; yuvanin kendisi sabit kalir
        depth = min(groove_d, (used_v / 2.0) * math.tan(half_turn))

        r_mid = max(0.2, float(s.get("radius", 3.0) or 3.0)) + t / 2.0
        die_pts = self._die_points(grooves, die_l, die_r, die_h)
        sheet_pts = self._sheet_points(r_mid, depth, leg_a, leg_b, half_turn)

        # Ponson: ucu sacin ic yuzeyine deger
        tip_y = -depth + t / 2.0
        punch_h = 90.0
        punch_pts = [
            (-pw / 2.0, tip_y + punch_h),
            (-pw / 2.0, tip_y + tip_r * 2.0),
            (0.0, tip_y),
            (pw / 2.0, tip_y + tip_r * 2.0),
            (pw / 2.0, tip_y + punch_h),
        ]

        # Dayama parmagi (arka stop): sagda, kalip ustunde
        finger_w = 12.0
        finger_h = 30.0
        arm_h = 10.0
        bg_pts = [
            (bg_x, 0.0), (bg_x + finger_w, 0.0),
            (bg_x + finger_w, finger_h), (bg_x, finger_h),
        ]
        arm_pts = [
            (bg_x + finger_w, finger_h - arm_h),
            (bg_x + finger_w + 70.0, finger_h - arm_h),
            (bg_x + finger_w + 70.0, finger_h - arm_h * 3),
            (bg_x + finger_w, finger_h - arm_h * 3),
        ]

        # Makine tablasi (kalibin oturdugu yatak)
        bed_pts = [
            (die_l - 45.0, -die_h), (die_r + 45.0, -die_h),
            (die_r + 45.0, -die_h - 14.0), (die_l - 45.0, -die_h - 14.0),
        ]

        # ---- olcek
        draw_pts = die_pts + sheet_pts + punch_pts + bg_pts + arm_pts
        all_x = [q[0] for q in draw_pts]
        all_y = [q[1] for q in draw_pts]
        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)
        span_x = max(1.0, max_x - min_x)
        span_y = max(1.0, max_y - min_y)
        scale = min((self.width() - 110) / span_x, (self.height() - 90) / span_y)
        scale = max(0.3, scale)
        ox = (self.width() - span_x * scale) / 2 - min_x * scale
        oy = 40 + (self.height() - 80 - span_y * scale) / 2 + max_y * scale

        def to_screen(q):
            return QPointF(ox + q[0] * scale, oy - q[1] * scale)

        # ---- kalip
        die_poly = QPolygonF([to_screen(q) for q in die_pts])
        p.setBrush(QBrush(QColor("#33414F")))
        p.setPen(QPen(QColor("#5B7186"), 1.4))
        p.drawPolygon(die_poly)

        # ---- kullanilan V yuvasi (isaretli)
        mark = QColor(theme.OK)
        mark.setAlpha(70)
        p.setBrush(QBrush(mark))
        p.setPen(QPen(QColor(theme.OK), 1.6))
        p.drawPolygon(QPolygonF([
            to_screen((-used_v / 2.0, 0.0)),
            to_screen((0.0, -groove_d)),
            to_screen((used_v / 2.0, 0.0)),
        ]))

        # ---- tabla
        p.setBrush(QBrush(QColor("#1B2834")))
        p.setPen(QPen(QColor("#3B5368"), 1.2))
        p.drawPolygon(QPolygonF([to_screen(q) for q in bed_pts]))

        # ---- dayama (sac altinda kalir)
        for pts in (bg_pts, arm_pts):
            p.setBrush(QBrush(QColor("#22455F")))
            p.setPen(QPen(QColor("#4E87AE"), 1.2))
            p.drawPolygon(QPolygonF([to_screen(q) for q in pts]))

        # ---- ponson
        p.setBrush(QBrush(QColor("#7FA8C9")))
        p.setPen(QPen(QColor("#BCD6EC"), 1.4))
        p.drawPolygon(QPolygonF([to_screen(q) for q in punch_pts]))

        # ---- sac (orta hat, kalin cizgi)
        sheet_poly = QPolygonF([to_screen(q) for q in sheet_pts])
        width_px = max(3.0, t * scale)
        pen = QPen(QColor(theme.BORDER), width_px + 2.0)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPolyline(sheet_poly)
        pen = QPen(QColor(theme.ACCENT), width_px)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPolyline(sheet_poly)

        # ---- olcu ve etiketler
        p.setFont(theme.mono_font(8, 600))
        p.setPen(QColor(theme.TEXT_DIM))
        die_label = str(s.get("die_code") or "V kalıp")
        all_v = "/".join(f"{w:.0f}" for w in openings)
        extra = (f"  ·  V {all_v}  ·  kullanılan V{used_v:.0f}"
                 if len(openings) > 1 else f"  ·  V{used_v:.0f}")
        p.drawText(QRectF(12, 10, self.width() - 24, 16),
                   Qt.AlignmentFlag.AlignLeft,
                   f"{die_label}{extra}  ·  {die_angle:.0f}°  ·  H{die_h:.0f}")

        # her yuvanin acikligi
        p.setFont(theme.mono_font(7, 700))
        for i, (w, c, d) in enumerate(grooves):
            base = to_screen((c, -d))
            used = i == used_i
            p.setPen(QColor(theme.OK if used else theme.TEXT_MUTE))
            p.drawText(QRectF(base.x() - 22, base.y() + 2, 44, 12),
                       Qt.AlignmentFlag.AlignCenter,
                       ("▶" if used else "") + f"{w:.0f}")

        # V acikligi olcusu
        a1, b1 = to_screen((-used_v / 2.0, 0.0)), to_screen((used_v / 2.0, 0.0))
        p.setPen(QPen(QColor(theme.OK), 1.0))
        p.drawLine(QPointF(a1.x(), a1.y() + 10), QPointF(b1.x(), b1.y() + 10))
        p.drawText(QRectF((a1.x() + b1.x()) / 2 - 34, a1.y() + 13, 68, 14),
                   Qt.AlignmentFlag.AlignCenter, f"V {used_v:.0f} mm")

        # dayama olcusu
        if bg_x > 0:
            c0 = to_screen((0.0, 0.0))
            c1 = to_screen((bg_x, 0.0))
            p.setPen(QPen(QColor("#4E87AE"), 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(c0.x(), c0.y() - 16), QPointF(c1.x(), c1.y() - 16))
            p.drawText(QRectF(c1.x() - 96, c1.y() - 34, 92, 14),
                       Qt.AlignmentFlag.AlignRight,
                       f"dayama {bg_x:.0f} mm")

        # aci etiketi
        p.setFont(theme.mono_font(9, 700))
        p.setPen(QColor(theme.OK))
        p.drawText(QRectF(self.width() - 110, 10, 98, 16),
                   Qt.AlignmentFlag.AlignRight, f"{bend_amount:.1f}°")
        p.end()


class ProfilePreview(_Canvas):
    """Katlanmis profil ve duz acinim."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._result: ProfileResult | None = None
        self._segments: list[ProfileSegment] = []
        self._thickness = 1.0

    def set_profile(self, result: ProfileResult | None, segments: list[ProfileSegment],
                    thickness: float) -> None:
        self._result = result
        self._segments = segments
        self._thickness = max(0.1, thickness)
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)

        res = self._result
        if not res or len(res.points) < 2:
            self._empty(p, "Kenar uzunluklarını girin — profil burada görünecek")
            p.end()
            return

        pts = res.points
        xs = [q[0] for q in pts]
        ys = [q[1] for q in pts]
        span_x = max(1e-6, max(xs) - min(xs))
        span_y = max(1e-6, max(ys) - min(ys))
        top_h = self.height() * 0.68

        scale = min((self.width() - 140) / span_x, (top_h - 70) / max(span_y, 1e-6))
        scale = max(0.2, min(scale, 12.0))

        ox = (self.width() - span_x * scale) / 2 - min(xs) * scale
        oy = 30 + (top_h - span_y * scale) / 2 + max(ys) * scale

        def to_screen(q):
            return QPointF(ox + q[0] * scale, oy - q[1] * scale)

        poly = QPolygonF([to_screen(q) for q in pts])
        width_px = max(3.0, self._thickness * scale)

        pen = QPen(QColor(theme.BORDER), width_px + 2)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPolyline(poly)

        pen = QPen(QColor(theme.ACCENT), width_px)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPolyline(poly)

        # kose noktalari ve numaralar
        p.setFont(theme.mono_font(7, 700))
        for i, q in enumerate(pts):
            pt = to_screen(q)
            p.setBrush(QBrush(QColor(theme.OK)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(pt, 3, 3)
            p.setPen(QColor(theme.TEXT_MUTE))
            p.drawText(QRectF(pt.x() + 5, pt.y() - 14, 30, 12),
                       Qt.AlignmentFlag.AlignLeft, str(i + 1))

        # duz acinim
        strip_y = self.height() - 40
        strip_h = 12
        margin = 36
        sw = self.width() - margin * 2
        flat = max(1.0, res.flat)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QBrush(QColor("#15202C")))
        p.drawRoundedRect(QRectF(margin, strip_y, sw, strip_h), 3, 3)

        pos = 0.0
        p.setPen(QPen(QColor(theme.ACCENT), 1, Qt.PenStyle.DashLine))
        for seg, bd in zip(self._segments, res.deductions):
            pos += seg.length - bd
            x = margin + (pos / flat) * sw
            p.drawLine(QPointF(x, strip_y - 4), QPointF(x, strip_y + strip_h + 4))

        p.setFont(theme.mono_font(8, 700))
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(0, strip_y + strip_h + 5, self.width(), 16),
                   Qt.AlignmentFlag.AlignCenter, f"AÇINIM  {self._len(res.flat)}")
        p.end()


class ConePreview(_Canvas):
    """Kesik koninin acinim dilimi + on gorunus."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._res: ConeResult | None = None

    def set_cone(self, res: ConeResult | None) -> None:
        self._res = res
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)

        res = self._res
        if not res or res.r_big <= 0 or res.sector_deg <= 0:
            self._empty(p, "Çapları ve yüksekliği girin — açınım burada görünecek")
            p.end()
            return

        r_big, r_small = res.r_big, max(0.0, res.r_small)
        ang = math.radians(min(359.0, res.sector_deg))

        # Acinim dilimi (sol), on gorunus (sag)
        left_w = self.width() * 0.58
        cx = left_w * 0.5
        cy = self.height() * 0.46
        scale = min((left_w - 80) / (2 * r_big), (self.height() - 110) / (2 * r_big))
        scale = max(0.02, scale)

        def sector_path(radius: float, a0: float, a1: float) -> QPainterPath:
            path = QPainterPath()
            path.moveTo(cx + radius * scale * math.cos(a0), cy + radius * scale * math.sin(a0))
            steps = 40
            for i in range(1, steps + 1):
                a = a0 + (a1 - a0) * i / steps
                path.lineTo(cx + radius * scale * math.cos(a), cy + radius * scale * math.sin(a))
            return path

        a0 = -math.pi / 2 - ang / 2
        a1 = -math.pi / 2 + ang / 2

        outer = sector_path(r_big, a0, a1)
        inner = sector_path(r_small, a1, a0) if r_small > 0 else None

        poly = QPainterPath(outer)
        if inner is not None:
            poly.lineTo(cx + r_small * scale * math.cos(a1), cy + r_small * scale * math.sin(a1))
            steps = 40
            for i in range(1, steps + 1):
                a = a1 + (a0 - a1) * i / steps
                poly.lineTo(cx + r_small * scale * math.cos(a), cy + r_small * scale * math.sin(a))
            poly.closeSubpath()
        else:
            poly.lineTo(cx, cy)
            poly.closeSubpath()

        fill = QColor(theme.ACCENT)
        fill.setAlpha(28)
        p.setBrush(QBrush(fill))
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        p.drawPath(poly)

        # yay etiketi
        p.setFont(theme.mono_font(8, 700))
        p.setPen(QColor(theme.OK))
        p.drawText(QRectF(cx - 60, cy + r_big * scale * 0.55, 120, 16),
                   Qt.AlignmentFlag.AlignCenter, f"{fmt(res.sector_deg, 1)}°")

        # on gorunus (sag)
        right_cx = self.width() * 0.8
        top = 34
        bottom = self.height() - 60
        h_vis = bottom - top
        ratio = (res.d_small_neutral / res.d_big_neutral) if res.d_big_neutral else 0.3
        w_big = min(150.0, self.width() * 0.28)
        w_small = max(14.0, w_big * ratio)

        poly2 = QPolygonF([
            QPointF(right_cx - w_big / 2, bottom),
            QPointF(right_cx + w_big / 2, bottom),
            QPointF(right_cx + w_small / 2, top),
            QPointF(right_cx - w_small / 2, top),
        ])
        p.setBrush(QBrush(QColor("#15202C")))
        p.setPen(QPen(QColor(theme.BORDER), 1.5))
        p.drawPolygon(poly2)

        p.setFont(theme.mono_font(7, 600))
        p.setPen(QColor(theme.TEXT_DIM))
        p.drawText(QRectF(right_cx - 60, bottom + 4, 120, 14),
                   Qt.AlignmentFlag.AlignCenter, f"Ø{fmt(res.d_big_neutral * self._unit_factor, 0)}")
        p.drawText(QRectF(right_cx - 60, top - 20, 120, 14),
                   Qt.AlignmentFlag.AlignCenter, f"Ø{fmt(res.d_small_neutral * self._unit_factor, 0)}")
        p.end()


class CollisionPreview(_Canvas):
    """Çarpışma raporu çizimi: parça, ponsan, kalıp, dayama ve işaretler."""

    _ETIKET = {
        "punch_part": "P-Ar",
        "die_part": "K-Ar",
        "punch_die": "P-K",
        "punch_holder": "P-Tut",
        "die_holder": "K-Tut",
        "part_machine": "Mak",
        "part_backgauge": "Dayama",
        "self_intersection": "Kendi",
    }

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scene: dict | None = None
        self.setMinimumHeight(240)

    def set_scene(self, scene: dict | None) -> None:
        self._scene = scene
        self.update()

    def paintEvent(self, _event) -> None:
        p = self._begin()
        self._grid(p)
        s = self._scene
        if not s or not s.get("part_outer"):
            self._empty(p, "Çarpışma kontrolü sonucu burada çizilecek")
            p.end()
            return

        anahtarlar = ("part_outer", "part_inner", "die", "punch",
                      "upper_holder", "lower_holder")
        pts: list[tuple[float, float]] = []
        for key in anahtarlar:
            pts.extend(s.get(key) or [])
        for x in s.get("backgauges") or []:
            pts.extend([(x - 6, -22), (x + 6, 22)])
        makine = s.get("machine")
        if makine:
            pts.extend([(0.0, 0.0), (makine["throat_depth"], 0.0),
                        (makine["throat_depth"], makine["daylight"])])
        for x, y, _sev, _tur in s.get("markers") or []:
            pts.append((x, y))
        if not pts:
            self._empty(p, "Çizilecek geometri yok")
            p.end()
            return

        xs = [q[0] for q in pts]
        ys = [q[1] for q in pts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span_x = max(1.0, max_x - min_x)
        span_y = max(1.0, max_y - min_y)
        scale = min((self.width() - 36) / span_x,
                    max(40.0, self.height() - 90) / span_y)
        scale = max(0.02, min(scale, 30.0))
        ox = (self.width() - span_x * scale) / 2 - min_x * scale
        oy = 44 + (max(40.0, self.height() - 90) - span_y * scale) / 2 + max_y * scale

        def ekran(q: tuple[float, float]) -> QPointF:
            return QPointF(ox + q[0] * scale, oy - q[1] * scale)

        def cizgi(poly: list[tuple[float, float]]) -> QPolygonF:
            return QPolygonF([ekran(q) for q in poly])

        # Makine gövdesi / boğazı
        if makine:
            p.setPen(QPen(QColor(theme.BORDER), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(ekran((min_x, 0.0)), ekran((max_x, 0.0)))
            p.drawLine(ekran((makine["throat_depth"], 0.0)),
                       ekran((makine["throat_depth"], makine["daylight"])))
            p.setFont(theme.mono_font(7, 600))
            p.setPen(QColor(theme.TEXT_MUTE))
            nokta = ekran((makine["throat_depth"], makine["daylight"]))
            p.drawText(QPointF(nokta.x() + 4, nokta.y() + 12),
                       f"Boğaz {fmt(makine['throat_depth'], 0)} mm")

        # Kalıp
        if s.get("die"):
            p.setBrush(QBrush(QColor("#26313E")))
            p.setPen(QPen(QColor(theme.BORDER), 1.5))
            p.drawPolygon(cizgi(s["die"]))

        # Tutucular
        if s.get("upper_holder"):
            p.setBrush(QBrush(QColor("#1B2733")))
            p.setPen(QPen(QColor(theme.TEXT_MUTE), 1.2))
            p.drawPolygon(cizgi(s["upper_holder"]))
        if s.get("lower_holder"):
            p.setBrush(QBrush(QColor("#1B2733")))
            p.setPen(QPen(QColor(theme.TEXT_MUTE), 1.2))
            p.drawPolygon(cizgi(s["lower_holder"]))

        # Dayama parmakları
        for x in s.get("backgauges") or []:
            p.setBrush(QBrush(QColor(theme.WARN)))
            p.setPen(QPen(QColor(theme.WARN), 1))
            p.drawPolygon(cizgi([(x - 5, -18), (x + 5, -18), (x + 5, 18), (x - 5, 18)]))

        # Parça kesiti (dış + iç profil arası dolgu)
        dis = s.get("part_outer") or []
        ic = s.get("part_inner") or []
        if dis and ic and len(dis) == len(ic):
            serit = list(dis) + list(reversed(ic))
            dolgu = QColor(theme.ACCENT)
            dolgu.setAlpha(55)
            p.setBrush(QBrush(dolgu))
            p.setPen(QPen(QColor(theme.ACCENT), 1.8))
            p.drawPolygon(cizgi(serit))
        elif dis:
            p.setPen(QPen(QColor(theme.ACCENT), 2.0))
            p.drawPolyline(cizgi(dis))

        # Ponsan
        if s.get("punch"):
            p.setBrush(QBrush(QColor("#33465A")))
            p.setPen(QPen(QColor(theme.TEXT_DIM), 1.5))
            p.drawPolygon(cizgi(s["punch"]))

        # Çarpışma işaretleri
        for x, y, sev, tur in s.get("markers") or []:
            q = ekran((x, y))
            renk = QColor(theme.DANGER if sev == "error" else theme.WARN)
            p.setBrush(QBrush(renk))
            p.setPen(QPen(QColor("#0A121B"), 1.5))
            p.drawEllipse(q, 6.0, 6.0)
            p.setFont(theme.mono_font(7, 700))
            p.setPen(renk)
            etiket = self._ETIKET.get(tur, tur)
            p.drawText(QPointF(q.x() + 9, q.y() - 6), etiket)

        # Üst bilgi
        p.setFont(theme.mono_font(8, 700))
        p.setPen(QColor(theme.TEXT))
        p.drawText(12, 18, f"Ponsan: {s.get('punch_code', '')}  ·  Kalıp: {s.get('die_code', '')}")
        hata = s.get("errors", 0)
        uyari = s.get("warnings", 0)
        p.setPen(QColor(theme.DANGER if hata else (theme.WARN if uyari else theme.OK)))
        p.drawText(12, 34, f"Hata: {hata}  ·  Uyarı: {uyari}  ·  Büküm: {s.get('bends', 0)}")
        p.setFont(theme.mono_font(7, 600))
        p.setPen(QColor(theme.TEXT_MUTE))
        p.drawText(QRectF(self.width() - 120, 10, 108, 16),
                   Qt.AlignmentFlag.AlignRight, "Çarpışma kesiti")
        p.end()
