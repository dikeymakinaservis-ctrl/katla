"""Katla - Büküm siralamasi ve olcum (Machine Measure benzeri).

BENDIQ'deki MachineMeasureView: parcayi 4D'de katla, FOLD kartlarinin
dayama degerleriyle bük, sonra tum kanatlari olc, gir.
Farklari kaydet, ogren (K faktoru duzeltme).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import math

from .core import ProfileSegment, compute_profile, bend_deduction, k_factor, material, fmt
from .profiles import ProfileCalculation, calculate_profile
from .jobs import MeasurementRecord, get_job_store


@dataclass
class FoldCard:
    """Katlanmis kart (FOLD) - tek bir büküm adimi."""
    index: int
    leg_length: float          # Kanat uzunlugu (mm)
    angle: float               # Büküm açisi (derece)
    calculated_flat_pos: float # Hesaplanan düz boy konumu (mm)
    calculated_angle: float    # Hesaplanan açi
    # Olcumler (kullanici girer)
    measured_flat_pos: Optional[float] = None
    measured_angle: Optional[float] = None
    measured_leg: Optional[float] = None
    # Farklar
    flat_diff: Optional[float] = None      # measured - calculated (mm)
    angle_diff: Optional[float] = None     # measured - calculated (deg)
    leg_diff: Optional[float] = None       # measured - calculated (mm)


@dataclass
class BendSequence:
    """Büküm sirasi (bend sequence) - profilin tum bükümleri."""
    profile_calc: 'ProfileCalculation'
    material_name: str
    thickness: float
    radius: float
    v_die: float
    machine_name: str = ""
    # Katlanmis kartlar (her büküm icin bir tane)
    fold_cards: list[FoldCard] = field(default_factory=list)
    # Ogrenme
    learned_k_correction: float = 0.0  # K faktör düzeltmesi
    measurements: list = field(default_factory=list)  # Ham olcumler

    def __post_init__(self):
        self._build_fold_cards()

    def _build_fold_cards(self):
        """Profil hesaplamasindan FOLD kartlarini olustur."""
        self.fold_cards = []
        flat_pos = 0.0
        profile = self.profile_calc

        for i, seg in enumerate(profile.segments[:-1]):  # Son segment bükümsüz
            if seg.angle <= 0:
                continue

            flat_pos += seg.length
            if i < len(profile.deductions):
                flat_pos -= profile.deductions[i]

            card = FoldCard(
                index=i + 1,
                leg_length=seg.length,
                angle=seg.angle,
                calculated_flat_pos=flat_pos,
                calculated_angle=seg.angle,
            )
            self.fold_cards.append(card)

    def enter_measurement(self, fold_index: int,
                          measured_flat_pos: Optional[float] = None,
                          measured_angle: Optional[float] = None,
                          measured_leg: Optional[float] = None) -> FoldCard:
        """Bir FOLD karti icin olcum gir."""
        if fold_index < 0 or fold_index >= len(self.fold_cards):
            raise IndexError("Gecersiz FOLD indeksi")

        card = self.fold_cards[fold_index]
        if measured_flat_pos is not None:
            card.measured_flat_pos = measured_flat_pos
            card.flat_diff = measured_flat_pos - card.calculated_flat_pos
        if measured_angle is not None:
            card.measured_angle = measured_angle
            card.angle_diff = measured_angle - card.calculated_angle
        if measured_leg is not None:
            card.measured_leg = measured_leg
            card.leg_diff = measured_leg - card.leg_length
        return card

    def compute_corrections(self) -> dict:
        """Olcumlerden K faktör düzeltmesi hesapla.

        Basit yontem: ortalama düz boy farkina dayali K duzeltmesi.
        """
        if not self.fold_cards:
            return {"k_correction": 0.0, "avg_flat_diff": 0.0, "count": 0}

        diffs = [c.flat_diff for c in self.fold_cards if c.flat_diff is not None]
        if not diffs:
            return {"k_correction": 0.0, "avg_flat_diff": 0.0, "count": 0}

        avg_diff = sum(diffs) / len(diffs)
        # K faktörüne yansima: BA = theta * (R + K*t) => dK = dBA / (theta * t)
        # Basit yaklasim: her büküm icin theta ortalamasi
        profile = self.profile_calc
        mat = material(profile.params.get("material_name", "S235 Yumusak Celik") if isinstance(profile.params, dict) else "S235 Yumusak Celik")
        t = profile.params.get("thickness", 3.0) if isinstance(profile.params, dict) else 3.0

        # Ortalama aci (radyan)
        angles = [c.angle for c in self.fold_cards if c.angle > 0]
        avg_theta = math.radians(sum(angles) / len(angles)) if angles else math.radians(90)

        # K duzeltmesi (yaklasik)
        k_correction = avg_diff / (avg_theta * t) if avg_theta * t != 0 else 0.0

        # Sinirla
        k_correction = max(-0.05, min(0.05, k_correction))

        self.learned_k_correction = k_correction

        return {
            "k_correction": k_correction,
            "avg_flat_diff": avg_diff,
            "count": len(diffs),
            "diffs": diffs,
        }

    def apply_learned_k(self, profile_calc: 'ProfileCalculation') -> 'ProfileCalculation':
        """Ogrenilen K duzeltmesini yeni profilde uygula."""
        if self.learned_k_correction == 0.0:
            return profile_calc

        # Yeni K = eski K + duzeltme
        new_k = profile_calc.k_factor_used + self.learned_k_correction
        new_k = max(0.28, min(0.50, new_k))

        # BDs'yi yeniden hesapla
        from .core import bend_deduction
        new_deductions = []
        for i, seg in enumerate(profile_calc.segments[:-1]):
            if seg.angle > 0:
                bd = bend_deduction(seg.angle,
                                    profile_calc.params.get("radius", 3.0),
                                    profile_calc.params.get("thickness", 3.0),
                                    new_k)
                new_deductions.append(bd)
            else:
                new_deductions.append(0.0)

        total_deduction = sum(new_deductions)
        total_leg = sum(s.length for s in profile_calc.segments)
        new_flat = total_leg - total_deduction

        # Yeni hesaplama dondur
        from .profiles import ProfileCalculation
        return ProfileCalculation(
            template_key=profile_calc.template_key,
            params=profile_calc.params,
            segments=profile_calc.segments,
            flat_length=new_flat,
            bend_count=profile_calc.bend_count,
            total_deduction=total_deduction,
            deductions=new_deductions,
            k_factor_used=new_k,
            warnings=profile_calc.warnings,
        )

    def save_measurement(self, job_id: str = "") -> MeasurementRecord:
        """Olcumu kaydet (JobStore'a)."""
        # Ortalama sapma
        diffs = [c.flat_diff for c in self.fold_cards if c.flat_diff is not None]
        avg_dev = sum(diffs) / len(diffs) if diffs else 0.0

        record = MeasurementRecord(
            material=self.profile_calc.params.get("material_name", "") if isinstance(self.profile_calc.params, dict) else "",
            thickness=self.profile_calc.params.get("thickness", 0.0) if isinstance(self.profile_calc.params, dict) else 0.0,
            v_die=self.profile_calc.params.get("v_die", 0.0) if isinstance(self.profile_calc.params, dict) else 0.0,
            radius=self.profile_calc.params.get("radius", 0.0) if isinstance(self.profile_calc.params, dict) else 0.0,
            angle=self.fold_cards[0].angle if self.fold_cards else 90.0,
            leg_a=self.fold_cards[0].leg_length if self.fold_cards else 0.0,
            leg_b=self.fold_cards[-1].leg_length if len(self.fold_cards) > 1 else 0.0,
            measured_flat_pos=self.fold_cards[-1].measured_flat_pos if self.fold_cards else None,
            calculated_flat=self.profile_calc.flat_length,
            measured_bd=None,  # Profil icin genel BD yok
            calculated_bd=self.profile_calc.total_deduction,
            deviation=avg_dev,
            use_as_correction=self.learned_k_correction != 0.0,
            notes=f"Büküm sayisi: {len(self.fold_cards)}, Ortalama düz boy farki: {fmt(avg_dev, 2)} mm",
        )

        if job_id:
            store = get_job_store()
            job = store.get(job_id)
            if job:
                job.measurements.append(record)
                store.update(job)

        return record


# ---------------------------------------------------------------------------
# Yardimci: Tek büküm icin olcum (BENDIQ TestBend benzeri)
# ---------------------------------------------------------------------------

@dataclass
class SingleBendMeasurement:
    """Tek büküm olcumu (Test Bend)."""
    material: str
    thickness: float
    v_die: float
    radius: float
    angle: float
    leg_a: float
    leg_b: float
    # Olcumler
    measured_flat: Optional[float] = None
    measured_angle: Optional[float] = None
    measured_leg_a: Optional[float] = None
    measured_leg_b: Optional[float] = None
    # Sonuclar
    calculated_flat: float = 0.0
    calculated_bd: float = 0.0
    measured_bd: Optional[float] = None
    k_correction: float = 0.0

    def compute(self) -> 'SingleBendMeasurement':
        from .core import SingleBend, bend_deduction, k_factor, material

        mat = material(self.material)
        k = k_factor(self.radius, self.thickness, mat)
        bd = bend_deduction(self.angle, self.radius, self.thickness, k)
        self.calculated_flat = self.leg_a + self.leg_b - bd
        self.calculated_bd = bd

        if self.measured_flat is not None:
            self.measured_bd = self.leg_a + self.leg_b - self.measured_flat
            # K duzeltmesi
            # BD = 2*OSSB - BA => BA = 2*OSSB - BD
            # BA = theta * (R + K*t)
            # K = BA / (theta * t) - R/t
            theta = math.radians(self.angle)
            ossb = (self.radius + self.thickness) * math.tan(theta / 2)
            ba_measured = 2 * ossb - self.measured_bd if self.measured_bd else 0
            if theta * self.thickness != 0:
                k_measured = ba_measured / (theta * self.thickness) - self.radius / self.thickness
                self.k_correction = k_measured - k_factor(self.radius, self.thickness, mat)
                self.k_correction = max(-0.05, min(0.05, self.k_correction))

        return self