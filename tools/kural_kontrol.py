"""Kisaltma kuralini CADCraft olmadan denetler.

Calistirma: python tools/kural_kontrol.py

Kural: uzun metinli satir "..." ile kesilir ve kesilen satir, gercek fontta da
siniri asmaz. Gercek font payi = _MARGIN * KISALTMA_PAYI. CADCraft olcumu bu
payin en az 1,36 olmasini gerektirdi (CADCraft fontu Arial'in 1,255-1,363
kati cikti).

Denetim:
1. Gercek font payi yeterli mi?
2. Kisa surumun en genis satiri sinirdir. Uzun surumde kesilen satir, gercek
   fontta bu siniri asamaz.
3. Her turde en az bir satir kesilmis olmali; yoksa kontrol bostur.

Cikis kodu: 0 gecti, 1 kaldi.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from katla.dxf_export import KISALTMA_PAYI, _MARGIN, text_width  # noqa: E402
from tests.dxf_check import ensure_app, texts  # noqa: E402
from tools.kontrol_dxf import dxfler  # noqa: E402

GERCEK_FONT_PAYI = 1.36   # olculen en genis gercek font / Arial orani
TOLERANS_MM = 0.05        # yuvarlama payi
# Olctugumuz genislik _MARGIN payini icerir. Gercek fontta genislik
# mm * (GERCEK_FONT_PAYI / _MARGIN) olur; bu deger siniri asmamali.
FONT_ORANI = GERCEK_FONT_PAYI / _MARGIN


def satirlar(dxf: Path) -> list[tuple[str, float]]:
    """INFO satirlari: (metin, genislik mm).

    Genislik _MARGIN payini icerir; Qt uygulamasi main'de hazirdir.
    """
    info = [t for t in texts(dxf.read_text(encoding="utf-8")) if t[0] == "INFO"]
    info.sort(key=lambda t: -t[2])
    return [(metin, text_width(metin, boy)) for _, _, _, boy, metin in info]


def kontrol(tur: str, kisa: list, uzun: list) -> bool:
    """Sinir kisa surumden gelir; kesilen satir sinirin altinda kalmali."""
    sinir = max(mm for _, mm in kisa)
    kesilen = [(metin, mm) for metin, mm in uzun if metin.endswith("...")]
    print(f"{tur}: sinir {sinir:.2f} mm, kesilen satir {len(kesilen)}")
    if not kesilen:
        print(f"   {tur}: kesilen satir yok - kontrol bos")
        return False

    sonuc = True
    for metin, mm in kesilen:
        asim = mm * FONT_ORANI > sinir + TOLERANS_MM
        print(f"   {mm:6.2f} mm{('  ASIM' if asim else '      ')}  {metin}")
        sonuc = sonuc and not asim
    return sonuc


def main() -> int:
    # DXF'ler uygulamadaki gibi Qt acikken yazilmali; yoksa kesme ve olcum
    # farkli font olcusuyle yapilir ve sonuc karsilastirilamaz.
    ensure_app()
    pay = _MARGIN * KISALTMA_PAYI
    print(f"gercek font payi: {pay:.3f} (en az {GERCEK_FONT_PAYI:.2f})")
    sonuc = pay >= GERCEK_FONT_PAYI - 1e-9
    if not sonuc:
        print(f"   PAY YETERSIZ: {pay:.3f} < {GERCEK_FONT_PAYI:.2f}")

    klasor = Path(tempfile.mkdtemp(prefix="katla_kural_"))
    try:
        olcum = {ad: satirlar(dxf) for ad, dxf in dxfler(klasor)}
    finally:
        shutil.rmtree(klasor, ignore_errors=True)

    for tur in ("esa", "profil"):
        sonuc = kontrol(tur, olcum[f"{tur}_kisa"], olcum[f"{tur}_uzun"]) and sonuc

    print("SONUC:", "gecti" if sonuc else "kaldi")
    return 0 if sonuc else 1


if __name__ == "__main__":
    raise SystemExit(main())
