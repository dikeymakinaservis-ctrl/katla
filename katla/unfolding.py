"""Katla - Sheet Metal Unfolding (DXF Import + Flatten).

3D CAD dosyasindan (STEP/IGES) veya DXF'ten sac parcasini al,
bükümleri tespit et, düz boy (flat pattern) uret.
Basit DXF parser + büküm tespiti.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
import math
import re
from io import StringIO

from .core import ProfileSegment, bend_deduction, k_factor, material
from .profiles import ProfileCalculation


class BendDirection(Enum):
    UP = "up"      # Yukari büküm (ponson yukari)
    DOWN = "down"  # Asagi büküm (ponson asagi)


@dataclass
class DxfEntity:
    """DXF varligi."""
    entity_type: str  # LINE, ARC, CIRCLE, LWPOLYLINE, POLYLINE
    layer: str = "0"
    color: int = 7
    data: dict = field(default_factory=dict)


@dataclass
class DxfPoint:
    x: float
    y: float
    z: float = 0.0


@dataclass
class DxfLine:
    start: DxfPoint
    end: DxfPoint
    layer: str = "0"


@dataclass
class DxfArc:
    center: DxfPoint
    radius: float
    start_angle: float  # derece
    end_angle: float    # derece
    layer: str = "0"


@dataclass
class DxfPolyline:
    points: list[DxfPoint]
    closed: bool = False
    layer: str = "0"


@dataclass
class DetectedBend:
    """Tespit edilen büküm."""
    index: int
    line_start: DxfPoint
    line_end: DxfPoint
    angle: float              # Büküm açisi (derece)
    direction: BendDirection  # Yukari/Asagi
    radius: float             # Ic yaricap
    length: float             # Büküm uzunlugu (hat boyu)
    flange_a: float           # Kanat A uzunlugu
    flange_b: float           # Kanat B uzunlugu
    confidence: float = 1.0   # Tespit guveni (0-1)


@dataclass
class UnfoldResult:
    """Açınım (flatten) sonucu."""
    flat_length: float
    bend_count: int
    total_deduction: float
    deductions: list[float]
    flat_pattern_polygon: list[tuple[float, float]]  # (x, y) noktalari
    bends: list[DetectedBend]
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# DXF Parser (Basit R12/2000)
# ---------------------------------------------------------------------------

class DxfParser:
    """Basit DXF parser (ENTITIES bolumu)."""

    def __init__(self):
        self.entities: list[DxfEntity] = []
        self.lines: list[DxfLine] = []
        self.arcs: list[DxfArc] = []
        self.polylines: list[DxfPolyline] = []

    def parse(self, content: str) -> 'DxfParser':
        """DXF icerigini parse et."""
        lines = content.split('\n')
        i = 0
        in_entities = False

        while i < len(lines):
            line = lines[i].strip()
            code = line

            if code == "0":
                i += 1
                if i < len(lines):
                    entity_type = lines[i].strip()
                    if entity_type == "SECTION":
                        i += 1
                        if i < len(lines) and lines[i].strip() == "2":
                            i += 1
                            if i < len(lines):
                                section_name = lines[i].strip()
                                in_entities = (section_name == "ENTITIES")
                    elif in_entities and entity_type == "ENDSEC":
                        in_entities = False
                    elif in_entities:
                        self._parse_entity(entity_type, lines, i)
            i += 1

        return self

    def _parse_entity(self, entity_type: str, lines: list[str], start_idx: int):
        """Tek varlik parse et."""
        i = start_idx + 1
        entity_data = {"type": entity_type}
        layer = "0"
        color = 7

        while i < len(lines):
            code = lines[i].strip()
            if code == "0":  # Yeni varlik
                break

            if code == "8":  # Layer
                i += 1
                if i < len(lines):
                    layer = lines[i].strip()
            elif code == "62":  # Color
                i += 1
                if i < len(lines):
                    try:
                        color = int(lines[i].strip())
                    except ValueError:
                        pass
            elif code == "10":  # X
                i += 1
                if i < len(lines):
                    entity_data["x"] = float(lines[i].strip())
            elif code == "20":  # Y
                i += 1
                if i < len(lines):
                    entity_data["y"] = float(lines[i].strip())
            elif code == "30":  # Z
                i += 1
                if i < len(lines):
                    entity_data["z"] = float(lines[i].strip())
            elif code == "11":  # X2 (LINE icin)
                i += 1
                if i < len(lines):
                    entity_data["x2"] = float(lines[i].strip())
            elif code == "21":  # Y2
                i += 1
                if i < len(lines):
                    entity_data["y2"] = float(lines[i].strip())
            elif code == "40":  # Radius (ARC/CIRCLE)
                i += 1
                if i < len(lines):
                    entity_data["radius"] = float(lines[i].strip())
            elif code == "50":  # Start angle
                i += 1
                if i < len(lines):
                    entity_data["start_angle"] = float(lines[i].strip())
            elif code == "51":  # End angle
                i += 1
                if i < len(lines):
                    entity_data["end_angle"] = float(lines[i].strip())
            elif code == "90":  # Vertex count (LWPOLYLINE)
                i += 1
                if i < len(lines):
                    entity_data["vertex_count"] = int(lines[i].strip())
            else:
                pass
            i += 1

        # Entity olustur
        if entity_type == "LINE":
            self.lines.append(DxfLine(
                start=DxfPoint(entity_data.get("x", 0), entity_data.get("y", 0),
                               entity_data.get("z", 0)),
                end=DxfPoint(entity_data.get("x2", 0), entity_data.get("y2", 0),
                             entity_data.get("z", 0)),
                layer=layer
            ))
        elif entity_type == "ARC":
            self.arcs.append(DxfArc(
                center=DxfPoint(entity_data.get("x", 0), entity_data.get("y", 0),
                                entity_data.get("z", 0)),
                radius=entity_data.get("radius", 0),
                start_angle=entity_data.get("start_angle", 0),
                end_angle=entity_data.get("end_angle", 360),
                layer=layer
            ))
        elif entity_type == "LWPOLYLINE":
            # Basit: vertex'leri topla (bu parser basit oldugu icin
            # tam LWPOLYLINE desteklemez; gercekte ezdxf kullanilmali)
            pass


def parse_dxf_file(path: str) -> DxfParser:
    """DXF dosyasini oku ve parse et."""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    parser = DxfParser()
    return parser.parse(content)


# ---------------------------------------------------------------------------
# Büküm Tespiti (Bend Detection)
# ---------------------------------------------------------------------------

def detect_bends_from_dxf(parser: DxfParser,
                          thickness: float = 3.0,
                          min_angle: float = 30.0,
                          max_angle: float = 170.0,
                          min_flange: float = 10.0) -> list[DetectedBend]:
    """DXF ciziminden bükümleri tespit et.

    Algoritma:
    1. Tum cizgileri topla (layer filtresi ile)
    2. Kesisen/bitisik cizgileri bul -> kose noktalari
    3. Her kose icin iki kenar vektoru -> aci hesapla
    4. Aci egilimi varsa (min_angle < aci < max_angle) -> büküm adayi
    5. Kanat uzunluklarini kontrol et (min_flange)
    6. Yay (ARC) varsa yaricap tahmin et
    """
    bends = []

    # 1. Tum cizgileri topla
    lines = parser.lines
    if len(lines) < 2:
        return bends

    # 2. Uclari birlestir (nokta kumesi)
    points = {}
    for i, line in enumerate(lines):
        p1 = (round(line.start.x, 3), round(line.start.y, 3))
        p2 = (round(line.end.x, 3), round(line.end.y, 3))
        if p1 not in points:
            points[p1] = []
        if p2 not in points:
            points[p2] = []
        points[p1].append((i, p2))
        points[p2].append((i, p1))

    # 3. Her kose noktasinda birlesen cizgileri bul
    bend_index = 0
    for pt, connections in points.items():
        if len(connections) != 2:
            continue  # Kose degil (uc veya T-baglanti)

        (idx1, other1), (idx2, other2) = connections

        # Iki kenar vektoru
        v1 = (other1[0] - pt[0], other1[1] - pt[1])
        v2 = (other2[0] - pt[0], other2[1] - pt[1])

        len1 = math.hypot(v1[0], v1[1])
        len2 = math.hypot(v2[0], v2[1])

        if len1 < min_flange or len2 < min_flange:
            continue

        # Aci hesapla (iki vektor arasi)
        dot = v1[0] * v2[0] + v1[1] * v2[1]
        cos_angle = dot / (len1 * len2) if len1 * len2 > 0 else 1.0
        cos_angle = max(-1.0, min(1.0, cos_angle))
        angle_rad = math.acos(cos_angle)
        angle_deg = math.degrees(angle_rad)

        # Büküm acisi = 180 - kose acisi (dis büküm)
        # veya kose acisi (ic büküm) - basit: 180 - aci
        bend_angle = 180.0 - angle_deg

        if bend_angle < min_angle or bend_angle > max_angle:
            continue

        # Yay (ARC) varsa yaricap al
        radius = thickness
        for arc in parser.arcs:
            arc_center = (round(arc.center.x, 3), round(arc.center.y, 3))
            if math.hypot(arc_center[0] - pt[0], arc_center[1] - pt[1]) < 1.0:
                radius = arc.radius
                break

        # Yon belirleme (basit: cross product)
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        direction = BendDirection.UP if cross > 0 else BendDirection.DOWN

        bend = DetectedBend(
            index=bend_index,
            line_start=DxfPoint(pt[0], pt[1]),
            line_end=DxfPoint(pt[0], pt[1]),  # ayni nokta
            angle=bend_angle,
            direction=direction,
            radius=radius,
            length=min(len1, len2),  # yaklasik
            flange_a=len1,
            flange_b=len2,
            confidence=0.8,
        )
        bends.append(bend)
        bend_index += 1

    return bends


# ---------------------------------------------------------------------------
# Flat Pattern (Açınım) Uretimi
# ---------------------------------------------------------------------------

def unfold_from_bends(bends: list[DetectedBend],
                      material_name: str = "S235 Yumusak Celik",
                      thickness: float = 3.0,
                      default_v_die: float = 24.0) -> UnfoldResult:
    """Tespit edilen bükümlerden düz boy (flat pattern) uret."""

    if not bends:
        return UnfoldResult(
            flat_length=0.0, bend_count=0, total_deduction=0.0,
            deductions=[], flat_pattern_polygon=[], bends=[]
        )

    mat = material(material_name)
    k = 0.38  # varsayilan K faktoru

    # Her büküm icin BD hesapla
    deductions = []
    for bend in bends:
        bd = bend_deduction(bend.angle, bend.radius, thickness, k)
        deductions.append(bd)

    total_deduction = sum(deductions)

    # Kanat uzunluklari toplami
    total_flange = sum(b.flange_a for b in bends) + bends[-1].flange_b if bends else 0
    flat_length = total_flange - total_deduction

    # Flat pattern poligonu olustur (2D)
    polygon = []
    x, y = 0.0, 0.0
    heading = 0.0

    for i, bend in enumerate(bends):
        # Kanat A
        x += math.cos(heading) * bend.flange_a
        y += math.sin(heading) * bend.flange_a
        polygon.append((x, y))

        if i < len(bends) - 1:
            # Büküm yayi (yaklasik)
            angle_rad = math.radians(bend.angle)
            turn = math.pi - angle_rad
            r_mid = bend.radius + thickness / 2.0
            s = r_mid * math.tan(angle_rad / 2.0)

            # Yay baslangici
            arc_start_x = x - math.cos(heading) * s
            arc_start_y = y - math.sin(heading) * s

            # Yay merkezi
            cx = arc_start_x - math.sin(heading) * r_mid
            cy = arc_start_y + math.cos(heading) * r_mid

            # Yay noktalari
            a0 = math.atan2(arc_start_y - cy, arc_start_x - cx)
            a1 = a0 + turn
            steps = max(4, int(abs(turn) / math.pi * 12))
            for j in range(1, steps):
                a = a0 + (a1 - a0) * j / steps
                bx = cx + r_mid * math.cos(a)
                by = cy + r_mid * math.sin(a)
                polygon.append((bx, by))

            x = cx + r_mid * math.cos(a1)
            y = cy + r_mid * math.sin(a1)
            heading += turn

    # Son kanat
    if bends:
        last = bends[-1]
        x += math.cos(heading) * last.flange_b
        y += math.sin(heading) * last.flange_b
        polygon.append((x, y))

    # Uyarilar
    warnings = []
    if flat_length <= 0:
        warnings.append("Açınım sıfır veya negatif - bükümleri kontrol edin.")
    for b in bends:
        if b.flange_a < 15 or b.flange_b < 15:
            warnings.append(f"Büküm {b.index}: Kanat kisa ({b.flange_a:.0f}/{b.flange_b:.0f} mm)")

    return UnfoldResult(
        flat_length=flat_length,
        bend_count=len(bends),
        total_deduction=sum(deductions),
        deductions=deductions,
        flat_pattern_polygon=polygon,
        bends=bends,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Ana giris fonksiyonlari
# ---------------------------------------------------------------------------

def unfold_from_dxf_file(path: str,
                         thickness: float = 3.0,
                         material_name: str = "S235 Yumusak Celik",
                         v_die: float = 24.0) -> UnfoldResult:
    """DXF dosyasindan düz boy uret."""
    parser = parse_dxf_file(path)
    bends = detect_bends_from_dxf(parser, thickness=thickness)
    return unfold_from_bends(bends, material_name, thickness, v_die)


def unfold_from_dxf_string(content: str,
                           thickness: float = 3.0,
                           material_name: str = "S235 Yumusak Celik",
                           v_die: float = 24.0) -> UnfoldResult:
    """DXF string'inden düz boy uret."""
    parser = DxfParser()
    parser.parse(content)
    bends = detect_bends_from_dxf(parser, thickness=thickness)
    return unfold_from_bends(bends, material_name, thickness, v_die)


# ---------------------------------------------------------------------------
# DXF Cikti (Flat Pattern icin)
# ---------------------------------------------------------------------------

def export_unfold_dxf(result: UnfoldResult,
                      material_name: str = "",
                      thickness: float = 0.0,
                      title: str = "Flat Pattern") -> str:
    """Açınım sonucunu DXF olarak cikti ver."""
    from .dxf_export import DxfDocument

    doc = DxfDocument()

    # Flat pattern poligonu
    if result.flat_pattern_polygon:
        doc.add_polyline(result.flat_pattern_polygon, layer="OUTLINE", color=7)

    # Büküm cizgileri (kesik)
    x, y = 0.0, 0.0
    heading = 0.0

    for i, bend in enumerate(result.bends):
        # Kanat
        x += math.cos(heading) * bend.flange_a
        y += math.sin(heading) * bend.flange_a

        if i < len(result.bends) - 1:
            angle_rad = math.radians(bend.angle)
            turn = math.pi - angle_rad
            r_mid = bend.radius + thickness / 2.0
            s = r_mid * math.tan(angle_rad / 2.0)

            cx = x - math.cos(heading) * s - math.sin(heading) * r_mid
            cy = y - math.sin(heading) * s + math.cos(heading) * r_mid

            a0 = math.atan2(y - s - cy, x - cx)
            a1 = a0 + turn

            doc.add_arc(cx, cy, r_mid, math.degrees(a0), math.degrees(a1), layer="BEND", color=1)

            heading += turn

    # Olculer
    if result.flat_pattern_polygon:
        # Toplam acinim
        first = result.flat_pattern_polygon[0]
        last = result.flat_pattern_polygon[-1]
        doc.add_text(first[0], first[1] - 20,
                     f"{title} - Toplam: {result.flat_length:.1f} mm",
                     height=3.0, layer="INFO", color=4)

    return doc.to_string()


# ---------------------------------------------------------------------------
# Yardimci: Büküm tespiti icin yardimci fonksiyonlar
# ---------------------------------------------------------------------------

def merge_collinear_lines(lines: list, tolerance: float = 1e-3) -> list:
    """Ayni dogrultudaki bitisik cizgileri birlestir."""
    # Basit implementasyon
    return lines


def filter_bend_lines(lines: list, bend_layer: str = "BEND") -> list:
    """Büküm katmanindaki cizgileri filtrele."""
    return [l for l in lines if l.layer == bend_layer]


def bend_lines_to_bends(lines: list) -> list[DetectedBend]:
    """Büküm cizgilerinden DetectedBend olustur (basit)."""
    # Ileride gelistirilecek
    return []


# ---------------------------------------------------------------------------
# STEP/IGES icin placeholder (gercekte pythonocc/ezdxf gerekir)
# ---------------------------------------------------------------------------

def unfold_from_step_file(path: str,
                          thickness: float = 3.0,
                          material_name: str = "S235 Yumusak Celik") -> UnfoldResult:
    """STEP dosyasindan açınım (pythonocc gerektirir - placeholder)."""
    warnings = ["STEP dosyasi desteklenmiyor - pythonocc gerekli. DXF kullanin."]
    return UnfoldResult(
        flat_length=0.0, bend_count=0, total_deduction=0.0,
        deductions=[], flat_pattern_polygon=[], bends=[],
        warnings=warnings,
    )