"""Cekirdek matematik testleri: python -m tests.test_core"""

import math
import sys
import unittest

sys.path.insert(0, ".")

from katla.core import (  # noqa: E402
    SingleBend, ProfileSegment, compute_profile, compute_cone,
    bend_allowance, bend_deduction, k_factor, tonnage_per_meter,
    kn_to_ton, min_flange, recommend_die, material, fmt,
)


class TestBendMath(unittest.TestCase):
    def test_k_factor_range(self):
        self.assertAlmostEqual(k_factor(0.1, 2.0), 0.33, places=2)
        self.assertAlmostEqual(k_factor(20.0, 2.0), 0.50, places=2)
        mid = k_factor(2.0, 2.0)          # R/t = 1
        self.assertAlmostEqual(mid, 0.38, places=2)

    def test_stainless_offset(self):
        steel = k_factor(2.0, 1.0, material("S235 Yumusak Celik"))
        stain = k_factor(2.0, 1.0, material("Paslanmaz 304"))
        self.assertGreater(stain, steel)

    def test_allowance_quarter_circle(self):
        # 90 derece, R=2, t=2, K=0.5 -> pi/2 * 3 = 4.712
        ba = bend_allowance(90, 2.0, 2.0, 0.5)
        self.assertAlmostEqual(ba, math.pi / 2 * 3.0, places=6)

    def test_deduction_90(self):
        bd = bend_deduction(90, 2.0, 2.0, 0.42)
        ossb = (2.0 + 2.0) * math.tan(math.radians(45))
        self.assertAlmostEqual(bd, 2 * ossb - bend_allowance(90, 2.0, 2.0, 0.42), places=6)

    def test_flat_length_symmetry(self):
        b = SingleBend("S235 Yumusak Celik", 3.0, 24.0, 3.0, 90.0, 40.0, 40.0).compute()
        self.assertAlmostEqual(b.flat, 80.0 - b.deduction, places=6)
        self.assertGreater(b.deduction, 0)

    def test_tonnage_reference(self):
        # 3 mm S235, V=24 -> ~24 ton/m (bilinen referans)
        kn = tonnage_per_meter(400, 3.0, 24.0)
        self.assertAlmostEqual(kn_to_ton(kn), 21.7, delta=1.5)

    def test_min_flange_and_die(self):
        self.assertAlmostEqual(min_flange(16, 2), 10.0)
        self.assertIn(16, recommend_die(2.0))
        self.assertEqual(recommend_die(3.0), [20, 25])

    def test_warnings_trigger(self):
        b = SingleBend("S235 Yumusak Celik", 3.0, 10.0, 3.0, 90.0, 5.0, 40.0).compute()
        self.assertTrue(any("V kalıp çok dar" in w for w in b.warnings))
        self.assertTrue(any("Kenar boyu kısa" in w for w in b.warnings))


class TestProfile(unittest.TestCase):
    def test_two_bends(self):
        segs = [ProfileSegment(50, 90), ProfileSegment(50, 90), ProfileSegment(50, 0)]
        res = compute_profile(segs, "S235 Yumusak Celik", 2.0, 2.0, 16.0)
        self.assertEqual(res.bends, 2)
        self.assertAlmostEqual(res.flat, 150.0 - sum(res.deductions), places=6)
        self.assertEqual(len(res.points), 4)

    def test_folded_geometry_right_angle(self):
        segs = [ProfileSegment(100, 90), ProfileSegment(100, 0)]
        res = compute_profile(segs, "S235 Yumusak Celik", 1.0, 1.0, 8.0)
        (x0, y0), (x1, y1), (x2, y2) = res.points
        self.assertAlmostEqual(x1, 100.0, places=6)
        self.assertAlmostEqual(y1, 0.0, places=6)
        self.assertAlmostEqual(x2, 100.0, places=6)
        self.assertAlmostEqual(y2, 100.0, places=6)


class TestCone(unittest.TestCase):
    def test_cone_sector(self):
        # D1=200, D2=100, H=100, t=0 -> slant = sqrt(50^2+100^2)
        res = compute_cone(200, 100, 100, 0, 1)
        slant = math.hypot(50, 100)
        self.assertAlmostEqual(res.slant, slant, places=6)
        self.assertAlmostEqual(res.sector_deg, 360 * 100 / (2 * slant), places=4)
        self.assertGreater(res.r_big, res.r_small)
        self.assertAlmostEqual(res.r_big - res.r_small, slant, places=6)

    def test_cone_pieces(self):
        res = compute_cone(300, 120, 200, 2, 4)
        self.assertAlmostEqual(res.sector_per_piece, res.sector_deg / 4, places=6)

    def test_invalid_cone(self):
        res = compute_cone(100, 200, 100, 2, 1)
        self.assertTrue(res.warnings)


class TestFormat(unittest.TestCase):
    def test_turkish_decimal(self):
        self.assertEqual(fmt(1234.5, 1), "1.234,5")
        self.assertEqual(fmt(0.25, 2), "0,25")


if __name__ == "__main__":
    unittest.main(verbosity=2)
