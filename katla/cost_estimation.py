"""Katla - Cost Estimation Module.

Büküm maliyeti hesaplamasi: makine suresi, malzeme, takim asinimi,
enerji, iscilik, overhead.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
import math

from .core import material, material_code, ProfileSegment
from .profiles import ProfileCalculation, calculate_profile
from .machine import Machine, get_machine
from .tooling import Tool, get_tool
from .optimizer import SequenceStep


class CostComponent(Enum):
    """Maliyet bileseni."""
    MATERIAL = "material"           # Sac maliyeti
    MACHINE_TIME = "machine_time"   # Makine suresi (basinc/enerji)
    LABOR = "labor"                 # Iscilik (operator)
    TOOL_WEAR = "tool_wear"         # Takim asinimi
    SETUP = "setup"                 # Kurulum suresi
    HANDLING = "handling"           # Yukleme/boşaltma
    QUALITY = "quality"             # Kalite kontrol
    OVERHEAD = "overhead"           # Genel giderler
    SCRAP = "scrap"                 # Hurda/iskarta


class MachineRateType(Enum):
    """Makine saatlik ucret turu."""
    HOURLY = "hourly"               # Sabit saatlik
    PER_BEND = "per_bend"           # Büküm basina
    PER_TON = "per_ton"             # Tonaj basina
    HYBRID = "hybrid"               # Karma


@dataclass
class CostRate:
    """Maliyet orani."""
    component: CostComponent
    rate: float                      # Birim maliyet (TL/birim)
    unit: str                        # Birim (saat, kg, büküm, kWh, vb.)
    description: str = ""


@dataclass
class CostBreakdown:
    """Maliyet detayi."""
    component: CostComponent
    quantity: float                  # Miktar
    unit_cost: float                 # Birim maliyet
    total_cost: float                # Toplam maliyet
    description: str = ""

    def __post_init__(self):
        self.total_cost = self.quantity * self.unit_cost


@dataclass
class CostEstimate:
    """Maliyet tahmini sonucu."""
    breakdown: list[CostBreakdown] = field(default_factory=list)
    subtotal: float = 0.0
    overhead_percent: float = 15.0   # Overhead yuzdesi
    overhead_cost: float = 0.0
    profit_margin_percent: float = 20.0  # Kar marji
    profit_margin: float = 0.0
    total: float = 0.0
    currency: str = "TL"

    def calculate(self):
        self.subtotal = sum(b.total_cost for b in self.breakdown)
        self.overhead_cost = self.subtotal * self.overhead_percent / 100.0
        self.profit_margin = (self.subtotal + self.overhead_cost) * self.profit_margin_percent / 100.0
        self.total = self.subtotal + self.overhead_cost + self.profit_margin

    def summary(self) -> str:
        lines = ["MALIYET DETAYI", "=" * 50]
        for b in self.breakdown:
            lines.append(f"{b.component.value:20s} {b.quantity:8.2f} {b.description:15s} "
                         f"{b.unit_cost:10.2f} TL/{b.unit_cost} = {b.total_cost:10.2f} TL")
        lines.append("-" * 50)
        lines.append(f"{'ARA TOPLAM':20s} {'':30s} {self.subtotal:10.2f} TL")
        lines.append(f"{'OVERHEAD (%'+str(self.overhead_percent)+')':20s} {'':30s} {self.overhead_cost:10.2f} TL")
        lines.append(f"{'KAR MARJI (%'+str(self.profit_margin_percent)+')':20s} {'':30s} {self.profit_margin:10.2f} TL")
        lines.append("=" * 50)
        lines.append(f"{'GENEL TOPLAM':20s} {'':30s} {self.total:10.2f} TL")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Varsayilan maliyet oranlari (Turkiye pazar 2024 yaklasik)
# ---------------------------------------------------------------------------

DEFAULT_RATES: dict[CostComponent, CostRate] = {
    CostComponent.MATERIAL: CostRate(CostComponent.MATERIAL, 85.0, "kg", "Sac maliyeti (S235, 3mm)"),
    CostComponent.MACHINE_TIME: CostRate(CostComponent.MACHINE_TIME, 450.0, "saat", "Makine saatlik (100t hidrolik)"),
    CostComponent.LABOR: CostRate(CostComponent.LABOR, 180.0, "saat", "Operator maliyeti (brut + SGK)"),
    CostComponent.TOOL_WEAR: CostRate(CostComponent.TOOL_WEAR, 2.5, "büküm", "Ponson/kalip asinimi"),
    CostComponent.SETUP: CostRate(CostComponent.SETUP, 350.0, "is", "Kurulum/programlama"),
    CostComponent.HANDLING: CostRate(CostComponent.HANDLING, 120.0, "is", "Yukleme/bosaltma"),
    CostComponent.QUALITY: CostRate(CostComponent.QUALITY, 80.0, "saat", "Olcum/kalite kontrol"),
    CostComponent.OVERHEAD: CostRate(CostComponent.OVERHEAD, 0.0, "%", "Genel giderler (yuzde)"),
    CostComponent.SCRAP: CostRate(CostComponent.SCRAP, 5.0, "%", "Hurda/iskarta payi"),
}


# Malzeme bazli kg fiyatlari (TL/kg, 2024 yaklasik)
MATERIAL_PRICES = {
    "S235 Yumusak Celik": 85.0,
    "S355 Yapi Celigi": 95.0,
    "Galvanizli Celik": 110.0,
    "Paslanmaz 304": 280.0,
    "Paslanmaz 316": 320.0,
    "Aluminyum 5754": 165.0,
    "Aluminyum 6061": 185.0,
    "Bakir": 380.0,
    "Pirinc": 220.0,
    "Hardox 450": 210.0,
}


def material_price(material_name: str, thickness: float = 0.0,
                   width: float = 0.0) -> float:
    """Malzeme kg fiyati (TL/kg). Malzeme veritabani fiyati onceliklidir."""
    code = material_code(material_name)
    if code:
        try:
            from .material_db import get_material_database
            db = get_material_database()
            price = db.get_best_price(code, thickness, width) or db.get_best_price(code)
            if price is not None and price.price > 0:
                return float(price.price)
        except Exception:
            pass
    return MATERIAL_PRICES.get(material_name, 85.0)


def material_density(material_name: str) -> float:
    """Malzeme yogunlugu (kg/m3). Malzeme veritabanindaki yogunluk kullanilir."""
    return float(material(material_name).get("density", 7.85)) * 1000.0


# Makine saatlik maliyetleri (TL/saat)
MACHINE_HOURLY_RATES = {
    "Generic 100t/3100": 400.0,
    "Generic 175t/4100": 550.0,
    "Generic 220t/4100": 650.0,
    "Generic 320t/6100": 900.0,
    "TRUMPF TruBend 5130": 600.0,
    "TRUMPF TruBend 7036": 1200.0,
    "Bystronic Xpert 150/3100": 550.0,
    "Bystronic Xpert 400/6100": 1100.0,
    "Amada HFE 100-3": 450.0,
    "Amada HFE 220-4": 700.0,
    "LVD PPEB 100/3100": 400.0,
    "LVD PPEB 350/6100": 1000.0,
    "Salvagnini P4Xe 100/3100": 800.0,
    "Prima Power eP 1350": 700.0,
}


# ---------------------------------------------------------------------------
# Maliyet hesaplama fonksiyonlari
# ---------------------------------------------------------------------------

def estimate_material_cost(profile_calc: ProfileCalculation,
                           material_name: str,
                           width: float = 1000.0,  # mm
                           length: Optional[float] = None) -> CostBreakdown:
    """Malzeme maliyeti (yalniz sac agirligi; hurda ayri kalemdir)."""
    t = profile_calc.params.get("thickness", 3.0) if isinstance(profile_calc.params, dict) else 3.0
    mat_price = material_price(material_name, t, width)  # TL/kg
    flat_len = profile_calc.flat_length if profile_calc.flat_length > 0 else 0.0

    if length is None:
        length = flat_len

    density = material_density(material_name)
    area_m2 = (length / 1000.0) * (width / 1000.0)
    volume_m3 = area_m2 * (t / 1000.0)
    weight_kg = volume_m3 * density
    cost = weight_kg * mat_price

    return CostBreakdown(
        component=CostComponent.MATERIAL,
        quantity=weight_kg,
        unit_cost=mat_price,
        total_cost=cost,
        description=f"{material_name} {t}mm x {length:.0f}mm x {width:.0f}mm"
    )


def estimate_machine_time(profile_calc: ProfileCalculation,
                          machine_name: str = "",
                          setup_time_min: float = 30.0) -> tuple[float, CostBreakdown]:
    """Makine suresi tahmini (saat)."""
    from .optimizer import estimate_bend_time, count_backgauge_moves, count_tool_changes

    steps = []
    flat_pos = 0.0
    bend_count = 0

    for seg in profile_calc.segments[:-1]:
        if seg.angle > 0:
            flat_pos += seg.length
            bend_count += 1

    # Büküm suresi
    total_bend_time = 0.0
    t = profile_calc.params.get("thickness", 3.0) if isinstance(profile_calc.params, dict) else 3.0
    mat = material(profile_calc.params.get("material_name", "S235 Yumusak Celik")
                   if isinstance(profile_calc.params, dict) else "S235 Yumusak Celik")
    tonnage_t = 20.0  # ortalama

    for seg in profile_calc.segments[:-1]:
        if seg.angle > 0:
            total_bend_time += estimate_bend_time(seg.angle, t, tonnage_t)

    # Backgauge hareketleri
    # Basit: her büküm icin 1 hareket
    bg_moves = bend_count

    # Takim degisimi (varsayilan: yok)
    tool_changes = 0

    total_seconds = total_bend_time + bg_moves * 3.0 + tool_changes * 45.0 + setup_time_min * 60
    total_hours = total_seconds / 3600.0

    # Saatlik ucret
    hourly_rate = MACHINE_HOURLY_RATES.get(machine_name, 450.0)
    machine_cost = total_hours * hourly_rate

    breakdown = CostBreakdown(
        component=CostComponent.MACHINE_TIME,
        quantity=total_hours,
        unit_cost=hourly_rate,
        total_cost=machine_cost,
        description=f"{bend_count} büküm, {bg_moves} backgauge, kurulum {setup_time_min}dk"
    )

    return total_hours, breakdown


def estimate_labor(profile_calc: ProfileCalculation,
                   machine_hours: float,
                   labor_rate: float = 180.0) -> CostBreakdown:
    """Iscilik maliyeti (operator + yardimci)."""
    # Operator makine suresinin %100'u, yardimci %50'si
    operator_hours = machine_hours
    helper_hours = machine_hours * 0.5
    total_hours = operator_hours + helper_hours

    cost = total_hours * labor_rate

    return CostBreakdown(
        component=CostComponent.LABOR,
        quantity=total_hours,
        unit_cost=labor_rate,
        total_cost=cost,
        description=f"Operator {operator_hours:.1f}h + Yardimci {helper_hours:.1f}h"
    )


def estimate_tool_wear(profile_calc: ProfileCalculation,
                       punch_code: str = "", die_code: str = "",
                       wear_rate: float = 2.5) -> CostBreakdown:
    """Takim asinimi maliyeti."""
    bend_count = profile_calc.bend_count
    cost = bend_count * wear_rate

    return CostBreakdown(
        component=CostComponent.TOOL_WEAR,
        quantity=bend_count,
        unit_cost=wear_rate,
        total_cost=cost,
        description=f"Ponson: {punch_code}, Kalip: {die_code}"
    )


def estimate_setup_cost(profile_calc: ProfileCalculation,
                        setup_rate: float = 350.0,
                        setup_time_min: float = 30.0) -> CostBreakdown:
    """Kurulum maliyeti (programlama, takim degistirme, ilk parca testi).

    Varsayilan 30 dk = 1 kurulum; sure arttikca maliyet dogru orantili artar.
    """
    base = max(0.0, float(setup_time_min)) / 30.0
    if profile_calc.bend_count > 5:
        base += 0.25
    if profile_calc.bend_count > 10:
        base += 0.25

    cost = base * setup_rate

    return CostBreakdown(
        component=CostComponent.SETUP,
        quantity=base,
        unit_cost=setup_rate,
        total_cost=cost,
        description=f"Programlama + takim kurulumu + ilk parca testi ({setup_time_min:.0f} dk)"
    )


def estimate_handling(profile_calc: ProfileCalculation,
                      handling_rate: float = 120.0) -> CostBreakdown:
    """Yukleme/bosaltma maliyeti."""
    base = 1.0  # 1 is
    weight_kg = estimate_material_cost(profile_calc, "S235 Yumusak Celik").quantity
    if weight_kg > 50:
        base += 0.5
    if weight_kg > 200:
        base += 1.0

    cost = base * handling_rate

    return CostBreakdown(
        component=CostComponent.HANDLING,
        quantity=base,
        unit_cost=handling_rate,
        total_cost=cost,
        description=f"Yukleme/bosaltma (~{weight_kg:.0f} kg)"
    )


def estimate_quality_cost(profile_calc: ProfileCalculation,
                          quality_rate: float = 80.0) -> CostBreakdown:
    """Kalite kontrol maliyeti."""
    # Her büküm icin olcum + son kontrol
    base = 0.5 + profile_calc.bend_count * 0.1
    cost = base * quality_rate

    return CostBreakdown(
        component=CostComponent.QUALITY,
        quantity=base,
        unit_cost=quality_rate,
        total_cost=cost,
        description=f"Büküm olcumleri + son kontrol ({profile_calc.bend_count} büküm)"
    )


def estimate_scrap_cost(profile_calc: ProfileCalculation,
                        material_cost: CostBreakdown,
                        scrap_rate: float = 0.05) -> CostBreakdown:
    """Hurda/iskarta maliyeti."""
    cost = material_cost.total_cost * scrap_rate

    return CostBreakdown(
        component=CostComponent.SCRAP,
        quantity=scrap_rate * 100,
        unit_cost=material_cost.total_cost / 100,
        total_cost=cost,
        description=f"Hurda payi %{scrap_rate*100:.1f}"
    )


# ---------------------------------------------------------------------------
# Ana maliyet tahmin fonksiyonu
# ---------------------------------------------------------------------------

def estimate_total_cost(profile_calc: ProfileCalculation,
                        material_name: str = "S235 Yumusak Celik",
                        machine_name: str = "",
                        punch_code: str = "",
                        die_code: str = "",
                        width: float = 1000.0,
                        custom_rates: dict[CostComponent, CostRate] = None,
                        overhead_percent: float = 15.0,
                        profit_margin_percent: float = 20.0,
                        scrap_rate: float = 0.05,
                        setup_time_min: float = 30.0) -> CostEstimate:
    """Tam maliyet tahmini."""

    rates = custom_rates or DEFAULT_RATES

    estimate = CostEstimate(
        overhead_percent=overhead_percent,
        profit_margin_percent=profit_margin_percent,
    )

    # 1. Malzeme
    mat_breakdown = estimate_material_cost(profile_calc, material_name, width=width)
    estimate.breakdown.append(mat_breakdown)

    # 2. Makine suresi
    machine_hours, machine_breakdown = estimate_machine_time(
        profile_calc, machine_name, setup_time_min=setup_time_min)
    estimate.breakdown.append(machine_breakdown)

    # 3. Iscilik
    labor_breakdown = estimate_labor(profile_calc, machine_hours)
    estimate.breakdown.append(labor_breakdown)

    # 4. Takim asinimi
    tool_breakdown = estimate_tool_wear(profile_calc, punch_code, die_code)
    estimate.breakdown.append(tool_breakdown)

    # 5. Kurulum
    setup_breakdown = estimate_setup_cost(
        profile_calc, setup_time_min=setup_time_min)
    estimate.breakdown.append(setup_breakdown)

    # 6. Yukleme/bosaltma
    handling_breakdown = estimate_handling(profile_calc)
    estimate.breakdown.append(handling_breakdown)

    # 7. Kalite kontrol
    quality_breakdown = estimate_quality_cost(profile_calc)
    estimate.breakdown.append(quality_breakdown)

    # 8. Hurda
    scrap_breakdown = estimate_scrap_cost(
        profile_calc, mat_breakdown, scrap_rate=max(0.0, scrap_rate))
    estimate.breakdown.append(scrap_breakdown)

    # Overhead ve kar hesapla
    estimate.overhead_percent = overhead_percent
    estimate.profit_margin_percent = profit_margin_percent
    estimate.calculate()

    return estimate


def cost_per_bend(estimate: CostEstimate, bend_count: int) -> float:
    """Büküm basina maliyet."""
    if bend_count <= 0:
        return 0.0
    return estimate.total / bend_count


def cost_per_kg(estimate: CostEstimate, weight_kg: float) -> float:
    """kg basina maliyet."""
    if weight_kg <= 0:
        return 0.0
    return estimate.total / weight_kg


def compare_scenarios(profile_calc: ProfileCalculation,
                      scenarios: list[dict]) -> list[dict]:
    """Farkli senaryolari karsilastir (farkli makine, malzeme, vb.)."""
    results = []
    for scenario in scenarios:
        est = estimate_total_cost(
            profile_calc,
            material_name=scenario.get("material", "S235 Yumusak Celik"),
            machine_name=scenario.get("machine", ""),
            punch_code=scenario.get("punch", ""),
            die_code=scenario.get("die", ""),
            overhead_percent=scenario.get("overhead", 15.0),
            profit_margin=scenario.get("margin", 20.0),
        )
        results.append({
            "name": scenario.get("name", "Senaryo"),
            "total": est.total,
            "per_bend": cost_per_bend(est, profile_calc.bend_count),
            "per_kg": cost_per_kg(est, est.breakdown[0].quantity),
            "breakdown": est.breakdown,
        })
    return sorted(results, key=lambda x: x["total"])


# ---------------------------------------------------------------------------
# Tekli büküm icin hizli maliyet
# ---------------------------------------------------------------------------

def quick_bend_cost(material_name: str, thickness: float, length_m: float,
                    bend_count: int, machine_name: str = "") -> CostEstimate:
    """Hizli tek büküm maliyeti."""
    from .core import SingleBend

    bend = SingleBend(
        material=material_name,
        thickness=thickness,
        v_die=8 * thickness,
        radius=thickness,
        angle=90.0,
        leg_a=100.0,
        leg_b=100.0,
        length_m=length_m,
    ).compute()

    calc = ProfileCalculation(
        flat_length=bend.flat,
        bend_count=bend_count,
        total_deduction=bend.deduction,
        deductions=[bend.deduction] * bend_count,
        k_factor_used=bend.k,
        params={
            "material_name": material_name,
            "thickness": thickness,
            "v_die": bend.v_die,
            "radius": bend.radius,
        },
        warnings=[],
    )

    return estimate_total_cost(calc, material_name, machine_name)