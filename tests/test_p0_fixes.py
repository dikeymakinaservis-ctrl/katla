"""P0 denetim duzeltmeleri: toplu islem, maliyet, malzeme, inc modu,
koni ciktilari, optimizasyon ve simulasyon hizi."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, ".")

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from katla import theme  # noqa: E402
from katla.main_window import MainWindow  # noqa: E402


def _sayi(metin: str) -> float:
    return float(metin.replace(".", "").replace(",", "."))


class TestBatchOutputs(unittest.TestCase):
    def test_batch_writes_pdf_dxf_cnc_and_job(self):
        from katla.jobs import JobStore
        from katla.templates import BatchJob, BatchProcessor

        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(Path(tmp) / "jobs.json")
            batch = BatchJob(id="b1", name="B", template_id="std_bend")
            batch.add_item("P1", {
                "malzeme": "S235 Yumusak Celik", "kalinlik": "4",
                "v_die": "24", "radius": "3", "angle": "90",
                "leg_a": "50", "leg_b": "50", "length_m": "1",
                "ponsan": "PR-01", "kalip": "PR-D25",
            })
            BatchProcessor(output_dir=tmp, job_store=store).process(batch)
            item = batch.items[0]
            self.assertEqual(item.status, "done", item.error)
            for uzanti in ("pdf", "dxf", "cnc"):
                yol = Path(tmp) / "b1" / "P1" / f"P1.{uzanti}"
                self.assertTrue(yol.is_file(), yol)
                self.assertGreater(yol.stat().st_size, 20, yol)
            self.assertEqual(len(store.get_all()), 1)
            # Turkce "kalinlik" anahtari sablonun "thickness" alanina gitti.
            self.assertAlmostEqual(store.get_all()[0].bend.thickness, 4.0)

    def test_batch_template_legs_csv_alias(self):
        from katla.jobs import JobStatus, JobStore, JobType
        from katla.templates import BatchJob, BatchProcessor

        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(Path(tmp) / "jobs.json")
            batch = BatchJob(id="b2", name="B2", template_id="batch")
            batch.add_item("P2", {
                "malzeme": "S235 Yumusak Celik", "kalinlik": "5",
                "legs_csv": "60,40;80,80", "ponsan": "PR-01",
                "kalip": "PR-D25",
            })
            BatchProcessor(output_dir=tmp, job_store=store).process(batch)
            item = batch.items[0]
            self.assertEqual(item.status, "done", item.error)
            self.assertTrue((Path(tmp) / "b2" / "P2" / "P2.pdf").is_file())
            job = store.get_all()[0]
            self.assertEqual(job.job_type, JobType.SINGLE_BEND)
            self.assertEqual(job.status, JobStatus.CALCULATED)
            self.assertAlmostEqual(job.bend.leg_a, 60.0)
            self.assertAlmostEqual(job.bend.leg_b, 40.0)
            self.assertAlmostEqual(job.bend.thickness, 5.0)


class TestCostInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def setUp(self):
        self.win = MainWindow()
        self.cost = self.win.cost_tab

    def _hesapla(self, **degerler):
        for ad, deger in degerler.items():
            getattr(self.cost, ad).set_value(deger)
        self.cost.calculate()
        metin = self.cost.results_text.toPlainText()
        return metin

    @staticmethod
    def _toplam(metin: str) -> float:
        for satir in metin.splitlines():
            if satir.startswith("Genel toplam:"):
                return _sayi(satir.split(":", 1)[1].split()[0])
        return 0.0

    @staticmethod
    def _kalem(metin: str, ad: str) -> float:
        for satir in metin.splitlines():
            if satir.strip().startswith(ad):
                return _sayi(satir.split(":", 1)[1].split()[0])
        return 0.0

    def test_bend_count_setup_scrap_change_total(self):
        temel = self._hesapla(bend_count=3, setup_time=30.0, scrap=5.0)
        b9 = self._hesapla(bend_count=9, setup_time=30.0, scrap=5.0)
        k120 = self._hesapla(bend_count=3, setup_time=120.0, scrap=5.0)
        h50 = self._hesapla(bend_count=3, setup_time=30.0, scrap=50.0)
        self.assertGreater(self._toplam(b9), self._toplam(temel))
        self.assertGreater(self._toplam(k120), self._toplam(temel))
        self.assertGreater(self._toplam(h50), self._toplam(temel))
        # Malzeme 1000x2000x3 mm S235: ~47,1 kg * 85 TL/kg
        self.assertAlmostEqual(self._kalem(temel, "Malzeme"), 47.1 * 85.0, delta=2.0)
        self.assertAlmostEqual(self._kalem(temel, "Hurda"),
                               self._kalem(temel, "Malzeme") * 0.05, delta=0.5)
        self.assertAlmostEqual(self._kalem(h50, "Hurda"),
                               self._kalem(h50, "Malzeme") * 0.50, delta=0.5)

    def test_cost_tiles_do_not_overlap(self):
        self.win.resize(1400, 880)
        self.win.show()
        self.win._select_tab(5)
        self.app.processEvents()
        self.assertNotEqual(self.cost.t_handling.geometry(),
                            self.cost.t_overhead.geometry())


class TestMaterialComparison(unittest.TestCase):
    def test_weight_and_price_correct(self):
        from katla.material_db import MaterialDatabase

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "m.json")
            r = db.material_cost_comparison(["S235JR"], 3.0, 1000.0, 1000.0)
            self.assertEqual(len(r), 1)
            self.assertAlmostEqual(r[0]["weight_kg"], 23.55, delta=0.02)
            self.assertAlmostEqual(r[0]["total_cost"], 23.55 * 85.0, delta=2.0)
            for kod in ("S235JR", "S355J2", "1.4301", "1.4401",
                        "5754", "6061", "HARDOX450", "CU-ETP"):
                self.assertEqual(
                    len(db.material_cost_comparison([kod], 3.0, 1000.0, 1000.0)),
                    1, kod)

    def test_new_material_has_fallback_price(self):
        from katla.material_db import (
            MaterialCategory, MaterialDatabase, MaterialGrade,
        )

        with tempfile.TemporaryDirectory() as tmp:
            db = MaterialDatabase(path=Path(tmp) / "m.json")
            db.add_grade(MaterialGrade(
                code="T600", name="T600 Deneme",
                category=MaterialCategory.STEEL_HIGH,
                tensile_strength=600, yield_strength=500, density=7850.0))
            r = db.material_cost_comparison(["T600"], 3.0, 1000.0, 1000.0)
            self.assertEqual(len(r), 1)
            self.assertTrue(r[0]["fallback_price"])

    def test_material_tab_unit_switch(self):
        app = QApplication.instance() or QApplication([])
        app.setStyleSheet(theme.qss())
        win = MainWindow()
        win._set_unit("inç")
        self.assertAlmostEqual(win.material_tab.comp_thickness.value(),
                               3.0 / 25.4, delta=1e-3)
        self.assertEqual(win.material_tab.comp_thickness.unit.text(), "in")
        win._set_unit("mm")
        self.assertAlmostEqual(win.material_tab.comp_thickness.value(),
                               3.0, delta=1e-3)


class TestInchAndConeOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(theme.qss())

    def test_esa_job_converts_inch_to_mm(self):
        win = MainWindow()
        bend = win.bend_tab
        bend.thickness.set_value(3.0)
        bend.leg_a.set_value(50.0)
        bend.leg_b.set_value(60.0)
        bend.v_die.set_value(24.0)
        bend.radius.set_value(3.0)

        prof = win.profile_tab
        prof.thickness.set_value(2.0)
        prof.v_die.set_value(16.0)

        win._set_unit("inç")
        job = win._esa_job()
        self.assertAlmostEqual(job.thickness, 3.0, delta=0.01)
        self.assertAlmostEqual(job.v_die, 24.0, delta=0.01)
        self.assertAlmostEqual(job.radius, 3.0, delta=0.01)
        self.assertAlmostEqual(job.segments[0][0], 50.0, delta=0.01)
        self.assertAlmostEqual(job.segments[1][0], 60.0, delta=0.01)

        win._select_tab(1)
        pjob = win._esa_job()
        self.assertAlmostEqual(pjob.thickness, 2.0, delta=0.01)
        self.assertAlmostEqual(pjob.v_die, 16.0, delta=0.01)
        win._set_unit("mm")

    def test_cone_dxf_exports_cone_not_bend(self):
        win = MainWindow()
        win._select_tab(2)
        with tempfile.TemporaryDirectory() as tmp:
            yol = os.path.join(tmp, "koni.dxf")
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(yol, "")), \
                    mock.patch.object(QMessageBox, "warning") as uyari:
                win.export_dxf()
            self.assertEqual(uyari.call_count, 0)
            icerik = Path(yol).read_text(encoding="utf-8", errors="ignore")
            self.assertIn("Koni", icerik)
            self.assertIn("OUTLINE", icerik)
            self.assertIn("Sektor acisi", icerik)

    def test_cone_cnc_and_esa_do_not_produce_bend_files(self):
        win = MainWindow()
        win._select_tab(2)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(QMessageBox, "information") as bilgi, \
                    mock.patch.object(QFileDialog, "getSaveFileName",
                                      return_value=(os.path.join(tmp, "x"), "")):
                win.export_cnc()
            self.assertEqual(bilgi.call_count, 1)
            with mock.patch.object(QMessageBox, "information") as bilgi2, \
                    mock.patch.object(QFileDialog, "getExistingDirectory") as klasor:
                win.export_esa()
            self.assertEqual(bilgi2.call_count, 1)
            self.assertEqual(klasor.call_count, 0)
            self.assertEqual(os.listdir(tmp), [])


class TestOptimizerGoals(unittest.TestCase):
    def _calc(self):
        from katla.core import ProfileSegment, k_factor, material
        from katla.profiles import ProfileCalculation
        segs = [ProfileSegment(uzunluk, aci) for uzunluk, aci in (
            (100, 90), (50, 90), (100, 90), (50, 90), (50, 0))]
        return ProfileCalculation(
            template_key="test",
            params={"thickness": 3.0, "radius": 3.0, "v_die": 24.0,
                    "material_name": "S235 Yumusak Celik"},
            segments=segs, flat_length=350.0, bend_count=4,
            total_deduction=0.0, deductions=[0.0] * 4,
            k_factor_used=k_factor(3.0, 3.0, material("S235 Yumusak Celik")),
            warnings=[])

    def test_goal_changes_selected_order(self):
        from katla.collision import CollisionReport
        from katla.optimizer import (
            OptimizationConfig, OptimizationGoal, optimize_bend_sequence,
        )
        calc = self._calc()
        punches = ["PR-01", "PR-01", "PR-01-415", "PR-01-415"]
        dies = ["PR-D25"] * 4
        with mock.patch("katla.optimizer.check_sequence_collisions",
                        return_value=CollisionReport()):
            arac = optimize_bend_sequence(
                calc, punches, dies,
                config=OptimizationConfig(goal=OptimizationGoal.MIN_TOOL_CHANGES))
            arka = optimize_bend_sequence(
                calc, punches, dies,
                config=OptimizationConfig(goal=OptimizationGoal.MIN_BACKGAUGE_MOVES))
        self.assertIsNotNone(arac.collision_report)
        self.assertIsNotNone(arka.collision_report)
        self.assertEqual(arac.tool_changes, 1)
        self.assertEqual(arac.backgauge_moves, 3)
        self.assertEqual(arka.backgauge_moves, 2)
        self.assertEqual(arka.tool_changes, 2)
        self.assertNotEqual([s.original_index for s in arac.steps],
                            [s.original_index for s in arka.steps])


class TestSimulationSpeed(unittest.TestCase):
    def _calc(self):
        from katla.profiles import calculate_profile
        return calculate_profile(
            "corner_bend_l", {"leg_a": 50, "leg_b": 50, "angle": 90},
            "S235 Yumusak Celik", 3.0, 3.0, 24.0)

    def _run(self, speed, radius=3.0, thickness=3.0):
        from katla.simulation import BendingSimulator, SimulationConfig
        calc = self._calc()
        sim = BendingSimulator(SimulationConfig(fps=10, speed_multiplier=speed))
        sim.load_sequence(
            calc, calc.segments, "PR-01", "PR-D25", "",
            "S235 Yumusak Celik", thickness, radius, 24.0, 1000.0)
        return sim, sim.run()

    def test_higher_speed_shortens_playback(self):
        _, yavas = self._run(1.0)
        _, hizli = self._run(4.0)
        self.assertGreater(len(yavas.frames), len(hizli.frames))
        self.assertGreater(len(yavas.frames) / 10.0,
                           len(hizli.frames) / 10.0)
        self.assertAlmostEqual(yavas.frames[-1].time_elapsed,
                               hizli.frames[-1].time_elapsed, delta=0.6)

    def test_sheet_polygon_uses_selected_radius(self):
        sim1, _ = self._run(1.0, radius=3.0)
        sim2, _ = self._run(1.0, radius=12.0)
        p1 = sim1._generate_sheet_polygon(0.5, 0)
        p2 = sim2._generate_sheet_polygon(0.5, 0)
        self.assertNotEqual(p1, p2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
