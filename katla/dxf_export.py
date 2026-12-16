"""Katla - DXF cikti (Flat Pattern / Açınım).

R12 (AC1009) DXF uretir: sadece o surumde gecerli varliklar yazilir.
Yazi genisligi Qt varsa gercek Arial olcusuyle, yoksa tahminle bulunur.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from io import StringIO

from .core import material_names
from .profiles import ProfileCalculation


@dataclass
class DxfEntity:
    """Genel DXF varligi."""
    entity_type: str  # LINE, ARC, POLYLINE, TEXT
    data: dict


# DXF R12 ASCII'dir: Turkce karakterler ve derece isareti sadelesir.
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def ascii_text(text: str) -> str:
    return text.translate(_ASCII).replace("°", " deg")


# Yerlesim kurali: iki yazi arasinda en az yarim yazi boyu bosluk kalir.
MIN_BOSLUK_ORANI = 0.5
# Bilgi satirlari yazi boyunun 1.8 kati aralikla yazilir; aralarinda 0.8 yazi
# boyu bosluk kalir, yani kural saglanir. Testler ikisini birlikte kontrol eder.
INFO_SATIR_ARALIGI = 1.8


def label_height(span: float) -> float:
    """Yazi yuksekligi parca boyuna gore: 100 mm'de 4 mm, 1000 mm'de 10 mm."""
    return min(10.0, max(4.0, span / 100.0))


# Arial'de buyuk harf yuksekligi / em orani. DXF yuksekligi buyuk harf olcusudur.
_CAP_RATIO = 0.716
# Cad programlarinin fontu Arial'den genis olabiliyor. CADCraft'ta ayni yazi
# 10 mm yukseklikte 80,4 mm cikti; Arial olcusu 67,5 mm (oran 1,19).
# Pay 1,30 secildi: %19'luk farki kapatir ve bashka okuyucularin fontlari
# icin de biraz bosluk birakir. Kucuk payda etiketler sifir boslukla bitisiyordu.
_MARGIN = 1.30


@lru_cache(maxsize=1)
def _arial_in_db() -> bool:
    from PySide6.QtGui import QFontDatabase

    return "Arial" in QFontDatabase.families()


def _arial_ready() -> bool:
    """Arial olcusu alinabilir mi? Offscreen Qt'de Arial yok, olcu sahte olur."""
    from PySide6.QtGui import QGuiApplication

    if QGuiApplication.instance() is None:
        return False
    return _arial_in_db()


def text_width(text: str, height: float, margin: float | None = None) -> float:
    """Yazi kutusu genisligi (mm). Gercek Arial olcusu; olculemiyorsa tahmin."""
    pay = _MARGIN if margin is None else margin
    if _arial_ready():
        from PySide6.QtGui import QFont, QFontMetricsF

        font = QFont("Arial")
        font.setPixelSize(100)
        advance = QFontMetricsF(font).horizontalAdvance(text)
        return advance / 100.0 * height / _CAP_RATIO * pay
    return len(text) * height * 0.62 * pay   # kaba tahmin: her karakter 0,62 em


# CADCraft'in fontu Arial'den %4'e kadar genis cikti. Kisaltilan satir gercek
# fontta da siniri asmasin diye kesme sirasinda %5 pay birakilir.
KISALTMA_PAYI = 1.05


def kisalt(text: str, height: float, sinir: float) -> str:
    """Yaziyi sinir genisligine sigdirir; sigan kismin sonuna "..." ekler.

    Sigan yazi oldugu gibi doner. Kesilen yazi %5 pay birakilarak kesilir
    (KISALTMA_PAYI), yani gercek fontta da siniri asmaz.
    """
    if text_width(text, height) <= sinir:
        return text
    kesme = sinir / KISALTMA_PAYI
    while text and text_width(text + "...", height) > kesme:
        text = text[:-1]
    return text + "..."


def _overlap_area(box: tuple[float, float, float, float], left: float,
                  width: float, top: float, height: float) -> float:
    """Etiket kutunun (min_x, max_x, min_y, max_y) ne kadarini kaplar?"""
    ox = min(box[1], left + width) - max(box[0], left)
    oy = min(box[3], top + height) - max(box[2], top)
    if ox <= 0.0 or oy <= 0.0:
        return 0.0
    return ox * oy


def _inside_box(box: tuple[float, float, float, float], left: float,
                width: float, top: float, height: float) -> bool:
    """Etiket kutusu cizim sinirinin (min_x, max_x, min_y, max_y) icinde mi?"""
    return _overlap_area(box, left, width, top, height) > 0.0


def dimension_offset(height: float, part_size: float) -> float:
    """Olcu cizgisi kaymasi (mm): yazi yuksekligine ve parca boyuna gore.

    Kucuk parcada kisa kayma kullanilir; boyu buyuk parcada kayma en fazla
    12 mm olur. `part_size` parcanin kisa kenaridir.
    """
    return min(12.0, max(height * 1.5, part_size * 0.3))


def place_label(placed: list[tuple[float, float, float]], text: str,
                left: float, top: float, height: float,
                keep_out: tuple[float, float, float, float] | None = None,
                floor_y: float = 0.0) -> float:
    """Etiketi bos bir yere koyar; yeni y'sini dondurur.

    `placed` onceki etiketlerdir: (sol, sag, y). `keep_out` verilirse cizimin
    icinde kalan etiket `floor_y` satirina, yani cizim disina tasinir.
    Cakisma varsa etiket parcadan uzak tarafa satir satir kaydirilir.
    """
    # Dosyaya yazilan metin ASCII'ye cevrilir ("90 deg"); olcu onunla yapilir.
    width = text_width(ascii_text(text), height)
    if keep_out is not None and _inside_box(keep_out, left, width, top, height):
        top = floor_y
    # Parcanin altindaki yazi asagi acilir: parcayi gecip tepeye tirmanmaz.
    step = height * 1.7
    if keep_out is not None and top + height <= keep_out[2]:
        step = -step

    def bos(dy: float) -> bool:
        """Kaydirilmis yer bos mu? (Parcanin icine girmemeli.)"""
        if keep_out is not None and _inside_box(keep_out, left, width,
                                                top + dy, height):
            return False
        # Yazilar arasinda bir yazi boyuna yakin bosluk birakilir; CAD
        # yazilimlari bosluk karakterini daha genis cizebilir.
        return not any(left < pr + height * 1.0
                       and pl < left + width + height * 1.0
                       and abs(py - (top + dy)) < height * 1.6
                       for pl, pr, py in placed)

    for i in range(60):
        if bos(step * i):
            top += step * i
            break
    else:
        top += step * 60
    placed.append((left, left + width, top))
    return top


class DxfDocument:
    """Basit DXF belgesi olusturucu."""

    def __init__(self):
        # Surum sabit: R12 (AC1009).
        self.entities: list[DxfEntity] = []
        # Katmanlar kullanildikca eklenir; tabloda bos katman kalmaz.
        self.layers: set[str] = {"0"}
        self.header_vars = {
            "$ACADVER": "AC1009",  # surum acikca yazilir; yoksa okuyucu tahmin eder
            "$MEASUREMENT": 1,  # 1 = metrik (R12); yoksa okuyucu inç sanir
            "$INSUNITS": 4,     # mm (R2000 ve sonrasi)
            "$LUNITS": 2,       # ondalik
            "$AUNITS": 0,       # ondalik derece
        }

    def add_line(self, x1: float, y1: float, x2: float, y2: float,
                 layer: str = "0", color: int = 7):
        self.entities.append(DxfEntity("LINE", {
            "start": (x1, y1), "end": (x2, y2), "layer": layer, "color": color
        }))
        self.layers.add(layer)

    def add_arc(self, cx: float, cy: float, radius: float,
                start_angle: float, end_angle: float,
                layer: str = "0", color: int = 7):
        # DXF acilari: 0=derece, trigonometrik (ters saat yonunde)
        self.entities.append(DxfEntity("ARC", {
            "center": (cx, cy), "radius": radius,
            "start_angle": start_angle, "end_angle": end_angle,
            "layer": layer, "color": color
        }))
        self.layers.add(layer)

    def add_polyline(self, points: list[tuple[float, float]],
                     layer: str = "0", color: int = 7, closed: bool = False):
        # R12'de LWPOLYLINE yok; klasik POLYLINE/VERTEX yazilir.
        self.entities.append(DxfEntity("POLYLINE", {
            "points": points, "layer": layer, "color": color, "closed": closed
        }))
        self.layers.add(layer)

    def add_text(self, x: float, y: float, text: str, height: float = 2.5,
                 layer: str = "TEXT", color: int = 3):
        # R12 ASCII: unicode karakterler dosyayi bozar.
        self.entities.append(DxfEntity("TEXT", {
            "insert": (x, y), "text": ascii_text(text), "height": height,
            "layer": layer, "color": color
        }))
        self.layers.add(layer)

    def add_dimension_line(self, x1: float, y1: float, x2: float, y2: float,
                           offset: float, text: str, layer: str = "DIMENSION",
                           color: int = 2, height: float = 2.5,
                           placed: list[tuple[float, float, float]] | None = None,
                           keep_out: tuple[float, float, float, float] | None = None,
                           floor_y: float = 0.0):
        """Olcu cizgisi (iki uzatma cizgisi + orta cizgi + metin)."""
        # Yon vektoru
        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        if length == 0:
            return
        nx, ny = -dy / length, dx / length  # Normal (sol)
        # Kayma kucuk parcada kucuk kalir; yoksa yazi parcanin icine duser.
        if offset > 0 and keep_out is not None:
            kisa_kenar = min(keep_out[1] - keep_out[0], keep_out[3] - keep_out[2])
            offset = min(offset, dimension_offset(height, kisa_kenar))
        # Yazi parcaya giriyorsa olcu oteki tarafa alinir. Iki taraf da
        # giriyorsa parcaya en az giren taraf secilir.
        if keep_out is not None:
            width = text_width(ascii_text(text), height)
            metin = offset + height * 2.0
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            ters = _overlap_area(keep_out, mx - nx * metin, width,
                                 my - ny * metin, height)
            duz = _overlap_area(keep_out, mx + nx * metin, width,
                                my + ny * metin, height)
            if ters < duz:
                nx, ny = -nx, -ny
        # Uzatma cizgileri
        self.add_line(x1, y1, x1 + nx * offset, y1 + ny * offset, layer, color)
        self.add_line(x2, y2, x2 + nx * offset, y2 + ny * offset, layer, color)
        # Olcu cizgisi
        self.add_line(x1 + nx * offset, y1 + ny * offset,
                      x2 + nx * offset, y2 + ny * offset, layer, color)
        # Ok baslari
        arrow = 2.0
        self.add_line(x1 + nx * offset, y1 + ny * offset,
                      x1 + nx * offset - dx/length * arrow + ny * arrow,
                      y1 + ny * offset - dy/length * arrow - nx * arrow, layer, color)
        self.add_line(x2 + nx * offset, y2 + ny * offset,
                      x2 + nx * offset + dx/length * arrow - ny * arrow,
                      y2 + ny * offset + dy/length * arrow + nx * arrow, layer, color)
        # Metin (ortada)
        # Metin olcu cizgisinin ustunde kalsin; cizgi yazinin icinden gecmesin.
        mx = (x1 + x2) / 2 + nx * (offset + height * 2.0)
        my = (y1 + y2) / 2 + ny * (offset + height * 2.0)
        if placed is not None:
            my = place_label(placed, text, mx, my, height, keep_out, floor_y)
        self.add_text(mx, my, text, height=height, layer=layer, color=color)

    def to_string(self) -> str:
        """DXF metnini uret (R12 formatinda)."""
        out = StringIO()

        # HEADER
        out.write("  0\nSECTION\n  2\nHEADER\n")
        for var, val in self.header_vars.items():
            out.write(f"  9\n{var}\n")
            if isinstance(val, str):
                out.write(f"  1\n{val}\n")
            elif isinstance(val, int):
                out.write(f" 70\n{val}\n")
            elif isinstance(val, float):
                out.write(f" 40\n{val}\n")
        out.write("  0\nENDSEC\n")

        # TABLES - LAYER
        out.write("  0\nSECTION\n  2\nTABLES\n")
        out.write("  0\nTABLE\n  2\nLAYER\n 70\n{}\n".format(len(self.layers)))
        for layer in sorted(self.layers):
            out.write("  0\nLAYER\n  2\n{}\n 70\n0\n 62\n7\n  6\nCONTINUOUS\n".format(layer))
        out.write("  0\nENDTAB\n  0\nENDSEC\n")

        # BLOCKS
        out.write("  0\nSECTION\n  2\nBLOCKS\n  0\nENDSEC\n")

        # ENTITIES
        out.write("  0\nSECTION\n  2\nENTITIES\n")
        for ent in self.entities:
            self._write_entity(out, ent)
        out.write("  0\nENDSEC\n")

        out.write("  0\nEOF\n")
        return out.getvalue()

    def _write_entity(self, out: StringIO, ent: DxfEntity):
        t = ent.entity_type
        d = ent.data

        if t == "LINE":
            out.write("  0\nLINE\n")
            out.write(f"  8\n{d['layer']}\n")
            out.write(f" 62\n{d['color']}\n")
            out.write(f" 10\n{d['start'][0]}\n 20\n{d['start'][1]}\n 30\n0.0\n")
            out.write(f" 11\n{d['end'][0]}\n 21\n{d['end'][1]}\n 31\n0.0\n")

        elif t == "ARC":
            out.write("  0\nARC\n")
            out.write(f"  8\n{d['layer']}\n")
            out.write(f" 62\n{d['color']}\n")
            out.write(f" 10\n{d['center'][0]}\n 20\n{d['center'][1]}\n 30\n0.0\n")
            out.write(f" 40\n{d['radius']}\n")
            out.write(f" 50\n{d['start_angle']}\n 51\n{d['end_angle']}\n")

        elif t == "POLYLINE":
            # R12 bicimi: POLYLINE + VERTEX x N + SEQEND
            pts = d["points"]
            out.write("  0\nPOLYLINE\n")
            out.write(f"  8\n{d['layer']}\n")
            out.write(f" 62\n{d['color']}\n")
            out.write(" 66\n1\n")            # vertex'ler takip eder
            out.write(f" 10\n0.0\n 20\n0.0\n 30\n0.0\n")
            out.write(" 70\n{}\n".format(1 if d.get("closed", False) else 0))
            for x, y in pts:
                out.write("  0\nVERTEX\n")
                out.write(f"  8\n{d['layer']}\n")
                out.write(f" 10\n{x}\n 20\n{y}\n 30\n0.0\n")
                out.write(" 70\n0\n")
            out.write("  0\nSEQEND\n")
            out.write(f"  8\n{d['layer']}\n")

        elif t == "TEXT":
            out.write("  0\nTEXT\n")
            out.write(f"  8\n{d['layer']}\n")
            out.write(f" 62\n{d['color']}\n")
            out.write(f" 10\n{d['insert'][0]}\n 20\n{d['insert'][1]}\n 30\n0.0\n")
            out.write(f" 40\n{d['height']}\n")
            out.write(f"  1\n{d['text']}\n")
            out.write(" 50\n0.0\n")  # rotation
            out.write("  7\nSTANDARD\n")  # style


# ---------------------------------------------------------------------------
# Flat Pattern (Açınım) DXF uretimi
# ---------------------------------------------------------------------------

def export_flat_pattern_dxf(profile_calc: ProfileCalculation,
                            material_name: str = "",
                            thickness: float = 0.0,
                            radius: float = 0.0,
                            v_die: float = 0.0,
                            title: str = "Flat Pattern") -> str:
    """Profil hesaplamasindan Flat Pattern DXF uret.

    Cizim: Kanatlar + büküm yaylari (kesik cizgiler olarak).
    Olculer: Her kanat uzunlugu, büküm acilari, toplam acinim.
    """
    doc = DxfDocument()

    segments = profile_calc.segments
    if not segments:
        return doc.to_string()

    # Hesaplamalar
    t = profile_calc.params.get("thickness", 3.0) if isinstance(profile_calc.params, dict) else 3.0
    r = profile_calc.params.get("radius", 3.0) if isinstance(profile_calc.params, dict) else 3.0

    # Yazi yuksekligi parca boyuna gore; etiketler ust uste binmesin.
    label_h = label_height(profile_calc.flat_length)
    placed: list[tuple[float, float, float]] = []

    # 1) Geometri: kenarlar, bukum yaylari ve bukum merkezleri
    x, y = 0.0, 0.0
    heading = 0.0  # radyan, +X yonunde basla
    points = [(x, y)]
    arcs: list[tuple[float, float, float, float, float]] = []  # cx, cy, r, a0, a1
    r_mid = max(0.4, r + t / 2.0)

    for i, seg in enumerate(segments):
        # Duz kenar
        x += math.cos(heading) * seg.length
        y += math.sin(heading) * seg.length
        points.append((x, y))

        # Büküm varsa
        if i < len(segments) - 1 and seg.angle > 0:
            angle_rad = math.radians(seg.angle)
            turn = math.pi - angle_rad  # Yon degisimi

            s = r_mid * math.tan(angle_rad / 2.0)  # OSSB / tan(theta/2) -> s

            # Yay baslangic noktasi (kenar ucundan 's' geride)
            arc_start_x = x - math.cos(heading) * s
            arc_start_y = y - math.sin(heading) * s

            # Yay merkezi
            normal_x = -math.sin(heading)
            normal_y = math.cos(heading)
            cx = arc_start_x + normal_x * r_mid
            cy = arc_start_y + normal_y * r_mid

            # Yay acilari (DXF: derece, saat yonu ters)
            a0 = math.degrees(math.atan2(arc_start_y - cy, arc_start_x - cx))
            a1 = a0 - math.degrees(turn)  # Sag büküm icin negatif

            arcs.append((cx, cy, r_mid, a0, a1))
            heading += turn

    doc.add_polyline(points, layer="OUTLINE", color=7, closed=False)

    # 2) Cizim siniri: kenarlar ve yaylar. Etiketler bu sinirin disinda durur.
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    for cx, cy, cr, a0, a1 in arcs:
        doc.add_arc(cx, cy, cr, a0, a1, layer="BEND", color=1)
        xs += [cx - cr, cx + cr]
        ys += [cy - cr, cy + cr]
    bbox = (min(xs), max(xs), min(ys), max(ys))
    # Sadece cizimin icine dusen etiket disari tasinir; disaridakiler yerinde kalir.
    keep = bbox
    floor_y = bbox[3] + label_h * 2.5   # cizimin ustundeki ilk etiket satiri

    def place(text: str, left: float, top: float) -> float:
        """Etiketi cizimin disinda tutar; cakisma olursa kaydirir."""
        return place_label(placed, text, left, top, label_h, keep, floor_y)

    # 3) Olculer: kanat uzunluklari ve bukum acilari
    # Kanat yazilari once yerlesir: kendi olcu cizgisinin yaninda kalirlar.
    for i, seg in enumerate(segments):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        doc.add_dimension_line(x1, y1, x2, y2, offset=12.0,
                               text=f"{seg.length:.1f}", layer="DIMENSION", color=2,
                               height=label_h, placed=placed,
                               keep_out=keep, floor_y=floor_y)

    # Bukum yaricapi etiketleri
    for cx, cy, cr, _, _ in arcs:
        txt = f"R{cr:.1f}"
        top = place(txt, cx, cy)
        doc.add_text(cx, top, txt, height=label_h, layer="BEND", color=1)

    # Bukum acisi etiketleri (bukum sirasina gore)
    bend_i = 0
    for seg in segments[:-1]:
        if seg.angle <= 0:
            continue
        cx, cy = arcs[bend_i][0], arcs[bend_i][1]
        bend_i += 1
        txt = f"{seg.angle:.0f}°"
        top = place(txt, cx, cy + label_h * 2.4)
        doc.add_text(cx, top, txt, height=label_h, layer="DIMENSION", color=2)

    # Toplam acinim olcusu
    doc.add_dimension_line(points[0][0], points[0][1],
                           points[-1][0], points[-1][1],
                           offset=-25.0, text=f"Toplam: {profile_calc.flat_length:.1f} mm",
                           layer="DIMENSION", color=3, height=label_h, placed=placed,
                           keep_out=keep, floor_y=floor_y)

    # Bilgi blogu. Sinir genisligi, kisalmayan sabit satirlardan gelir. Baslik
    # ve malzeme adi bu siniri asmaz; uzunsa "..." ile kisaltilir.
    info_lines = [
        f"Kalınlık: {t:.1f} mm",
        f"İç Yarıçap: {r:.1f} mm",
        f"V Kalıp: {profile_calc.params.get('v_die', 0):.1f} mm",
        f"K Faktörü: {profile_calc.k_factor_used:.3f}",
        f"Açınım: {profile_calc.flat_length:.1f} mm",
        f"Büküm Sayısı: {profile_calc.bend_count}",
    ]
    # Sinir: kisalmayan satirlar + bilinen malzeme adlari. Standart malzeme adi
    # kesilmez; baska uzun metinler (baslik) siniri asmaz.
    sinir = max(text_width(s, label_h) for s in
                info_lines + [f"Malzeme: {ad}" for ad in material_names()])
    malzeme = f"Malzeme: {material_name or 'Bilinmiyor'}"
    info_lines = [kisalt(title, label_h, sinir),
                  kisalt(malzeme, label_h, sinir),
                  *info_lines]
    # Bilgi blogu cizimin altinda durur; olcu yazilariyla cizime binmez.
    base_x = bbox[0]
    base_y = (bbox[2] - 25.0 - label_h * 3.0
              - len(info_lines) * label_h * INFO_SATIR_ARALIGI)
    for i, line in enumerate(info_lines):
        doc.add_text(base_x, base_y + i * label_h * INFO_SATIR_ARALIGI, line,
                     height=label_h, layer="INFO", color=4)

    return doc.to_string()


def export_cone_dxf(cone_res, material_name: str = "", thickness: float = 0.0,
                    title: str = "Koni acinimi") -> str:
    """Kesik koni acinimini DXF olarak uret (yay sektoru)."""
    doc = DxfDocument()
    r_big = float(cone_res.r_big)
    r_small = max(0.0, float(cone_res.r_small))
    if r_big <= 0 or cone_res.sector_deg <= 0:
        return doc.to_string()

    ang = math.radians(min(359.0, cone_res.sector_deg))
    a0 = math.pi / 2.0 - ang / 2.0
    a1 = math.pi / 2.0 + ang / 2.0
    steps = max(24, int(abs(cone_res.sector_deg) / 3.0) + 1)
    outer = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        outer.append((r_big * math.cos(a), r_big * math.sin(a)))

    if r_small > 0:
        inner = []
        for i in range(steps + 1):
            a = a1 + (a0 - a1) * i / steps
            inner.append((r_small * math.cos(a), r_small * math.sin(a)))
        points = outer + inner
    else:
        points = outer + [(0.0, 0.0)]
    doc.add_polyline(points, layer="OUTLINE", color=7, closed=True)

    label_h = label_height(max(r_big * 2.0, 100.0))
    info_lines = [
        title,
        f"Malzeme: {material_name or 'Bilinmiyor'}",
        f"Kalinlik: {thickness:.2f} mm",
        f"Sektor acisi: {cone_res.sector_deg:.2f} deg",
        f"Buyuk yay R: {r_big:.1f} mm",
        f"Kucuk yay R: {r_small:.1f} mm",
        f"Hat uzunlugu: {cone_res.slant:.1f} mm",
        f"Parca: {cone_res.pieces} x {cone_res.sector_per_piece:.2f} deg",
    ]
    min_y = min(p[1] for p in points)
    line_h = label_h * INFO_SATIR_ARALIGI
    base_y = min_y - label_h * 2.0 - len(info_lines) * line_h
    for i, line in enumerate(info_lines):
        doc.add_text(0.0, base_y + i * line_h, line,
                     height=label_h, layer="INFO", color=4)
    return doc.to_string()


def save_dxf_file(dxf_content: str, path: str) -> bool:
    """DXF dosyasini kaydet."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(dxf_content)
        return True
    except Exception:
        return False