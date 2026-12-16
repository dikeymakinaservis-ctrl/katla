"""Katla - Project Templates & Batch Processing.

Sablon projeler, toplu isleme, tekrar eden isler icin otomasyon.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum
from datetime import datetime
from pathlib import Path
import json
import uuid
from copy import deepcopy

from .core import ProfileSegment, material_names
from .profiles import ProfileCalculation, calculate_profile, create_profile_segments
from .jobs import Job, JobType, JobStatus, JobStore, get_job_store
from .cost_estimation import CostEstimate, estimate_total_cost
from .simulation import SimulationConfig, simulate_bending
from .cnc_export import export_cnc, CNCFormat


# CSV'de kullanilabilecek Turkce/Ingilizce parametre adlari
CSV_PARAM_ALIASES = {
    "malzeme": "material", "material": "material",
    "kalinlik": "thickness", "thickness": "thickness",
    "v": "v_die", "v_kalip": "v_die", "v_die": "v_die",
    "yaricap": "radius", "radius": "radius",
    "aci": "angle", "angle": "angle",
    "kanat_a": "leg_a", "kenar_a": "leg_a", "leg_a": "leg_a",
    "kanat_b": "leg_b", "kenar_b": "leg_b", "leg_b": "leg_b",
    "boy": "length_m", "bukum_boyu": "length_m", "length_m": "length_m",
    "ponsan": "punch_code", "punch_code": "punch_code",
    "kalip": "die_code", "die_code": "die_code",
    "taban": "base", "base": "base",
    "kanat": "leg", "leg": "leg",
    "d1": "d1", "d2": "d2",
    "yukseklik": "height", "height": "height",
    "parca": "pieces", "parca_sayisi": "pieces", "pieces": "pieces",
    "ic_olcu": "inner_ref", "inner_ref": "inner_ref",
    "legs_csv": "legs_csv",
}


def _tr_lower(text: str) -> str:
    return (str(text).strip().lower()
            .replace("ı", "i").replace("İ", "i")
            .replace("ş", "s").replace("ğ", "g")
            .replace("ü", "u").replace("ö", "o").replace("ç", "c"))


def _coerce_param(param: TemplateParameter, value):
    """CSV metnini parametre tipine cevirir."""
    if isinstance(value, str):
        value = value.strip()
    if param.type == "int":
        try:
            return int(float(str(value).replace(",", ".")))
        except (TypeError, ValueError):
            return value
    if param.type == "float":
        try:
            return float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            return value
    if param.type == "bool":
        if isinstance(value, bool):
            return value
        return _tr_lower(value) in ("evet", "true", "1", "yes", "var")
    return str(value) if value is not None else ""


def normalize_parameters(template: ProjectTemplate, params: dict) -> dict:
    """CSV/girdi anahtarlarini sablon parametre adlarina ve tiplerine cevirir."""
    sonuc = {}
    for ham, deger in (params or {}).items():
        anahtar = _tr_lower(ham)
        anahtar = CSV_PARAM_ALIASES.get(anahtar, anahtar)
        sonuc[anahtar] = deger
    for param in template.parameters:
        if param.name in sonuc:
            sonuc[param.name] = _coerce_param(param, sonuc[param.name])
    return sonuc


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
        """Sablonu degerlerle ornekle (degiskenleri yerine koy).

        Verilmeyen parametreler sablonun varsayilan degerini alir.
        """
        result = deepcopy(self.defaults)

        for param in self.parameters:
            value = values[param.name] if param.name in values else param.default
            self._set_nested(result, param.name, value)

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
                errors.append(f"Gerekli parametre eksik: {param.label}")
                continue
            if param.name in values:
                val = values[param.name]
                if param.type in ("float", "int"):
                    try:
                        num = float(val)
                        if param.min_val is not None and num < param.min_val:
                            errors.append(f"{param.label}: minimum {param.min_val}")
                        if param.max_val is not None and num > param.max_val:
                            errors.append(f"{param.label}: maksimum {param.max_val}")
                    except ValueError:
                        errors.append(f"{param.label}: sayisal deger bekleniyor")
                elif param.type == "choice":
                    secenekler = material_names() if param.name == "material" else param.choices
                    if val not in secenekler:
                        errors.append(f"{param.label}: gecersiz secim")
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
            TemplateParameter("die_code", "Kalip Kodu", "str", "PR-D25"),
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
            TemplateParameter("die_code", "Kalip Kodu", "str", "PR-D25"),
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

    def __init__(self, output_dir: str = "", job_store=None):
        self.output_dir = Path(output_dir) if output_dir else Path.home() / ".katla" / "batch_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.job_store = job_store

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
            item.status = "processing"
            try:
                # Sablonu ornekle (Turkce anahtarlar dahil)
                values = normalize_parameters(template, item.parameters)
                instance = template.instantiate(values)

                # Isi olustur
                job = self._create_job_from_instance(template, instance)
                if job:
                    store = self.job_store if self.job_store is not None else get_job_store()
                    if store is not None:
                        store.add(job)
                    # Ciktilari uret
                    outputs = self._generate_outputs(job, template, output_dir, item.name)
                    item.result = {"job_id": job.id, "outputs": outputs}
                    item.status = "done"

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
        # "batch" gibi JobType'da olmayan turler tek buku gibi islenir.
        if job_type not in {jt.value for jt in JobType}:
            job_type = "single_bend"
        job = Job(
            name=instance.get("name", "Batch Item"),
            job_type=JobType(job_type),
            status=JobStatus.CALCULATED,
            machine_name=instance.get("machine", ""),
            punch_code=instance.get("punch_code", ""),
            die_code=instance.get("die_code", ""),
        )

        if job_type == "single_bend":
            from .jobs import BendRecord
            leg_a = instance.get("leg_a")
            leg_b = instance.get("leg_b")
            if (leg_a is None or leg_b is None) and instance.get("legs_csv"):
                ilk = str(instance.get("legs_csv", "50,50")).split(";")[0]
                parcalar = [p.strip() for p in ilk.split(",") if p.strip()]
                if len(parcalar) >= 2:
                    leg_a, leg_b = float(parcalar[0]), float(parcalar[1])
            leg_a = 50.0 if leg_a is None else float(leg_a)
            leg_b = 50.0 if leg_b is None else float(leg_b)
            job.bend = BendRecord(
                material=instance.get("material", "S235 Yumusak Celik"),
                thickness=float(instance.get("thickness", 3.0)),
                v_die=float(instance.get("v_die", 24.0)),
                radius=float(instance.get("radius", 3.0)),
                angle=float(instance.get("angle", 90.0)),
                leg_a=float(leg_a),
                leg_b=float(leg_b),
                length_m=float(instance.get("length_m", 1.0)),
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
                          output_dir: Path, item_name: str) -> list[str]:
        """Cikti dosyalarini uret (PDF, DXF, CNC); yazilan yollari dondur."""
        from . import report
        from .core import SingleBend, compute_cone, compute_profile
        from .profiles import calculate_profile
        from .dxf_export import (
            export_cone_dxf, export_flat_pattern_dxf, save_dxf_file,
        )
        from .optimizer import optimize_bend_sequence

        item_dir = output_dir / item_name
        item_dir.mkdir(parents=True, exist_ok=True)
        produced: list[str] = []
        job_type = job.job_type.value

        bend = None
        profile_res = None
        cone_res = None
        calc = None
        material_name = ""
        thickness = radius = v_die = 0.0

        if job_type == "single_bend" and job.bend:
            b = job.bend
            material_name, thickness, radius, v_die = (
                b.material, b.thickness, b.radius, b.v_die)
            bend = SingleBend(
                material=b.material, thickness=b.thickness, v_die=b.v_die,
                radius=b.radius, angle=b.angle, leg_a=b.leg_a, leg_b=b.leg_b,
                length_m=b.length_m,
            ).compute()
            calc = calculate_profile(
                "corner_bend_l",
                {"leg_a": b.leg_a, "leg_b": b.leg_b, "angle": b.angle},
                b.material, b.thickness, b.radius, b.v_die)
        elif job_type == "profile" and job.profile:
            p = job.profile
            material_name, thickness, radius, v_die = (
                p.material, p.thickness, p.radius, p.v_die)
            calc = calculate_profile(
                p.profile_type, p.params, material_name, thickness, radius, v_die)
            profile_res = compute_profile(
                calc.segments, material_name, thickness, radius, v_die)
        elif job_type == "cone" and job.cone:
            c = job.cone
            thickness = c.thickness
            cone_res = compute_cone(c.d1, c.d2, c.height, c.thickness,
                                    c.pieces, inner_ref=c.inner_ref)
        else:
            return produced

        for fmt in template.output_formats or ["pdf"]:
            if fmt == "pdf":
                path = item_dir / f"{item_name}.pdf"
                if job_type == "single_bend":
                    report.export_bend(str(path), bend)
                elif job_type == "profile":
                    report.export_profile(str(path), profile_res, calc.segments,
                                          material_name, thickness, radius, v_die)
                elif job_type == "cone":
                    c = job.cone
                    report.export_cone(str(path), cone_res, c.d1, c.d2,
                                       c.height, c.thickness)
                produced.append(str(path))
            elif fmt == "dxf":
                if job_type == "cone":
                    content = export_cone_dxf(
                        cone_res, material_name="", thickness=thickness,
                        title=f"Koni {item_name}")
                else:
                    content = export_flat_pattern_dxf(
                        calc, material_name, thickness, radius, v_die)
                path = item_dir / f"{item_name}.dxf"
                if not save_dxf_file(content, str(path)):
                    raise OSError(f"DXF yazilamadi: {path}")
                produced.append(str(path))
            elif fmt == "cnc" and job_type in ("single_bend", "profile"):
                try:
                    cnc_fmt = CNCFormat(template.default_cnc_format)
                except ValueError:
                    cnc_fmt = CNCFormat.GENERIC
                punch = job.punch_code or ""
                die = job.die_code or ""
                adet = max(1, calc.bend_count)
                seq = optimize_bend_sequence(
                    calc, [punch] * adet, [die] * adet,
                    machine_name=job.machine_name or "")
                prog = export_cnc(seq.steps, calc, cnc_fmt, punch, die,
                                  job.machine_name or "")
                path = item_dir / f"{item_name}.cnc"
                if not prog.save(str(path)):
                    raise OSError(f"CNC yazilamadi: {path}")
                produced.append(str(path))
        return produced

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