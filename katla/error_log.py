"""Katla - hata gunlugu.

Kullaniciya gosterilen hatalari `~/.katla/katla.log` dosyasina yazar.
Testler `KATLA_LOG_PATH` ortam degiskeniyle baska bir dosya secebilir.
"""

from __future__ import annotations

import os
import traceback
from datetime import datetime
from pathlib import Path


def log_path() -> Path:
    """Gunluk dosyasi yolunu dondurur."""
    ozel = os.environ.get("KATLA_LOG_PATH")
    if ozel:
        return Path(ozel)
    return Path.home() / ".katla" / "katla.log"


def log_error(context: str, exc: BaseException) -> Path | None:
    """Hatayi zaman damgasi ve iz yiginiyla gunluge yazar.

    Yazma basarisiz olursa uygulamayi engellemez; None dondurur.
    """
    try:
        yol = log_path()
        yol.parent.mkdir(parents=True, exist_ok=True)
        zaman = datetime.now().isoformat(timespec="seconds")
        with yol.open("a", encoding="utf-8") as dosya:
            dosya.write(f"[{zaman}] {context}: {exc}\n")
            dosya.write("".join(traceback.format_exception(
                type(exc), exc, exc.__traceback__)))
            dosya.write("\n")
        return yol
    except Exception:
        return None
