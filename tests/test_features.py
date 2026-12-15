"""Yeni ozellikler icin testler: profiles, tooling, machine, bend_sequence,
jobs, backgauge_crowning, dxf_export."""

import os
import re
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, ".")

from katla import (  # noqa: E402
    # Machine
    Machine, MachineType, ToolStyle, get_machine, list_machines,
    # Tooling
    Tool, ToolType, ToolStyle as TS, get_tool, get_punches, get_dies,
    find_die_for_v, find_punch_for_angle, recommend_tooling,
    PROMACAM_PUNCHES, PROMACAM_DIES, WT_PUNCHES, WT_DIES,
    # Profiles
    ProfileType, ProfileTemplate, ProfileCalculation,
    calculate_profile, create_profile_segments,
    generate_u_channel, generate_z_profile, generate_omega,
    generate_corner_bend_l, list_profile_templates,
    # Bend Sequence
    FoldCard, BendSequence, SingleBendMeasurement,
    # Jobs
    Job, JobStatus, JobType, BendRecord, ProfileRecord, JobStore,
    # Backgauge/Crowning
    BackgaugeStep, BackgaugeProgram, CrowningCompensation,
    generate_backgauge_program, calculate_crowning,
    # DXF
    export_flat_pattern_dxf, save_dxf_file,
    # Core
    material, fmt,
)
from katla.dxf_export import dimension_offset, text_width  # noqa: E402
from tests.dxf_check import (  # noqa: E402
    close_labels, ensure_app, header, label_boxes, outline, overlaps, texts,
)


class TestMachine(unittest.TestCase):
    def test_machine_database(self):
        machines = list_machines()
        self.assertGreater(len(machines), 10)

    def test_get_machine(self):
        m = get_machine("Generic 100t/3100")
        self.assertEqual(m.tonnage, 100.0)
        self.assertEqual(m.bending_length, 3100.0)

    def test_machine_specs(self):
        m = get_machine("TRUMPF TruBend 5130")
        self.assertEqual(m.upper_tool_style, ToolStyle.WT)
        self.assertEqual(m.lower_tool_style, ToolStyle.WT)


class TestTooling(unittest.TestCase):
    def test_promecam_punches(self):
        self.assertGreater(len(PROMACAM_PUNCHES), 10)
        p = PROMACAM_PUNCHES[0]
        self.assertEqual(p.style, ToolStyle.PROMECAM)
        self.assertEqual(p.tool_type, ToolType.PUNCH)

    def test_promecam_dies(self):
        self.assertGreater(len(PROMACAM_DIES), 10)
        d = PROMACAM_DIES[0]
        self.assertEqual(d.v_opening, 4.0)

    def test_wt_tooling(self):
        self.assertGreater(len(WT_PUNCHES), 3)
        self.assertGreater(len(WT_DIES), 3)
        for t in WT_PUNCHES + WT_DIES:
            self.assertEqual(t.style, ToolStyle.WT)

    def test_find_die_for_v(self):
        dies = find_die_for_v(10.0)
        self.assertTrue(any(abs(d.v_opening - 10.0) < 0.1 for d in dies))

    def test_find_punch_for_angle(self):
        punches = find_punch_for_angle(85.0)
        self.assertTrue(any(abs(p.angle - 85.0) < 1.0 for p in punches))

    def test_recommend_tooling(self):
        rec = recommend_tooling(3.0, 24.0, 90.0)
        self.assertIn("dies", rec)
        self.assertIn("punches", rec)


class TestProfiles(unittest.TestCase):
    def test_list_templates(self):
        # PROFILE_TEMPLATES dict keys'lerini kontrol et
        from katla.profiles import PROFILE_TEMPLATES
        self.assertIn("u_channel", PROFILE_TEMPLATES)

    def test_create_u_channel(self):
        segs = create_profile_segments("u_channel", {"base": 100, "leg": 50, "angle": 90})
        self.assertEqual(len(segs), 4)
        self.assertAlmostEqual(segs[0].angle, 90.0)
        self.assertAlmostEqual(segs[1].angle, 90.0)
        self.assertAlmostEqual(segs[2].angle, 90.0)
        self.assertAlmostEqual(segs[3].angle, 0.0)

    def test_create_z_profile(self):
        segs = create_profile_segments("z_profile", {"base": 100, "leg": 50, "angle": 90})
        self.assertEqual(len(segs), 4)
        # Z-profil: 3. büküm 180-90 = 90 derece (ama zıt yon)
        self.assertAlmostEqual(segs[2].angle, 90.0)

    def test_create_omega(self):
        segs = create_profile_segments("omega", {"base": 100, "leg1": 30, "leg2": 40, "leg3": 30, "angle": 90})
        self.assertEqual(len(segs), 6)

    def test_create_corner_bend(self):
        segs = create_profile_segments("corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90})
        self.assertEqual(len(segs), 2)
        self.assertAlmostEqual(segs[0].angle, 90.0)
        self.assertAlmostEqual(segs[1].angle, 0.0)

    def test_calculate_profile(self):
        calc = calculate_profile("u_channel", {"base": 100, "leg": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        self.assertGreater(calc.flat_length, 0)
        self.assertEqual(calc.bend_count, 3)
        self.assertEqual(len(calc.deductions), 3)

    def test_corner_bend_calculation(self):
        calc = calculate_profile("corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        self.assertEqual(calc.bend_count, 1)
        self.assertGreater(calc.flat_length, 0)


class TestBendSequence(unittest.TestCase):
    def test_fold_cards_creation(self):
        calc = calculate_profile("u_channel", {"base": 100, "leg": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        seq = BendSequence(calc, "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        self.assertEqual(len(seq.fold_cards), 3)

    def test_enter_measurement(self):
        calc = calculate_profile("corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        seq = BendSequence(calc, "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        card = seq.enter_measurement(0, measured_flat_pos=95.0)
        self.assertIsNotNone(card.flat_diff)

    def test_single_bend_measurement(self):
        mbm = SingleBendMeasurement(
            material="S235 Yumusak Celik", thickness=3.0, v_die=24.0, radius=3.0,
            angle=90.0, leg_a=50.0, leg_b=50.0, measured_flat=94.5
        ).compute()
        self.assertIsNotNone(mbm.measured_bd)
        self.assertIsNotNone(mbm.k_correction)


class TestJobs(unittest.TestCase):
    def setUp(self):
        self.store = JobStore(Path(tempfile.gettempdir()) / "test_jobs.json")

    def test_create_job(self):
        job = Job(name="Test Is", job_type=JobType.SINGLE_BEND)
        job.bend = BendRecord(material="S235 Yumusak Celik", thickness=3.0)
        saved = self.store.add(job)
        self.assertEqual(saved.id, job.id)

    def test_job_retrieval(self):
        job = Job(name="Test", job_type=JobType.PROFILE)
        self.store.add(job)
        retrieved = self.store.get(job.id)
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "Test")

    def test_favorite_toggle(self):
        job = Job(name="Fav Test")
        self.store.add(job)
        self.store.toggle_favorite(job.id)
        job2 = self.store.get(job.id)
        self.assertTrue(job2.is_favorite)

    def test_search(self):
        job1 = Job(name="Büküm Projesi")
        job2 = Job(name="Profil Isi")
        self.store.add(job1)
        self.store.add(job2)
        results = self.store.search("büküm")
        self.assertEqual(len(results), 1)

    def tearDown(self):
        if self.store.path.exists():
            self.store.path.unlink()


class TestBackgaugeCrowning(unittest.TestCase):
    def test_backgauge_program(self):
        calc = calculate_profile("u_channel", {"base": 100, "leg": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        prog = generate_backgauge_program(calc.segments, calc, 24.0, 3.0, 3.0, "S235 Yumusak Celik")
        self.assertEqual(prog.total_bends, 3)
        self.assertEqual(len(prog.steps), 3)

    def test_crowning_calculation(self):
        crowning = calculate_crowning(21.7, 3.0, 100.0, 3.0)  # 21.7 t/m, 3m, 100t, 3m
        self.assertGreater(crowning.required_crowning, 0)
        self.assertIn(crowning.crowning_type, ["none", "mechanical", "wedge", "hydraulic"])

    def test_crowning_none_for_small(self):
        crowning = calculate_crowning(5.0, 1.0, 200.0, 3.0)  # Dusuk tonaj
        self.assertEqual(crowning.crowning_type, "none")


class TestDxfExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_app()

    def _omega(self):
        # Kucuk kanatlar: yazilar ve olcu etiketleri dar alana sigar.
        return calculate_profile("omega", {"base": 15, "leg1": 15, "leg2": 15,
                                           "leg3": 15, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)

    def test_dxf_header_version_and_units(self):
        # Baslik yanlissa CAD yazilimi dosyayi yanlis surum veya inc olarak acar.
        dxf = export_flat_pattern_dxf(self._omega(), "S235 Yumusak Celik",
                                      3.0, 3.0, 24.0)
        baslik = header(dxf)
        self.assertEqual(baslik.get("$ACADVER"), ["AC1009"])
        self.assertEqual(baslik.get("$MEASUREMENT"), ["1"])

    def test_dxf_labels_never_overlap(self):
        dxf = export_flat_pattern_dxf(self._omega(), "S235 Yumusak Celik",
                                      3.0, 3.0, 24.0)
        yazilar = texts(dxf)
        self.assertGreaterEqual(len(yazilar), 8)
        etiketler = [(x, y, h, t) for _, x, y, h, t in yazilar]
        self.assertEqual(overlaps(label_boxes(etiketler)), [])

    def test_profile_labels_keep_half_height_gap(self):
        # Etiketler birbirine yapisik gorunmemeli: en az yarim yazi boyu bosluk.
        # Cok etiketli parcalar ve kalin sac da ayni kurala uymali.
        durumlar = (
            ("omega", {"base": 15, "leg1": 15, "leg2": 15, "leg3": 15,
                       "angle": 90}, 3.0, 8),
            ("u_channel", {"base": 100, "leg": 50, "angle": 90}, 3.0, 15),
            ("z_profile", {"base": 100, "leg": 50, "angle": 90}, 3.0, 15),
            ("corner_bend_l", {"leg_a": 150, "leg_b": 120, "angle": 45},
             2.0, 10),
            ("omega", {"base": 150, "leg1": 50, "leg2": 60, "leg3": 50,
                       "angle": 90}, 5.0, 20),
        )
        for ad, params, kalinlik, en_az in durumlar:
            with self.subTest(ad=ad, kalinlik=kalinlik):
                calc = calculate_profile(ad, params, "S235 Yumusak Celik",
                                         kalinlik, kalinlik, 24.0)
                yazilar = texts(export_flat_pattern_dxf(
                    calc, "S235 Yumusak Celik", kalinlik, kalinlik, 24.0))
                self.assertGreaterEqual(len(yazilar), en_az)
                self.assertEqual(
                    close_labels([(x, y, h, t) for _, x, y, h, t in yazilar]),
                    [], f"{ad} {kalinlik} mm")

    def _info(self, dxf):
        return [(x, y, h, t) for katman, x, y, h, t in texts(dxf) if katman == "INFO"]

    def test_long_title_and_material_do_not_widen_info_block(self):
        # Uzun baslik ve malzeme adi INFO sinirini buyutmez: standard metinlerin
        # en genis satiri sinirdir, uzun satirlar "..." ile kesilir.
        calc = self._omega()
        kisa = self._info(export_flat_pattern_dxf(calc, "S235 Yumusak Celik",
                                                  3.0, 3.0, 24.0))
        uzun = self._info(export_flat_pattern_dxf(
            calc, "Cok Uzun Malzeme Adi " * 6, 3.0, 3.0, 24.0,
            title="Cok Uzun Baslik " * 6))
        sinir = max(text_width(t, h) for _, _, h, t in kisa)

        for _, _, h, t in uzun:
            self.assertLessEqual(text_width(t, h), sinir + 0.01, t)
        self.assertTrue(any(t.endswith("...") for _, _, _, t in uzun))

    def test_standard_material_name_is_not_cut(self):
        # Malzeme adlari bilinen listeden gelir: en uzun ad bile kesilmemeli.
        from katla.core import MATERIALS
        ad = max(MATERIALS, key=len)
        yazilar = self._info(export_flat_pattern_dxf(self._omega(), ad, 3.0, 3.0, 24.0))
        malzeme = [t for _, _, _, t in yazilar if t.startswith("Malzeme: ")]
        self.assertEqual(malzeme, [f"Malzeme: {ad}"])

    def test_dimension_offset_scales_with_part(self):
        # Kucuk parcada kisa kayma, buyuk parcada 12 mm kayma.
        self.assertLess(dimension_offset(4.0, 15.0), 12.0)
        self.assertEqual(dimension_offset(4.0, 300.0), 12.0)

    def test_small_part_leg_labels_stay_near_their_line(self):
        # Kucuk parcada 12 mm kayma kanat yazisini parcaya sokup tepeye
        # topluyordu. Kayma yazi boyu ve parca boyuna gore kuculur.
        dxf = export_flat_pattern_dxf(self._omega(), "S235 Yumusak Celik",
                                      3.0, 3.0, 24.0)
        min_x, max_x, min_y, max_y = outline(dxf)
        kanat = [(x, y, h, t) for _, x, y, h, t in texts(dxf)
                 if re.fullmatch(r"\d+\.\d", t)]
        self.assertGreaterEqual(len(kanat), 6)
        for x, y, h, t in kanat:
            w = text_width(t, h, 1.0)
            boluk = 5.0 * h  # bes yazi boyu
            # 1) Yazi parcanin icine girmemeli.
            self.assertFalse(x < max_x and x + w > min_x
                             and y < max_y and y + h > min_y, t)
            # 2) Yazi kendi olcu cizgisinin yaninda kalmali.
            yakin = ((y >= max_y and y - max_y <= boluk)
                     or (y + h <= min_y and min_y - (y + h) <= boluk)
                     or (x >= max_x and x - max_x <= boluk)
                     or (x + w <= min_x and min_x - (x + w) <= boluk))
            self.assertTrue(yakin, f"{t} olcu cizgisinden kopmus: x={x:.1f} y={y:.1f}")

    def test_dxf_labels_stay_where_they_fit(self):
        # Kural: sadece parcaya giren yazi disari tasinir; disaridakiler
        # kendi olcu cizgisinin yaninda kalir (hepsi ust satira toplanmaz).
        dxf = export_flat_pattern_dxf(self._omega(), "S235 Yumusak Celik",
                                      3.0, 3.0, 24.0)
        min_x, max_x, min_y, max_y = outline(dxf)
        yazilar = texts(dxf)
        self.assertGreaterEqual(len(yazilar), 8)

        icinde = [t for _, x, y, h, t in yazilar
                  if x < max_x and x + text_width(t, h, 1.0) > min_x
                  and y < max_y and y + h > min_y]
        self.assertEqual(icinde, [], "yazi parcanin icine girmis")

        yaninda = [t for _, x, y, h, t in yazilar if min_y < y < max_y]
        self.assertTrue(yaninda, "butun etiketler ust satira toplanmis")

    def test_dxf_generation(self):
        calc = calculate_profile("corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        dxf = export_flat_pattern_dxf(calc, "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        self.assertIn("SECTION", dxf)
        self.assertIn("ENTITIES", dxf)
        self.assertIn("\nPOLYLINE\n", dxf)

    def test_dxf_save(self):
        calc = calculate_profile("corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90},
                                 "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        dxf = export_flat_pattern_dxf(calc, "S235 Yumusak Celik", 3.0, 3.0, 24.0)
        with tempfile.NamedTemporaryFile(suffix=".dxf", delete=False) as f:
            path = f.name
        try:
            self.assertTrue(save_dxf_file(dxf, path))
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("\nPOLYLINE\n", content)
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestFormat(unittest.TestCase):
    def test_turkish_format(self):
        self.assertEqual(fmt(1234.5, 1), "1.234,5")
        self.assertEqual(fmt(0.25, 2), "0,25")
        self.assertEqual(fmt(100.0, 0), "100")


class TestSurum(unittest.TestCase):
    def test_surum_tek_kaynak(self):
        from katla import __version__
        from katla.main_window import APP_VERSION
        from tools.make_version_info import surum_oku, surum_bilgisi

        self.assertEqual(APP_VERSION, __version__)
        self.assertEqual(surum_oku(), __version__)
        dosya = Path(__file__).resolve().parent.parent / "tools" / "version_info.txt"
        self.assertEqual(dosya.read_text(encoding="utf-8"), surum_bilgisi(__version__))


if __name__ == "__main__":
    unittest.main(verbosity=2)