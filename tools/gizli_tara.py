"""Depodaki izlenen dosyalarda ve commit gecmisinde gizli bilgi kalibi arar.

Calistirma: python tools/gizli_tara.py

Gizli bilgi: anahtar, sifre, token ve URL icinde sifre. Ikili dosyalar
atlanir. Bir satir yanlis alarm ise satirin sonuna "gizli-tara: izin" yaz.
Bulunan deger ekrana yazilmaz; yalniz dosya (ve gecmiste commit), satir ve
kural adi gorunur.

Gecmis taramasi tum dallari kapsar. Bir commit'te eklenen ve sonraki bir
commit'te silinen satir da yakalanir. Bunun icin klonda tum commitler
bulunmalidir; CI'da checkout adimi fetch-depth: 0 kullanir.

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


def git(*args: str) -> bytes:
    """Git komutunu calistirir ve ham ciktisini dondurur."""
    return subprocess.run(["git", *args], cwd=ROOT,
                          capture_output=True, check=True).stdout


def eslesmeler(satir: str) -> list[str]:
    """Satirda eslesen kural adlari; izin isaretli satir atlanir."""
    if IZIN in satir:
        return []
    return [ad for ad, kalip in KURALLAR if kalip.search(satir)]


def izlenen_dosyalar() -> list[str]:
    """Git'in izledigi dosyalarin yollarini dondurur."""
    cikti = git("ls-files", "-z")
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

    return [(no, ad) for no, satir in enumerate(satirlar, 1)
            for ad in eslesmeler(satir)]


def gecmis_bulgulari() -> tuple[int, list[tuple[str, str, int, str]]]:
    """Tum commitlerde eklenen satirlardaki bulgular.

    Donus: (commit sayisi, [(kisa commit, yol, satir, kural), ...]).
    """
    cikti = git("log", "--all", "--format=COMMIT:%H", "--unified=0",
                "--no-color", "-p").decode("utf-8", "replace")
    commit = yol = ""
    commitler = set()
    no = 0
    bulgular = []
    for satir in cikti.splitlines():
        if satir.startswith("COMMIT:"):
            commit = satir[7:]
            commitler.add(commit)
            yol = ""
        elif satir.startswith("+++ "):
            yol = satir[6:] if satir.startswith("+++ b/") else ""
        elif satir.startswith("@@"):
            esle = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", satir)
            no = int(esle.group(1)) if esle else 0
        elif satir.startswith("+") and yol:
            bulgular += [(commit[:7], yol, no, ad)
                         for ad in eslesmeler(satir[1:])]
            no += 1
    return len(commitler), bulgular


def main() -> int:
    try:
        dosyalar = izlenen_dosyalar()
        commit_sayisi, gecmis = gecmis_bulgulari()
    except (OSError, subprocess.CalledProcessError) as hata:
        print("git calismadi:", hata)
        return 1

    bulgular = [(yol, no, ad) for yol in dosyalar
                for no, ad in tara(ROOT / yol)]
    for yol, no, ad in bulgular:
        print(f"{yol}:{no}: {ad}")
    for commit, yol, no, ad in gecmis:
        print(f"{commit} {yol}:{no}: {ad}")

    toplam = len(bulgular) + len(gecmis)
    print(f"{len(dosyalar)} dosya, {commit_sayisi} commit tarandi, {toplam} bulgu")
    print("SONUC:", "gecti" if not toplam else "kaldi")
    return 0 if not toplam else 1


if __name__ == "__main__":
    raise SystemExit(main())
