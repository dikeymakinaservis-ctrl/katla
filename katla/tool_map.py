"""Takım kodu eşlemesi: Katla kodu -> tezgahtaki gerçek kalıp/ponsan numarası.

Kullanıcı tablosu: ~/.katla/tool-map.json

Örnek::

    {
      "PR-01": "P-100",
      "PR-D24": "K-24"
    }

Eşlemesi olmayan kod olduğu gibi yazılır. Dosya yoksa veya bozuksa eşleme
boş sayılır; çıktı yine üretilir.
"""

from __future__ import annotations

import json
from pathlib import Path

TOOL_MAP_FILE = Path.home() / ".katla" / "tool-map.json"


def load_tool_map(path: str | Path | None = None) -> dict[str, str]:
    """Eşleme dosyasını okur; hata olursa boş sözlük döner."""
    try:
        data = json.loads(Path(path or TOOL_MAP_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    eslesme: dict[str, str] = {}
    for kod, numara in data.items():
        if not isinstance(kod, str) or not isinstance(numara, (str, int)):
            continue
        kod, numara = kod.strip(), str(numara).strip()
        if kod and numara:
            eslesme[kod] = numara
    return eslesme


def map_tool_code(code: str, mapping: dict[str, str] | None = None) -> str:
    """Katla kodunu tezgah numarasına çevirir; eşleme yoksa kodu döndürür."""
    if not code:
        return code
    return (mapping or {}).get(code, code)


def tool_label(code: str, mapping: dict[str, str] | None = None) -> str:
    """Ekranda gösterilecek ad: eşliyse "P-100 (PR-01)", değilse kod.

    Eşleme yoksa veya tezgah numarası kodla aynıysa yalnız kodu döndürür.
    """
    numara = map_tool_code(code, mapping)
    if not code or numara == code:
        return numara
    return f"{numara} ({code})"
