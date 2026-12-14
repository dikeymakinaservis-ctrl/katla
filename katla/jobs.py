"""Katla - Is gecmisi ve proje yonetimi.

BENDIQ'deki Job management: calisan isler, gecmis, favoriler,
olcum kayitlari.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
import json
import uuid
from typing import Optional, Any


class JobStatus(Enum):
    """Is durumu."""
    DRAFT = "draft"               # Taslak
    CALCULATED = "calculated"     # Hesaplandi
    IN_PROGRESS = "in_progress"   # Uretimde
    COMPLETED = "completed"       # Tamamlandi
    ARCHIVED = "archived"         # Arsivlendi


class JobType(Enum):
    """Is turu."""
    SINGLE_BEND = "single_bend"       # Tek büküm
    PROFILE = "profile"               # Coklu büküm / Profil
    CONE = "cone"                     # Koni açınımı
    MEASUREMENT = "measurement"       # Olcum / Kalibrasyon


@dataclass
class BendRecord:
    """Tek büküm kaydi."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    # Girdiler
    material: str = ""
    thickness: float = 0.0
    v_die: float = 0.0
    radius: float = 0.0
    angle: float = 90.0
    leg_a: float = 0.0
    leg_b: float = 0.0
    length_m: float = 1.0
    # Sonuclar
    flat_length: float = 0.0
    bend_allowance: float = 0.0
    bend_deduction: float = 0.0
    k_factor: float = 0.0
    tonnage_t_per_m: float = 0.0
    total_tonnage_t: float = 0.0
    # Olcum (opsiyonel)
    measured_bd: Optional[float] = None
    measured_angle: Optional[float] = None
    # Metadata
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""


@dataclass
class ProfileBendRecord:
    """Profil büküm kaydi."""
    index: int
    length: float
    angle: float
    deduction: float = 0.0
    flat_position: float = 0.0
    measured_length: Optional[float] = None
    measured_angle: Optional[float] = None


@dataclass
class ProfileRecord:
    """Profil is kaydi."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    profile_type: str = "custom"
    params: dict = field(default_factory=dict)
    material: str = ""
    thickness: float = 0.0
    radius: float = 0.0
    v_die: float = 0.0
    segments: list[ProfileBendRecord] = field(default_factory=list)
    flat_length: float = 0.0
    total_deduction: float = 0.0
    bend_count: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""


@dataclass
class ConeRecord:
    """Koni is kaydi."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    d1: float = 0.0
    d2: float = 0.0
    height: float = 0.0
    thickness: float = 0.0
    pieces: int = 1
    inner_ref: bool = False
    # Sonuclar
    sector_angle: float = 0.0
    slant: float = 0.0
    r_big: float = 0.0
    r_small: float = 0.0
    chord_big: float = 0.0
    chord_small: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""


@dataclass
class MeasurementRecord:
    """Olcum / Kalibrasyon kaydi (BENDIQ MachineMeasureView benzeri)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    # Test büküm parametreleri
    material: str = ""
    thickness: float = 0.0
    v_die: float = 0.0
    radius: float = 0.0
    angle: float = 90.0
    leg_a: float = 0.0
    leg_b: float = 0.0
    # Olcumler
    measured_leg_a: Optional[float] = None
    measured_leg_b: Optional[float] = None
    measured_angle: Optional[float] = None
    # Hesaplanan vs Gercek
    calculated_flat: float = 0.0
    measured_flat: Optional[float] = None
    # Sonuc
    measured_bd: Optional[float] = None
    calculated_bd: float = 0.0
    deviation: Optional[float] = None  # measured - calculated
    # Kullanim
    use_as_correction: bool = False    # Bu olcum K faktör düzeltmesine kullanilsin mi?
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""


@dataclass
class Job:
    """Is / Proje kaydi."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "Yeni Is"
    job_type: JobType = JobType.SINGLE_BEND
    status: JobStatus = JobStatus.DRAFT
    # Icerik (bir turu dolu olur)
    bend: Optional[BendRecord] = None
    profile: Optional[ProfileRecord] = None
    cone: Optional[ConeRecord] = None
    measurements: list[MeasurementRecord] = field(default_factory=list)
    # Makine / Takim
    machine_name: str = ""
    punch_code: str = ""
    die_code: str = ""
    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    is_favorite: bool = False
    notes: str = ""

    def touch(self):
        self.updated_at = datetime.now().isoformat()
        if self.status == JobStatus.DRAFT:
            self.status = JobStatus.CALCULATED

    def complete(self):
        self.status = JobStatus.COMPLETED
        self.completed_at = datetime.now().isoformat()
        self.touch()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "job_type": self.job_type.value,
            "status": self.status.value,
            "bend": self.bend.__dict__ if self.bend else None,
            "profile": self.profile.__dict__ if self.profile else None,
            "cone": self.cone.__dict__ if self.cone else None,
            "measurements": [m.__dict__ for m in self.measurements],
            "machine_name": self.machine_name,
            "punch_code": self.punch_code,
            "die_code": self.die_code,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "tags": self.tags,
            "is_favorite": self.is_favorite,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Job":
        job = cls(
            id=data.get("id", ""),
            name=data.get("name", "Yeni Is"),
            job_type=JobType(data.get("job_type", "single_bend")),
            status=JobStatus(data.get("status", "draft")),
            machine_name=data.get("machine_name", ""),
            punch_code=data.get("punch_code", ""),
            die_code=data.get("die_code", ""),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            completed_at=data.get("completed_at"),
            tags=data.get("tags", []),
            is_favorite=data.get("is_favorite", False),
            notes=data.get("notes", ""),
        )
        # Nested objects
        if data.get("bend"):
            job.bend = BendRecord(**data["bend"])
        if data.get("profile"):
            prof_data = data["profile"]
            prof_data["segments"] = [ProfileBendRecord(**s) for s in prof_data.get("segments", [])]
            job.profile = ProfileRecord(**prof_data)
        if data.get("cone"):
            job.cone = ConeRecord(**data["cone"])
        if data.get("measurements"):
            job.measurements = [MeasurementRecord(**m) for m in data["measurements"]]
        return job


# ---------------------------------------------------------------------------
# Depolama (JSON dosya tabanli)
# ---------------------------------------------------------------------------

DEFAULT_STORAGE = Path.home() / ".katla" / "jobs.json"


class JobStore:
    """Is depolama yoneticisi."""

    def __init__(self, path: Path = DEFAULT_STORAGE):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._jobs: dict[str, Job] = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for jdata in data.get("jobs", []):
                    job = Job.from_dict(jdata)
                    self._jobs[job.id] = job
            except Exception:
                self._jobs = {}

    def save(self):
        data = {"jobs": [job.to_dict() for job in self._jobs.values()]}
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------------
    def add(self, job: Job) -> Job:
        self._jobs[job.id] = job
        self.save()
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def get_all(self) -> list[Job]:
        return list(self._jobs.values())

    def get_recent(self, limit: int = 20) -> list[Job]:
        jobs = sorted(self._jobs.values(),
                      key=lambda j: j.updated_at, reverse=True)
        return jobs[:limit]

    def get_favorites(self) -> list[Job]:
        return [j for j in self._jobs.values() if j.is_favorite]

    def get_by_status(self, status: JobStatus) -> list[Job]:
        return [j for j in self._jobs.values() if j.status == status]

    def get_by_type(self, job_type: JobType) -> list[Job]:
        return [j for j in self._jobs.values() if j.job_type == job_type]

    def search(self, query: str) -> list[Job]:
        q = query.lower()
        return [j for j in self._jobs.values()
                if q in j.name.lower() or q in j.notes.lower()
                or any(q in t.lower() for t in j.tags)]

    def update(self, job: Job) -> Job:
        job.touch()
        self._jobs[job.id] = job
        self.save()
        return job

    def delete(self, job_id: str) -> bool:
        if job_id in self._jobs:
            del self._jobs[job_id]
            self.save()
            return True
        return False

    def toggle_favorite(self, job_id: str) -> Optional[Job]:
        job = self.get(job_id)
        if job:
            job.is_favorite = not job.is_favorite
            job.touch()
            self.save()
            return job
        return None


# Global store instance
_job_store: Optional[JobStore] = None


def get_job_store() -> JobStore:
    global _job_store
    if _job_store is None:
        _job_store = JobStore()
    return _job_store