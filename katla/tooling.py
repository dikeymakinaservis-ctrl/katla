"""Katla - Takim (tooling) veritabani.

Amada/Promecam, WT, European, American stillerinde ponson, kalip ve tutucu
veritabani. Eurostamp standartlarina gore duzenlenmistir.

Kullanici arayuzunden istedigi takimi secebilir.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

from .machine import ToolStyle


class ToolType(Enum):
    """Takim turu."""
    PUNCH = "punch"          # Ust takim (ponson)
    DIE = "die"              # Alt takim (kalip)
    HOLDER = "holder"        # Tutucu (holder)


@dataclass
class Tool:
    """Genel takim tanimi."""
    code: str                  # Ornek: "PR-01", "WT-30-85"
    name: str                  # Gorunen ad
    style: ToolStyle
    tool_type: ToolType
    manufacturer: str = ""
    # Geometri
    height: float = 0.0        # Yukseklik (mm)
    width: float = 0.0         # Genislik (mm)
    length: float = 0.0        # Uzunluk (mm) - 835, 415, 200, 100, 50 mm
    v_opening: float = 0.0     # V aciligi (kalip icin) (mm)
    angle: float = 0.0         # Aci (ponson icin, derece)
    tip_r: float = 0.0         # Ucu yaricapi (mm)
    shoulder_r: float = 0.0    # Omuz yaricapi (mm)
    # Ponson ozellikleri
    punch_type: str = "standard"       # standard, gooseneck_left, gooseneck_right, offset, u_profile, square, hemming_pre, hemming_final, custom
    tip_angle: float = 85.0           # Ucu acisi
    gooseneck_depth: float = 0.0      # Goz derinligi
    gooseneck_side: str = "left"      # left/right
    offset_distance: float = 0.0      # Ofset mesafesi
    # Kalip ozellikleri
    die_type: str = "single_v"        # single_v, double_v, multi_v, heel_less, conical, flattening, custom
    die_angle: float = 85.0           # Kalip acisi
    second_v: float = 0.0             # Cift V icin ikinci V
    v_openings: list[float] = field(default_factory=list)  # Cok V'li kalip: tum acikliklar
    heel_height: float = 0.0          # Patin yuksekligi
    # Tutucu ozellikleri
    holder_type: str = "upper_promecam"   # upper_promecam, upper_wt, upper_euro, lower_promecam, lower_wt, lower_euro, custom
    holder_width: float = 0.0
    holder_height: float = 80.0
    clamp_style: str = "promecam"     # promecam, wt, euro
    segment_lengths: list[float] = field(default_factory=list)  # Segmentli icin
    # Uygulama
    max_tonnage_per_m: float = 0.0  # Max tonaj/m (kN/m)
    min_flange: float = 0.0         # Min kenar (mm)
    # Metadata
    description: str = ""
    tags: list[str] = field(default_factory=list)

    def display_name(self) -> str:
        """Kullanici arayuzu icin gorunur ad."""
        parts = [self.name]
        if self.length:
            parts.append(f"{self.length:.0f}mm")
        if self.tool_type == ToolType.DIE and self.v_opening:
            parts.append(f"V{self.v_opening:.0f}")
        if self.tool_type == ToolType.PUNCH and self.angle:
            parts.append(f"{self.angle:.0f}°")
        return " - ".join(parts)


# ===========================================================================
# PROMACAM / AMADA STILI PONSONLAR (Ust Takimlar)
# Eurostamp standartlarina gore: 835mm, 415mm, 200mm, 100mm, 50mm
# Aci: 90°, 85°, 75°, 60°, 45°, 30°
# ===========================================================================

PROMACAM_PUNCHES: list[Tool] = [
    # ----- Standart ponsonlar 85° -----
    Tool("PR-01", "Promecam Ponson 85°", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=835.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "85deg", "835mm"]),
    Tool("PR-01-415", "Promecam Ponson 85° 415mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=415.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "85deg", "415mm"]),
    Tool("PR-01-200", "Promecam Ponson 85° 200mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=200.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "85deg", "200mm"]),
    Tool("PR-01-100", "Promecam Ponson 85° 100mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=100.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "85deg", "100mm"]),

    # ----- Standart ponsonlar 90° -----
    Tool("PR-02", "Promecam Ponson 90° 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=835.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "90deg", "835mm"]),
    Tool("PR-02-415", "Promecam Ponson 90° 415mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=415.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "90deg", "415mm"]),
    Tool("PR-02-200", "Promecam Ponson 90° 200mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=200.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "90deg", "200mm"]),

    # ----- Standart ponsonlar 75° -----
    Tool("PR-03", "Promecam Ponson 75° 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=835.0, angle=75.0, tip_r=1.0, shoulder_r=2.5,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "75deg", "835mm"]),
    Tool("PR-03-415", "Promecam Ponson 75° 415mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=415.0, angle=75.0, tip_r=1.0, shoulder_r=2.5,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "75deg", "415mm"]),

    # ----- Standart ponsonlar 60° -----
    Tool("PR-04", "Promecam Ponson 60° 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=835.0, angle=60.0, tip_r=1.0, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "60deg", "835mm"]),

    # ----- Standart ponsonlar 45° -----
    Tool("PR-05", "Promecam Ponson 45° 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=15.0, length=835.0, angle=45.0, tip_r=1.0, shoulder_r=2.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "45deg", "835mm"]),

    # ----- Standart ponsonlar 30° -----
    Tool("PR-06", "Promecam Ponson 30° 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=130.0, width=8.0, length=835.0, angle=30.0, tip_r=0.2, shoulder_r=1.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "standard", "30deg", "835mm"]),

    # ----- Dar ponsonlar -----
    Tool("PR-10", "Promecam Dar Ponson 85° (10mm)", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=10.0, length=835.0, angle=85.0, tip_r=0.3, shoulder_r=1.5,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "narrow", "85deg"]),
    Tool("PR-11", "Promecam Dar Ponson 30°", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=130.0, width=8.0, length=835.0, angle=30.0, tip_r=0.2, shoulder_r=1.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "narrow", "30deg", "deep"]),

    # ----- Goz ponsonlari (Gooseneck) - Sol/Sag -----
    Tool("PR-20", "Promecam Goz Ponsonu 85° (Sol) 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=150.0, width=20.0, length=835.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         gooseneck_depth=50.0, gooseneck_side="left",
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "gooseneck", "left", "85deg"]),
    Tool("PR-21", "Promecam Goz Ponsonu 85° (Sag) 835mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=150.0, width=20.0, length=835.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         gooseneck_depth=50.0, gooseneck_side="right",
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "gooseneck", "right", "85deg"]),
    Tool("PR-22", "Promecam Goz Ponsonu 30° (Sol)", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=180.0, width=15.0, length=835.0, angle=30.0, tip_r=0.2, shoulder_r=1.0,
         gooseneck_depth=60.0, gooseneck_side="left",
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "gooseneck", "left", "30deg", "deep"]),
    Tool("PR-23", "Promecam Goz Ponsonu 30° (Sag)", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=180.0, width=15.0, length=835.0, angle=30.0, tip_r=0.2, shoulder_r=1.0,
         gooseneck_depth=60.0, gooseneck_side="right",
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "gooseneck", "right", "30deg", "deep"]),

    # ----- Ofset ponsonlar -----
    Tool("PR-30", "Promecam Ofset Ponson 10mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=130.0, width=15.0, length=835.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         offset_distance=10.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "offset", "10mm"]),
    Tool("PR-31", "Promecam Ofset Ponson 20mm", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=130.0, width=15.0, length=835.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         offset_distance=20.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "offset", "20mm"]),

    # ----- U-profil / Kare ponsonlar -----
    Tool("PR-40", "Promecam U-Profil Ponson 85°", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=150.0, width=30.0, length=835.0, angle=85.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "u-profile", "85deg"]),
    Tool("PR-41", "Promecam Kare Ponson 90°", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=120.0, width=25.0, length=835.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "square", "90deg"]),

    # ----- Hemer (Hemming) ponsonlari -----
    Tool("PR-50", "Promecam Hemer Ponsonu (Ilk Evre)", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=100.0, width=30.0, length=835.0, angle=30.0, tip_r=2.0, shoulder_r=5.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "hemming", "pre"]),
    Tool("PR-51", "Promecam Hemer Ponsonu (Son Evre)", ToolStyle.PROMECAM, ToolType.PUNCH,
         height=80.0, width=30.0, length=835.0, angle=180.0, tip_r=5.0, shoulder_r=10.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "hemming", "final"]),
]


# ===========================================================================
# PROMACAM / AMADA STILI KALIPLAR (Alt Takimlar)
# Eurostamp standartlarina gore: V4, V6, V8, V10, V12, V16, V20, V25, V32, V40, V50, V63
# Aci: 85°, 90°, 45°, 30°
# ===========================================================================

PROMACAM_DIES: list[Tool] = [
    # ----- Tek V kalip (Tek taraflı) -----
    Tool("PR-D04", "Promecam Tek V Kalip V=4 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=30.0, length=835.0, v_opening=4.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v4", "835mm"]),
    Tool("PR-D06", "Promecam Tek V Kalip V=6 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=40.0, length=835.0, v_opening=6.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v6", "835mm"]),
    Tool("PR-D08", "Promecam Tek V Kalip V=8 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=45.0, length=835.0, v_opening=8.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v8", "835mm"]),
    Tool("PR-D10", "Promecam Tek V Kalip V=10 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=50.0, length=835.0, v_opening=10.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v10", "835mm"]),
    Tool("PR-D12", "Promecam Tek V Kalip V=12 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=70.0, width=55.0, length=835.0, v_opening=12.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v12", "835mm"]),
    Tool("PR-D16", "Promecam Tek V Kalip V=16 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=80.0, width=65.0, length=835.0, v_opening=16.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v16", "835mm"]),
    Tool("PR-D20", "Promecam Tek V Kalip V=20 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=90.0, width=75.0, length=835.0, v_opening=20.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v20", "835mm"]),
    Tool("PR-D25", "Promecam Tek V Kalip V=25 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=100.0, width=85.0, length=835.0, v_opening=25.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v25", "835mm"]),
    Tool("PR-D32", "Promecam Tek V Kalip V=32 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=110.0, width=100.0, length=835.0, v_opening=32.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v32", "835mm"]),
    Tool("PR-D40", "Promecam Tek V Kalip V=40 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=120.0, width=115.0, length=835.0, v_opening=40.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v40", "835mm"]),
    Tool("PR-D50", "Promecam Tek V Kalip V=50 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=130.0, width=130.0, length=835.0, v_opening=50.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v50", "835mm"]),
    Tool("PR-D63", "Promecam Tek V Kalip V=63 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=140.0, width=150.0, length=835.0, v_opening=63.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v63", "835mm"]),

    # ----- Tek V kalip 415mm uzunluk -----
    Tool("PR-D06-415", "Promecam Tek V Kalip V=6 415mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=40.0, length=415.0, v_opening=6.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v6", "415mm"]),
    Tool("PR-D08-415", "Promecam Tek V Kalip V=8 415mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=45.0, length=415.0, v_opening=8.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v8", "415mm"]),
    Tool("PR-D10-415", "Promecam Tek V Kalip V=10 415mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=50.0, length=415.0, v_opening=10.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v10", "415mm"]),
    Tool("PR-D12-415", "Promecam Tek V Kalip V=12 415mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=70.0, width=55.0, length=415.0, v_opening=12.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v12", "415mm"]),
    Tool("PR-D16-415", "Promecam Tek V Kalip V=16 415mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=80.0, width=65.0, length=415.0, v_opening=16.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v16", "415mm"]),

    # ----- Cift V kalip (Iki taraflı) -----
    Tool("PR-DD0610", "Promecam Cift V Kalip V=6/10 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=70.0, width=60.0, length=835.0, v_opening=6.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v6", "v10"]),
    Tool("PR-DD0812", "Promecam Cift V Kalip V=8/12 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=75.0, width=70.0, length=835.0, v_opening=8.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v8", "v12"]),
    Tool("PR-DD1016", "Promecam Cift V Kalip V=10/16 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=85.0, width=80.0, length=835.0, v_opening=10.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v10", "v16"]),
    Tool("PR-DD1220", "Promecam Cift V Kalip V=12/20 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=95.0, width=95.0, length=835.0, v_opening=12.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v12", "v20"]),
    Tool("PR-DD1625", "Promecam Cift V Kalip V=16/25 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=110.0, width=110.0, length=835.0, v_opening=16.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v16", "v25"]),
    Tool("PR-DD2032", "Promecam Cift V Kalip V=20/32 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=120.0, width=130.0, length=835.0, v_opening=20.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "double-v", "v20", "v32"]),

    # ----- Uzun kalip (Segmentli) -----
    Tool("PR-DL08", "Promecam Uzun Kalip V=8 (Segmentli) 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=500.0, length=835.0, v_opening=8.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v8", "segmented", "long"]),
    Tool("PR-DL12", "Promecam Uzun Kalip V=12 (Segmentli) 835mm", ToolStyle.PROMECAM, ToolType.DIE,
         height=70.0, width=500.0, length=835.0, v_opening=12.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "single-v", "v12", "segmented", "long"]),

    # ----- Konik / Duzen kalip -----
    Tool("PR-DC10", "Promecam Konik Kalip V=10 (Duzen)", ToolStyle.PROMECAM, ToolType.DIE,
         height=80.0, width=60.0, length=835.0, v_opening=10.0, angle=85.0,
         manufacturer="Amada/Promecam", tags=["promecam", "amada", "conical", "flattening", "v10"]),

    # ----- Eurostamp 4V kaliplar -----
    # Kaynak: Eurostamp katalog, 4V matris 2067: H60, 85°, V 50/16/35/22,
    # R 2/1/2.5, C45, max 80 T/m. Ana V = 16 mm.
    Tool("EU-2067", "Eurostamp 2067 4V Kalıp 85° H60", ToolStyle.PROMECAM, ToolType.DIE,
         height=60.0, width=160.0, length=835.0, v_opening=16.0, angle=85.0,
         die_type="multi_v", die_angle=85.0, second_v=22.0,
         v_openings=[50.0, 16.0, 35.0, 22.0],
         max_tonnage_per_m=784.5, min_flange=9.0,
         manufacturer="Eurostamp",
         description="4V: 50 / 16 / 35 / 22 mm, H60, 85°, C45, max 80 T/m",
         tags=["eurostamp", "2067", "4v", "promecam", "amada", "85deg", "835mm"]),
]


# ===========================================================================
# WT (Wila/Trumpf) STILI TAKIMLAR
# ===========================================================================

WT_PUNCHES: list[Tool] = [
    Tool("WT-01", "WT Standart Ponson 85°", ToolStyle.WT, ToolType.PUNCH,
         height=120.0, width=15.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Wila", tags=["wt", "standard", "85deg"]),
    Tool("WT-02", "WT Standart Ponson 90°", ToolStyle.WT, ToolType.PUNCH,
         height=120.0, width=15.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="Wila", tags=["wt", "standard", "90deg"]),
    Tool("WT-10", "WT Goz Ponsonu 85° (Sol)", ToolStyle.WT, ToolType.PUNCH,
         height=155.0, width=20.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Wila", tags=["wt", "gooseneck", "left"]),
    Tool("WT-11", "WT Goz Ponsonu 85° (Sag)", ToolStyle.WT, ToolType.PUNCH,
         height=155.0, width=20.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="Wila", tags=["wt", "gooseneck", "right"]),
    Tool("WT-20", "WT Hemer Ponsonu", ToolStyle.WT, ToolType.PUNCH,
         height=95.0, width=30.0, angle=180.0, tip_r=5.0, shoulder_r=10.0,
         manufacturer="Wila", tags=["wt", "hemming", "final"]),
]

WT_DIES: list[Tool] = [
    Tool("WT-D06", "WT Tek V Kalip V=6", ToolStyle.WT, ToolType.DIE,
         height=65.0, width=40.0, v_opening=6.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v6"]),
    Tool("WT-D08", "WT Tek V Kalip V=8", ToolStyle.WT, ToolType.DIE,
         height=65.0, width=45.0, v_opening=8.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v8"]),
    Tool("WT-D10", "WT Tek V Kalip V=10", ToolStyle.WT, ToolType.DIE,
         height=65.0, width=50.0, v_opening=10.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v10"]),
    Tool("WT-D12", "WT Tek V Kalip V=12", ToolStyle.WT, ToolType.DIE,
         height=75.0, width=55.0, v_opening=12.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v12"]),
    Tool("WT-D16", "WT Tek V Kalip V=16", ToolStyle.WT, ToolType.DIE,
         height=85.0, width=65.0, v_opening=16.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v16"]),
    Tool("WT-D20", "WT Tek V Kalip V=20", ToolStyle.WT, ToolType.DIE,
         height=95.0, width=75.0, v_opening=20.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "single-v", "v20"]),
    Tool("WT-DD0610", "WT Cift V Kalip V=6/10", ToolStyle.WT, ToolType.DIE,
         height=75.0, width=60.0, v_opening=6.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "double-v", "v6", "v10"]),
    Tool("WT-DD1016", "WT Cift V Kalip V=10/16", ToolStyle.WT, ToolType.DIE,
         height=90.0, width=80.0, v_opening=10.0, angle=85.0,
         manufacturer="Wila", tags=["wt", "double-v", "v10", "v16"]),
]


# ===========================================================================
# EUROPEAN (Euro) STILI
# ===========================================================================

EUROPEAN_PUNCHES: list[Tool] = [
    Tool("EU-01", "Euro Standart Ponson 85°", ToolStyle.EUROPEAN, ToolType.PUNCH,
         height=130.0, width=15.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="European", tags=["euro", "standard", "85deg"]),
    Tool("EU-02", "Euro Standart Ponson 90°", ToolStyle.EUROPEAN, ToolType.PUNCH,
         height=130.0, width=15.0, angle=90.0, tip_r=1.0, shoulder_r=3.0,
         manufacturer="European", tags=["euro", "standard", "90deg"]),
    Tool("EU-10", "Euro Goz Ponsonu 85°", ToolStyle.EUROPEAN, ToolType.PUNCH,
         height=160.0, width=20.0, angle=85.0, tip_r=0.5, shoulder_r=2.0,
         manufacturer="European", tags=["euro", "gooseneck"]),
]

EUROPEAN_DIES: list[Tool] = [
    Tool("EU-D08", "Euro Tek V Kalip V=8", ToolStyle.EUROPEAN, ToolType.DIE,
         height=70.0, width=50.0, v_opening=8.0, angle=85.0,
         manufacturer="European", tags=["euro", "single-v", "v8"]),
    Tool("EU-D10", "Euro Tek V Kalip V=10", ToolStyle.EUROPEAN, ToolType.DIE,
         height=70.0, width=55.0, v_opening=10.0, angle=85.0,
         manufacturer="European", tags=["euro", "single-v", "v10"]),
    Tool("EU-D12", "Euro Tek V Kalip V=12", ToolStyle.EUROPEAN, ToolType.DIE,
         height=75.0, width=60.0, v_opening=12.0, angle=85.0,
         manufacturer="European", tags=["euro", "single-v", "v12"]),
    Tool("EU-D16", "Euro Tek V Kalip V=16", ToolStyle.EUROPEAN, ToolType.DIE,
         height=85.0, width=70.0, v_opening=16.0, angle=85.0,
         manufacturer="European", tags=["euro", "single-v", "v16"]),
]


# ===========================================================================
# AMERICAN STILI
# ===========================================================================

AMERICAN_PUNCHES: list[Tool] = [
    Tool("US-01", "US Standart Ponson 90°", ToolStyle.AMERICAN, ToolType.PUNCH,
         height=5.5, width=0.625, angle=90.0, tip_r=0.02, shoulder_r=0.1,
         manufacturer="American", tags=["us", "standard", "90deg", "inch"]),
    Tool("US-02", "US Goz Ponsonu 90°", ToolStyle.AMERICAN, ToolType.PUNCH,
         height=6.5, width=0.75, angle=90.0, tip_r=0.02, shoulder_r=0.1,
         manufacturer="American", tags=["us", "gooseneck", "inch"]),
]

AMERICAN_DIES: list[Tool] = [
    Tool("US-D025", "US Tek V Kalip V=0.25in", ToolStyle.AMERICAN, ToolType.DIE,
         height=2.5, width=1.25, v_opening=6.35, angle=90.0,
         manufacturer="American", tags=["us", "single-v", "v0.25in", "inch"]),
    Tool("US-D0375", "US Tek V Kalip V=0.375in", ToolStyle.AMERICAN, ToolType.DIE,
         height=2.75, width=1.5, v_opening=9.525, angle=90.0,
         manufacturer="American", tags=["us", "single-v", "v0.375in", "inch"]),
    Tool("US-D05", "US Tek V Kalip V=0.5in", ToolStyle.AMERICAN, ToolType.DIE,
         height=3.0, width=2.0, v_opening=12.7, angle=90.0,
         manufacturer="American", tags=["us", "single-v", "v0.5in", "inch"]),
    Tool("US-D075", "US Tek V Kalip V=0.75in", ToolStyle.AMERICAN, ToolType.DIE,
         height=3.5, width=2.5, v_opening=19.05, angle=90.0,
         manufacturer="American", tags=["us", "single-v", "v0.75in", "inch"]),
    Tool("US-D10", "US Tek V Kalip V=1.0in", ToolStyle.AMERICAN, ToolType.DIE,
         height=4.0, width=3.0, v_opening=25.4, angle=90.0,
         manufacturer="American", tags=["us", "single-v", "v1in", "inch"]),
]


# ===========================================================================
# TUTUCULAR (HOLDERS)
# ===========================================================================

HOLDERS: list[Tool] = [
    # Promecam ust tutucu
    Tool("PR-HU-835", "Promecam Ust Tutucu 835mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=835.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "835mm"]),
    Tool("PR-HU-415", "Promecam Ust Tutucu 415mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=415.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "415mm"]),
    Tool("PR-HU-200", "Promecam Ust Tutucu 200mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=200.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "200mm"]),
    Tool("PR-HU-100", "Promecam Ust Tutucu 100mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=100.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "100mm"]),
    Tool("PR-HU-50", "Promecam Ust Tutucu 50mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=50.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "50mm"]),
    Tool("PR-HU-25", "Promecam Ust Tutucu 25mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=80.0, width=25.0, manufacturer="Generic",
         tags=["promecam", "upper-holder", "25mm"]),

    # Promecam alt tutucu
    Tool("PR-HL-835", "Promecam Alt Tutucu 835mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=70.0, width=835.0, manufacturer="Generic",
         tags=["promecam", "lower-holder", "835mm"]),
    Tool("PR-HL-415", "Promecam Alt Tutucu 415mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=70.0, width=415.0, manufacturer="Generic",
         tags=["promecam", "lower-holder", "415mm"]),
    Tool("PR-HL-200", "Promecam Alt Tutucu 200mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=70.0, width=200.0, manufacturer="Generic",
         tags=["promecam", "lower-holder", "200mm"]),
    Tool("PR-HL-100", "Promecam Alt Tutucu 100mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=70.0, width=100.0, manufacturer="Generic",
         tags=["promecam", "lower-holder", "100mm"]),
    Tool("PR-HL-50", "Promecam Alt Tutucu 50mm", ToolStyle.PROMECAM, ToolType.HOLDER,
         height=70.0, width=50.0, manufacturer="Generic",
         tags=["promecam", "lower-holder", "50mm"]),

    # WT ust tutucu
    Tool("WT-HU-835", "WT Ust Tutucu 835mm", ToolStyle.WT, ToolType.HOLDER,
         height=85.0, width=835.0, manufacturer="Wila",
         tags=["wt", "upper-holder", "835mm"]),
    Tool("WT-HU-415", "WT Ust Tutucu 415mm", ToolStyle.WT, ToolType.HOLDER,
         height=85.0, width=415.0, manufacturer="Wila",
         tags=["wt", "upper-holder", "415mm"]),
    Tool("WT-HL-835", "WT Alt Tutucu 835mm", ToolStyle.WT, ToolType.HOLDER,
         height=75.0, width=835.0, manufacturer="Wila",
         tags=["wt", "lower-holder", "835mm"]),

    # European
    Tool("EU-HU-835", "Euro Ust Tutucu 835mm", ToolStyle.EUROPEAN, ToolType.HOLDER,
         height=80.0, width=835.0, manufacturer="European",
         tags=["euro", "upper-holder", "835mm"]),
    Tool("EU-HL-835", "Euro Alt Tutucu 835mm", ToolStyle.EUROPEAN, ToolType.HOLDER,
         height=70.0, width=835.0, manufacturer="European",
         tags=["euro", "lower-holder", "835mm"]),
]


# ===========================================================================
# TUM TAKIMLAR
# ===========================================================================

ALL_TOOLS: list[Tool] = (
    PROMACAM_PUNCHES + PROMACAM_DIES +
    WT_PUNCHES + WT_DIES +
    EUROPEAN_PUNCHES + EUROPEAN_DIES +
    AMERICAN_PUNCHES + AMERICAN_DIES +
    HOLDERS
)


# ===========================================================================
# YARDIMCI FONKSIYONLAR
# ===========================================================================

def get_tool(code: str) -> Optional[Tool]:
    """Kodla takim getir."""
    for t in ALL_TOOLS:
        if t.code == code:
            return t
    return None


def get_tools_by_style(style: ToolStyle) -> list[Tool]:
    """Stile gore takimlari filtrele."""
    return [t for t in ALL_TOOLS if t.style == style]


def get_tools_by_type(tool_type: ToolType) -> list[Tool]:
    """Ture gore takimlari filtrele."""
    return [t for t in ALL_TOOLS if t.tool_type == tool_type]


def get_punches(style: Optional[ToolStyle] = None) -> list[Tool]:
    """Ponsonlari getir."""
    tools = [t for t in ALL_TOOLS if t.tool_type == ToolType.PUNCH]
    if style:
        tools = [t for t in tools if t.style == style]
    return tools


def get_dies(style: Optional[ToolStyle] = None) -> list[Tool]:
    """Kaliplari getir."""
    tools = [t for t in ALL_TOOLS if t.tool_type == ToolType.DIE]
    if style:
        tools = [t for t in tools if t.style == style]
    return tools


def get_holders(style: Optional[ToolStyle] = None) -> list[Tool]:
    """Tutuculari getir."""
    tools = [t for t in ALL_TOOLS if t.tool_type == ToolType.HOLDER]
    if style:
        tools = [t for t in tools if t.style == style]
    return tools


def find_die_for_v(v_opening: float, style: Optional[ToolStyle] = None,
                   tolerance: float = 0.5) -> list[Tool]:
    """V aciligi icin uygun kalip(lar)i bul."""
    dies = get_dies(style)
    return [d for d in dies if abs(d.v_opening - v_opening) <= tolerance]


def find_punch_for_angle(angle: float, style: Optional[ToolStyle] = None,
                         tolerance: float = 2.0) -> list[Tool]:
    """Aci icin uygun ponsonu bul."""
    punches = get_punches(style)
    return [p for p in punches if abs(p.angle - angle) <= tolerance]


def recommend_tooling(thickness: float, v_opening: float, angle: float,
                      style: ToolStyle = ToolStyle.PROMECAM) -> dict:
    """Kalinlik, V ve aciya gore takim oner."""
    dies = find_die_for_v(v_opening, style, 0.5)
    punches = find_punch_for_angle(angle, style, 2.0)

    # Tonaj kontrolu
    suitable_dies = []
    for d in dies:
        if d.max_tonnage_per_m == 0 or d.max_tonnage_per_m > 100:
            suitable_dies.append(d)

    return {
        "dies": suitable_dies[:3],
        "punches": punches[:3],
        "style": style,
        "v_opening": v_opening,
        "angle": angle,
    }
