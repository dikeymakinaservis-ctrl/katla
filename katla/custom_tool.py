"""Katla - Custom Tool Designer.

Kullanici kendi ponson/kalip/tutucularini tasarlayip kaydedebilir.
Parametrik tanim + 2D/3D gorsellestirme.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
import math
import json
from pathlib import Path

from .tooling import Tool, ToolType, ToolStyle, Tool, ALL_TOOLS, get_tool


class PunchType(Enum):
    STANDARD = "standard"
    GOOSENECK_LEFT = "gooseneck_left"
    GOOSENECK_RIGHT = "gooseneck_right"
    OFFSET = "offset"
    U_PROFILE = "u_profile"
    SQUARE = "square"
    HEMMING_PRE = "hemming_pre"
    HEMMING_FINAL = "hemming_final"
    CUSTOM = "custom"


class DieType(Enum):
    SINGLE_V = "single_v"
    DOUBLE_V = "double_v"
    MULTI_V = "multi_v"
    HEEL_LESS = "heel_less"
    CONICAL = "conical"
    FLATTENING = "flattening"
    CUSTOM = "custom"


class HolderType(Enum):
    UPPER_PROMOCAM = "upper_promecam"
    UPPER_WT = "upper_wt"
    UPPER_EURO = "upper_euro"
    LOWER_PROMOCAM = "lower_promecam"
    LOWER_WT = "lower_wt"
    LOWER_EURO = "lower_euro"
    CUSTOM = "custom"


@dataclass
class ToolGeometry:
    """Takim geometrisi (parametrik)."""
    # Genel
    name: str = ""
    code: str = ""
    description: str = ""
    manufacturer: str = "Custom"

    # Boyutlar (mm)
    height: float = 0.0
    width: float = 0.0
    length: float = 0.0  # Tutucu icin

    # Ponson spesifik
    tip_angle: float = 85.0       # Ucu acisi
    tip_radius: float = 0.5       # Ucu yaricapi
    shoulder_radius: float = 2.0  # Omuz yaricapi
    punch_type: str = "standard"
    gooseneck_depth: float = 0.0  # Goz derinligi
    gooseneck_side: str = "left"  # left/right
    offset_distance: float = 0.0  # Ofset mesafesi

    # Kalip spesifik
    v_opening: float = 0.0        # V aciligi
    die_angle: float = 85.0       # Kalip acisi
    die_type: str = "single_v"
    second_v: float = 0.0         # Cift V icin ikinci V
    heel_height: float = 0.0      # Patin yuksekligi

    # Tutucu spesifik
    holder_type: str = "upper_promecam"
    holder_width: float = 0.0
    holder_height: float = 80.0
    clamp_style: str = "promecam"  # promecam, wt, euro
    segment_lengths: list[float] = field(default_factory=list)  # Segmentli icin

    # Malzeme / Kaplama
    material: str = "Tool Steel"
    hardness_hrc: float = 58.0
    coating: str = "None"  # None, TiN, TiCN, CrN, DLC

    # Uretim
    drawing_number: str = ""
    revision: str = "A"
    notes: str = ""


@dataclass
class CustomTool:
    """Ozel takim (Custom Tool)."""
    id: str
    tool_type: str  # punch, die, holder
    style: str      # promecam, wt, euro, american
    geometry: ToolGeometry
    created_at: str = ""
    modified_at: str = ""
    tags: list[str] = field(default_factory=list)
    is_favorite: bool = False

    def to_tool(self) -> 'Tool':
        """Tool sinifina cevir."""
        from .tooling import Tool, ToolType, ToolStyle
        from . import tooling

        # Stil map
        style_map = {
            "promecam": tooling.ToolStyle.PROMECAM,
            "wt": tooling.ToolStyle.WT,
            "euro": tooling.ToolStyle.EUROPEAN,
            "american": tooling.ToolStyle.AMERICAN,
        }

        g = self.geometry
        t = Tool(
            code=g.code,
            name=g.name,
            style=style_map.get(self.style.lower(), tooling.ToolStyle.PROMECAM),
            tool_type=tooling.ToolType.PUNCH if self.tool_type == "punch"
            else tooling.ToolType.DIE if self.tool_type == "die"
            else tooling.ToolType.HOLDER,
            manufacturer=g.manufacturer,
            height=g.height,
            width=g.width,
            length=g.length,
            angle=g.tip_angle if self.tool_type == "punch" else g.die_angle,
            tip_r=g.tip_radius,
            shoulder_r=g.shoulder_radius,
            punch_type=g.punch_type,
            tip_angle=g.tip_angle,
            gooseneck_depth=g.gooseneck_depth,
            gooseneck_side=g.gooseneck_side,
            offset_distance=g.offset_distance,
            v_opening=g.v_opening,
            die_type=g.die_type,
            die_angle=g.die_angle,
            second_v=g.second_v,
            heel_height=g.heel_height,
            holder_type=g.holder_type,
            holder_width=g.holder_width,
            holder_height=g.holder_height,
            clamp_style=g.clamp_style,
            segment_lengths=g.segment_lengths,
            description=g.description,
        )
        return t

    def to_json(self) -> str:
        """JSON serilestirme."""
        data = {
            "id": self.id,
            "tool_type": self.tool_type,
            "style": self.style,
            "geometry": {
                "name": self.geometry.name,
                "code": self.geometry.code,
                "description": self.geometry.description,
                "manufacturer": self.geometry.manufacturer,
                "height": self.geometry.height,
                "width": self.geometry.width,
                "length": self.geometry.length,
                "tip_angle": self.geometry.tip_angle,
                "tip_radius": self.geometry.tip_radius,
                "shoulder_radius": self.geometry.shoulder_radius,
                "punch_type": self.geometry.punch_type,
                "gooseneck_depth": self.geometry.gooseneck_depth,
                "gooseneck_side": self.geometry.gooseneck_side,
                "offset_distance": self.geometry.offset_distance,
                "v_opening": self.geometry.v_opening,
                "die_angle": self.geometry.die_angle,
                "die_type": self.geometry.die_type,
                "second_v": self.geometry.second_v,
                "heel_height": self.geometry.heel_height,
                "holder_type": self.geometry.holder_type,
                "holder_width": self.geometry.holder_width,
                "holder_height": self.geometry.holder_height,
                "clamp_style": self.geometry.clamp_style,
                "segment_lengths": self.geometry.segment_lengths,
                "material": self.geometry.material,
                "hardness_hrc": self.geometry.hardness_hrc,
                "coating": self.geometry.coating,
                "drawing_number": self.geometry.drawing_number,
                "revision": self.geometry.revision,
                "notes": self.geometry.notes,
            },
            "created_at": self.created_at,
            "modified_at": self.modified_at,
            "tags": self.tags,
            "is_favorite": self.is_favorite,
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> 'CustomTool':
        data = json.loads(json_str)
        geom_data = data["geometry"]
        geom = ToolGeometry(
            name=geom_data.get("name", ""),
            code=geom_data.get("code", ""),
            description=geom_data.get("description", ""),
            manufacturer=geom_data.get("manufacturer", "Custom"),
            height=geom_data.get("height", 0.0),
            width=geom_data.get("width", 0.0),
            length=geom_data.get("length", 0.0),
            tip_angle=geom_data.get("tip_angle", 85.0),
            tip_radius=geom_data.get("tip_radius", 0.5),
            shoulder_radius=geom_data.get("shoulder_radius", 2.0),
            punch_type=geom_data.get("punch_type", "standard"),
            gooseneck_depth=geom_data.get("gooseneck_depth", 0.0),
            gooseneck_side=geom_data.get("gooseneck_side", "left"),
            offset_distance=geom_data.get("offset_distance", 0.0),
            v_opening=geom_data.get("v_opening", 0.0),
            die_angle=geom_data.get("die_angle", 85.0),
            die_type=geom_data.get("die_type", "single_v"),
            second_v=geom_data.get("second_v", 0.0),
            heel_height=geom_data.get("heel_height", 0.0),
            holder_type=geom_data.get("holder_type", "upper_promecam"),
            holder_width=geom_data.get("holder_width", 0.0),
            holder_height=geom_data.get("holder_height", 80.0),
            clamp_style=geom_data.get("clamp_style", "promecam"),
            segment_lengths=geom_data.get("segment_lengths", []),
            material=geom_data.get("material", "Tool Steel"),
            hardness_hrc=geom_data.get("hardness_hrc", 58.0),
            coating=geom_data.get("coating", "None"),
            drawing_number=geom_data.get("drawing_number", ""),
            revision=geom_data.get("revision", "A"),
            notes=geom_data.get("notes", ""),
        )
        return cls(
            id=data["id"],
            tool_type=data["tool_type"],
            style=data["style"],
            geometry=geom,
            created_at=data.get("created_at", ""),
            modified_at=data.get("modified_at", ""),
            tags=data.get("tags", []),
            is_favorite=data.get("is_favorite", False),
        )


# ---------------------------------------------------------------------------
# Takim Kutuphanesi Yoneticisi
# ---------------------------------------------------------------------------

class CustomToolLibrary:
    """Ozel takim kutuphanesi (JSON dosya tabanli)."""

    def __init__(self, path: Path = None):
        if path is None:
            path = Path.home() / ".katla" / "custom_tools.json"
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.tools: dict[str, CustomTool] = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for item in data.get("tools", []):
                    tool = CustomTool.from_json(json.dumps(item))
                    self.tools[tool.id] = tool
            except Exception:
                self.tools = {}

    def save(self):
        data = {"tools": [json.loads(t.to_json()) for t in self.tools.values()]}
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def add(self, tool: CustomTool) -> CustomTool:
        self.tools[tool.id] = tool
        self.save()
        return tool

    def get(self, tool_id: str) -> Optional[CustomTool]:
        return self.tools.get(tool_id)

    def get_all(self) -> list[CustomTool]:
        return list(self.tools.values())

    def get_by_type(self, tool_type: str) -> list[CustomTool]:
        return [t for t in self.tools.values() if t.tool_type == tool_type]

    def get_by_style(self, style: str) -> list[CustomTool]:
        return [t for t in self.tools.values() if t.style.lower() == style.lower()]

    def search(self, query: str) -> list[CustomTool]:
        q = query.lower()
        return [t for t in self.tools.values()
                if q in t.geometry.name.lower()
                or q in t.geometry.code.lower()
                or q in t.geometry.description.lower()
                or any(q in tag.lower() for tag in t.tags)]

    def delete(self, tool_id: str) -> bool:
        if tool_id in self.tools:
            del self.tools[tool_id]
            self.save()
            return True
        return False

    def update(self, tool: CustomTool) -> CustomTool:
        tool.modified_at = __import__('datetime').datetime.now().isoformat()
        self.tools[tool.id] = tool
        self.save()
        return tool


# ---------------------------------------------------------------------------
# Parametrik Takim Olusturucular (Factory)
# ---------------------------------------------------------------------------

def create_standard_punch(code: str, name: str, height: float = 120.0,
                          width: float = 15.0, tip_angle: float = 85.0,
                          tip_r: float = 0.5, shoulder_r: float = 2.0,
                          style: str = "promecam") -> CustomTool:
    """Standart ponson olustur."""
    import uuid
    from datetime import datetime

    geom = ToolGeometry(
        name=name, code=code, height=height, width=width,
        tip_angle=tip_angle, tip_radius=tip_r, shoulder_radius=shoulder_r,
        punch_type="standard", style=style,
    )
    return CustomTool(
        id=str(uuid.uuid4())[:8],
        tool_type="punch",
        style=style,
        geometry=geom,
        created_at=datetime.now().isoformat(),
        modified_at=datetime.now().isoformat(),
    )


def create_gooseneck_punch(code: str, name: str, height: float = 150.0,
                           width: float = 20.0, tip_angle: float = 85.0,
                           side: str = "left", depth: float = 50.0,
                           style: str = "promecam") -> CustomTool:
    """Goz ponsonu olustur."""
    import uuid
    from datetime import datetime

    geom = ToolGeometry(
        name=name, code=code, height=height, width=width,
        tip_angle=tip_angle, tip_radius=0.5, shoulder_radius=2.0,
        punch_type="gooseneck_left" if side == "left" else "gooseneck_right",
        gooseneck_depth=depth, gooseneck_side=side,
    )
    return CustomTool(
        id=__import__('uuid').uuid4().hex[:8],
        tool_type="punch",
        style=style,
        geometry=geom,
        created_at=__import__('datetime').datetime.now().isoformat(),
        modified_at=__import__('datetime').datetime.now().isoformat(),
    )


def create_single_v_die(code: str, name: str, v_opening: float,
                        height: float = 60.0, width: float = 0.0,
                        die_angle: float = 85.0,
                        style: str = "promecam") -> CustomTool:
    """Tek V kalip olustur."""
    import uuid
    from datetime import datetime

    if width == 0.0:
        width = v_opening * 1.5  # yaklasik

    geom = ToolGeometry(
        name=name, code=code, height=height, width=width,
        v_opening=v_opening, die_angle=die_angle,
        die_type="single_v",
    )
    return CustomTool(
        id=__import__('uuid').uuid4().hex[:8],
        tool_type="die",
        style=style,
        geometry=geom,
        created_at=__import__('datetime').datetime.now().isoformat(),
        modified_at=__import__('datetime').datetime.now().isoformat(),
    )


def create_double_v_die(code: str, name: str, v1: float, v2: float,
                        height: float = 75.0, width: float = 0.0,
                        style: str = "promecam") -> CustomTool:
    """Cift V kalip olustur."""
    import uuid
    from datetime import datetime

    if width == 0.0:
        width = max(v1, v2) * 1.5

    geom = ToolGeometry(
        name=name, code=code, height=height, width=width,
        v_opening=v1, die_angle=85.0,
        die_type="double_v",
        second_v=v2,
    )
    return CustomTool(
        id=__import__('uuid').uuid4().hex[:8],
        tool_type="die",
        style=style,
        geometry=geom,
        created_at=__import__('datetime').datetime.now().isoformat(),
        modified_at=__import__('datetime').datetime.now().isoformat(),
    )


def create_promecam_upper_holder(code: str, name: str, width: float,
                                 height: float = 80.0,
                                 segments: list[float] = None) -> CustomTool:
    """Promecam ust tutucu."""
    import uuid
    from datetime import datetime

    if segments is None:
        segments = [10, 15, 20, 40, 50, 100, 200, 400]

    geom = ToolGeometry(
        name=name, code=code, height=height, width=width, length=width,
        holder_type="upper_promecam", clamp_style="promecam",
        holder_width=width, holder_height=80.0,
        segment_lengths=segments,
    )
    return CustomTool(
        id=__import__('uuid').uuid4().hex[:8],
        tool_type="holder",
        style="promecam",
        geometry=geom,
        created_at=__import__('datetime').datetime.now().isoformat(),
        modified_at=__import__('datetime').datetime.now().isoformat(),
    )


# ---------------------------------------------------------------------------
# Takim Doğrulama (Validation)
# ---------------------------------------------------------------------------

@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_tool_geometry(geom: ToolGeometry) -> ValidationResult:
    """Takim geometrisini dogrula."""
    errors = []
    warnings = []

    if geom.height <= 0:
        errors.add("Yukseklik pozitif olmali")
    if geom.width <= 0:
        errors.add("Genislik pozitif olmali")

    if geom.tip_angle <= 0 or geom.tip_angle >= 180:
        errors.add("Uc acisi 0-180 arasinda olmali")

    if geom.tool_type == "punch":
        if geom.tip_radius < 0:
            errors.add("Uc yaricapi negatif olamaz")
        if geom.tip_radius > geom.width / 2:
            warnings.add("Uc yaricapi genisligin yarisindan buyuk")

    if geom.v_opening > 0:
        if geom.v_opening < 4:
            warnings.add("V aciligi cok kucuk (< 4mm)")
        if geom.height < geom.v_opening * 0.8:
            warnings.add("Kalip yuksekligi V aciligi icin dusuk olabilir")

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Kutuphane Dosyasi Yolu
# ---------------------------------------------------------------------------

DEFAULT_LIBRARY_PATH = Path.home() / ".katla" / "custom_tools.json"


def get_tool_library(path: Path = None) -> 'CustomToolLibrary':
    """Global kutuphane ornegi."""
    global _tool_library
    if '_tool_library' not in globals() or _tool_library is None:
        _tool_library = CustomToolLibrary(path)
    return _tool_library