"""Katla - Backgauge (arka stop) pozisyonlamasi.

Her büküm icin backgauge X pozisyonunu hesaplar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import math

from .core import ProfileSegment, bend_deduction, k_factor, material


@dataclass
class BackgaugeStep:
    """Tek bir backgauge adimi."""
    step: int                    # Adim numarasi (1-baslangic)
    bend_index: int              # Hangi büküm (0-baslangic)
    x_position: float            # Backgauge X pozisyonu (mm)
    description: str             # Aciklama
    target_flat_pos: float       # Hedef düz boy konumu (mm)
    leg_length: float            # Bu adim icin kanat uzunlugu (mm)
    angle: float                 # Büküm açisi
    deduction: float             # Bu büküm icin kesinti (mm)


@dataclass
class BackgaugeProgram:
    """Backgauge programi - tum adimlar."""
    steps: list[BackgaugeStep] = field(default_factory=list)
    total_bends: int = 0
    total_length: float = 0.0

    def add_step(self, step: BackgaugeStep):
        self.steps.append(step)

    def to_cnc_format(self, format_type: str = "generic") -> list[dict]:
        """CNC formati icin disa aktar."""
        if format_type == "trumpf":
            return [{"Step": s.step, "X": round(s.x_position, 2), "Angle": s.angle}
                    for s in self.steps]
        elif format_type == "bystronic":
            return [{"Bend": s.step, "PosX": round(s.x_position, 2), "Angle": s.angle}
                    for s in self.steps]
        elif format_type == "amada":
            return [{"No": s.step, "X": round(s.x_position, 2), "Ang": s.angle}
                    for s in self.steps]
        else:
            return [{
                "step": s.step,
                "bend_index": s.bend_index,
                "x_mm": round(s.x_position, 2),
                "angle_deg": s.angle,
                "flat_pos_mm": round(s.target_flat_pos, 2),
                "leg_mm": round(s.leg_length, 2),
                "deduction_mm": round(s.deduction, 2),
                "desc": s.description,
            } for s in self.steps]


def generate_backgauge_program(segments: list, profile_calc,
                               v_die: float, thickness: float,
                               radius: float, material_name: str,
                               start_from_front: bool = True,
                               gauge_finger_width: float = 10.0) -> BackgaugeProgram:
    """Profil segmentlerinden backgauge programi olustur.

    Args:
        segments: ProfilSegment listesi
        profile_calc: ProfileCalculation sonucu
        v_die: V kalip aciligi
        thickness: Kalinlik
        radius: Ic yaricap
        material_name: Malzeme adi
        start_from_front: True = on kanattan basla (standart), False = arka kanattan
        gauge_finger_width: Stop parmagi genisligi (mm)
    """
    program = BackgaugeProgram()
    program.total_bends = profile_calc.bend_count
    program.total_length = profile_calc.flat_length

    mat = material(profile_calc.params.get("material_name", "S235 Yumusak Celik")
                   if isinstance(profile_calc.params, dict) else "S235 Yumusak Celik")
    k = k_factor(radius, thickness, mat)

    flat_pos = 0.0
    bend_count = 0

    for i, seg in enumerate(profile_calc.segments[:-1]):
        if seg.angle <= 0:
            flat_pos += seg.length
            continue

        # Bu büküm icin kesinti
        bd = profile_calc.deductions[bend_count] if bend_count < len(profile_calc.deductions) else 0.0
        flat_pos += seg.length - bd

        # Backgauge X pozisyonu: Kanat ucundan stop parmagina kadar
        # Standart: backgauge, büküm ekseninden 'leg_length - gauge_finger_width' uzaklikta
        x_pos = seg.length - gauge_finger_width
        if x_pos < 0:
            x_pos = 0.0

        step_num = bend_count + 1 if start_from_front else profile_calc.bend_count - bend_count

        step = BackgaugeStep(
            step=step_num,
            bend_index=bend_count,
            x_position=x_pos,
            description=f"Büküm {bend_count + 1}: {seg.length:.1f}mm kanat, {seg.angle:.1f}°",
            target_flat_pos=flat_pos,
            leg_length=seg.length,
            angle=seg.angle,
            deduction=profile_calc.deductions[bend_count] if bend_count < len(profile_calc.deductions) else 0.0,
        )
        program.add_step(step)

        flat_pos -= bd  # Kesinti zaten cikarildi, flat_pos dogru
        bend_count += 1

    return program


# ---------------------------------------------------------------------------
# Crowning (Kalip egilme kompanzasyonu)
# ---------------------------------------------------------------------------

@dataclass
class CrowningCompensation:
    """Crowning kompanzasyonu sonucu."""
    required_crowning: float       # Gerekli crowning miktari (mm) - ortada yukari
    max_deflection: float          # Maksimum egilme (mm)
    crowning_type: str             # "hydraulic", "mechanical", "wedge", "none"
    recommended_shims: list[float] # Mekanik icin sim kalinliklari (mm)
    warning: str = ""


def calculate_crowning(tonnage_per_meter: float, bending_length: float,
                       machine_tonnage: float, machine_length: float,
                       frame_stiffness: float = 1.0,
                       crowning_type: str = "auto") -> CrowningCompensation:
    """Crowning miktarini hesapla.

    Basit model: Maksimum egilme ~ (F * L^3) / (E * I)
    - F: Toplam kuvvet (kN)
    - L: Büküm uzunlugu (m)
    - E: Cati elastik modulu (~210 GPa)
    - I: Cati kesit ataleti (yaklasik)

    Pratik formul (amperik): max_deflection = C * (F_total / L) * L^3 / (E * I)
    Crowning = max_deflection (ters yonde)
    """
    total_force_kn = tonnage_per_meter * 9.80665 * bending_length  # Toplam kN
    F_per_m = tonnage_per_meter * 9.80665  # kN/m

    # Makine uzunluguna gore katsayi
    length_factor = min(1.0, bending_length / machine_length) if machine_length > 0 else 1.0

    # Amperik formul (mm)
    # Tipik 100t/3m makinede ~0.05-0.15mm egilme
    base_deflection = 0.08 * (F_per_m / 100.0) * (bending_length / 3.0) ** 3 * frame_stiffness

    # Makine tonajina gore olceklendir
    tonnage_ratio = min(1.5, total_force_kn / (machine_tonnage * 9.80665)) if machine_tonnage > 0 else 1.0
    max_deflection = base_deflection * tonnage_ratio * length_factor

    # Crowning tipi sec
    if crowning_type == "auto":
        if max_deflection < 0.02:
            c_type = "none"
        elif max_deflection < 0.1:
            c_type = "mechanical"
        elif max_deflection < 0.3:
            c_type = "wedge"
        else:
            c_type = "hydraulic"
    else:
        c_type = crowning_type

    # Crowning miktari = egilme miktari (ters yon)
    required_crowning = max_deflection

    # Mekanik icin sim kalinliklari (parabolik dagilim)
    recommended_shims = []
    if c_type == "mechanical" and required_crowning > 0:
        num_shims = 5
        for i in range(num_shims):
            # Parabolik: ortada en kaldi, uclarda 0
            x = (i - (num_shims - 1) / 2) / ((num_shims - 1) / 2)
            shim = required_crowning * (1 - x * x)
            recommended_shims.append(max(0.0, round(shim, 3)))

    warning = ""
    if c_type == "none":
        warning = "Crowing gerekli degil (egilme < 0.02mm)."
    elif required_crowning > 0.5:
        warning = f"Yuksek egilme ({required_crowning:.2f}mm) - makine kapasitesi kontrol edin."

    return CrowningCompensation(
        required_crowning=round(required_crowning, 3),
        max_deflection=round(max_deflection, 3),
        crowning_type=c_type,
        recommended_shims=recommended_shims,
        warning=warning,
    )