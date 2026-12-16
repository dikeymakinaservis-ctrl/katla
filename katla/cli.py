"""Komut satiri araci (arayuz olmadan hesap).

Ornekler:
    python -m katla.cli bend --t 3 --v 24 --r 3 --aci 90 --a 50 --b 50
    python -m katla.cli cone --d1 300 --d2 150 --y 200 --t 1.5 --parca 1
    python -m katla.cli malzemeler
"""

from __future__ import annotations

import argparse
import sys

from .core import (
    SingleBend, compute_cone, fmt, kn_to_ton, material, material_names,
    recommend_die, tonnage_per_meter,
)


def _header(title: str) -> None:
    print()
    print(title)
    print("─" * max(28, len(title)))


def cmd_materials(_args: argparse.Namespace) -> int:
    _header("Malzemeler")
    print(f"{'Ad':<20}{'σb (MPa)':>10}{'σy (MPa)':>10}{'E (GPa)':>9}")
    for name in material_names():
        m = material(name)
        print(f"{name:<20}{m['sigma_b']:>10}{m['sigma_y']:>10}{m['e_mod']:>9}")
    return 0


def cmd_bend(args: argparse.Namespace) -> int:
    b = SingleBend(
        material=args.malzeme, thickness=args.t, v_die=args.v,
        radius=args.r, angle=args.aci, leg_a=args.a, leg_b=args.b,
        length_m=args.boy,
    ).compute()

    _header("Tekli büküm")
    print(f"Malzeme          : {b.material}")
    print(f"Kalınlık         : {fmt(b.thickness, 2)} mm")
    print(f"V kalıp          : {fmt(b.v_die, 1)} mm")
    print(f"İç yarıçap       : {fmt(b.radius, 2)} mm")
    print(f"Büküm açısı      : {fmt(b.angle, 1)}°")
    print()
    print(f"K faktörü        : {fmt(b.k, 3)}")
    print(f"Büküm payı (BA)  : {fmt(b.allowance, 2)} mm")
    print(f"Kesinti (BD)     : {fmt(b.deduction, 2)} mm")
    print(f"Açınım (düz boy) : {fmt(b.flat, 2)} mm")
    print(f"Tonaj            : {fmt(b.tonnage_t, 1)} t/m"
          f"  ({fmt(b.tonnage_total_t, 1)} t / {fmt(b.length_m, 2)} m)")
    print(f"En küçük kenar   : {fmt(b.min_flange, 1)} mm")
    print(f"En küçük iç R    : {fmt(b.r_min, 2)} mm")
    print(f"Yay geri (tahmin): {fmt(b.springback_deg, 2)}°")
    oneri_uyarilari: list[str] = []
    onerilen = recommend_die(b.thickness, oneri_uyarilari)
    print(f"Önerilen V       : {', '.join(fmt(v, 0) for v in onerilen)} mm")

    if b.warnings or oneri_uyarilari:
        print()
        for w in [*b.warnings, *oneri_uyarilari]:
            print("  ! " + w)
    return 0


def cmd_cone(args: argparse.Namespace) -> int:
    res = compute_cone(args.d1, args.d2, args.y, args.t, args.parca,
                       inner_ref=args.ic)
    _header("Kesik koni açınımı")
    print(f"Nötr çaplar      : Ø{fmt(res.d_big_neutral, 1)} / Ø{fmt(res.d_small_neutral, 1)} mm")
    print(f"Hat uzunluğu     : {fmt(res.slant, 1)} mm")
    print(f"Büyük yay R      : {fmt(res.r_big, 1)} mm")
    print(f"Küçük yay R      : {fmt(res.r_small, 1)} mm")
    print(f"Açınım açısı     : {fmt(res.sector_deg, 2)}°")
    print(f"Büyük kiriş      : {fmt(res.chord_big, 1)} mm")
    print(f"Küçük kiriş      : {fmt(res.chord_small, 1)} mm")
    if res.pieces > 1:
        print(f"Parça başı açı   : {fmt(res.sector_per_piece, 2)}° ({res.pieces} parça)")

    if res.warnings:
        print()
        for w in res.warnings:
            print("  ! " + w)
    return 0


def cmd_table(args: argparse.Namespace) -> int:
    """Kalınlığa göre V kalıbı ve tonaj tablosu."""
    mat = material(args.malzeme)
    _header(f"{args.malzeme} — kalınlık / V / tonaj")
    print(f"{'t (mm)':>8}{'V önerisi':>16}{'kN/m':>10}{'t/m':>9}")
    for t in (1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12):
        vs = recommend_die(t)
        v = vs[0] if vs else 8 * t
        kn = tonnage_per_meter(mat["sigma_b"], t, v)
        print(f"{fmt(t, 1):>8}{', '.join(fmt(x, 0) for x in vs):>16}"
              f"{fmt(kn, 1):>10}{fmt(kn_to_ton(kn), 1):>9}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="katla", description="Abkant pres açınım ve büküm hesaplayıcı (CLI)")
    sub = parser.add_subparsers(dest="komut", required=True)

    bend = sub.add_parser("bend", help="tekli büküm hesabı")
    bend.add_argument("--malzeme", default="S235 Yumusak Celik")
    bend.add_argument("--t", type=float, default=3.0, help="kalınlık (mm)")
    bend.add_argument("--v", type=float, default=24.0, help="V kalıp (mm)")
    bend.add_argument("--r", type=float, default=3.0, help="iç yarıçap (mm)")
    bend.add_argument("--aci", type=float, default=90.0, help="büküm açısı")
    bend.add_argument("--a", type=float, default=50.0, help="kenar A (mm)")
    bend.add_argument("--b", type=float, default=50.0, help="kenar B (mm)")
    bend.add_argument("--boy", type=float, default=1.0, help="büküm boyu (m)")
    bend.set_defaults(func=cmd_bend)

    cone = sub.add_parser("cone", help="kesik koni açınımı")
    cone.add_argument("--d1", type=float, default=300.0)
    cone.add_argument("--d2", type=float, default=150.0)
    cone.add_argument("--y", type=float, default=200.0, help="yükseklik (mm)")
    cone.add_argument("--t", type=float, default=1.5, help="kalınlık (mm)")
    cone.add_argument("--parca", type=int, default=1)
    cone.add_argument("--ic", action="store_true", help="ölçüler iç çaptır")
    cone.set_defaults(func=cmd_cone)

    table = sub.add_parser("tablo", help="kalınlık/V/tonaj tablosu")
    table.add_argument("--malzeme", default="S235 Yumusak Celik")
    table.set_defaults(func=cmd_table)

    mats = sub.add_parser("malzemeler", help="malzeme listesi")
    mats.set_defaults(func=cmd_materials)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
