"""CI kapisi: birim testleri ve iki kisaltma kontrolunu tek komutta calistirir.

Calistirma: python tools/ci_check.py [--strict]

- kisaltma kurali kontrolu CADCraft istemez; font payini ve kesilen satirlari
  denetler, her yerde kosar.
- CADCraft piksel kontrolu kesilen satiri gercek fontta olcer. CADCraft kurulu
  degilse bu adim atlanir; --strict ile atlama da hata sayilir.

Cikis kodu: 0 her sey gecti, 1 hata var.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ATLANDI = 2   # tools/cadcraft_check.py: CADCraft bulunamadi
PIKSEL = "CADCraft piksel kontrolu"
ADIMLAR = (
    ("birim testleri", [sys.executable, "-m", "unittest", "discover",
                        "-s", "tests", "-p", "test_*.py"]),
    ("kisaltma kurali kontrolu", [sys.executable, "tools/kural_kontrol.py"]),
    (PIKSEL, [sys.executable, "tools/cadcraft_check.py"]),
)


def calistir(ad: str, komut: list[str]) -> int:
    """Adimi calistirir ve cikis kodunu dondurur."""
    print(f"== {ad} ==", flush=True)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    kod = subprocess.run(komut, cwd=ROOT, env=env).returncode
    print(f"== {ad}: cikis {kod} ==", flush=True)
    return kod


def main() -> int:
    kodlar = {ad: calistir(ad, komut) for ad, komut in ADIMLAR}
    hatalar = [ad for ad, kod in kodlar.items() if kod != 0]

    if kodlar[PIKSEL] == ATLANDI:
        print(f"{PIKSEL}: ATLANDI (CADCraft bulunamadi)")
        if "--strict" not in sys.argv[1:]:
            hatalar.remove(PIKSEL)

    print("SONUC:", "gecti" if not hatalar else "kaldi - " + ", ".join(hatalar))
    return 0 if not hatalar else 1


if __name__ == "__main__":
    raise SystemExit(main())
