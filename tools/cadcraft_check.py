"""CADCraft piksel kontrolu: kisalan INFO satirlari gercek fontta siniri asar mi?

Calistirma: python tools/cadcraft_check.py

Her tur icin iki DXF uretilir: kisa metinli (standart) ve uzun metinli
(uzun parca adi, uzun ponsan/kalip kodu, uzun malzeme adi, uzun baslik).
CADCraft bu DXF'leri PNG'ye cevirir ve INFO satirlarinin gercek piksel
genisligi olculur.

Sinir: kisa surumun en genis satiri. Uzun surumde "..." ile kesilen satir
bu siniri asarsa betik hata verir (cikis kodu 1).

Gecici dosyalar is bitince silinir. CADCraft yolu CADCRAFT_CLI ortam
degiskeniyle degistirilebilir.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402

from katla.dxf_export import INFO_SATIR_ARALIGI  # noqa: E402
from tests.dxf_check import texts  # noqa: E402
from tools.kontrol_dxf import dxfler  # noqa: E402

CADCRAFT = os.environ.get("CADCRAFT_CLI") or r"C:\Program Files\CADCraft\cadcraft-cli.exe"
TOLERANS_MM = 0.5   # olcum yuvarlamasi icin pay


def cevir(dxf: Path, png: Path) -> None:
    """CADCraft DXF'i PNG'ye cevirir."""
    subprocess.run([CADCRAFT, "convert", str(dxf.resolve()), str(png.resolve())],
                   check=True, capture_output=True)


def bantlar(png: Path) -> list[tuple[int, int]]:
    """INFO yazilarinin bantlari: (ust y, genislik px). Camgobegi pikseller."""
    im = Image.open(png).convert("RGB")
    px = im.load()
    en, boy = im.size
    satir: dict[int, tuple[int, int]] = {}
    for y in range(boy):
        for x in range(en):
            r, g, b = px[x, y]
            if g > 130 and b > 130 and r < g - 50 and r < b - 50:
                sol, sag = satir.get(y, (x, x))
                satir[y] = (min(sol, x), max(sag, x))

    gruplar: list[list[int]] = []   # [sol, sag, ust, alt]
    for y, (sol, sag) in sorted(satir.items()):
        if gruplar and y - gruplar[-1][3] <= 3:
            g = gruplar[-1]
            g[0] = min(g[0], sol)
            g[1] = max(g[1], sag)
            g[3] = y
        else:
            gruplar.append([sol, sag, y, y])
    return [(ust, sag - sol + 1) for sol, sag, ust, alt in gruplar if alt - ust >= 5]


def satirlar(ad: str, dxf: Path) -> tuple[list[tuple[str, float]], float]:
    """INFO satirlari (metin, genislik mm) ve olcek (px/mm)."""
    png = dxf.with_suffix(".png")
    cevir(dxf, png)
    # Her yazi: (tur, x, y, yazi boyu, metin). En ust satir once gelsin.
    info = [y for y in texts(dxf.read_text(encoding="utf-8")) if y[0] == "INFO"]
    info.sort(key=lambda y: -y[2])
    bant = bantlar(png)
    if len(bant) != len(info):
        raise ValueError(f"{ad}: bant {len(bant)}, yazi {len(info)} - olcum guvenilir degil")

    aralik_mm = info[0][3] * INFO_SATIR_ARALIGI
    olcek = (bant[-1][0] - bant[0][0]) / ((len(bant) - 1) * aralik_mm)   # px / mm
    return [(info[i][4], bant[i][1] / olcek) for i in range(len(info))], olcek


def kontrol(tur: str, kisa: list, uzun: list, olcek: float) -> bool:
    """Uzun surumun kesilen satirlari kisa surumun sinirini asiyor mu?"""
    sinir = max(mm for _, mm in kisa)
    print(f"{tur}: olcek {olcek:.2f} px/mm, sinir {sinir:.2f} mm "
          f"(kisa surumun en genis satiri)")

    asan = []
    for metin, mm in uzun:
        kesik = metin.endswith("...")
        asim = kesik and mm > sinir + TOLERANS_MM
        print(f"   {'KESIK' if kesik else '     '} {mm:6.2f} mm  {metin}"
              f"{'  ASIM' if asim else ''}")
        if asim:
            asan.append((metin, mm))

    if not any(metin.endswith("...") for metin, _ in uzun):
        print(f"   {tur}: kesilen satir yok - kontrol bos")
    for metin, mm in asan:
        print(f"   {tur}: SINIR ASILDI {mm:.2f} > {sinir:.2f} mm: {metin}")
    return not asan


def main() -> int:
    if not Path(CADCRAFT).exists():
        print(f"CADCraft bulunamadi: {CADCRAFT}")
        print("Yolu CADCRAFT_CLI ortam degiskeniyle ver.")
        return 2

    klasor = Path(tempfile.mkdtemp(prefix="katla_cadcraft_"))
    try:
        olcum = {ad: satirlar(ad, dxf) for ad, dxf in dxfler(klasor)}
    finally:
        shutil.rmtree(klasor, ignore_errors=True)

    sonuc = True
    for tur in ("esa", "profil"):
        kisa, olcek = olcum[f"{tur}_kisa"]
        uzun, _ = olcum[f"{tur}_uzun"]
        sonuc = kontrol(tur, kisa, uzun, olcek) and sonuc
    print("SONUC:", "gecti" if sonuc else "kaldi")
    return 0 if sonuc else 1


if __name__ == "__main__":
    raise SystemExit(main())
