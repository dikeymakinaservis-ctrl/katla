"""Katla - Collision Detection (Tool-Part Interference).

Uc boyutlu parca ve takim geometrisi kullanarak carpismayi tespit eder.
BENDIQ/Trumpf/Bystronic/Amada benzeri cakisma kontrolu.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import math
from enum import Enum

from .core import ProfileSegment, material
from .profiles import ProfileCalculation
from .tooling import Tool, ToolType, ToolStyle, get_tool
from .machine import Machine, get_machine


class CollisionType(Enum):
    """Carpisma turu."""
    PUNCH_PART = "punch_part"           # Ponson - parca
    DIE_PART = "die_part"               # Kalip - parca
    PUNCH_DIE = "punch_die"             # Ponson - kalip
    PUNCH_HOLDER = "punch_holder"       # Ponson - tutucu
    DIE_HOLDER = "die_holder"           # Kalip - tutucu
    PART_MACHINE = "part_machine"       # Parca - makine cati
    PART_BACKGAUGE = "part_backgauge"   # Parca - arka stop
    SELF_INTERSECTION = "self_intersection"  # Parca kendisiyle


class Severity(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class CollisionResult:
    """Tek bir carpisma sonucu."""
    collision_type: CollisionType
    severity: Severity
    step: int                    # Büküm adimi (0-index)
    description: str
    # Ozel veriler
    punch_code: Optional[str] = None
    die_code: Optional[str] = None
    holder_code: Optional[str] = None
    penetration_depth: float = 0.0  # mm
    clearance: float = 0.0          # mm (pozitif = guvenli)
    suggestion: str = ""


@dataclass
class CollisionReport:
    """Tam carpisma raporu."""
    collisions: list[CollisionResult] = field(default_factory=list)
    has_errors: bool = False
    has_warnings: bool = False
    total_checked: int = 0

    def add(self, result: CollisionResult):
        self.collisions.append(result)
        if result.severity == Severity.ERROR:
            self.has_errors = True
        elif result.severity == Severity.WARNING:
            self.has_warnings = True
        self.total_checked += 1

    def summary(self) -> str:
        errors = len([c for c in self.collisions if c.severity == Severity.ERROR])
        warns = len([c for c in self.collisions if c.severity == Severity.WARNING])
        infos = len([c for c in self.collisions if c.severity == Severity.INFO])
        return f"Hatalar: {errors}, Uyarilar: {warns}, Bilgiler: {infos}"


# ---------------------------------------------------------------------------
# Geometri yardimcilari
# ---------------------------------------------------------------------------

@dataclass
class BBox2D:
    """2D sinir kutu."""
    min_x: float
    max_x: float
    min_y: float
    max_y: float

    def overlaps(self, other: 'BBox2D', tolerance: float = 0.0) -> bool:
        return not (self.max_x + tolerance < other.min_x or
                    other.max_x + tolerance < self.min_x or
                    self.max_y + tolerance < other.min_y or
                    other.max_y + tolerance < self.min_y)

    def contains_point(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y


def polygon_bbox(points: list[tuple[float, float]]) -> BBox2D:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return BBox2D(min(xs), max(xs), min(ys), max(ys))


def rotate_point(x: float, y: float, angle: float, cx: float = 0.0, cy: float = 0.0) -> tuple[float, float]:
    """Noktayi merkez etrafinda dondur."""
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    tx, ty = x - cx, y - cy
    rx = tx * cos_a - ty * sin_a
    ry = tx * sin_a + ty * cos_a
    return rx + cx, ry + cy


def polygon_area(points: list[tuple[float, float]]) -> float:
    """Shoelace formulu ile polygon alani."""
    area = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def point_in_polygon(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    """Ray casting ile nokta polygon icinde mi?"""
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1):
            inside = not inside
    return inside


def polygons_intersect(poly1: list[tuple[float, float]], poly2: list[tuple[float, float]]) -> bool:
    """Iki polygon kesisiyor mu? (Separating Axis Theorem - basit versiyon)."""
    # Once bbox kontrol
    if not polygon_bbox(poly1).overlaps(polygon_bbox(poly2)):
        return False

    # Her bir kenar icin ayiran eksen test et
    for poly in (poly1, poly2):
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            # Kenar normale
            nx, ny = -(y2 - y1), x2 - x1
            length = math.hypot(nx, ny)
            if length == 0:
                continue
            nx, ny = nx / length, ny / length

            # Projeksiyonlar
            min1 = max1 = poly1[0][0] * nx + poly1[0][1] * ny
            for px, py in poly1[1:]:
                proj = px * nx + py * ny
                min1, max1 = min(min1, proj), max(max1, proj)

            min2 = max2 = poly2[0][0] * nx + poly2[0][1] * ny
            for px, py in poly2[1:]:
                proj = px * nx + py * ny
                min2, max2 = min(min2, proj), max(max2, proj)

            if max1 < min2 or max2 < min1:
                return False  # Ayiran eksen bulundu

    return True  # Ayiran eksen yok -> kesisiyor


# ---------------------------------------------------------------------------
# Takim geometrisi olusturma
# ---------------------------------------------------------------------------

def punch_polygon(tool: 'Tool', x_center: float = 0.0, y_base: float = 0.0,
                  angle: float = 0.0) -> list[tuple[float, float]]:
    """Ponson 2D profili (kesit)."""
    w = tool.width
    h = tool.height
    tip_r = tool.tip_r
    shoulder_r = tool.shoulder_r
    tip_angle = math.radians(tool.angle) if tool.angle > 0 else math.radians(85)

    # Basit simetrik ponson profili
    half_w = w / 2.0
    pts = [
        (-half_w, 0.0),
        (-half_w + tip_r, 0.0),
        (-tip_r / math.tan(tip_angle / 2), tip_r),
        (tip_r / math.tan(tip_angle / 2), tip_r),
        (half_w - tip_r, 0.0),
        (half_w, 0.0),
        (half_w, h),
        (-half_w, h),
    ]

    # Dondur ve konumlandir
    return [(rotate_point(px, py, angle, 0, 0)[0] + x_center,
             rotate_point(px, py, angle, 0, 0)[1] + y_base) for px, py in pts]


def die_polygon(tool: 'Tool', x_center: float = 0.0, y_base: float = 0.0) -> list[tuple[float, float]]:
    """Kalip 2D profili (kesit). V aciligi simetrik."""
    v = tool.v_opening
    h = tool.height
    half_v = v / 2.0
    half_w = tool.width / 2.0

    pts = [
        (-half_v, 0.0),
        (-half_w, h),
        (half_w, h),
        (half_v, 0.0),
    ]

    return [(px + x_center, py + y_base) for px, py in pts]


def holder_polygon(tool: 'Tool', x_center: float = 0.0, y_base: float = 0.0) -> list[tuple[float, float]]:
    """Tutucu 2D profili (kutu)."""
    w = tool.width
    h = tool.height
    half_w = w / 2.0
    pts = [
        (-half_w, 0.0),
        (half_w, 0.0),
        (half_w, h),
        (-half_w, h),
    ]
    return [(px + x_center, py + y_base) for px, py in pts]


def part_profile_polygons(profile_calc: ProfileCalculation,
                          radius: float, thickness: float,
                          material_name: str = "") -> list[list[tuple[float, float]]]:
    """Parcanin her büküm adimindaki 2D profilleri (kesit).

    Her büküm adimi icin parcanin o anki sekli.
    """
    polygons = []
    segments = profile_calc.segments
    t = thickness
    r = radius

    x, y = 0.0, 0.0
    heading = 0.0
    profile_poly = [(x, y)]

    for i, seg in enumerate(segments):
        # Duz kenar
        x += math.cos(heading) * seg.length
        y += math.sin(heading) * seg.length
        profile_poly.append((x, y))

        if i < len(segments) - 1 and seg.angle > 0:
            angle_deg = seg.angle
            angle_rad = math.radians(angle_deg)
            turn = math.pi - angle_rad

            # Büküm yarıçapı (notr eksen)
            r_mid = max(0.4, r + t / 2.0)
            s = r_mid * math.tan(angle_rad / 2.0)

            # Yay merkezi
            cx = x - math.cos(heading) * s + (-math.sin(heading)) * r_mid
            cy = y - math.sin(heading) * s + (math.cos(heading)) * r_mid

            # Yay noktalari (dis profil icin)
            a0 = math.atan2(y - s - cy, x - cx)
            a1 = a0 - turn
            steps = max(8, int(abs(turn) / math.pi * 16))
            for j in range(steps + 1):
                a = a0 + (a1 - a0) * j / steps
                bx = cx + (r_mid + t) * math.cos(a)
                by = cy + (r_mid + t) * math.sin(a)
                profile_poly.append((bx, by))

            heading += turn

    # Kalinlik icin dis ve ic profil
    # Basit: dis profil (ust yuzey) + kalinlik ofseti
    outer = profile_poly
    inner = []
    for px, py in reversed(profile_poly):
        # Normal hesapla (basit: yukari)
        inner.append((px, py - thickness))

    # Kapanmis polygon
    outer.append(outer[0])
    inner.append(inner[0])

    return [outer, inner]


# ---------------------------------------------------------------------------
# Ana carpisma kontrol fonksiyonlari
# ---------------------------------------------------------------------------

def check_punch_part_collision(punch: 'Tool', part_polys: list,
                               x_punch: float, y_punch: float,
                               punch_angle: float = 0.0) -> list[CollisionResult]:
    """Ponson - parca carpisma kontrolu."""
    results = []
    punch_poly = punch_polygon(punch, x_punch, y_punch, punch_angle)

    for part_poly in part_polys:
        if polygons_intersect(punch_poly, part_poly):
            # Penetrasyon derinligi tahmini (basit: bbox kesisim alani)
            bbox1 = polygon_bbox(punch_poly)
            bbox2 = polygon_bbox(part_poly)
            overlap_x = min(bbox1.max_x, bbox2.max_x) - max(bbox1.min_x, bbox2.min_x)
            overlap_y = min(bbox1.max_y, bbox2.max_y) - max(bbox1.min_y, bbox2.min_y)
            penetration = min(overlap_x, overlap_y) if overlap_x > 0 and overlap_y > 0 else 0.0

            results.append(CollisionResult(
                collision_type=CollisionType.PUNCH_PART,
                severity=Severity.ERROR if penetration > 0.5 else Severity.WARNING,
                step=-1,
                description=f"Ponson ({punch.code}) parça ile çakışıyor. Penetrasyon: {penetration:.2f} mm",
                punch_code=punch.code,
                penetration_depth=penetration,
                clearance=-penetration,
                suggestion="Ponson tipini değiştirin (gooseneck/offset) veya büküm sırasını değiştirin."
            ))
    return results


def check_die_part_collision(die: 'Tool', part_polys: list,
                             x_die: float, y_die: float) -> list[CollisionResult]:
    """Kalip - parca carpisma kontrolu."""
    results = []
    die_poly = die_polygon(die, x_die, y_die)

    for part_poly in part_polys:
        if polygons_intersect(die_poly, part_poly):
            bbox1 = polygon_bbox(die_poly)
            bbox2 = polygon_bbox(part_poly)
            overlap_x = min(bbox1.max_x, bbox2.max_x) - max(bbox1.min_x, bbox2.min_x)
            overlap_y = min(bbox1.max_y, bbox2.max_y) - max(bbox1.min_y, bbox2.min_y)
            penetration = min(overlap_x, overlap_y) if overlap_x > 0 and overlap_y > 0 else 0.0

            results.append(CollisionResult(
                collision_type=CollisionType.DIE_PART,
                severity=Severity.WARNING,
                step=-1,
                description=f"Kalıp ({die.code}) parça ile çakışıyor. Penetrasyon: {penetration:.2f} mm",
                die_code=die.code,
                penetration_depth=penetration,
                clearance=-penetration,
                suggestion="Daha geniş V kalıbı kullanın veya büküm açısını azaltın."
            ))
    return results


def check_punch_die_collision(punch: 'Tool', die: 'Tool',
                              x_punch: float, y_punch: float,
                              x_die: float, y_die: float,
                              punch_angle: float = 0.0) -> list[CollisionResult]:
    """Ponson - Kalip carpisma (kapama kontrolu)."""
    results = []
    punch_poly = punch_polygon(punch, x_punch, y_punch, punch_angle)
    die_poly = die_polygon(die, 0.0, 0.0)

    if polygons_intersect(punch_poly, die_poly):
        results.append(CollisionResult(
            collision_type=CollisionType.PUNCH_DIE,
            severity=Severity.ERROR,
            step=-1,
            description=f"Ponson ({punch.code}) kalıba ({die.code}) çarpıyor.",
            punch_code=punch.code,
            die_code=die.code,
            penetration_depth=1.0,
            clearance=-1.0,
            suggestion="Daha geniş V kalıbı, farklı ponson tipi (gooseneck) veya farklı büküm açısı deneyin."
        ))
    return results


def check_holder_interference(holder: 'Tool', part_polys: list,
                              x_holder: float, y_holder: float) -> list[CollisionResult]:
    """Tutucu - parca carpisma."""
    results = []
    holder_poly = holder_polygon(holder, x_holder, y_holder)

    for part_poly in part_polys:
        if polygons_intersect(holder_poly, part_poly):
            results.append(CollisionResult(
                collision_type=CollisionType.PUNCH_HOLDER,
                severity=Severity.WARNING,
                step=-1,
                description=f"Tutucu ({holder.code}) parça ile çakışıyor.",
                holder_code=holder.code,
                suggestion="Daha kısa tutucu seçin veya büküm sırasını değiştirin."
            ))
    return results


def check_self_intersection(part_polys: list) -> list[CollisionResult]:
    """Parcanin kendisiyle carpisma (self-intersection)."""
    results = []
    # Dis profil ile ic profil kesisiyor mu?
    if len(part_polys) >= 2:
        outer = part_polys[0]
        inner = part_polys[1] if len(part_polys) > 1 else None
        if inner and polygons_intersect(outer, inner):
            results.append(CollisionResult(
                collision_type=CollisionType.SELF_INTERSECTION,
                severity=Severity.ERROR,
                step=-1,
                description="Parçanın iç ve dış profilleri kesişiyor (kalınlık çok büyük veya iç yarıçap çok küçük).",
                suggestion="İç yarıçabı artırın, kalınlığı azaltın veya büküm açısını küçültün."
            ))
    return results


def check_machine_interference(part_polys: list, machine: Machine,
                               x_part: float = 0.0, y_part: float = 0.0) -> list[CollisionResult]:
    """Parca - Makine cati carpisma."""
    results = []
    # Basit: Makine bogaz derinligi ve yuksekligi kontrolu
    throat_depth = machine.frame.throat_depth
    gap = machine.frame.gap
    daylight = machine.daylight

    for poly in part_polys:
        bbox = polygon_bbox(poly)
        # Parca makine bogazindan disari cikiyor mu?
        if bbox.max_x > throat_depth + 50:  # 50mm guvenlik
            results.append(CollisionResult(
                collision_type=CollisionType.PART_MACHINE,
                severity=Severity.WARNING,
                step=-1,
                description=f"Parça makine boğazından ({throat_depth} mm) çıkıyor: {bbox.max_x:.1f} mm",
                suggestion="Daha büyük boğazlı makine seçin veya parçayı döndürün."
            ))

        # Yukseklik kontrolu
        if bbox.max_y > daylight - 50:
            results.append(CollisionResult(
                collision_type=CollisionType.PART_MACHINE,
                severity=Severity.WARNING,
                step=-1,
                description=f"Parça makine gün ışığı yüksekliğini ({daylight} mm) aşıyor: {bbox.max_y:.1f} mm",
                suggestion="Daha yüksek gün ışığına sahip makine seçin."
            ))

    return results


def check_backgauge_interference(part_polys: list, backgauge_x: float,
                                  finger_width: float = 10.0) -> list[CollisionResult]:
    """Arka stop (backgauge) carpisma."""
    results = []
    finger_left = backgauge_x - 50  # Stop parmagi yari genisligi
    finger_right = backgauge_x + 50

    for poly in part_polys:
        bbox = polygon_bbox(poly)
        if bbox.min_x < finger_right and bbox.max_x > finger_left:
            results.append(CollisionResult(
                collision_type=CollisionType.PART_BACKGAUGE,
                severity=Severity.WARNING,
                step=-1,
                description=f"Parça arka stop (X={backgauge_x:.1f}) ile çakışıyor.",
                suggestion="Backgauge pozisyonunu ayarlayın veya stop parmağını değiştirin."
            ))
    return results


# ---------------------------------------------------------------------------
# Tum büküm sirasi icin tam kontrol
# ---------------------------------------------------------------------------

def check_sequence_collisions(profile_calc: ProfileCalculation,
                              material_name: str, thickness: float,
                              radius: float, v_die: float,
                              punch_code: str, die_code: str,
                              machine_name: str = "",
                              upper_holder_code: str = "",
                              lower_holder_code: str = "",
                              backgauge_positions: list[float] = None) -> CollisionReport:
    """Tum büküm sirasi icin carpisma kontrolu."""
    report = CollisionReport()

    # Araclar
    punch = get_tool(punch_code)
    die = get_tool(die_code)
    upper_holder = get_tool(upper_holder_code) if upper_holder_code else None
    lower_holder = get_tool(lower_holder_code) if lower_holder_code else None
    machine = get_machine(machine_name) if machine_name else None

    if not punch or not die:
        report.add(CollisionResult(
            collision_type=CollisionType.PUNCH_DIE,
            severity=Severity.ERROR,
            step=-1,
            description="Ponson veya kalıp kodu bulunamadı.",
            suggestion="Geçerli ponson/kalıp kodları girin."
        ))
        return report

    # Parca profilleri her adim icin
    part_polys_per_step = []
    segments = profile_calc.segments

    x, y = 0.0, 0.0
    heading = 0.0
    bend_idx = 0

    # Her büküm adimi icin parca profili olustur
    for i, seg in enumerate(segments):
        part_polys = part_profile_polygons(profile_calc, profile_calc.params.get("radius", 3.0),
                                           profile_calc.params.get("thickness", 3.0))
        part_polys_per_step.append(part_polys)

        if i < len(segments) - 1 and seg.angle > 0:
            angle_rad = math.radians(seg.angle)
            turn = math.pi - angle_rad

            r_mid = max(0.4, profile_calc.params.get("radius", 3.0) +
                        profile_calc.params.get("thickness", 3.0) / 2.0)
            s = r_mid * math.tan(math.radians(seg.angle) / 2.0)

            cx = x - math.cos(heading) * s + (-math.sin(heading)) * r_mid
            cy = y - math.sin(heading) * s + (math.cos(heading)) * r_mid

            # Ponson pozisyonu (büküm merkezi uzerinde)
            px = cx
            py = cy + max(0.4, profile_calc.params.get("radius", 3.0) +
                          profile_calc.params.get("thickness", 3.0) / 2.0) + 50  # 50mm yukari

            # Kalip pozisyonu
            dx_die = 0.0
            dy_die = 0.0

            # Her adim icin carpisma kontrol
            part_polys = part_polys_per_step[-1]

            # 1. Ponson - Parca
            report.collisions.extend(check_punch_part_collision(
                get_tool(punch_code), part_polys, px, py, 0.0))

            # 2. Kalip - Parca
            report.collisions.extend(check_die_part_collision(
                get_tool(die_code), part_polys, dx_die, dy_die))

            # 3. Ponson - Kalip
            report.collisions.extend(check_punch_die_collision(
                get_tool(punch_code), get_tool(die_code), px, py, dx_die, dy_die, 0.0))

            # 4. Ust tutucu
            if upper_holder:
                report.collisions.extend(check_holder_interference(
                    upper_holder, [part_polys[0]], px, py + 100))

            # 5. Alt tutucu
            if lower_holder:
                report.collisions.extend(check_holder_interference(
                    lower_holder, [part_polys[0]], dx_die, dy_die - 50))

            # 6. Makine carpisma
            if machine:
                report.collisions.extend(check_machine_interference(
                    [part_polys[0]], machine))

            # 7. Self intersection
            report.collisions.extend(check_self_intersection(part_polys))

            # 8. Backgauge
            if backgauge_positions and bend_idx < len(backgauge_positions):
                report.collisions.extend(check_backgauge_interference(
                    [part_polys[0]], backgauge_positions[bend_idx]))

            # Sonraki büküm icin pozisyon guncelle
            angle_rad = math.radians(seg.angle)
            turn = math.pi - angle_rad
            x += math.cos(heading) * seg.length
            y += math.sin(heading) * seg.length
            heading += turn
            bend_idx += 1

    # Ozet guncelle
    for c in report.collisions:
        if c.severity == Severity.ERROR:
            report.has_errors = True
        elif c.severity == Severity.WARNING:
            report.has_warnings = True
    report.total_checked = len(report.collisions)

    return report


# ---------------------------------------------------------------------------
# Yardimci: Takim onerisi carpisma olmadan
# ---------------------------------------------------------------------------

def recommend_tooling_no_collision(thickness: float, v_opening: float, angle: float,
                                   profile_calc: ProfileCalculation,
                                   machine_name: str = "") -> dict:
    """Carpisma olmayan takim kombinasyonlarini oner."""
    from .tooling import recommend_tooling, get_punches, get_dies, ToolStyle

    base_rec = recommend_tooling(thickness, v_opening, angle)
    machine = get_machine(machine_name) if machine_name else None

    safe_punches = []
    safe_dies = []

    # Punches icin
    for punch in base_rec["punches"]:
        # Basit: gooseneck ve offset ponsonlari oncelikle
        if "gooseneck" in punch.tags or "offset" in punch.tags:
            safe_punches.append(punch)
        elif punch.angle >= angle:
            safe_punches.append(punch)

    # Dies icin
    for die in base_rec["dies"]:
        if die.v_opening >= v_opening:
            safe_dies.append(die)

    return {
        "punches": safe_punches[:5],
        "dies": safe_dies[:5],
        "style": base_rec["style"],
        "v_opening": v_opening,
        "angle": angle,
        "note": "Gooseneck/offset ponsonlar carpisma riskini azaltir."
    }