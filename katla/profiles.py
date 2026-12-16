"""Katla - Profil tipleri ve coklu büküm.

BENDIQ'deki profil tipleri: Duz plaka, U-kanal, Z-profil, Omega/Sapka,
Kosebent L, ve ozel profiller.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import math

from .core import ProfileSegment, compute_profile, bend_deduction, k_factor, material


class ProfileType(Enum):
    """Profil turu."""
    FLAT = "flat"                    # Duz plaka
    U_CHANNEL = "u_channel"          # U-kanal
    Z_PROFILE = "z_profile"          # Z-profil
    OMEGA = "omega"                  # Omega / Sapka
    CORNER_BEND_L = "corner_bend_l"  # Kosebent L
    CUSTOM = "custom"                # Ozel


@dataclass
class ProfileTemplate:
    """Profil sabloonu - kenar uzunluklari ve büküm açilari."""
    name: str
    profile_type: ProfileType
    description: str = ""
    # Parametrik boyutlar (None = kullanici girer)
    params: dict[str, float] = field(default_factory=dict)
    # Sabit segmentler (parametreler kullanilarak olusturulur)
    fixed_segments: list[ProfileSegment] = field(default_factory=list)

    def generate_segments(self, params: dict[str, float],
                          material_name: str, thickness: float,
                          radius: float, v_die: float) -> list[ProfileSegment]:
        """Parametrelerden segmentleri olustur."""
        return self.fixed_segments


# ---------------------------------------------------------------------------
# Hazir profil sablonlari
# ---------------------------------------------------------------------------

def _bend_segments(legs: list[float], angles: list[float]) -> list[ProfileSegment]:
    """Kenar uzunluk ve aci listelerinden segmentleri olustur."""
    segs = []
    for i, (leg, angle) in enumerate(zip(legs, angles)):
        segs.append(ProfileSegment(leg, angle))
    # Son kenar (aci 0)
    if len(legs) > len(angles):
        segs.append(ProfileSegment(legs[-1], 0.0))
    return segs


# --- Duz Plaka ---
FLAT_TEMPLATE = ProfileTemplate(
    name="Duz Plaka",
    profile_type=ProfileType.FLAT,
    description="Tek bükümsüz duz sac plakasi.",
    fixed_segments=[ProfileSegment(100.0, 0.0)],
)

# --- U-Kanal ---
U_CHANNEL_TEMPLATE = ProfileTemplate(
    name="U-Kanal",
    profile_type=ProfileType.U_CHANNEL,
    description="Iki yan bükümlü U-kanal (kanatlar ayni yonde).",
    params={
        "base": 100.0,      # Taban genisligi
        "leg": 50.0,        # Kanat yuksekligi
        "angle": 90.0,      # Büküm açisi
    },
    fixed_segments=[],  # Parametrik olusturulur
)

# --- Z-Profil ---
Z_PROFILE_TEMPLATE = ProfileTemplate(
    name="Z-Profil",
    profile_type=ProfileType.Z_PROFILE,
    description="Z-sekilli profil (kanatlar zıt yonde).",
    params={
        "base": 100.0,
        "leg": 50.0,
        "angle": 90.0,
    },
    fixed_segments=[],
)

# --- Omega / Sapka ---
OMEGA_TEMPLATE = ProfileTemplate(
    name="Omega / Sapka",
    profile_type=ProfileType.OMEGA,
    description="Omega (şapka) profili - iki dis büküm + iki ic büküm.",
    params={
        "base": 100.0,
        "leg1": 30.0,       # Ilk kanat
        "leg2": 40.0,       # Ic kanat
        "leg3": 30.0,       # Son kanat
        "angle": 90.0,
    },
    fixed_segments=[],
)

# --- Kosebent L ---
CORNER_BEND_L_TEMPLATE = ProfileTemplate(
    name="Köşebent L",
    profile_type=ProfileType.CORNER_BEND_L,
    description="L-sekilli köşebent (tek büküm).",
    params={
        "leg_a": 50.0,
        "leg_b": 50.0,
        "angle": 90.0,
    },
    fixed_segments=[],
)

# --- J-Profil ---
J_PROFILE_TEMPLATE = ProfileTemplate(
    name="J-Profil",
    profile_type=ProfileType.CUSTOM,
    description="J-sekilli profil (bir kanat uzun, diger kisa).",
    params={
        "base": 100.0,
        "leg_long": 60.0,
        "leg_short": 20.0,
        "angle": 90.0,
    },
    fixed_segments=[],
)

# --- Hat-Profili ---
HAT_PROFILE_TEMPLATE = ProfileTemplate(
    name="Hat Profili",
    profile_type=ProfileType.CUSTOM,
    description="Hat profili (Omega tersi - ic bükümler disarda).",
    params={
        "base": 100.0,
        "leg1": 30.0,
        "leg2": 40.0,
        "leg3": 30.0,
        "angle": 90.0,
    },
    fixed_segments=[],
)

# --- C-Profil ---
C_PROFILE_TEMPLATE = ProfileTemplate(
    name="C-Profil",
    profile_type=ProfileType.CUSTOM,
    description="C-profili (iki yan ayni yonde, ust/alt kanatlar).",
    params={
        "base": 100.0,
        "leg": 50.0,
        "flange": 15.0,     # Ust/alt kanat
        "angle": 90.0,
    },
    fixed_segments=[],
)


# ---------------------------------------------------------------------------
# Parametrik segment olusturucular
# ---------------------------------------------------------------------------

def generate_u_channel(base: float, leg: float, angle: float) -> list[ProfileSegment]:
    """U-kanal: Taban - Kanat - Taban - Kanat"""
    return [
        ProfileSegment(base, angle),     # Taban -> 1. kanat
        ProfileSegment(leg, angle),      # 1. kanat -> Taban
        ProfileSegment(base, angle),     # Taban -> 2. kanat
        ProfileSegment(leg, 0.0),        # 2. kanat (son)
    ]


def generate_z_profile(base: float, leg: float, angle: float) -> list[ProfileSegment]:
    """Z-profil: Taban - Kanat - Taban - Kanat (zıt yon)"""
    return [
        ProfileSegment(base, angle),     # Taban -> 1. kanat (ornegin +90)
        ProfileSegment(leg, angle),      # 1. kanat -> Taban
        ProfileSegment(base, 180-angle), # Taban -> 2. kanat (zıt yon, 180-angle)
        ProfileSegment(leg, 0.0),        # 2. kanat (son)
    ]


def generate_omega(base: float, leg1: float, leg2: float, leg3: float, angle: float) -> list[ProfileSegment]:
    """Omega: Taban - Dis kanat1 - Taban - Ic kanat2 - Taban - Dis kanat3"""
    return [
        ProfileSegment(base, angle),     # Taban -> Dis kanat1
        ProfileSegment(leg1, angle),     # Dis kanat1 -> Taban
        ProfileSegment(base, angle),     # Taban -> Ic kanat2 (ayni yon)
        ProfileSegment(leg2, angle),     # Ic kanat2 -> Taban
        ProfileSegment(base, angle),     # Taban -> Dis kanat3
        ProfileSegment(leg3, 0.0),       # Dis kanat3 (son)
    ]


def generate_hat_profile(base: float, leg1: float, leg2: float, leg3: float, angle: float) -> list[ProfileSegment]:
    """Hat profili: Taban - Ic kanat1 - Taban - Dis kanat2 - Taban - Ic kanat3"""
    return [
        ProfileSegment(base, angle),     # Taban -> Ic kanat1
        ProfileSegment(leg1, angle),     # Ic kanat1 -> Taban
        ProfileSegment(base, 180-angle), # Taban -> Dis kanat2 (zıt yon)
        ProfileSegment(leg2, 180-angle), # Dis kanat2 -> Taban
        ProfileSegment(base, 180-angle), # Taban -> Ic kanat3
        ProfileSegment(leg3, 0.0),       # Ic kanat3 (son)
    ]


def generate_c_profile(base: float, leg: float, flange: float, angle: float) -> list[ProfileSegment]:
    """C-profil: Taban - Kanat - Ust kanat - Taban - Alt kanat"""
    return [
        ProfileSegment(base, angle),       # Taban -> Yan kanat
        ProfileSegment(leg, angle),        # Yan kanat -> Ust kanat
        ProfileSegment(flange, 180-angle), # Ust kanat -> Taban (zıt)
        ProfileSegment(base, 180-angle),   # Taban -> Alt kanat (zıt)
        ProfileSegment(flange, 0.0),       # Alt kanat (son)
    ]


def generate_j_profile(base: float, leg_long: float, leg_short: float, angle: float) -> list[ProfileSegment]:
    """J-profil: Taban - Uzun kanat - Taban - Kisa kanat"""
    return [
        ProfileSegment(base, angle),       # Taban -> Uzun kanat
        ProfileSegment(leg_long, angle),   # Uzun kanat -> Taban
        ProfileSegment(base, angle),       # Taban -> Kisa kanat
        ProfileSegment(leg_short, 0.0),    # Kisa kanat (son)
    ]


def generate_corner_bend_l(leg_a: float, leg_b: float, angle: float) -> list[ProfileSegment]:
    """Köşebent L - tek büküm."""
    return [
        ProfileSegment(leg_a, angle),
        ProfileSegment(leg_b, 0.0),
    ]


# ---------------------------------------------------------------------------
# Profil sablonu kayitlari
# ---------------------------------------------------------------------------

PROFILE_TEMPLATES: dict[str, ProfileTemplate] = {
    "flat": FLAT_TEMPLATE,
    "u_channel": U_CHANNEL_TEMPLATE,
    "z_profile": Z_PROFILE_TEMPLATE,
    "omega": OMEGA_TEMPLATE,
    "corner_bend_l": CORNER_BEND_L_TEMPLATE,
    "j_profile": J_PROFILE_TEMPLATE,
    "hat_profile": HAT_PROFILE_TEMPLATE,
    "c_profile": C_PROFILE_TEMPLATE,
}


# Dinamik segment olusturucu haritasi
SEGMENT_GENERATORS: dict[str, callable] = {
    "u_channel": generate_u_channel,
    "z_profile": generate_z_profile,
    "omega": generate_omega,
    "hat_profile": generate_hat_profile,
    "c_profile": generate_c_profile,
    "j_profile": generate_j_profile,
    "corner_bend_l": generate_corner_bend_l,
}


def create_profile_segments(template_key: str, params: dict[str, float]) -> list[ProfileSegment]:
    """Sablon anahtari ve parametrelerden segmentleri olustur.

    Parametre sozlugunde sablona ait olmayan ek alanlar (malzeme, kalinlik,
    takim kodu vb.) bulunabilir; bunlar yok sayilir.
    """
    generator = SEGMENT_GENERATORS.get(template_key)
    if not generator:
        return []
    import inspect
    kabul = inspect.signature(generator).parameters
    uygun = {k: v for k, v in params.items() if k in kabul}
    return generator(**uygun)


def get_profile_template(key: str) -> Optional[ProfileTemplate]:
    return PROFILE_TEMPLATES.get(key)


def list_profile_templates() -> list[ProfileTemplate]:
    return list(PROFILE_TEMPLATES.values())


# ---------------------------------------------------------------------------
# Profil hesaplama yardimcilari
# ---------------------------------------------------------------------------

@dataclass
class ProfileCalculation:
    """Profil hesaplama sonucu."""
    template_key: str
    params: dict[str, float]
    segments: list[ProfileSegment]
    flat_length: float
    bend_count: int
    total_deduction: float
    deductions: list[float]
    k_factor_used: float
    warnings: list[str] = field(default_factory=list)


def calculate_profile(template_key: str, params: dict[str, float],
                      material_name: str, thickness: float,
                      radius: float, v_die: float) -> ProfileCalculation:
    """Profil sablonunu hesapla."""
    mat = material(material_name)
    k = k_factor(radius, thickness, mat)

    # Hesap parametreleri (kalınlık, yarıçap, V, malzeme) sonuç nesnesinde de
    # saklanır; maliyet, çarpışma, optimizasyon ve DXF modülleri bunları okur.
    hesap_params = dict(params)
    hesap_params.update({"thickness": thickness, "radius": radius,
                         "v_die": v_die, "material_name": material_name})

    segments = create_profile_segments(template_key, params)
    if not segments:
        return ProfileCalculation(
            template_key=template_key,
            params=hesap_params,
            segments=[],
            flat_length=0.0,
            bend_count=0,
            total_deduction=0.0,
            deductions=[],
            k_factor_used=k,
            warnings=["Gecersiz sablon veya parametreler."],
        )

    # Her büküm icin BD hesapla
    deductions = []
    for seg in segments[:-1]:  # Son segment bükümsüz
        if seg.angle > 0:
            bd = bend_deduction(seg.angle, radius, thickness, k)
            deductions.append(bd)
        else:
            deductions.append(0.0)

    total_deduction = sum(deductions)
    total_leg = sum(seg.length for seg in segments)
    flat_length = total_leg - total_deduction
    bend_count = len([s for s in segments if s.angle > 0])

    warnings = []
    if flat_length <= 0:
        warnings.append("Açınım sıfır veya negatif: parametreleri kontrol edin.")
    if thickness <= 0:
        warnings.append("Kalınlık sıfırdan büyük olmalı.")

    return ProfileCalculation(
        template_key=template_key,
        params=hesap_params,
        segments=segments,
        flat_length=flat_length,
        bend_count=bend_count,
        total_deduction=total_deduction,
        deductions=deductions,
        k_factor_used=k,
        warnings=warnings,
    )