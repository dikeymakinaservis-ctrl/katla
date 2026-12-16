"""Katla - abkant pres acinim ve buku hesaplayicisinin cekirdek matematigi.

Tum fonksiyonlar saf (pure) fonksiyonlardir; birimler aksi belirtilmedikce
milimetre, MPa, derece ve kN'dir.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Malzeme kutuphanesi
# ---------------------------------------------------------------------------

# Standart V kalip genislikleri (mm)
STANDARD_V = [4, 6, 8, 10, 12, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160]

# Varsayilan malzemeler (Malzeme veritabani bos/bozuk oldugunda yedek).
# (sigma_b MPa, sigma_y MPa, E GPa, K ofset, yogunluk kg/dm3)
_BASE_MATERIALS: dict[str, dict] = {
    "S235 Yumusak Celik": dict(sigma_b=400, sigma_y=235, e_mod=210, k_offset=0.00, density=7.85),
    "S355 Yapi Celigi": dict(sigma_b=470, sigma_y=355, e_mod=210, k_offset=0.00, density=7.85),
    "Galvanizli Celik": dict(sigma_b=420, sigma_y=280, e_mod=210, k_offset=0.00, density=7.85),
    "Paslanmaz 304": dict(sigma_b=600, sigma_y=250, e_mod=200, k_offset=0.02, density=7.90),
    "Paslanmaz 316": dict(sigma_b=620, sigma_y=260, e_mod=200, k_offset=0.02, density=8.00),
    "Aluminyum 5754": dict(sigma_b=240, sigma_y=120, e_mod=70, k_offset=-0.01, density=2.66),
    "Aluminyum 6061": dict(sigma_b=310, sigma_y=275, e_mod=69, k_offset=-0.01, density=2.70),
    "Bakir": dict(sigma_b=220, sigma_y=70, e_mod=120, k_offset=-0.02, density=8.96),
    "Pirinc": dict(sigma_b=350, sigma_y=150, e_mod=100, k_offset=-0.01, density=8.50),
    "Hardox 450": dict(sigma_b=1400, sigma_y=1200, e_mod=210, k_offset=0.03, density=7.85),
}

# Arayuzde kullanilan malzeme adi <-> Malzeme veritabani kodu.
_BASE_TO_DB_CODE: dict[str, str] = {
    "S235 Yumusak Celik": "S235JR",
    "S355 Yapi Celigi": "S355J2",
    "Paslanmaz 304": "1.4301",
    "Paslanmaz 316": "1.4401",
    "Aluminyum 5754": "5754",
    "Aluminyum 6061": "6061",
    "Bakir": "CU-ETP",
    "Hardox 450": "HARDOX450",
}
_DB_CODE_TO_BASE: dict[str, str] = {v: k for k, v in _BASE_TO_DB_CODE.items()}


def _grade_to_props(grade, base: dict | None) -> dict:
    """Veritabani nuansini hesap motorunun malzeme sozlugune cevirir."""
    base = base or {}
    sigma_b = grade.tensile_strength or base.get("sigma_b", 400)
    sigma_y = grade.yield_strength or base.get("sigma_y", 235)
    e_mod = grade.elastic_modulus or base.get("e_mod", 210)
    k_offset = grade.k_offset
    yogunluk = grade.density or (base.get("density", 7.85) * 1000.0)
    return dict(sigma_b=float(sigma_b), sigma_y=float(sigma_y),
                e_mod=float(e_mod), k_offset=float(k_offset),
                density=float(yogunluk) / 1000.0)


def _build_materials() -> dict[str, dict]:
    """Malzeme listesini Malzeme veritabanindan turetir.

    Duzenlenen nuansin degerleri hesaplara gecer; eklenen nuans koduyla
    listelenir; silinen nuans listeden cikar.
    """
    try:
        from .material_db import get_material_database
        db = get_material_database()
        grades = db.grades
    except Exception:
        grades = {}

    sonuc: dict[str, dict] = {}
    for ad, temel in _BASE_MATERIALS.items():
        kod = _BASE_TO_DB_CODE.get(ad)
        if kod is None:
            sonuc[ad] = dict(temel)
            continue
        grade = grades.get(kod)
        if grade is None:
            continue
        sonuc[ad] = _grade_to_props(grade, temel)

    for kod, grade in grades.items():
        if kod in _DB_CODE_TO_BASE or kod in sonuc:
            continue
        sonuc[kod] = _grade_to_props(grade, None)
    return sonuc


class _MaterialLibrary(Mapping):
    """Malzeme veritabanini salt okunur bir eslestirme olarak sunar."""

    def __getitem__(self, key: str) -> dict:
        return _build_materials()[key]

    def __iter__(self):
        return iter(_build_materials())

    def __len__(self) -> int:
        return len(_build_materials())

    def get(self, key: str, default=None):
        return _build_materials().get(key, default)

    def items(self):
        return _build_materials().items()

    def keys(self):
        return _build_materials().keys()

    def values(self):
        return _build_materials().values()


MATERIALS: Mapping = _MaterialLibrary()


def material_names() -> list[str]:
    """Tum sekmelerde kullanilacak guncel malzeme adlari."""
    return list(_build_materials().keys())


def material_code(name: str) -> str | None:
    """Malzeme adinin veritabani kodunu dondurur (fiyat/ozellik icin)."""
    if name in _BASE_TO_DB_CODE:
        return _BASE_TO_DB_CODE[name]
    try:
        from .material_db import get_material_database
        if name in get_material_database().grades:
            return name
    except Exception:
        pass
    return None

# R/t oranina gore K faktoru (hava buku, yumusak celik referansi)
_K_TABLE = [
    (0.25, 0.33), (0.50, 0.34), (1.00, 0.38), (1.50, 0.40),
    (2.00, 0.42), (3.00, 0.44), (4.00, 0.46), (5.00, 0.475), (6.00, 0.50),
]


def material(name: str) -> dict:
    data = _build_materials()
    if name in data:
        return data[name]
    if name in _DB_CODE_TO_BASE and _DB_CODE_TO_BASE[name] in data:
        return data[_DB_CODE_TO_BASE[name]]
    return data.get("S235 Yumusak Celik") or next(iter(data.values()))


def k_factor(radius: float, thickness: float, mat: dict | None = None) -> float:
    """Ic yaricap / kalinlik oranina gore K faktorunu dondurur."""
    if thickness <= 0:
        return 0.5
    ratio = max(0.0, radius) / thickness

    if ratio <= _K_TABLE[0][0]:
        k = _K_TABLE[0][1]
    elif ratio >= _K_TABLE[-1][0]:
        k = _K_TABLE[-1][1]
    else:
        k = _K_TABLE[-1][1]
        for (r1, k1), (r2, k2) in zip(_K_TABLE, _K_TABLE[1:]):
            if r1 <= ratio <= r2:
                span = r2 - r1
                k = k1 if span <= 0 else k1 + (k2 - k1) * (ratio - r1) / span
                break

    if mat:
        k += mat.get("k_offset", 0.0)
    return max(0.28, min(0.50, k))


# ---------------------------------------------------------------------------
# Temel buyuklukler
# ---------------------------------------------------------------------------

def bend_allowance(angle_deg: float, radius: float, thickness: float, k: float) -> float:
    """Bukum payi (BA): notr eksen yay uzunlugu."""
    return math.radians(angle_deg) * (radius + k * thickness)


def setback(angle_deg: float, radius: float, thickness: float) -> float:
    """Kalip temas noktasindan kose noktasina uzaklik (OSSB)."""
    half = math.radians(angle_deg) / 2.0
    if half <= 0:
        return 0.0
    return (radius + thickness) * math.tan(half)


def bend_deduction(angle_deg: float, radius: float, thickness: float, k: float) -> float:
    """Bukum kesintisi (BD) = 2*OSSB - BA."""
    return 2.0 * setback(angle_deg, radius, thickness) - bend_allowance(
        angle_deg, radius, thickness, k)


def tonnage_per_meter(sigma_b: float, thickness: float, v_die: float) -> float:
    """Hava buku icin metrede kN cinsinden kuvvet."""
    if v_die <= 0 or thickness <= 0:
        return 0.0
    return 1.42 * sigma_b * thickness ** 2 / v_die


def kn_to_ton(kn: float) -> float:
    return kn / 9.80665


def min_flange(v_die: float, thickness: float) -> float:
    """90 derece buku icin onerilen en kucuk kenar boyu."""
    return v_die / 2.0 + thickness


def min_inside_radius(v_die: float) -> float:
    """Hava bukuda olusan en kucuk ic yaricap (yaklasik 0.16*V)."""
    return 0.16 * v_die


def recommend_die(thickness: float, warnings: list[str] | None = None) -> list[float]:
    """Kalinliga gore uygun V kaliplari: 6t .. 10t araligi, ideali 8t.

    Uygun standart V yoksa en yakinini dondurur ve uyarıyı ``warnings``
    listesine ekler. Kalinlik pozitif olmali.
    """
    if thickness <= 0:
        if warnings is not None:
            warnings.append("Kalınlık sıfırdan büyük olmalı.")
        return []
    low, ideal, high = 6 * thickness, 8 * thickness, 10 * thickness
    in_range = [v for v in STANDARD_V if low <= v <= high]
    if in_range:
        return in_range
    nearest = min(STANDARD_V, key=lambda v: abs(v - ideal))
    if warnings is not None:
        warnings.append(
            f"Kalınlık {thickness:g} mm için 6t–10t aralığında standart V yok; "
            f"en yakın V {nearest:g} mm önerilir.")
    return [nearest]


def springback(angle_deg: float, radius: float, thickness: float, mat: dict) -> float:
    """Yay geri (springback) tahmini, derece.

    R/t oranı, çekme dayanımı, elastisite modülü ve büküm açısına göre değişir.
    """
    if thickness <= 0 or angle_deg <= 0 or radius < 0:
        return 0.0
    ratio = max(0.05, radius / thickness)
    e_mod = max(50.0, float(mat.get("e_mod", 210.0)))
    return (1.2 * math.sqrt(ratio) * (mat.get("sigma_b", 400) / 450.0)
            * (angle_deg / 90.0) * (210.0 / e_mod))


# ---------------------------------------------------------------------------
# Tekli buku
# ---------------------------------------------------------------------------

@dataclass
class SingleBend:
    material: str
    thickness: float
    v_die: float
    radius: float
    angle: float
    leg_a: float
    leg_b: float
    length_m: float = 1.0
    punch_code: str = ""
    die_code: str = ""

    # hesaplanan
    k: float = 0.0
    allowance: float = 0.0
    deduction: float = 0.0
    flat: float = 0.0
    tonnage_kn: float = 0.0
    tonnage_t: float = 0.0
    tonnage_total_t: float = 0.0
    min_flange: float = 0.0
    r_min: float = 0.0
    springback_deg: float = 0.0
    warnings: list[str] = field(default_factory=list)

    def compute(self) -> "SingleBend":
        mat = material(self.material)
        t, v, r, a = self.thickness, self.v_die, self.radius, self.angle

        self.k = k_factor(r, t, mat)
        self.allowance = bend_allowance(a, r, t, self.k)
        self.deduction = bend_deduction(a, r, t, self.k)
        self.flat = self.leg_a + self.leg_b - self.deduction
        self.tonnage_kn = tonnage_per_meter(mat["sigma_b"], t, v)
        self.tonnage_t = kn_to_ton(self.tonnage_kn)
        self.tonnage_total_t = self.tonnage_t * max(0.0, self.length_m)
        self.min_flange = min_flange(v, t)
        self.r_min = min_inside_radius(v)
        self.springback_deg = springback(a, r, t, mat)

        w: list[str] = []
        if t <= 0:
            w.append("Kalınlık sıfırdan büyük olmalı.")
        if v <= 0:
            w.append("V kalıp sıfırdan büyük olmalı.")
        elif t > 0:
            if v < 6 * t:
                w.append(f"V kalıp çok dar: V ≥ 6·t önerilir (en az {6 * t:.1f} mm).")
            if v > 10 * t:
                w.append(f"V kalıp çok geniş: V ≤ 10·t önerilir (en fazla {10 * t:.1f} mm).")
        if r + 0.01 < self.r_min:
            w.append(f"İç yarıçap hava büküm için çok küçük: en az {self.r_min:.2f} mm.")
        if min(self.leg_a, self.leg_b) + 0.01 < self.min_flange:
            w.append(f"Kenar boyu kısa: en az {self.min_flange:.1f} mm olmalı.")
        if a <= 0 or a >= 180:
            w.append("Büküm açısı 0–180° arasında olmalı.")
        if self.flat <= 0:
            w.append("Açınım sıfır veya negatif: kenar ölçülerini kontrol edin.")
        self.warnings = w
        return self


# ---------------------------------------------------------------------------
# Coklu buku (profil)
# ---------------------------------------------------------------------------

@dataclass
class ProfileSegment:
    """Bir duz kenar ve ardindan gelen buku acisi."""
    length: float
    angle: float = 90.0   # bu kenardan sonraki buku acisi (0 = son kenar)


@dataclass
class ProfileResult:
    flat: float = 0.0
    bends: int = 0
    deductions: list[float] = field(default_factory=list)
    allowances: list[float] = field(default_factory=list)
    points: list[tuple[float, float]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def fold_points(segments: list[ProfileSegment]) -> list[tuple[float, float]]:
    """Kenar uzunluklarindan katlanmis profilin noktalarini uretir.

    Ilk kenar +X yonunde ilerler; her buku icin yon (180 - aci) kadar doner.
    """
    x = y = 0.0
    heading = 0.0
    pts = [(x, y)]
    for i, seg in enumerate(segments):
        x += math.cos(heading) * seg.length
        y += math.sin(heading) * seg.length
        pts.append((x, y))
        if i < len(segments) - 1:
            heading += math.radians(180.0 - seg.angle)
    return pts


def compute_profile(segments: list[ProfileSegment], material_name: str,
                    thickness: float, radius: float, v_die: float) -> ProfileResult:
    mat = material(material_name)
    k = k_factor(radius, thickness, mat)

    res = ProfileResult()
    total = sum(max(0.0, s.length) for s in segments)
    for i, seg in enumerate(segments[:-1]):
        a = seg.angle
        res.allowances.append(bend_allowance(a, radius, thickness, k))
        res.deductions.append(bend_deduction(a, radius, thickness, k))
        res.bends += 1

    res.flat = total - sum(res.deductions)
    res.points = fold_points(segments)

    if thickness <= 0:
        res.warnings.append("Kalınlık sıfırdan büyük olmalı.")
    for i, seg in enumerate(segments):
        if seg.length <= 0:
            res.warnings.append(f"{i + 1}. kenar uzunluğu geçersiz.")
    if res.flat <= 0:
        res.warnings.append("Toplam açınım sıfır veya negatif.")
    if v_die > 0 and thickness > 0 and not (6 * thickness <= v_die <= 10 * thickness):
        res.warnings.append(f"V kalıp {6 * thickness:.0f}–{10 * thickness:.0f} mm aralığında önerilir.")
    return res


# ---------------------------------------------------------------------------
# Koni acinimi
# ---------------------------------------------------------------------------

@dataclass
class ConeResult:
    slant: float = 0.0
    r_big: float = 0.0
    r_small: float = 0.0
    sector_deg: float = 0.0
    chord_big: float = 0.0
    chord_small: float = 0.0
    d_big_neutral: float = 0.0
    d_small_neutral: float = 0.0
    pieces: int = 1
    sector_per_piece: float = 0.0
    warnings: list[str] = field(default_factory=list)


def compute_cone(d_big: float, d_small: float, height: float, thickness: float,
                 pieces: int = 1, inner_ref: bool = False) -> ConeResult:
    """Kesik koninin acinimi.

    d_big / d_small dis (veya ic) caplardir; notr cap icin kalinlik yarisi
    kadar duzeltme yapilir.
    """
    res = ConeResult()
    res.pieces = max(1, int(pieces or 1))

    if d_big <= d_small or height <= 0 or thickness < 0:
        res.warnings.append("Geçerli bir koni için D1 > D2 ve yükseklik > 0 olmalı.")
        return res

    # Notr cap: dis olcuden kalinlik kadar kucuk, ic olcuden kalinlik kadar buyuk
    delta = thickness if inner_ref else -thickness
    d1 = d_big + delta
    d2 = d_small + delta
    res.d_big_neutral, res.d_small_neutral = d1, d2

    if d2 <= 0:
        res.warnings.append("Küçük çap kalınlığa göre çok küçük.")
        return res

    slant = math.hypot((d1 - d2) / 2.0, height)
    res.slant = slant
    res.r_big = slant * d1 / (d1 - d2)
    res.r_small = res.r_big - slant
    res.sector_deg = 360.0 * (d1 - d2) / (2.0 * slant) if slant > 0 else 0.0
    half = math.radians(res.sector_deg) / 2.0
    res.chord_big = 2.0 * res.r_big * math.sin(half)
    res.chord_small = 2.0 * res.r_small * math.sin(half)
    res.sector_per_piece = res.sector_deg / res.pieces

    if res.sector_deg >= 359.9:
        res.warnings.append("Açınım neredeyse tam daire: koni çok kısa, kontrol edin.")
    if res.r_small < 0:
        res.warnings.append("Küçük yarıçap negatif çıktı, ölçüleri kontrol edin.")
    return res


# ---------------------------------------------------------------------------
# Bicimlendirme
# ---------------------------------------------------------------------------

def fmt(value: float, decimals: int = 2) -> str:
    """Turkce ondalik ayiriciyla sayi bicimler."""
    if value is None or not math.isfinite(value):
        return "–"
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")


def fmt_signed(value: float, decimals: int = 2) -> str:
    text = fmt(value, decimals)
    return text if value < 0 else "+" + text
