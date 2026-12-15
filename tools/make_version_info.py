"""tools/version_info.txt dosyasini tek surum kaynagindan yazar.

Surum kaynagi: katla/__init__.py icindeki __version__ satiri.
Cikti: PyInstaller EXE surum kaynagi (tools/version_info.txt).

Calistirma: python tools/make_version_info.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KAYNAK = ROOT / "katla" / "__init__.py"
CIKTI = ROOT / "tools" / "version_info.txt"


def surum_oku() -> str:
    """katla/__init__.py icindeki __version__ degerini okur (ornek: '3.1')."""
    metin = KAYNAK.read_text(encoding="utf-8")
    eslesme = re.search(r'^__version__\s*=\s*"([^"]+)"', metin, re.MULTILINE)
    if not eslesme:
        raise SystemExit("Hata: katla/__init__.py icinde __version__ bulunamadi.")
    return eslesme.group(1)


def surum_bilgisi(metin: str) -> str:
    """Surum dizesinden VSVersionInfo icerigini uretir."""
    parcalar = [int(p) for p in re.findall(r"\d+", metin)]
    if not parcalar:
        raise SystemExit(f"Hata: surum sayisal degil: {metin!r}")
    parcalar = (parcalar + [0, 0, 0, 0])[:4]
    dortlu = ",".join(str(p) for p in parcalar)
    tam = ".".join(str(p) for p in parcalar)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({dortlu}),
    prodvers=({dortlu}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904b0', [
        StringStruct('CompanyName', 'Katla'),
        StringStruct('FileDescription', 'Katla - Abkant pres acinim ve buku hesaplayici'),
        StringStruct('FileVersion', '{tam}'),
        StringStruct('InternalName', 'Katla'),
        StringStruct('OriginalFilename', 'Katla.exe'),
        StringStruct('ProductName', 'Katla'),
        StringStruct('ProductVersion', '{tam}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main() -> int:
    surum = surum_oku()
    CIKTI.write_text(surum_bilgisi(surum), encoding="utf-8", newline="\r\n")
    print(f"surum {surum} -> {CIKTI.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
