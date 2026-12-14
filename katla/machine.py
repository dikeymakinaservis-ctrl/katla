"""Katla - Makine veritabani ve pres fren modeli.

BENDIQ'deki makine modeline dayanir: cati, ram, tabla, crowning,
klemeler, tutucular, destek kollar, panel, pedal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class ToolStyle(Enum):
    """Tutucu stilleri."""
    PROMECAM = "promecam"
    WT = "wt"
    EUROPEAN = "european"
    AMERICAN = "american"


class MachineType(Enum):
    """Makine turleri."""
    HYDRAULIC = "hydraulic"
    ELECTRIC = "electric"
    HYBRID = "hybrid"
    MANUAL = "manual"


@dataclass
class FrameSpec:
    """Cati (frame) oezellikleri."""
    throat_depth: float = 410.0      # Bogaz derinligi (mm)
    gap: float = 2600.0              # Aralik (kolonlar arasi) (mm)
    bed_length: float = 3000.0       # Tabla uzunlugu (mm)
    table_height: float = 900.0      # Tabla yuksekligi (mm)
    daylight: float = 530.0          # Gunisigi (max aciklik) (mm)
    overall_height: float = 2980.0   # Toplam yukseklik (mm)
    frame_thick: float = 60.0        # Cati kalinligi (mm)
    frame_behind: float = 450.0      # Cati arka mesafe (mm)
    frame_front: float = 220.0       # Cati on mesafe (mm)
    throat_above: float = 150.0      # Bogaz ustu mesafe (mm)
    support_arms_count: int = 2
    support_arm_x0: float = 40.0
    support_arm_x1: float = 360.0
    support_arm_top: float = -60.0
    support_arm_h: float = 40.0
    support_arm_w: float = 50.0


@dataclass
class RamSpec:
    """Ram (ust kiris) oezellikleri."""
    beam_thick: float = 80.0         # Kiris kalinligi (mm)
    ram_min: float = 650.0           # Minimum ram pozisyonu (mm)
    crown_h: float = 380.0           # Crowning yuksekligi (mm)
    crown_clear: float = 40.0        # Crowning ayrigi (mm)


@dataclass
class ClampSpec:
    """Kleme (ust tutucu) oezellikleri."""
    h: float = 70.0                  # Yukseklik (mm)
    half_x: float = 32.0             # Yarim genislik (mm)
    count: int = 16                  # Kleme sayisi
    fill: float = 0.82               # Doluluk orani
    lever_x: float = 14.0            # Kol genisligi (mm)
    lever_h: float = 26.0            # Kol yuksekligi (mm)


@dataclass
class HolderSpec:
    """Tutucu (alt/ust) oezellikleri."""
    h: float = 40.0                  # Yukseklik (mm)
    half_x: float = 45.0             # Yarim genislik (mm)


@dataclass
class WTClampSpec:
    """WT (Wila/Trumpf) klemasi."""
    half_x: float = 32.0
    above: float = 30.0


@dataclass
class WTRailSpec:
    """WT ray oezellikleri."""
    below: float = 15.0


@dataclass
class BedClampSpec:
    """Tabla klemasi (alt)."""
    w: float = 12.0
    h: float = 14.0
    bolt: float = 16.0
    bolt_out: float = 8.0
    pitch: float = 150.0


@dataclass
class PanelSpec:
    """Kontrol paneli."""
    w: float = 540.0
    h: float = 390.0
    d: float = 80.0
    x: float = 650.0
    eye: float = 1500.0


@dataclass
class FootPedalSpec:
    """Ayak pedali."""
    x: float = 620.0
    w: float = 300.0
    d: float = 280.0
    h: float = 190.0


@dataclass
class Machine:
    """Tam pres fren makinesi tanimi."""
    name: str
    manufacturer: str
    tonnage: float                   # Tonaj (ton)
    bending_length: float            # Büküm uzunlugu (mm)
    machine_type: MachineType = MachineType.HYDRAULIC
    frame: FrameSpec = field(default_factory=FrameSpec)
    ram: RamSpec = field(default_factory=RamSpec)
    clamp: ClampSpec = field(default_factory=ClampSpec)
    holder: HolderSpec = field(default_factory=HolderSpec)
    wt_clamp: WTClampSpec = field(default_factory=WTClampSpec)
    wt_rail: WTRailSpec = field(default_factory=WTRailSpec)
    bed_clamp: BedClampSpec = field(default_factory=BedClampSpec)
    panel: PanelSpec = field(default_factory=PanelSpec)
    foot_pedal: FootPedalSpec = field(default_factory=FootPedalSpec)
    upper_tool_style: ToolStyle = ToolStyle.PROMECAM
    lower_tool_style: ToolStyle = ToolStyle.PROMECAM
    # Hesaplanan / uretilen
    throat_depth: float = 0.0
    gap: float = 0.0
    bed_length: float = 0.0
    table_height: float = 0.0
    daylight: float = 0.0
    overall_height: float = 0.0

    def __post_init__(self):
        self.throat_depth = self.frame.throat_depth
        self.gap = self.frame.gap
        self.bed_length = self.frame.bed_length
        self.table_height = self.frame.table_height
        self.daylight = self.frame.daylight
        self.overall_height = self.frame.overall_height


# ---------------------------------------------------------------------------
# Oem makine kutuphanesi (ornekler)
# ---------------------------------------------------------------------------

MACHINES: dict[str, Machine] = {
    "Generic 100t/3100": Machine(
        name="Generic 100t/3100",
        manufacturer="Generic",
        tonnage=100.0,
        bending_length=3100.0,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=2600.0,
            bed_length=3100.0,
            table_height=900.0,
            daylight=530.0,
            overall_height=2980.0,
        ),
    ),
    "Generic 175t/4100": Machine(
        name="Generic 175t/4100",
        manufacturer="Generic",
        tonnage=175.0,
        bending_length=4100.0,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=3600.0,
            bed_length=4100.0,
            table_height=900.0,
            daylight=530.0,
            overall_height=3100.0,
        ),
    ),
    "Generic 220t/4100": Machine(
        name="Generic 220t/4100",
        manufacturer="Generic",
        tonnage=220.0,
        bending_length=4100.0,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=3600.0,
            bed_length=4100.0,
            table_height=920.0,
            daylight=550.0,
            overall_height=3200.0,
        ),
        ram=RamSpec(beam_thick=100.0, ram_min=700.0, crown_h=420.0, crown_clear=50.0),
        clamp=ClampSpec(h=80.0, half_x=35.0, count=20, fill=0.85),
    ),
    "Generic 320t/6100": Machine(
        name="Generic 320t/6100",
        manufacturer="Generic",
        tonnage=320.0,
        bending_length=6100.0,
        frame=FrameSpec(
            throat_depth=500.0,
            gap=5100.0,
            bed_length=6100.0,
            table_height=950.0,
            daylight=600.0,
            overall_height=3600.0,
            frame_thick=80.0,
            frame_behind=500.0,
        ),
        ram=RamSpec(beam_thick=120.0, ram_min=800.0, crown_h=500.0, crown_clear=60.0),
        clamp=ClampSpec(h=90.0, half_x=40.0, count=24, fill=0.88),
    ),
    "TRUMPF TruBend 5130": Machine(
        name="TruBend 5130",
        manufacturer="TRUMPF",
        tonnage=130.0,
        bending_length=3050.0,
        frame=FrameSpec(
            throat_depth=420.0,
            gap=2550.0,
            bed_length=3050.0,
            table_height=900.0,
            daylight=520.0,
            overall_height=2950.0,
            frame_thick=55.0,
        ),
        ram=RamSpec(beam_thick=75.0, ram_min=620.0, crown_h=360.0, crown_clear=35.0),
        clamp=ClampSpec(h=68.0, half_x=30.0, count=14, fill=0.80),
        upper_tool_style=ToolStyle.WT,
        lower_tool_style=ToolStyle.WT,
    ),
    "TRUMPF TruBend 7036": Machine(
        name="TruBend 7036",
        manufacturer="TRUMPF",
        tonnage=360.0,
        bending_length=4000.0,
        frame=FrameSpec(
            throat_depth=420.0,
            gap=3500.0,
            bed_length=4000.0,
            table_height=920.0,
            daylight=550.0,
            overall_height=3300.0,
        ),
        ram=RamSpec(beam_thick=110.0, ram_min=750.0, crown_h=450.0, crown_clear=45.0),
        upper_tool_style=ToolStyle.WT,
        lower_tool_style=ToolStyle.WT,
    ),
    "Bystronic Xpert 150/3100": Machine(
        name="Xpert 150/3100",
        manufacturer="Bystronic",
        tonnage=150.0,
        bending_length=3100.0,
        frame=FrameSpec(
            throat_depth=415.0,
            gap=2600.0,
            bed_length=3100.0,
            table_height=900.0,
            daylight=530.0,
            overall_height=3000.0,
        ),
        ram=RamSpec(beam_thick=85.0, ram_min=650.0, crown_h=380.0, crown_clear=40.0),
        clamp=ClampSpec(h=72.0, half_x=32.0, count=16, fill=0.83),
    ),
    "Bystronic Xpert 400/6100": Machine(
        name="Xpert 400/6100",
        manufacturer="Bystronic",
        tonnage=400.0,
        bending_length=6100.0,
        frame=FrameSpec(
            throat_depth=500.0,
            gap=5100.0,
            bed_length=6100.0,
            table_height=950.0,
            daylight=600.0,
            overall_height=3700.0,
            frame_thick=90.0,
        ),
        ram=RamSpec(beam_thick=130.0, ram_min=850.0, crown_h=520.0, crown_clear=50.0),
        clamp=ClampSpec(h=95.0, half_x=42.0, count=28, fill=0.90),
    ),
    "Amada HFE 100-3": Machine(
        name="HFE 100-3",
        manufacturer="Amada",
        tonnage=100.0,
        bending_length=3100.0,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=2600.0,
            bed_length=3100.0,
            table_height=880.0,
            daylight=510.0,
            overall_height=2900.0,
        ),
        ram=RamSpec(beam_thick=70.0, ram_min=600.0, crown_h=350.0, crown_clear=30.0),
    ),
    "Amada HFE 220-4": Machine(
        name="HFE 220-4",
        manufacturer="Amada",
        tonnage=220.0,
        bending_length=4100.0,
        frame=FrameSpec(
            throat_depth=420.0,
            gap=3600.0,
            bed_length=4100.0,
            table_height=920.0,
            daylight=540.0,
            overall_height=3150.0,
        ),
        ram=RamSpec(beam_thick=95.0, ram_min=700.0, crown_h=400.0, crown_clear=40.0),
    ),
    "LVD PPEB 100/3100": Machine(
        name="PPEB 100/3100",
        manufacturer="LVD",
        tonnage=100.0,
        bending_length=3100.0,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=2600.0,
            bed_length=3100.0,
            table_height=890.0,
            daylight=520.0,
            overall_height=2950.0,
        ),
    ),
    "LVD PPEB 350/6100": Machine(
        name="PPEB 350/6100",
        manufacturer="LVD",
        tonnage=350.0,
        bending_length=6100.0,
        frame=FrameSpec(
            throat_depth=500.0,
            gap=5100.0,
            bed_length=6100.0,
            table_height=950.0,
            daylight=600.0,
            overall_height=3600.0,
        ),
        ram=RamSpec(beam_thick=125.0, ram_min=800.0, crown_h=480.0, crown_clear=50.0),
    ),
    "Salvagnini P4Xe 100/3100": Machine(
        name="P4Xe 100/3100",
        manufacturer="Salvagnini",
        tonnage=100.0,
        bending_length=3100.0,
        machine_type=MachineType.HYBRID,
        frame=FrameSpec(
            throat_depth=410.0,
            gap=2600.0,
            bed_length=3100.0,
            table_height=880.0,
            daylight=510.0,
            overall_height=2850.0,
        ),
        ram=RamSpec(beam_thick=65.0, ram_min=580.0, crown_h=340.0, crown_clear=30.0),
    ),
    "Prima Power eP 1350": Machine(
        name="eP 1350",
        manufacturer="Prima Power",
        tonnage=135.0,
        bending_length=3050.0,
        machine_type=MachineType.ELECTRIC,
        frame=FrameSpec(
            throat_depth=415.0,
            gap=2550.0,
            bed_length=3050.0,
            table_height=900.0,
            daylight=520.0,
            overall_height=2900.0,
        ),
        ram=RamSpec(beam_thick=70.0, ram_min=600.0, crown_h=350.0, crown_clear=35.0),
    ),
}


def get_machine(name: str) -> Machine:
    """Isimle makine getir, yoksa generic dondur."""
    return MACHINES.get(name, MACHINES["Generic 100t/3100"])


def list_machines() -> list[Machine]:
    """Tum makineleri listele."""
    return list(MACHINES.values())


def machines_by_tonnage(min_ton: float = 0, max_ton: float = 10000) -> list[Machine]:
    """Tonaj araligina gore filtrele."""
    return [m for m in MACHINES.values() if min_ton <= m.tonnage <= max_ton]


def machines_by_length(min_len: float = 0, max_len: float = 10000) -> list[Machine]:
    """Bukum uzunluguna gore filtrele."""
    return [m for m in MACHINES.values() if min_len <= m.bending_length <= max_len]