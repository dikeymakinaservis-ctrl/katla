"""Depodaki izlenen dosyalarda gizli bilgi kalibi arar.

Calistirma: python tools/gizli_tara.py

Gizli bilgi: anahtar, sifre, token ve URL icinde sifre. Ikili dosyalar
atlanir. Bir satir yanlis alarm ise satirin sonuna "gizli-tara: izin" yaz.
Bulunan deger ekrana yazilmaz; yalniz dosya, satir ve kural adi gorunur.

Cikis kodu: 0 temiz, 1 bulgu var.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IZIN = "gizli-tara: izin"

KURALLAR = (
    ("ozel anahtar", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS anahtari", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GitHub tokeni", re.compile(r"(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}")),
    ("OpenAI anahtari", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("Slack tokeni", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("Google anahtari", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("JWT", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")),
    ("URL icinde sifre", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@")),
    ("atanmis gizli deger", re.compile(
        r"\b(?:api[_-]?key|secret|password|passwd|parola|sifre|token)\b"
        r"\s*[:=]\s*['\"][^'\"]{6,}['\"]", re.IGNORECASE)),
)


def izlenen_dosyalar() -> list[str]:
    """Git'in izledigi dosyalarin yollarini dondurur."""
    cikti = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT,
                           capture_output=True, check=True).stdout
    return [yol for yol in cikti.decode("utf-8").split("\0") if yol]


def tara(yol: Path) -> list[tuple[int, str]]:
    """Dosyadaki bulgular: (satir numarasi, kural adi)."""
    veri = yol.read_bytes()
    if b"\0" in veri[:4096]:
        return []
    try:
        satirlar = veri.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return []

    bulgular = []
    for no, satir in enumerate(satirlar, 1):
        if IZIN in satir:
            continue
        bulgular += [(no, ad) for ad, kalip in KURALLAR if kalip.search(satir)]
    return bulgular


def main() -> int:
    try:
        dosyalar = izlenen_dosyalar()
    except (OSError, subprocess.CalledProcessError) as hata:
        print("git calismadi:", hata)
        return 1

    bulgular = [(yol, no, ad) for yol in dosyalar
                for no, ad in tara(ROOT / yol)]
    for yol, no, ad in bulgular:
        print(f"{yol}:{no}: {ad}")

    print(f"{len(dosyalar)} dosya tarandi, {len(bulgular)} bulgu")
    print("SONUC:", "gecti" if not bulgular else "kaldi")
    return 0 if not bulgular else 1


if __name__ == "__main__":
    raise SystemExit(main())
