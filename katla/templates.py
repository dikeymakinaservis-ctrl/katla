"""Katla - Project Templates & Batch Processing.

Sablon projeler, toplu isleme, tekrar eden isler icin otomasyon.
"""

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum
from datetime import datetime
from pathlib import Path
import json
import uuid
from copy import deepcopy

from .core import ProfileSegment
from .profiles import ProfileCalculation, calculate_profile, create_profile_segments
from .jobs import Job, JobType, JobStatus, JobStore, get_job_store
from .cost_estimation import CostEstimate, estimate_total_cost
from .simulation import SimulationConfig, simulate_bending
from .cnc_export import export_cnc, CNCFormat


class TemplateCategory(Enum):
    SINGLE_BEND = "single_bend"
    PROFILE = "profile"
    CONE = "cone"
    BATCH = "batch"


@dataclass
class TemplateParameter:
    """Sablon parametresi (degisken)."""
    name: str                    # Parametre adi
    label: str                   # Gorunen ad
    type: str                    # "float", "int", "str", "bool", "choice"
    default: Any                 # Varsayilan deger
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    choices: list[str] = field(default_factory=list)  # type "choice" icin
    description: str = ""
    required: bool = True


@dataclass
class ProjectTemplate:
    """Proje sablonu."""
    id: str
    name: str
    category: TemplateCategory
    description: str = ""
    version: str = "1.0"
    author: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    tags: list[str] = field(default_factory=list)
    is_public: bool = False

    # Sablon parametreleri
    parameters: list[TemplateParameter] = field(default_factory=list)

    # Varsayilan degerler (sablon icerigi)
    defaults: dict = field(default_factory=dict)

    # Cikti ayarlari
    output_formats: list[str] = field(default_factory=lambda: ["pdf", "dxf", "cnc"])
    default_cnc_format: str = "generic"

    def instantiate(self, values: dict) -> dict:
        """Sablonu degerlerle ornekle (degiskenleri yerine koy)."""
        result = deepcopy(self.defaults)

        # Parametreleri uygula
        for param in self.parameters:
            if param.name in values:
                self._set_nested(result, param.name, values[param.name])

        return result

    def _set_nested(self, obj: dict, key: str, value: Any):
        """Ic ice anahtari ayarla (nokta notasyonu: 'bend.thickness')."""
        parts = key.split('.')
        current = obj
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        current[parts[-1]] = value

    def validate(self, values: dict) -> list[str]:
        """Girilen degerleri dogrula."""
        errors = []
        for param in self.parameters:
            if param.required and param.name not in values:
                errors.add(f"Gerekli parametre eksik: {param.label}")
                continue
            if param.name in values:
                val = values[param.name]
                if param.type in ("float", "int"):
                    try:
                        num = float(val)
                        if param.min_val is not None and num < param.min_val:
                            errors.add(f"{param.label}: minimum {param.min_val}")
                        if param.max_val is not None and num > param.max_val:
                            errors.add(f"{param.label}: maksimum {param.max_val}")
                    except ValueError:
                        errors.add(f"{param.label}: sayisal deger bekleniyor")
                elif param.type == "choice" and val not in param.choices:
                    errors.add(f"{param.label}: gecersiz secim")
        return errors


# ---------------------------------------------------------------------------
# Hazir Sablonlar
# ---------------------------------------------------------------------------

def create_standard_bend_template() -> ProjectTemplate:
    """Standart tek büküm sablonu."""
    return ProjectTemplate(
        id="std_bend",
        name="Standart Tek Büküm",
        category=TemplateCategory.SINGLE_BEND,
        description="Tek büküm icin hizli hesaplama (malzeme, kalinlik, V kalip, aci, kanatlar)",
        parameters=[
            TemplateParameter("material", "Malzeme", "choice",
                              "S235 Yumusak Celik",
                              choices=["S235 Yumusak Celik", "S355 Yapi Celigi", "Galvanizli Celik",
                                       "Paslanmaz 304", "Paslanmaz 316", "Aluminyum 5754", "Aluminyum 6061"]),
            TemplateParameter("thickness", "Kalinlik (mm)", "float", 3.0, 0.5, 50.0),
            TemplateParameter("v_die", "V Kalip (mm)", "float", 24.0, 4.0, 200.0),
            TemplateParameter("radius", "Ic Yaricap (mm)", "float", 3.0, 0.2, 50.0),
            TemplateParameter("angle", "Bukum Acisi (derece)", "float", 90.0, 1.0, 170.0),
            TemplateParameter("leg_a", "Kanat A (mm)", "float", 50.0, 5.0, 2000.0),
            TemplateParameter("leg_b", "Kanat B (mm)", "float", 50.0, 5.0, 2000.0),
            TemplateParameter("length_m", "Bukum Boyu (m)", "float", 1.0, 0.01, 10.0),
            TemplateParameter("punch_code", "Ponson Kodu", "str", "PR-01"),
            TemplateParameter("die_code", "Kalip Kodu", "str", "PR-D24"),
        ],
        defaults={
            "job_type": "single_bend",
            "machine": "Generic 100t/3100",
            "output_formats": ["pdf", "dxf", "cnc"],
        },
    )


def create_u_channel_template() -> ProjectTemplate:
    """U-kanal profili sablonu."""
    return ProjectTemplate(
        id="u_channel",
        name="U-Kanal Profili",
        category=TemplateCategory.PROFILE,
        description="U-kanal profili icin parametrik hesaplama (taban, kanat, aci)",
        parameters=[
            TemplateParameter("material", "Malzeme", "choice",
                              "S235 Yumusak Celik",
                              choices=["S235 Yumusak Celik", "S355 Yapi Celigi", "Galvanizli Celik",
                                       "Paslanmaz 304", "Aluminyum 5754"]),
            TemplateParameter("thickness", "Kalinlik (mm)", "float", 2.0, 0.5, 20.0),
            TemplateParameter("v_die", "V Kalip (mm)", "float", 16.0, 4.0, 100.0),
            TemplateParameter("radius", "Ic Yaricap (mm)", "float", 2.0, 0.2, 20.0),
            TemplateParameter("base", "Taban Genisligi (mm)", "float", 100.0, 10.0, 1000.0),
            TemplateParameter("leg", "Kanat Yuksekligi (mm)", "float", 50.0, 5.0, 500.0),
            TemplateParameter("angle", "Bukum Acisi (derece)", "float", 90.0, 30.0, 150.0),
            TemplateParameter("punch_code", "Ponson Kodu", "str", "PR-01"),
            TemplateParameter("die_code", "Kalip Kodu", "str", "PR-D16"),
        ],
        defaults={
            "job_type": "profile",
            "profile_type": "u_channel",
            "machine": "Generic 100t/3100",
        },
    )


def create_omega_template() -> ProjectTemplate:
    """Omega/Sapka profili sablonu."""
    return ProjectTemplate(
        id="omega",
        name="Omega / Sapka Profili",
        category=TemplateCategory.PROFILE,
        description="Omega (sapka) profili icin parametrik hesaplama",
        parameters=[
            TemplateParameter("material", "Malzeme", "choice",
                              "S235 Yumusak Celik",
                              choices=["S235 Yumusak Celik", "S355 Yapi Celigi", "Galvanizli Celik",
                                       "Paslanmaz 304", "Aluminyum 5754"]),
            TemplateParameter("thickness", "Kalinlik (mm)", "float", 2.0, 0.5, 20.0),
            TemplateParameter("v_die", "V Kalip (mm)", "float", 16.0, 4.0, 100.0),
            TemplateParameter("radius", "Ic Yaricap (mm)", "float", 2.0, 0.2, 20.0),
            TemplateParameter("base", "Taban Genisligi (mm)", "float", 100.0, 10.0, 1000.0),
            TemplateParameter("leg1", "Ilk Kanat (mm)", "float", 30.0, 5.0, 200.0),
            TemplateParameter("leg2", "Ic Kanat (mm)", "float", 40.0, 5.0, 200.0),
            TemplateParameter("leg3", "Son Kanat (mm)", "float", 30.0, 5.0, 200.0),
            TemplateParameter("angle", "Bukum Acisi (derece)", "float", 90.0, 30.0, 150.0),
        ],
        defaults={
            "job_type": "profile",
            "profile_type": "omega",
        },
    )


def create_cone_template() -> ProjectTemplate:
    """Koni acinimi sablonu."""
    return ProjectTemplate(
        id="cone",
        name="Kesik Koni Acinimi",
        category=TemplateCategory.CONE,
        description="Kesik koni acinimi (buyuk cap, kucuk cap, yukseklik, kalinlik, parca sayisi)",
        parameters=[
            TemplateParameter("material", "Malzeme", "choice",
                              "S235 Yumusak Celik",
                              choices=["S235 Yumusak Celik", "S355 Yapi Celigi", "Paslanmaz 304", "Aluminyum 5754"]),
            TemplateParameter("thickness", "Kalinlik (mm)", "float", 1.5, 0.5, 10.0),
            TemplateParameter("d1", "Buyuk Cap D1 (mm)", "float", 300.0, 50.0, 2000.0),
            TemplateParameter("d2", "Kucuk Cap D2 (mm)", "float", 150.0, 10.0, 1500.0),
            TemplateParameter("height", "Yukseklik H (mm)", "float", 200.0, 10.0, 2000.0),
            TemplateParameter("pieces", "Parca Sayisi", "int", 1, 1, 8),
            TemplateParameter("inner_ref", "Ic Olcu Referansi", "bool", False),
        ],
        defaults={
            "job_type": "cone",
        },
    )


def create_batch_template() -> ProjectTemplate:
    """Toplu isleme sablonu."""
    return ProjectTemplate(
        id="batch_process",
        name="Toplu Isleme (Batch)",
        category=TemplateCategory.BATCH,
        description="Ayni parametrelerle farkli boyutlarda parcacik toplu isleme",
        parameters=[
            TemplateParameter("material", "Malzeme", "choice",
                              "S235 Yumusak Celik",
                              choices=["S235 Yumusak Celik", "S355 Yapi Celigi", "Galvanizli Celik",
                                       "Paslanmaz 304", "Aluminyum 5754"]),
            TemplateParameter("thickness", "Kalinlik (mm)", "float", 3.0, 0.5, 50.0),
            TemplateParameter("v_die", "V Kalip (mm)", "float", 24.0, 4.0, 200.0),
            TemplateParameter("radius", "Ic Yaricap (mm)", "float", 3.0, 0.2, 50.0),
            TemplateParameter("angle", "Bukum Acisi", "float", 90.0, 1.0, 170.0),
            TemplateParameter("legs_csv", "Kanat Ciftleri (CSV: a1,b1;a2,b2;...)", "str",
                              "50,50;60,40;80,80",
                              description="Noktali virgul ile ayrilmis kanat ciftleri"),
            TemplateParameter("punch_code", "Ponson Kodu", "str", "PR-01"),
            TemplateParameter("die_code", "Kalip Kodu", "str", "PR-D24"),
        ],
        defaults={
            "job_type": "batch",
        },
    )


# Tum sablonlar
BUILTIN_TEMPLATES = {
    "std_bend": create_standard_bend_template(),
    "u_channel": create_u_channel_template(),
    "omega": create_omega_template(),
    "cone": create_cone_template(),
    "batch": create_batch_template(),
}


# ---------------------------------------------------------------------------
# Sablon Yoneticisi
# ---------------------------------------------------------------------------

class TemplateManager:
    """Sablon yoneticisi (dosya + yerel)."""

    def __init__(self, path: Path = None):
        if path is None:
            path = Path.home() / ".katla" / "templates.json"
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.templates: dict[str, ProjectTemplate] = {}
        self.load()

    def load(self):
        # Once yerel sablonlari yukle
        self.templates = BUILTIN_TEMPLATES.copy()

        # Sonra kullanici sablonlarini
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for item in data.get("templates", []):
                    t = self._dict_to_template(item)
                    self.templates[t.id] = t
            except Exception:
                pass

    def save(self):
        data = {"templates": [self._template_to_dict(t) for t in self.templates.values()
                              if t.id not in BUILTIN_TEMPLATES]}
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def _template_to_dict(self, t: ProjectTemplate) -> dict:
        return {
            "id": t.id,
            "name": t.name,
            "category": t.category.value,
            "description": t.description,
            "version": t.version,
            "author": t.author,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
            "tags": t.tags,
            "is_public": t.is_public,
            "parameters": [
                {
                    "name": p.name, "label": p.label, "type": p.type,
                    "default": p.default, "min_val": p.min_val, "max_val": p.max_val,
                    "choices": p.choices, "description": p.description, "required": p.required,
                } for p in t.parameters
            ],
            "defaults": t.defaults,
            "output_formats": t.output_formats,
            "default_cnc_format": t.default_cnc_format,
        }

    def _dict_to_template(self, data: dict) -> ProjectTemplate:
        t = ProjectTemplate(
            id=data["id"],
            name=data["name"],
            category=TemplateCategory(data["category"]),
            description=data.get("description", ""),
            version=data.get("version", "1.0"),
            author=data.get("author", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            tags=data.get("tags", []),
            is_public=data.get("is_public", False),
            defaults=data.get("defaults", {}),
            output_formats=data.get("output_formats", []),
            default_cnc_format=data.get("default_cnc_format", "generic"),
        )
        t.parameters = [
            TemplateParameter(
                name=p["name"], label=p["label"], type=p["type"],
                default=p["default"], min_val=p.get("min_val"), max_val=p.get("max_val"),
                choices=p.get("choices", []), description=p.get("description", ""),
                required=p.get("required", True),
            ) for p in data.get("parameters", [])
        ]
        return t

    def get(self, template_id: str) -> Optional[ProjectTemplate]:
        return self.templates.get(template_id)

    def get_all(self) -> list[ProjectTemplate]:
        return list(self.templates.values())

    def get_by_category(self, category: TemplateCategory) -> list[ProjectTemplate]:
        return [t for t in self.templates.values() if t.category == category]

    def add(self, template: ProjectTemplate) -> ProjectTemplate:
        template.updated_at = datetime.now().isoformat()
        self.templates[template.id] = template
        self.save()
        return template

    def update(self, template: ProjectTemplate) -> ProjectTemplate:
        template.updated_at = datetime.now().isoformat()
        self.templates[template.id] = template
        self.save()
        return template

    def delete(self, template_id: str) -> bool:
        if template_id in self.templates and template_id not in BUILTIN_TEMPLATES:
            del self.templates[template_id]
            self.save()
            return True
        return False


# ---------------------------------------------------------------------------
# Batch Isleme (Toplu Isleme)
# ---------------------------------------------------------------------------

@dataclass
class BatchItem:
    """Batch islemdeki bir oge."""
    id: str
    name: str
    parameters: dict
    status: str = "pending"  # pending, processing, done, error
    result: Optional[dict] = None
    error: str = ""


@dataclass
class BatchJob:
    """Toplu is."""
    id: str
    name: str
    template_id: str
    items: list[BatchItem] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    status: str = "created"  # created, running, completed, failed
    output_dir: str = ""
    output_formats: list[str] = field(default_factory=lambda: ["pdf", "dxf", "cnc"])
    cnc_format: str = "generic"

    def add_item(self, name: str, parameters: dict) -> BatchItem:
        item = BatchItem(
            id=str(uuid.uuid4())[:8],
            name=name,
            parameters=parameters,
        )
        self.items.append(item)
        return item

    def add_csv_items(self, csv_content: str) -> int:
        """CSV iceriginden oge ekle."""
        count = 0
        for line in csv_content.strip().split('\n'):
            if not line.strip() or line.startswith('#'):
                continue
            parts = [p.strip() for p in line.split(',')]
            if len(parts) >= 2:
                name = parts[0]
                params = {}
                # Basit: key=value formatinda
                for p in parts[1:]:
                    if '=' in p:
                        k, v = p.split('=', 1)
                        params[k.strip()] = v.strip()
                self.add_item(name, params)
                count += 1
        return count


class BatchProcessor:
    """Toplu islem motoru."""

    def __init__(self, output_dir: str = ""):
        self.output_dir = Path(output_dir) if output_dir else Path.home() / ".katla" / "batch_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def process(self, batch: BatchJob,
                progress_callback=None) -> BatchJob:
        """Batch isini isle."""
        batch.status = "running"

        template_mgr = TemplateManager()
        template = template_mgr.get(batch.template_id)
        if not template:
            batch.status = "failed"
            return batch

        output_dir = self.output_dir / batch.id
        output_dir.mkdir(parents=True, exist_ok=True)

        total = len(batch.items)
        for i, item in enumerate(batch.items):
            if progress_callback:
                progress_callback(i, total, item.name)

            item.status = "processing"
            try:
                # Sablonu ornekle
                values = item.parameters
                instance = template.instantiate(values)

                # Isi olustur
                job = self._create_job_from_instance(template, instance)
                if job:
                    item.result = {"job_id": job.id}
                    item.status = "done"

                    # Ciktilari uret
                    self._generate_outputs(job, template, output_dir, item.name)

            except Exception as e:
                item.status = "error"
                item.error = str(e)

            if progress_callback:
                progress_callback(i + 1, total, item.name)

        # Ozet rapor
        self._generate_batch_report(batch, output_dir)
        batch.status = "completed"
        return batch

    def _create_job_from_instance(self, template: ProjectTemplate, instance: dict):
        """Ornekten Job olustur."""
        from .jobs import Job, JobType, JobStatus, BendRecord, ProfileRecord, ConeRecord
        from .core import ProfileSegment
        from .profiles import calculate_profile, create_profile_segments

        job_type = instance.get("job_type", "single_bend")
        job = Job(
            name=instance.get("name", "Batch Item"),
            job_type=JobType(job_type),
            status=JobStatus.CALCULATED,
        )

        if job_type == "single_bend":
            from .jobs import BendRecord
            job.bend = BendRecord(
                material=instance.get("material", "S235 Yumusak Celik"),
                thickness=instance.get("thickness", 3.0),
                v_die=instance.get("v_die", 24.0),
                radius=instance.get("radius", 3.0),
                angle=instance.get("angle", 90.0),
                leg_a=instance.get("leg_a", 50.0),
                leg_b=instance.get("leg_b", 50.0),
                length_m=instance.get("length_m", 1.0),
            )
        elif job_type == "profile":
            from .jobs import ProfileRecord, ProfileBendRecord
            segments = create_profile_segments(
                instance.get("profile_type", "u_channel"),
                {k: v for k, v in instance.items() if k != "profile_type"}
            )
            calc = calculate_profile(
                instance.get("profile_type", "u_channel"),
                {k: v for k, v in instance.items() if k != "profile_type"},
                instance.get("material", "S235 Yumusak Celik"),
                instance.get("thickness", 3.0),
                instance.get("radius", 3.0),
                instance.get("v_die", 24.0),
            )
            job.profile = ProfileRecord(
                profile_type=instance.get("profile_type", "custom"),
                params={k: v for k, v in instance.items() if k != "profile_type"},
                material=instance.get("material", "S235 Yumusak Celik"),
                thickness=instance.get("thickness", 3.0),
                radius=instance.get("radius", 3.0),
                v_die=instance.get("v_die", 24.0),
                segments=[ProfileBendRecord(
                    index=i, length=s.length, angle=s.angle, deduction=0.0, flat_position=0.0
                ) for i, s in enumerate(segments)],
                flat_length=calc.flat_length,
                total_deduction=calc.total_deduction,
                bend_count=calc.bend_count,
            )
        elif job_type == "cone":
            from .jobs import ConeRecord
            job.cone = ConeRecord(
                d1=instance.get("d1", 300.0),
                d2=instance.get("d2", 150.0),
                height=instance.get("height", 200.0),
                thickness=instance.get("thickness", 1.5),
                pieces=instance.get("pieces", 1),
                inner_ref=instance.get("inner_ref", False),
            )

        return job

    def _generate_outputs(self, job, template: ProjectTemplate,
                          output_dir: Path, item_name: str):
        """Cikti dosyalari uret."""
        item_dir = output_dir / item_name
        item_dir.mkdir(parents=True, exist_ok=True)

        for fmt in template.output_formats:
            if fmt == "pdf":
                # PDF uret
                pass
            elif fmt == "dxf":
                # DXF uret
                pass
            elif fmt == "cnc":
                # CNC uret
                pass

    def _generate_batch_report(self, batch: BatchJob, output_dir: Path):
        """Batch islem raporu."""
        report = {
            "batch_id": batch.id,
            "name": batch.name,
            "template": batch.template_id,
            "created_at": batch.created_at,
            "completed_at": datetime.now().isoformat(),
            "total_items": len(batch.items),
            "successful": len([i for i in batch.items if i.status == "done"]),
            "failed": len([i for i in batch.items if i.status == "error"]),
            "items": [
                {
                    "id": item.id,
                    "name": item.name,
                    "status": item.status,
                    "error": item.error,
                } for item in batch.items
            ],
        }
        (Path(output_dir) / "batch_report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# Global yoneticiler
# ---------------------------------------------------------------------------

_DEFAULT_TEMPLATE_MGR = None
_DEFAULT_BATCH_PROCESSOR = None


def get_template_manager() -> TemplateManager:
    global _template_manager
    if '_template_manager' not in globals() or _template_manager is None:
        _template_manager = TemplateManager()
    return _template_manager


def get_batch_processor(output_dir: str = "") -> BatchProcessor:
    global _batch_processor
    if '_batch_processor' not in globals() or _batch_processor is None:
        _batch_processor = BatchProcessor(output_dir)
    return _batch_processor