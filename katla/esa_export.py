"""ESA S640 icin operator kurulum foyu (PDF) ve duz acinim DXF.

ESA S640 genel G-code kabul etmez. Bu modul makineye elle girilecek
degerleri (dayama X, aci, kalip) tek sayfada verir ve duz acinimi
(faturalanacak duz sac) DXF olarak yazar.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF

from .core import (
    ProfileSegment, compute_profile, fmt, kn_to_ton, material,
    min_flange, min_inside_radius, tonnage_per_meter,
)
from .dxf_export import INFO_SATIR_ARALIGI, DxfDocument, kisalt, label_height, \
    place_label, save_dxf_file, text_width
from .report import MARGIN, LINE, MUTED, _Page, _footer, _header, \
    _kv_grid, _notes, _signatures, _table, _warnings
from .tool_map import load_tool_map, map_tool_code, tool_label

MACHINE = "ESA S640"

# Dayama parmagi payi: X = kanat boyu - pay
GAUGE_FINGER = 10.0

# Ogrenilen aci duzeltmeleri (malzeme|kalinlik|V -> derece)
LEARN_FILE = Path.home() / ".katla" / "esa-angle.json"


def _learn_key(job: "EsaJob") -> str:
    return f"{job.material}|{job.thickness:.2f}|{job.v_die:.1f}"


def _read_store(path: str | None = None) -> dict:
    try:
        data = json.loads(Path(path or LEARN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_store(store: dict, path: str | None = None) -> None:
    p = Path(path or LEARN_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")


def _parse_entry(raw) -> dict:
    """Tek kaydi okur; eski (duz sayi) kayit da kabul edilir."""
    if isinstance(raw, dict):
        return {"job": float(raw.get("job", 0.0)),
                "bends": {int(k): float(v)
                          for k, v in (raw.get("bends") or {}).items()}}
    return {"job": float(raw or 0.0), "bends": {}}


def _entry(store: dict, job: "EsaJob") -> dict:
    return _parse_entry(store.get(_learn_key(job), 0.0))


def load_angle_learning(path: str | None = None) -> dict[str, float]:
    """Is bazli aci duzeltmalarini okur (malzeme|kalinlik|V -> derece)."""
    return {str(k): _parse_entry(v)["job"] for k, v in _read_store(path).items()}


def record_angle(job: "EsaJob", measured: float, path: str | None = None,
                 bend: int | None = None) -> float:
    """Olculen aciyi ogrenir: duzeltme = hedef - olculen. Dereceyi dondurur.

    bend verilmezse is bazli, verilirse o büküm icin kaydedilir.
    """
    steps = job.steps
    if bend is not None:
        steps = [s for s in steps if s.index == bend] or steps
    target = max((s.angle for s in steps), default=0.0)
    correction = round(target - measured, 2)
    store = _read_store(path)
    entry = _entry(store, job)
    if bend is not None:
        entry["bends"][bend] = correction
    else:
        entry["job"] = correction
    store[_learn_key(job)] = {"job": entry["job"],
                              "bends": {str(k): v for k, v in entry["bends"].items()}}
    _write_store(store, path)
    return correction


def learned_angle_correction(job: "EsaJob", path: str | None = None) -> float:
    """Bu is icin ogrenilmis aci duzeltmesi (yoksa 0)."""
    return _entry(_read_store(path), job)["job"]


def learned_bend_corrections(job: "EsaJob",
                             path: str | None = None) -> dict[int, float]:
    """Büküm numarasina gore ogrenilmis duzeltmalar."""
    return _entry(_read_store(path), job)["bends"]

@dataclass
class EsaBendStep:
    """Tek büküm adimi (operatörün girecegi degerler)."""
    index: int
    leg: float              # Kanat boyu (mm)
    angle: float            # Büküm açisi (derece)
    backgauge_x: float      # Dayama X (mm)
    flat_position: float    # Düz boy üzerindeki konum (mm)
    deduction: float        # Kesinti (mm)


@dataclass
class EsaJob:
    """ESA föyü ve DXF için tüm is verisi."""
    material: str
    thickness: float
    radius: float
    v_die: float
    part_width: float
    punch_code: str = ""
    die_code: str = ""
    part_name: str = "Parça"
    segments: list[tuple[float, float]] = field(default_factory=list)
    flat_length: float = 0.0
    steps: list[EsaBendStep] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    angle_correction: float = 0.0   # ogrenilmis aci duzeltmesi (derece)
    bend_corrections: dict[int, float] = field(default_factory=dict)
    tool_map: dict[str, str] = field(default_factory=dict)  # Katla kodu -> tezgah no

    def machine_punch(self) -> str:
        """Ponsanin tezgah numarasi; esleme yoksa Katla kodu."""
        return map_tool_code(self.punch_code, self.tool_map)

    def machine_die(self) -> str:
        """Kalibin tezgah numarasi; esleme yoksa Katla kodu."""
        return map_tool_code(self.die_code, self.tool_map)

    def punch_label(self) -> str:
        """Foy/liste icin ponsan adi: esliyse 'P-100 (PR-01)'."""
        return tool_label(self.punch_code, self.tool_map)

    def die_label(self) -> str:
        """Foy/liste icin kalip adi: esliyse 'K-24 (PR-D24)'."""
        return tool_label(self.die_code, self.tool_map)

    def correction_for(self, step: "EsaBendStep") -> float:
        """Bu büküm icin gecerli duzeltme (büküm bazli, yoksa is bazli)."""
        return self.bend_corrections.get(step.index, self.angle_correction)

    @property
    def bend_count(self) -> int:
        return len(self.steps)

    def tonnage_kn(self) -> float:
        """Verilen parça genişliği için toplam kuvvet (kN)."""
        if self.part_width <= 0:
            return 0.0
        sigma_b = material(self.material).get("sigma_b", 400)
        return tonnage_per_meter(sigma_b, self.thickness, self.v_die) * self.part_width / 1000.0


def build_job(segments: list[tuple[float, float]], material_name: str,
              thickness: float, radius: float, v_die: float,
              part_width: float, punch_code: str = "", die_code: str = "",
              part_name: str = "Parça",
              tool_map: dict[str, str] | None = None) -> EsaJob:
    """Kenar listesinden (uzunluk, sonraki büküm açısı) ESA isi kurar.

    tool_map verilmezse ~/.katla/tool-map.json dosyası okunur.
    """
    job = EsaJob(
        material=material_name, thickness=thickness, radius=radius,
        v_die=v_die, part_width=part_width, punch_code=punch_code,
        die_code=die_code, part_name=part_name, segments=segments,
        tool_map=(load_tool_map() if tool_map is None else dict(tool_map)),
    )
    segs = [ProfileSegment(max(0.0, length), angle) for length, angle in segments]
    res = compute_profile(segs, material_name, thickness, radius, v_die)
    job.flat_length = res.flat

    pos = 0.0
    for i, seg in enumerate(segs[:-1]):
        if seg.angle <= 0:
            continue
        bd = res.deductions[i] if i < len(res.deductions) else 0.0
        pos += seg.length - bd
        job.steps.append(EsaBendStep(
            index=len(job.steps) + 1,
            leg=seg.length,
            angle=seg.angle,
            backgauge_x=max(0.0, seg.length - GAUGE_FINGER),
            flat_position=pos,
            deduction=bd,
        ))

    warns = list(res.warnings)
    min_edge = min_flange(v_die, thickness)
    for step in job.steps:
        if step.leg + 0.01 < min_edge:
            warns.append(f"Büküm {step.index}: kanat {step.leg:.1f} mm, en az "
                         f"{min_edge:.1f} mm olmalı.")
    r_min = min_inside_radius(v_die)
    if radius + 0.01 < r_min:
        warns.append(f"İç yarıçap hava büküm için çok küçük: en az {r_min:.2f} mm.")
    if job.tonnage_kn() <= 0:
        warns.append("Büküm boyu (parça genişliği) sıfır: tonaj hesaplanamadı.")
    auto = _auto_tooling(job)
    if auto:
        warns.append("Takım seçilmedi: takım listesinden öneri alındı — "
                     + ", ".join(auto) + ".")
    job.warnings = warns
    return job


def _auto_tooling(job: EsaJob) -> list[str]:
    """Boş ponsan/kalıp kodlarını takım listesinden doldurur."""
    from .tooling import get_dies, get_punches, get_tool

    picked: list[str] = []
    if not job.die_code:
        def v_gap(d) -> float:
            return min([abs(d.v_opening - job.v_die)]
                       + [abs(v - job.v_die) for v in d.v_openings])

        dies = sorted(get_dies(), key=lambda d: (v_gap(d), -d.length))
        if dies and v_gap(dies[0]) <= 3.0:
            die = dies[0]
            job.die_code = die.code
            picked.append(f"kalıp {die.code} (V{fmt(die.v_opening, 0)})")
    if not job.punch_code:
        # Ponson açısı kalıp açısını ve büküm açısını aşmamalı.
        angle = max([s.angle for s in job.steps] or [85.0])
        die = get_tool(job.die_code) if job.die_code else None
        if die is not None and die.die_angle > 0:
            angle = min(angle, die.die_angle)
        all_punch = get_punches()
        sharper = [p for p in all_punch if p.angle <= angle + 0.5]
        if sharper:
            best = max(p.angle for p in sharper)
            punches = [p for p in sharper if p.angle == best]
        else:
            best = min((p.angle for p in all_punch), default=0.0)
            punches = [p for p in all_punch if p.angle == best]
        punches.sort(key=lambda p: -p.length)  # en uzun (tam boy) ponson once
        if punches:
            job.punch_code = punches[0].code
            picked.append(f"ponsan {punches[0].code} ({fmt(punches[0].angle, 0)}°)")
    return picked


# ---------------------------------------------------------------------------
# PDF: operatör kurulum föyü
# ---------------------------------------------------------------------------

CROWNING_NOTE = ("Crowning (bomba): Katla bu değeri hesaplamaz. "
                 "ESA S640 büküm boyu ve tonaja göre kendi hesaplar.")
TURN_NOTE = ("Çevirme yönü: Katla bu değeri hesaplamaz. "
             "ESA S640 büküm sırasına göre yönü kendi hesaplar.")


def export_job_pdf(job: EsaJob, path: str) -> None:
    """A4 ESA S640 kurulum föyü. Uzun büküm listesi sayfa bölerek yazılır."""
    page = _Page(path)
    page.writer.setTitle(f"Katla - {MACHINE} kurulum föyü")
    subtitle = (f"{job.part_name}  ·  {job.material}  ·  t = {fmt(job.thickness, 2)} mm  ·  "
                f"V = {fmt(job.v_die, 1)} mm  ·  {job.bend_count} büküm")
    _header(page, f"{MACHINE} · Operatör Kurulum Föyü", subtitle)

    # Uyari kutusu: G-code yok
    box = QRectF(MARGIN, page.y, page.width - 2 * MARGIN, 40)
    p = page.p
    p.setPen(QPen(QColor("#F0D9B5")))
    p.setBrush(QColor("#FFF8EC"))
    p.drawRoundedRect(box, 5, 5)
    page.text(MARGIN + 12, box.y() + 5, box.width() - 24,
              "Bu föy elle programlama içindir. ESA S640 genel G-code kabul etmez.",
              size=9, bold=True, color=QColor("#8A5200"))
    page.text(MARGIN + 12, box.y() + 20, box.width() - 24,
              "Değerleri kontrol ünitesine elle girin. DXF dosyasını USB ile aktarın.",
              size=8.5, color=QColor("#8A5200"))
    page.y = box.bottom() + 14

    _kv_grid(page, [
        ("Makine", MACHINE),
        ("Malzeme", job.material),
        ("Kalınlık", f"{fmt(job.thickness, 2)} mm"),
        ("İç yarıçap", f"{fmt(job.radius, 2)} mm"),
        ("V kalıp", f"{fmt(job.v_die, 1)} mm"),
        ("Ponsan", job.punch_label() or "—"),
        ("Kalıp", job.die_label() or "—"),
        ("Büküm boyu", f"{fmt(job.part_width, 0)} mm"),
        ("Açınım (düz boy)", f"{fmt(job.flat_length, 1)} mm"),
        ("Toplam tonaj", f"{fmt(kn_to_ton(job.tonnage_kn()), 1)} t"),
        ("Crowning (bomba)", "S640 hesaplar"),
        ("Çevirme yönü", "S640 hesaplar"),
    ], columns=2)
    page.text(MARGIN, page.y - 2, page.width - 2 * MARGIN, CROWNING_NOTE,
              size=8.5, color=MUTED)
    page.text(MARGIN, page.y + 10, page.width - 2 * MARGIN, TURN_NOTE,
              size=8.5, color=MUTED)
    page.y += 27

    rows = [[
        str(step.index),
        f"{fmt(step.leg, 1)}",
        f"{fmt(step.angle, 1)}",
        f"{job.correction_for(step):+.2f}",
        f"{fmt(step.backgauge_x, 1)}",
        f"{fmt(step.flat_position, 1)}",
    ] for step in job.steps]
    page.text(MARGIN, page.y, page.width - 2 * MARGIN, "Büküm adımları", size=9.5, bold=True)
    page.y += 16
    _steps_table(page, job, subtitle, rows)

    if job.angle_correction or job.bend_corrections:
        page.y += 10
        page.text(MARGIN, page.y, page.width - 2 * MARGIN,
                  "Öğrenilen açı düzeltmesi (+) olan bükümlerde "
                  "kontrol ünitesine büküm açısına ekleyin.",
                  size=8.5, bold=True, color=QColor("#8A5200"))
        page.y += 18

    # Düz açınım ve kontroller son sayfada kalmalı
    if page.y + 380 > page.height - MARGIN - 70:
        _next_page(page, f"Düz açınım · {subtitle}")

    page.text(MARGIN, page.y, page.width - 2 * MARGIN,
              f"Dayama X = kanat boyu - {fmt(GAUGE_FINGER, 0)} mm (parmak payı).",
              size=8.5, color=MUTED)
    page.text(MARGIN, page.y + 13, page.width - 2 * MARGIN,
              "Düz boy konumu sacın sol kenarından ölçülür.",
              size=8.5, color=MUTED)
    page.y += 34

    _draw_flat(page, QRectF(MARGIN, page.y, page.width - 2 * MARGIN, 170), job)

    page.text(MARGIN, page.y, page.width - 2 * MARGIN, "Kontroller", size=9.5, bold=True)
    page.y += 18
    _warnings(page, job.warnings or ["Kural dışı girdi yok."])
    _notes(page)
    _signatures(page)
    _footer(page)
    page.end()


HEADERS = ["#", "Kanat (mm)", "Büküm (°)", "Düzeltme (°)",
           "Dayama X (mm)", "Düz boy konumu (mm)"]
WIDTHS = [0.07, 0.19, 0.17, 0.16, 0.20, 0.21]


def _steps_table(page: _Page, job: EsaJob, subtitle: str,
                 rows: list[list[str]]) -> None:
    """Büküm tablosunu yazar; sayfa dolunca yeni sayfaya geçer."""
    i = 0
    while i < len(rows):
        fit = int((page.height - MARGIN - 70 - page.y) / 20)
        if fit < 1:
            _next_page(page, f"Büküm adımları (devam) · {subtitle}")
            continue
        chunk = rows[i:i + fit]
        _table(page, HEADERS, chunk, WIDTHS)
        i += len(chunk)


def _next_page(page: _Page, subtitle: str) -> None:
    """Bir sonraki sayfayı açar (alt bilgi + başlık yeniden)."""
    _footer(page)
    page.writer.newPage()
    page.y = MARGIN
    page.text(MARGIN, page.y, page.width - 2 * MARGIN,
              f"{MACHINE} · devam", size=11, bold=True)
    page.y += 18
    page.text(MARGIN, page.y, page.width - 2 * MARGIN, subtitle, size=8.5, color=MUTED)
    page.y += 14
    page.rule(page.y)
    page.y += 12


def _draw_flat(page: _Page, rect: QRectF, job: EsaJob) -> None:
    """Düz açınım şeması: dış hat + büküm çizgileri (DXF ile aynı)."""
    p = page.p
    p.setPen(QPen(LINE, 1))
    p.setBrush(QColor("#FCFDFE"))
    p.drawRoundedRect(rect, 6, 6)

    pad = 44.0
    length = max(1.0, job.flat_length)
    width = max(1.0, job.part_width)

    # Uzun ince saclarda (genislik > boy) cizim dikey yatirilir
    vertical = width > length * 1.2
    # Yatay çizimde altta iki sıra büküm numarası için pay bırakılır.
    area = QRectF(rect.x() + pad, rect.y() + 26,
                  rect.width() - 2 * pad, rect.height() - (60 if vertical else 80))
    scale = min(area.width() / length, area.height() / width)
    if vertical:
        scale = min(area.width() / width, area.height() / length)
        bw, bh = width * scale, length * scale
    else:
        bw, bh = length * scale, width * scale
    x0 = area.center().x() - bw / 2
    y0 = area.center().y() - bh / 2

    if vertical:
        def pt(x, y):
            return QPointF(x0 + (width - y) * scale, y0 + (length - x) * scale)
    else:
        def pt(x, y):
            return QPointF(x0 + x * scale, y0 + bh - y * scale)

    p.setBrush(QColor("#F3F7FB"))
    p.setPen(QPen(QColor("#4B5B6B"), 1.4))
    p.drawPolygon(QPolygonF([pt(0, 0), pt(length, 0), pt(length, width), pt(0, width)]))

    pen = QPen(QColor("#C0392B"), 1.0, Qt.PenStyle.DashLine)
    p.setPen(pen)
    spots = [max(0.0, min(s.flat_position, length)) for s in job.steps]
    gaps = [abs(b - a) * scale for a, b in zip(spots, spots[1:])]
    # Sıkışık çizimde numaralar iki sıraya/kolona kaydırılır, çok sıkışıksa gizlenir.
    show_labels = not gaps or min(gaps) >= 12
    for i, (step, pos) in enumerate(zip(job.steps, spots)):
        shift = 18.0 if i % 2 else 0.0
        if vertical:
            sy = y0 + (length - pos) * scale
            p.drawLine(QPointF(x0, sy), QPointF(x0 + bw, sy))
            box = QRectF(x0 + 4 + shift, sy - 17, 20, 11)
        else:
            sx = x0 + pos * scale
            p.drawLine(QPointF(sx, y0), QPointF(sx, y0 + bh))
            box = QRectF(sx - 10, y0 + bh + 3 + shift, 20, 11)
        if show_labels:
            p.setFont(page.font(7.5, True))
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), str(step.index))
        p.setPen(pen)

    page.text(rect.x() + 12, rect.y() + 6, 300,
              f"Düz açınım {fmt(length, 1)} × {fmt(width, 1)} mm  (DXF ile aynı)",
              size=8, bold=True, color=MUTED)
    page.text(x0, rect.bottom() - 24, bw,
              f"Açınım {fmt(length, 1)} mm", size=8.5, color=MUTED,
              align=Qt.AlignmentFlag.AlignHCenter)
    if not vertical:
        page.text(x0 - 76, y0 + bh / 2 - 8, 70,
                  f"{fmt(width, 1)} mm", size=8.5, color=MUTED,
                  align=Qt.AlignmentFlag.AlignRight)
    page.y = rect.bottom() + 14


# ---------------------------------------------------------------------------
# DXF: düz açınım
# ---------------------------------------------------------------------------

def build_flat_dxf(job: EsaJob) -> str:
    """Düz sac: dış hat + büküm çizgileri. ESA S640 DXF içe alabilir."""
    doc = DxfDocument()

    length = max(1.0, job.flat_length)
    width = max(1.0, job.part_width)

    # Yazı parçaya göre büyür: 1000 mm genişlikte 10 mm, küçük parçada 4 mm.
    label_h = label_height(width)
    line_h = label_h * INFO_SATIR_ARALIGI

    # Dış hat: kapalı dikdörtgen
    doc.add_polyline([(0.0, 0.0), (length, 0.0), (length, width), (0.0, width)],
                     layer="OUTLINE", color=7, closed=True)

    # Büküm çizgileri (kesilmez). Etiketler üst üste binmesin diye
    # çakışan yazı bir satır yukarı kaydırılır.
    placed: list[tuple[float, float, float]] = []   # (sol, sağ, y)
    for step in job.steps:
        x = min(max(step.flat_position, 0.0), length)
        doc.add_line(x, 0.0, x, width, layer="BEND", color=1)
        text = f"{step.index}: {step.angle:.0f}  X{step.backgauge_x:.1f}"
        left = x + label_h * 0.4
        top = place_label(placed, text, left, width + label_h * 0.4, label_h)
        doc.add_text(left, top, text, height=label_h, layer="BEND", color=1)

    # Bilgi blogu. Sinir genisligi, kisalmayan sabit satirlardan gelir. Parca
    # adi ve ponsan/kalip kodu bu siniri asmaz; uzunsa "..." ile kesilir.
    sabit = [
        f"{MACHINE} DUZ ACINIM",
        f"Malzeme: {job.material}",
        f"Kalinlik: {job.thickness:.2f} mm",
        f"V kalip: {job.v_die:.1f} mm  R: {job.radius:.2f} mm",
        f"Acinim: {length:.1f} x {width:.1f} mm",
        f"Bukum: {job.bend_count}  Tonaj: {kn_to_ton(job.tonnage_kn()):.1f} t",
        "Crowning: S640 kendi hesaplar",
        "Cevirme yonu: S640 kendi hesaplar",
        datetime.now().strftime("%d.%m.%Y %H:%M"),
    ]
    sinir = max(text_width(s, label_h) for s in sabit)
    parca = kisalt(f"Parca: {job.part_name}", label_h, sinir)
    takim = kisalt(f"Ponsan: {job.machine_punch() or '-'}  "
                   f"Kalip: {job.machine_die() or '-'}", label_h, sinir)
    duzeltme = ([f"Aci duzeltmesi: {job.angle_correction:+.2f} derece"]
                if job.angle_correction else [])
    # Sirasi: baslik, parca, malzeme, kalinlik, V kalip, takim, duzeltme, ...
    info = [sabit[0], parca, *sabit[1:4], takim, *duzeltme, *sabit[4:]]
    # Bilgi blogu en sagdaki etiketin de sagina konur; hicbir yaziyla binismez.
    # Satirlar asagi dogru yazilir. Alcak parcada veya uzun blokta son satir
    # y=0'in altina inmesin diye blok gerekirse ust kenardan yukari baslar.
    info_x = max([length] + [pr for _, pr, _ in placed]) + label_h * 2.5
    info_top = max(width, (len(info) - 1) * line_h)
    for i, line in enumerate(info):
        doc.add_text(info_x, info_top - i * line_h, line,
                     height=label_h, layer="INFO", color=4)

    return doc.to_string()


def build_steps_csv(job: EsaJob) -> str:
    """Makineye girilecek degerler: noktali virgullu CSV (Excel)."""
    lines = ["Bukum;Kanat (mm);Aci (derece);Duzeltme (derece);"
             "Dayama X (mm);Duz boy konumu (mm)"]
    for step in job.steps:
        lines.append(";".join([
            str(step.index), f"{step.leg:.1f}", f"{step.angle:.1f}",
            f"{job.correction_for(step):+.2f}", f"{step.backgauge_x:.1f}",
            f"{step.flat_position:.1f}",
        ]))
    lines += ["", f"Ponsan;{job.machine_punch() or '-'}",
              f"Kalip;{job.machine_die() or '-'}"]
    lines += ["Crowning (bomba);S640 kendi hesaplar (Katla hesaplamaz)",
              "Cevirme yonu;S640 kendi hesaplar (Katla hesaplamaz)"]
    return "\n".join(lines) + "\n"


def export_steps_pdf(job: EsaJob, path: str) -> None:
    """Sahada okunacak buyuk puntolu liste. Uzun listede sayfa bolunur."""
    page = _Page(path)
    page.writer.setTitle(f"Katla - {MACHINE} buyuk liste")
    subtitle = (f"{job.part_name} · {job.material} · t = {fmt(job.thickness, 2)} mm · "
                f"V = {fmt(job.v_die, 1)} mm · Ponsan {job.punch_label() or '-'} · "
                f"Kalıp {job.die_label() or '-'}")
    _header(page, f"{MACHINE} · Sahada girilecek değerler", subtitle)

    width = page.width - 2 * MARGIN
    bottom = page.height - MARGIN - 44      # alt yazi ve alt bilgi icin pay
    steps = job.steps

    page.text(MARGIN, page.y, width, CROWNING_NOTE, size=8.5, color=MUTED)
    page.text(MARGIN, page.y + 11, width, TURN_NOTE, size=8.5, color=MUTED)
    page.y += 25

    def heading() -> None:
        page.text(MARGIN, page.y, width, "Büküm sırası", size=14, bold=True)
        page.y += 26

    # Yazi satira sigar; satir en az 30, en cok 54 piksel yuksek olur.
    page.y += 6
    avail = bottom - page.y - 26           # baslik icin pay
    row_h = min(54.0, max(30.0, avail / max(1, len(steps))))
    per_page = max(1, int(avail / row_h))
    size = min(22.0, row_h * 0.40)

    start = 0
    while start < len(steps):
        if start:
            _next_page(page, f"Büküm sırası (devam) · {subtitle}")
        heading()
        for step in steps[start:start + per_page]:
            corr = job.correction_for(step)
            page.text(MARGIN, page.y + 3, 48, str(step.index), size=size, bold=True)
            page.text(MARGIN + 48, page.y + 3, width * 0.40,
                      f"X = {fmt(step.backgauge_x, 1)} mm", size=size)
            page.text(MARGIN + width * 0.48, page.y + 3, width * 0.30,
                      f"Açı = {fmt(step.angle + corr, 1)}°", size=size)
            if corr:
                page.text(MARGIN + width * 0.79, page.y + size * 0.55, width * 0.21,
                          f"({corr:+.2f}°)", size=max(8.0, size * 0.45),
                          color=QColor("#8A5200"))
            page.rule(page.y + row_h - 5)
            page.y += row_h
        start += per_page

    page.text(MARGIN, page.y + 8, width,
              "Değerleri kontrol ünitesine elle girin. DXF dosyasını USB ile aktarın.",
              size=9, color=MUTED)
    _footer(page)
    page.end()


def _readme(job: EsaJob) -> str:
    """USB paketinin icindekiler."""
    return "\n".join([
        "ESA S640 · USB paketi",
        f"Parca: {job.part_name} · {job.material} · t = {job.thickness:.2f} mm",
        "",
        "esa-s640-foy.pdf         : operator kurulum foyu",
        "esa-s640-liste.pdf       : buyuk puntolu saha listesi",
        "esa-s640-adimlar.csv     : ayni degerler CSV (Excel)",
        "esa-s640-duz-acinim.dxf  : duz sac acinimi",
        "",
        "Crowning (bomba)         : S640 kendi hesaplar (Katla hesaplamaz).",
        "Cevirme yonu             : S640 kendi hesaplar (Katla hesaplamaz).",
        "S640 genel G-code kabul etmez; degerler elle girilir.",
    ]) + "\n"


def export_job(job: EsaJob, folder: str) -> tuple[str, str]:
    """PDF föy + DXF dosyalarını klasöre yazar. (pdf, dxf) yollarını döndürür."""
    from pathlib import Path

    base = Path(folder)
    base.mkdir(parents=True, exist_ok=True)
    pdf_path = str(base / "esa-s640-foy.pdf")
    dxf_path = str(base / "esa-s640-duz-acinim.dxf")

    export_job_pdf(job, pdf_path)
    export_steps_pdf(job, str(base / "esa-s640-liste.pdf"))
    (base / "esa-s640-adimlar.csv").write_text(build_steps_csv(job),
                                               encoding="utf-8-sig")
    (base / "OKU-BENI.txt").write_text(_readme(job), encoding="utf-8")
    if not save_dxf_file(build_flat_dxf(job), dxf_path):
        raise OSError(f"DXF yazılamadı: {dxf_path}")
    return pdf_path, dxf_path
