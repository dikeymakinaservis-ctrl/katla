"""Kontrol DXF'leri: kisa ve uzun metinli ESA ve profil acinimlari.

Iki kontrol betigi de ayni DXF'leri kullanir:
- tools/cadcraft_check.py: CADCraft piksel olcumu
- tools/kural_kontrol.py: font payiyla sinir denetimi
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from katla.dxf_export import export_flat_pattern_dxf, save_dxf_file  # noqa: E402
from katla.esa_export import build_flat_dxf, build_job  # noqa: E402
from katla.profiles import calculate_profile  # noqa: E402

UZUN_AD = "Cok Uzun Parca Adi Denemesi 12345 ABCDEF GHIJ KLMNOP"
UZUN_KOD = "P-1234567890 ABCDEF GHIJ KLMNOP QRST"
UZUN_KALIP = "EU-2067-UZUN-KOD-0001234-5678-9012"
UZUN_MALZEME = "Cok Uzun Malzeme Adi Denemesi ABCDEF GHIJ KLMNOP"
UZUN_BASLIK = "Cok Uzun Baslik Denemesi ABCDEF GHIJ KLMNOP QRST"


def esa_dxf(yol: Path, ad: str, kod: str, kalip: str) -> None:
    job = build_job([(10.0, 90.0)] * 20 + [(10.0, 0.0)], "S235JR", 3.0, 4.0, 24.0, 40.0,
                    punch_code=kod, die_code=kalip, part_name=ad)
    save_dxf_file(build_flat_dxf(job), str(yol))


def profil_dxf(yol: Path, malzeme: str, baslik: str) -> None:
    calc = calculate_profile("omega", {"base": 15, "leg1": 15, "leg2": 15, "leg3": 15,
                                       "angle": 90},
                             "S235 Yumusak Celik", 3.0, 3.0, 24.0)
    save_dxf_file(export_flat_pattern_dxf(calc, malzeme, 3.0, 3.0, 24.0, title=baslik),
                  str(yol))


def dxfler(klasor: Path) -> list[tuple[str, Path]]:
    """Kontrol DXF'lerini yazar: (ad, yol)."""
    dosyalar = []
    for ek, ad, kod, kalip in (("kisa", "Parca", "P-1", "EU-2067"),
                               ("uzun", UZUN_AD, UZUN_KOD, UZUN_KALIP)):
        yol = klasor / f"esa_{ek}.dxf"
        esa_dxf(yol, ad, kod, kalip)
        dosyalar.append((f"esa_{ek}", yol))
    for ek, malzeme, baslik in (("kisa", "S235 Yumusak Celik", "Flat Pattern"),
                                ("uzun", UZUN_MALZEME, UZUN_BASLIK)):
        yol = klasor / f"profil_{ek}.dxf"
        profil_dxf(yol, malzeme, baslik)
        dosyalar.append((f"profil_{ek}", yol))
    return dosyalar
