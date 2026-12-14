"""Katla - Springback Compensation Library.

Malzeme, kalinlik, yaricap, V kalip, büküm acisi ve makine turgusuna
gore yay geri (springback) tahmini ve duzeltme acisi onerisi.
Amperik modeller + makine turgusu kompenzasyonu.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
import math

from .core import material, STANDARD_V


class SpringbackModel(Enum):
    """Yay geri modeli."""
    EMPIRICAL = "empirical"           # Amperik (varsayilan)
    ANALYTICAL = "analytical"         # Analitik (elastik-plastik)
    MACHINE_COMPENSATED = "machine_compensated"  # Makine turgusu ile
    LEARNED = "learned"               # Olcumlerden ogrenilen


class MaterialGroup(Enum):
    """Malzeme grubu (yay geri icin)."""
    MILD_STEEL = "mild_steel"           # S235, S355, Galvanizli
    HIGH_STRENGTH = "high_strength"     # S460, S690, Hardox
    STAINLESS = "stainless"             # 304, 316
    ALUMINUM = "aluminum"               # 5754, 6061
    COPPER_ALLOY = "copper_alloy"       # Bakir, Pirinc
    TITANIUM = "titanium"               # Titanyum


@dataclass
class SpringbackParams:
    """Yay geri hesaplama parametreleri."""
    material_name: str
    thickness: float                   # mm
    v_die: float                       # mm
    radius: float                      # mm (ic yaricap)
    angle: float                       # derece (bukum acisi)
    material_yield: float = 0.0        # MPa (sigma_y)
    material_tensile: float = 0.0      # MPa (sigma_b)
    material_e_mod: float = 0.0        # GPa (E)
    machine_tonnage: float = 0.0       # ton (makine kapasitesi)
    machine_length: float = 0.0        # m (makine uzunlugu)
    bending_length: float = 0.0        # m (bukum boyu)
    friction_coeff: float = 0.15       # Surunme katsayisi
    model: SpringbackModel = SpringbackModel.EMPIRICAL


@dataclass
class SpringbackResult:
    """Yay geri sonucu."""
    springback_angle: float            # derece (yay geri miktari)
    compensated_angle: float           # derece (makineye girilecek aci)
    springback_factor: float           # K_sb = springback / angle
    elastic_recovery: float            # Elastik geri donus (mm)
    plastic_strain: float              # Plastik gerinim
    neutral_axis_shift: float = 0.0    # Notr eksen kaymasi (mm)
    model_used: SpringbackModel = SpringbackModel.EMPIRICAL
    confidence: float = 0.8            # 0-1 guven skor
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Malzeme grubu belirleme
# ---------------------------------------------------------------------------

MATERIAL_GROUPS = {
    # Mild Steel
    "S235 Yumusak Celik": MaterialGroup.MILD_STEEL,
    "S355 Yapi Celigi": MaterialGroup.MILD_STEEL,
    "Galvanizli Celik": MaterialGroup.MILD_STEEL,
    # High Strength
    "Hardox 450": MaterialGroup.HIGH_STRENGTH,
    # Stainless
    "Paslanmaz 304": MaterialGroup.STAINLESS,
    "Paslanmaz 316": MaterialGroup.STAINLESS,
    # Aluminum
    "Aluminyum 5754": MaterialGroup.ALUMINUM,
    "Aluminyum 6061": MaterialGroup.ALUMINUM,
    # Copper Alloys
    "Bakir": MaterialGroup.COPPER_ALLOY,
    "Pirinc": MaterialGroup.COPPER_ALLOY,
}


def get_material_group(material_name: str) -> MaterialGroup:
    return MATERIAL_GROUPS.get(material_name, MaterialGroup.MILD_STEEL)


# ---------------------------------------------------------------------------
# Amperik Springback Model (Varsayilan)
# ---------------------------------------------------------------------------

# Amperik katsayilar: (malzeme_grubu, R/t_araligi) -> katsayi
_SPRINGBACK_COEFFS = {
    # (malzeme_grubu, max_R_over_t) : katsayi
    (MaterialGroup.MILD_STEEL, 0.5): 0.015,
    (MaterialGroup.MILD_STEEL, 1.0): 0.018,
    (MaterialGroup.MILD_STEEL, 2.0): 0.022,
    (MaterialGroup.MILD_STEEL, 4.0): 0.028,
    (MaterialGroup.MILD_STEEL, float('inf')): 0.035,

    (MaterialGroup.HIGH_STRENGTH, 0.5): 0.022,
    (MaterialGroup.HIGH_STRENGTH, 1.0): 0.028,
    (MaterialGroup.HIGH_STRENGTH, 2.0): 0.035,
    (MaterialGroup.HIGH_STRENGTH, 4.0): 0.045,
    (MaterialGroup.HIGH_STRENGTH, float('inf')): 0.055,

    (MaterialGroup.STAINLESS, 0.5): 0.020,
    (MaterialGroup.STAINLESS, 1.0): 0.025,
    (MaterialGroup.STAINLESS, 2.0): 0.032,
    (MaterialGroup.STAINLESS, 4.0): 0.040,
    (MaterialGroup.STAINLESS, float('inf')): 0.050,

    (MaterialGroup.ALUMINUM, 0.5): 0.012,
    (MaterialGroup.ALUMINUM, 1.0): 0.015,
    (MaterialGroup.ALUMINUM, 2.0): 0.020,
    (MaterialGroup.ALUMINUM, 4.0): 0.025,
    (MaterialGroup.ALUMINUM, float('inf')): 0.030,

    (MaterialGroup.COPPER_ALLOY, 0.5): 0.010,
    (MaterialGroup.COPPER_ALLOY, 1.0): 0.013,
    (MaterialGroup.COPPER_ALLOY, 2.0): 0.018,
    (MaterialGroup.COPPER_ALLOY, 4.0): 0.022,
    (MaterialGroup.COPPER_ALLOY, float('inf')): 0.025,
}


def _get_springback_coeff(material_name: str, r_over_t: float) -> float:
    """R/t oranina gore amperik katsayi."""
    group = get_material_group(material_name)
    for (grp, max_r), coeff in sorted(_SPRINGBACK_COEFFS.items()):
        if grp == group and r_over_t <= max_r:
            return coeff
    # Varsayilan
    return 0.025


def springback_empirical(params: SpringbackParams) -> SpringbackResult:
    """Amperik model ile yay geri hesapla."""
    mat = material(params.material_name)
    t = params.thickness
    r = params.radius
    v = params.v_die
    angle = params.angle

    if t <= 0:
        return SpringbackResult(
            springback_angle=0.0, compensated_angle=angle,
            springback_factor=0.0, elastic_recovery=0.0,
            plastic_strain=0.0, model_used=SpringbackModel.EMPIRICAL,
            confidence=0.0, warnings=["Kalinlik sifir veya negatif"]
        )

    # R/t orani
    r_over_t = r / t if t > 0 else 0.0

    # Amperik katsayi
    coeff = _get_springback_coeff(params.material_name, r_over_t)

    # V kalip etkisi (dar V -> daha az yay geri)
    v_effect = 1.0
    if v > 0:
        v_ratio = v / (8 * t) if t > 0 else 1.0
        v_effect = max(0.7, min(1.3, 1.0 + 0.15 * (1.0 - v_ratio)))

    # Aci etkisi (buyuk acilerde daha fazla yay geri)
    angle_effect = 1.0 + 0.002 * max(0, params.angle - 90)

    # Malzeme ozellikleri (sigma_y / E etkisi)
    sigma_y = mat.get("sigma_y", 235)
    e_mod = mat.get("e_mod", 210)
    sy_over_e = (sigma_y / 1000.0) / (e_mod / 1000.0)  # sigma_y / E
    mat_effect = 1.0 + 2.0 * sy_over_e  # Yaklasik

    # Yay geri acisi (derece)
    springback_deg = coeff * params.angle * v_effect * angle_effect * mat_effect

    # Sinirla
    springback_deg = min(springback_deg, params.angle * 0.3)  # Max %30

    # Kompenze acisi
    compensated = params.angle + springback_deg

    # Elastik geri donus (mm) - kucuk bir tahmin
    elastic_recovery = (springback_deg / 360.0) * 2 * math.pi * params.radius * 0.1

    # Plastik gerinim tahmini
    plastic_strain = params.angle / 180.0 * 0.1

    warnings = []
    if springback_deg > 5.0:
        warnings.append(f"Yüksek yay geri ({springback_deg:.1f}°) - test bükümü önerilir.")
    if params.angle > 135:
        warnings.append("Açı 135° üzeri - yay geri tahmini doğruluğu azalır.")

    return SpringbackResult(
        springback_angle=springback_deg,
        compensated_angle=compensated,
        springback_factor=springback_deg / params.angle if params.angle > 0 else 0.0,
        elastic_recovery=elastic_recovery,
        plastic_strain=plastic_strain,
        model_used=SpringbackModel.EMPIRICAL,
        confidence=0.8,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Analitik Model (Elastik-Plastik)
# ---------------------------------------------------------------------------

def springback_analytical(params: SpringbackParams) -> SpringbackResult:
    """Analitik elastik-plastik model (Basit)."""
    mat = material(params.material_name)
    sigma_y = mat.get("sigma_y", 235)  # MPa
    E = mat.get("e_mod", 210) * 1000   # MPa
    t = params.thickness
    r = params.radius
    angle = params.angle

    if t <= 0:
        return SpringbackResult(0.0, params.angle, 0.0, 0.0, 0.0,
                                model_used=SpringbackModel.ANALYTICAL,
                                confidence=0.0, warnings=["Kalinlik sifir"])

    # Büküm gerinimi
    theta = math.radians(angle)
    epsilon_b = t / (2 * r + t)  # Büküm gerinimi (yaklasik)

    # Elastik gerinim geri donusu
    epsilon_e = sigma_y / E

    # Plastik gerinim
    epsilon_p = epsilon_b - epsilon_e
    if epsilon_p < 0:
        epsilon_p = 0.0

    # Yay geri acisi (rad -> deg)
    # Basit model: springback ~ (epsilon_e / epsilon_b) * angle
    if epsilon_b > 0:
        springback_ratio = epsilon_e / epsilon_b
    else:
        springback_ratio = 0.0

    springback_deg = angle * springback_ratio * 0.5  # Guvenlik katsayisi

    compensated = angle + springback_deg

    return SpringbackResult(
        springback_angle=springback_deg,
        compensated_angle=compensated,
        springback_factor=springback_ratio,
        elastic_recovery=epsilon_e * r,
        plastic_strain=epsilon_p,
        model_used=SpringbackModel.ANALYTICAL,
        confidence=0.7,
        warnings=["Analitik model yaklasiktir; test bukum onerilir."]
    )


# ---------------------------------------------------------------------------
# Makine Turgusu Kompenzasyonlu Model
# ---------------------------------------------------------------------------

def springback_machine_compensated(params: SpringbackParams) -> SpringbackResult:
    """Makine turgusunu (deflection) dahil eden model."""
    # Once amperik hesapla
    base = springback_empirical(params)

    if params.machine_tonnage <= 0 or params.machine_length <= 0:
        return base

    # Makine turgusu (deflection) mm cinsinden
    # Basit: delta = C * F * L^3 / (E * I)
    # C = 1/144 (iki uclu destekli kiri, merkezi yuk)
    # F = Toplam kuvvet (kN)
    # L = Makine uzunlugu (mm)
    # E = Cati elastik modulu (~210 GPa)
    # I = Kesit ataleti (tahmini)

    F_per_m = params.machine_tonnage * 9.80665  # kN/m
    total_force = F_per_m * params.bending_length / 1000.0  # kN

    L_mm = params.machine_length * 1000  # mm
    E_frame = 210000  # MPa
    # I tahmini: kiri kesiti ~ (genislik * yukseklik^3) / 12
    # Yaklasik: genislik=gap, yukseklik=frame_thick
    gap = 2600  # mm (tipik)
    frame_h = 400  # mm (tipik)
    I_est = (gap * frame_h**3) / 12.0  # mm^4

    # Maksimum egilme (mm)
    delta_mm = (1.0 / 144.0) * total_force * 1000 * (L_mm**3) / (E_frame * I_est)

    # Bu egilme, büküm acisini degistirir
    # Egilme -> ponson daha uste cikar -> efektif aci kuculur
    # Kacinmasi icin aci artirilmali
    angle_rad = math.radians(params.angle)
    # Egilme aci etkisi (yaklasik)
    if params.bending_length > 0:
        deflection_angle = math.degrees(delta_mm / (params.bending_length * 1000))
    else:
        deflection_angle = 0.0

    # Toplam yay geri = malzeme yay geri + makine turgusu etkisi
    total_springback = base.springback_angle + deflection_angle * 0.5  # Yarisi kompenze olur
    compensated = params.angle + total_springback

    result = SpringbackResult(
        springback_angle=total_springback,
        compensated_angle=compensated,
        springback_factor=total_springback / params.angle if params.angle > 0 else 0.0,
        elastic_recovery=base.elastic_recovery,
        plastic_strain=base.plastic_strain,
        model_used=SpringbackModel.MACHINE_COMPENSATED,
        confidence=0.75,
        warnings=base.warnings + [f"Makine turgusu etkisi: ~{deflection_angle:.2f}°"]
    )

    if deflection_angle > 1.0:
        result.warnings.append("Makine turgusu ciddi; crowning ayari gerekli.")

    return result


# ---------------------------------------------------------------------------
# Ogrenme Tabanli Model (Kullanici olcumlerinden)
# ---------------------------------------------------------------------------

@dataclass
class SpringbackDatabase:
    """Yay geri olcum veritabani."""
    records: list[dict] = field(default_factory=list)

    def add_record(self, params: SpringbackParams, measured_springback: float):
        self.records.append({
            "material": params.material_name,
            "thickness": params.thickness,
            "v_die": params.v_die,
            "radius": params.radius,
            "angle": params.angle,
            "predicted": 0.0,  # doldurulacak
            "measured": measured_springback,
            "deviation": 0.0,
        })

    def predict(self, params: SpringbackParams) -> float:
        """Benzer kayitlardan tahmin yap."""
        if not self.records:
            return 0.0

        # En yakin kayitlari bul (euclidean distance)
        best = None
        best_dist = float('inf')
        for rec in self.records:
            dist = math.sqrt(
                (rec["thickness"] - params.thickness)**2 +
                (rec["v_die"] - params.v_die)**2 / 100.0 +
                (rec["radius"] - params.radius)**2 / 10.0 +
                (rec["angle"] - params.angle)**2 / 100.0
            )
            if dist < best_dist:
                best_dist = dist
                best = rec

        if best and best_dist < 5.0:  # Yaklasik esik
            return best["measured"]

        return 0.0

    def learn_correction(self, params: SpringbackParams) -> float:
        """Katsayi duzeltmesi ogren."""
        pred = self.predict(params)
        if pred > 0:
            return pred / params.angle if params.angle > 0 else 0.0
        return 0.0


def springback_learned(params: SpringbackParams, db: SpringbackDatabase) -> SpringbackResult:
    """Ogrenilmis model ile tahmin."""
    base = springback_empirical(params)
    learned = db.learn_correction(params)

    if learned > 0:
        springback_deg = learned * params.angle
        compensated = params.angle + springback_deg
        return SpringbackResult(
            springback_angle=springback_deg,
            compensated_angle=compensated,
            springback_factor=learned,
            elastic_recovery=0.0,
            plastic_strain=0.0,
            model_used=SpringbackModel.LEARNED,
            confidence=0.85,
            warnings=["Ogrenilmis model kullanildi."]
        )

    return base


# ---------------------------------------------------------------------------
# Ana giris fonksiyonu
# ---------------------------------------------------------------------------

def calculate_springback(params: SpringbackParams,
                         db: Optional[SpringbackDatabase] = None) -> SpringbackResult:
    """Yay geri hesapla (model secimine gore)."""
    if params.model == SpringbackModel.EMPIRICAL:
        return springback_empirical(params)
    elif params.model == SpringbackModel.ANALYTICAL:
        return springback_analytical(params)
    elif params.model == SpringbackModel.MACHINE_COMPENSATED:
        return springback_machine_compensated(params)
    elif params.model == SpringbackModel.LEARNED and db:
        return springback_learned(params, db)
    else:
        return springback_empirical(params)


# ---------------------------------------------------------------------------
# Kolay kullanim fonksiyonu
# ---------------------------------------------------------------------------

def quick_springback(material_name: str, thickness: float, v_die: float,
                     radius: float, angle: float,
                     machine_tonnage: float = 0.0, machine_length: float = 0.0,
                     bending_length: float = 0.0) -> SpringbackResult:
    """Hizli yay geri hesapla (tum parametreler opsiyonel)."""
    params = SpringbackParams(
        material_name=material_name,
        thickness=thickness,
        v_die=v_die,
        radius=radius,
        angle=angle,
        machine_tonnage=machine_tonnage,
        machine_length=machine_length,
        bending_length=bending_length,
    )
    if machine_tonnage > 0 and machine_length > 0:
        params.model = SpringbackModel.MACHINE_COMPENSATED
    return calculate_springback(params)


# ---------------------------------------------------------------------------
# Yardimci: Katsayi tablosu cikti
# ---------------------------------------------------------------------------

def springback_coefficient_table(material_name: str) -> str:
    """Malzeme icin yay geri katsayi tablosu (R/t vs Katsayi)."""
    group = get_material_group(material_name)
    lines = [f"Yay geri katsayilari - {material_name} ({group.value})",
             "R/t    Katsayi  Aciklama"]
    for (grp, max_r), coeff in sorted(_SPRINGBACK_COEFFS.items()):
        if grp == group:
            desc = f"R/t <= {max_r:.1f}" if max_r != float('inf') else "R/t > 4.0"
            lines.append(f"<= {max_r:.1f}    {coeff:.4f}   {desc}")
    return "\n".join(lines)