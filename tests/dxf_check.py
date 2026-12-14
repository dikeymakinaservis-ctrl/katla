"""Testler icin DXF kontrol yardimcilari: baslik, yazi listesi, cakisma, bosluk."""

import os

from katla.dxf_export import MIN_BOSLUK_ORANI

# CADCraft ayni yaziyi Arial'in 1,19-1,36 kati genislikte ciziyor (olculdu:
# sayilar 1,19, "Toplam: ..." 1,29, "90 deg" 1,36).
CADCRAFT_PAY = 1.19  # alt sinir: cakisma kontrolu
CADCRAFT_PAY_GUVENLI = 1.4  # ust sinir + pay: bosluk kontrolu


def ensure_app():
    """Yazi olcusu icin Qt uygulamasini hazirlar (yoksa olusturur)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def header(dxf: str) -> dict[str, list[str]]:
    """HEADER bolumundeki degiskenler: ad -> deger listesi."""
    lines = dxf.splitlines()
    start = 0
    for i in range(len(lines) - 1):
        if lines[i].strip() == "2" and lines[i + 1].strip() == "HEADER":
            start = i + 2
            break
    out: dict[str, list[str]] = {}
    key = None
    for i in range(start, len(lines) - 1, 2):
        code, value = lines[i].strip(), lines[i + 1].strip()
        if code == "0":  # bolum bitti
            break
        if code == "9":
            key = value
            out[key] = []
        elif key:
            out[key].append(value)
    return out


def texts(dxf: str) -> list[tuple[str, float, float, float, str]]:
    """TEXT varliklari: (katman, x, y, yukseklik, metin)."""
    lines = dxf.splitlines()
    out = []
    i = 0
    while i < len(lines) - 1:
        if lines[i].strip() == "0" and lines[i + 1].strip() == "TEXT":
            groups: dict[str, str] = {}
            j = i + 2
            while j < len(lines) - 1 and lines[j].strip() != "0":
                groups[lines[j].strip()] = lines[j + 1]
                j += 2
            out.append((groups.get("8", "0"), float(groups["10"]),
                        float(groups["20"]), float(groups["40"]), groups["1"]))
            i = j
        else:
            i += 1
    return out


def outline(dxf: str) -> tuple[float, float, float, float]:
    """OUTLINE katmanindaki POLYLINE kose noktalarindan parca siniri."""
    lines = dxf.splitlines()
    points = []
    i = 0
    while i < len(lines) - 1:
        if lines[i].strip() == "0" and lines[i + 1].strip() == "VERTEX":
            groups: dict[str, str] = {}
            j = i + 2
            while j < len(lines) - 1 and lines[j].strip() != "0":
                groups[lines[j].strip()] = lines[j + 1]
                j += 2
            if groups.get("8") == "OUTLINE":
                points.append((float(groups["10"]), float(groups["20"])))
            i = j
        else:
            i += 1
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), max(xs), min(ys), max(ys))


def label_boxes(labels: list[tuple[float, float, float, str]],
                reader: float = CADCRAFT_PAY) -> list[tuple[float, float, float, float]]:
    """Etiket kutulari: (sol, sag, y, yukseklik).

    labels: (x, y, yukseklik, metin). Genislik `reader` payiyla olculur.
    """
    from katla.dxf_export import text_width

    return [(x, x + text_width(text, h, reader), y, h)
            for x, y, h, text in labels]


def close_labels(labels: list[tuple[float, float, float, str]],
                 reader: float = CADCRAFT_PAY_GUVENLI,
                 share: float = MIN_BOSLUK_ORANI) -> list[str]:
    """Birbirine cok yakin etiket ciftlerini yazar.

    labels: (x, y, yukseklik, metin). Iki yazi arasindaki bosluk, yatay ve
    dikey bosluktan buyuk olanidir. Bosluk `share * yukseklik`'ten azsa
    cift yakin sayilir.
    """
    boxes = label_boxes(labels, reader)
    found = []
    for i, (l1, r1, y1, h1) in enumerate(boxes):
        for j, (l2, r2, y2, h2) in enumerate(boxes[i + 1:], i + 1):
            bosluk = max(max(l2 - r1, l1 - r2), abs(y1 - y2) - h1)
            if bosluk < share * h1:
                found.append(f"{labels[i][3]} ile {labels[j][3]} arasi cok yakin")
    return found


def overlaps(boxes: list[tuple[float, float, float, float]]) -> list[str]:
    """Cakisan kutu ciftlerini yazar. Kutu: (sol, sag, y, yukseklik)."""
    found = []
    for i, (l1, r1, y1, h1) in enumerate(boxes):
        for l2, r2, y2, h2 in boxes[i + 1:]:
            if l1 < r2 and l2 < r1 and abs(y1 - y2) < max(h1, h2):
                found.append(f"y={y1:g} ile y={y2:g}")
    return found
