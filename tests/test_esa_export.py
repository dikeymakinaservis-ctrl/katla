"""ESA S640 foyu ve duz acinim DXF testleri."""

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, ".")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from tests.dxf_check import (  # noqa: E402
    close_labels, header, label_boxes, overlaps, texts,
)
from katla.dxf_export import (  # noqa: E402
    INFO_SATIR_ARALIGI, MIN_BOSLUK_ORANI, text_width,
)
from katla.esa_export import (  # noqa: E402
    build_flat_dxf, build_job, build_steps_csv, export_job, export_job_pdf,
    export_steps_pdf, GAUGE_FINGER, learned_angle_correction,
    learned_bend_corrections, load_angle_learning, record_angle,
)
from katla.tool_map import load_tool_map, map_tool_code, tool_label  # noqa: E402


def _pdf_pages(path: str) -> int:
    data = Path(path).read_bytes()
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", data))


def _bend_labels(dxf: str) -> list[tuple[float, float, float, str]]:
    """BEND katmanindaki yazilar: (x, y, yukseklik, metin)."""
    return [(x, y, h, text) for layer, x, y, h, text in texts(dxf)
            if layer == "BEND"]


class TestEsaExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.tmp = tempfile.mkdtemp(prefix="katla_esa_")

    def _job(self, segments, width=1000.0, **kw):
        ayar = dict(punch_code="P-1", die_code="EU-2067", tool_map={})
        ayar.update(kw)
        return build_job(segments, "S235JR", 3.0, 4.0, 24.0, width, **ayar)

    def test_steps_and_backgauge(self):
        job = self._job([(60.0, 90.0), (40.0, 90.0), (60.0, 0.0)])
        self.assertEqual(job.bend_count, 2)
        self.assertAlmostEqual(job.steps[0].backgauge_x, 60.0 - GAUGE_FINGER, 6)
        self.assertAlmostEqual(job.steps[1].backgauge_x, 40.0 - GAUGE_FINGER, 6)
        self.assertEqual([s.index for s in job.steps], [1, 2])
        self.assertGreater(job.flat_length, 0.0)
        self.assertGreater(job.tonnage_kn(), 0.0)

    def test_auto_tool_codes(self):
        job = build_job([(50.0, 90.0), (50.0, 0.0)], "S235JR", 3.0, 4.0, 24.0, 1000.0,
                        tool_map={})
        self.assertTrue(job.punch_code)
        self.assertTrue(job.die_code)
        self.assertIn(job.die_code, build_flat_dxf(job))
        self.assertTrue(any("Takım seçilmedi" in w for w in job.warnings))

    def test_bend_labels_never_overlap(self):
        # Dar parca, cok bukum: 129,4 mm acinim, 120 mm genislik, 20 etiket.
        job = self._job([(10.0, 90.0)] * 20 + [(10.0, 0.0)], width=120.0)
        self.assertEqual(job.bend_count, 20)
        labels = _bend_labels(build_flat_dxf(job))
        self.assertEqual(len(labels), 20)
        self.assertEqual(overlaps(label_boxes(labels)), [])

    def test_bend_labels_keep_half_height_gap(self):
        # Iki yazi birbirine yapisik gorunmemeli: en az yarim yazi boyu bosluk.
        job = self._job([(10.0, 90.0)] * 20 + [(10.0, 0.0)], width=120.0)
        labels = _bend_labels(build_flat_dxf(job))
        self.assertEqual(len(labels), 20)
        self.assertEqual(close_labels(labels), [])

    def test_all_layers_keep_half_height_gap(self):
        # Kural yalniz BEND katmani icin degil: INFO ve olcu yazilari da
        # yarim yazi boyu boslukla ayrilmali. Katmanlar arasi da kontrol edilir.
        job = self._job([(10.0, 90.0)] * 20 + [(10.0, 0.0)], width=120.0)
        yazilar = texts(build_flat_dxf(job))
        katmanlar = {katman for katman, *_ in yazilar}
        self.assertTrue({"BEND", "INFO"} <= katmanlar)
        for katman in sorted(katmanlar):
            etiketler = [(x, y, h, t) for k, x, y, h, t in yazilar if k == katman]
            self.assertEqual(close_labels(etiketler), [], katman)
        self.assertEqual(close_labels([(x, y, h, t) for _, x, y, h, t in yazilar]), [])

    def _info_lines(self, job):
        return [(x, y, h, text) for layer, x, y, h, text in texts(build_flat_dxf(job))
                if layer == "INFO"]

    @staticmethod
    def _en_genis(yazilar):
        return max(text_width(text, h, 1.4) for _, _, h, text in yazilar)

    def _tek_satir(self, yazilar, on_ek):
        satirlar = [text for _, _, _, text in yazilar if text.startswith(on_ek)]
        self.assertEqual(len(satirlar), 1, satirlar)
        return satirlar[0]

    def test_long_part_name_does_not_widen_info_block(self):
        # Uzun parca adi blok sag kenarini buyutmesin: ad "..." ile kesilir ve
        # blogun en genis satiri yine sabit satirlardan gelir.
        kisa = self._info_lines(self._job([(10.0, 90.0)], width=40.0, part_name="Parca"))
        uzun = self._info_lines(
            self._job([(10.0, 90.0)], width=40.0, part_name="Cok Uzun Parca Adi " * 6))

        self.assertAlmostEqual(self._en_genis(uzun), self._en_genis(kisa), places=6)
        self.assertTrue(self._tek_satir(uzun, "Parca: ").endswith("..."))

    def test_long_codes_do_not_widen_info_block(self):
        # Uzun ponsan/kalip kodu da siniri buyutmez: kod "..." ile kesilir ve
        # kisa parca adi kesilmeden kalir.
        kisa = self._info_lines(self._job([(10.0, 90.0)], width=40.0))
        uzun = self._info_lines(self._job([(10.0, 90.0)], width=40.0,
                                          punch_code="P-1234567890 ABCDEF GHIJ",
                                          die_code="EU-2067-UZUN-KOD-0001234"))

        self.assertAlmostEqual(self._en_genis(uzun), self._en_genis(kisa), places=6)
        self.assertTrue(self._tek_satir(uzun, "Ponsan: ").endswith("..."))
        self.assertFalse(self._tek_satir(uzun, "Parca: ").endswith("..."))

    def test_info_block_stays_above_bottom_edge(self):
        # Parca alcak olunca veya satir sayisi artinca bilgi blogu parcanin
        # altina (y=0'in altina) tasmamali.
        for width, correction in ((40.0, 0.0), (40.0, 0.3), (30.0, 0.3)):
            with self.subTest(width=width, correction=correction):
                job = self._job([(10.0, 90.0)], width=width)
                job.angle_correction = correction
                bilgi = [(x, y, h) for kat, x, y, h, t in texts(build_flat_dxf(job))
                         if kat == "INFO"]
                self.assertTrue(bilgi)
                alt = min(y for _, y, _ in bilgi)
                self.assertGreaterEqual(alt, 0.0, f"INFO blogu {alt:g} mm'de basliyor")

    def test_info_satir_araligi_rule_is_met(self):
        # Sabit dusecek olursa kural sessizce bozulmasin: aralik, yazinin
        # ustune en az MIN_BOSLUK_ORANI kadar bosluk birakmali.
        self.assertGreaterEqual(INFO_SATIR_ARALIGI - 1.0, MIN_BOSLUK_ORANI)

    def test_dxf_header_version_and_units(self):
        # Baslik yanlissa CAD yazilimi dosyayi yanlis surum veya inc olarak acar.
        baslik = header(build_flat_dxf(self._job([(60.0, 90.0), (40.0, 0.0)])))
        self.assertEqual(baslik.get("$ACADVER"), ["AC1009"])
        self.assertEqual(baslik.get("$MEASUREMENT"), ["1"])

    def test_flat_dxf(self):
        job = self._job([(60.0, 90.0), (40.0, 90.0), (60.0, 0.0)])
        text = build_flat_dxf(job)
        # R12 dosyasinda LWPOLYLINE gecersiz; klasik POLYLINE yazilir.
        self.assertIn("\nPOLYLINE\n", text)
        self.assertNotIn("LWPOLYLINE", text)
        self.assertIn("ESA S640 DUZ ACINIM", text)
        self.assertIn(f"Ponsan: {job.punch_code}  Kalip: {job.die_code}", text)
        # Katman tanimi + her büküm için çizgi ve yazi
        self.assertEqual(text.count("BEND"), 2 * job.bend_count + 1)
        self.assertIn("1: 90  X50.0", text)
        self.assertIn("2: 90  X30.0", text)
        # R12 ASCII: Turkce harf olmamali
        for ch in "çğıöşüÇĞİÖŞÜ":
            self.assertNotIn(ch, text)

    def test_pdf_single_page(self):
        job = self._job([(50.0, 90.0), (50.0, 0.0)])
        path = str(Path(self.tmp) / "tek.pdf")
        export_job_pdf(job, path)
        self.assertGreater(Path(path).stat().st_size, 4000)
        self.assertEqual(_pdf_pages(path), 1)

    def test_angle_learning_roundtrip(self):
        job = self._job([(60.0, 90.0), (60.0, 0.0)])
        store = str(Path(self.tmp) / "aci.json")
        self.assertEqual(learned_angle_correction(job, store), 0.0)

        correction = record_angle(job, 89.6, store)
        self.assertAlmostEqual(correction, 0.4, 6)
        self.assertAlmostEqual(learned_angle_correction(job, store), 0.4, 6)
        self.assertEqual(len(load_angle_learning(store)), 1)

        # Ayni is yeniden okununca duzeltme bulunur.
        job.angle_correction = learned_angle_correction(job, store)
        self.assertAlmostEqual(job.angle_correction, 0.4, 6)
        self.assertIn("Aci duzeltmesi: +0.40 derece", build_flat_dxf(job))

        # Duzeltmesiz iste DXF satiri yok.
        self.assertNotIn("Aci duzeltmesi", build_flat_dxf(self._job(
            [(60.0, 90.0), (60.0, 0.0)])))

        path = str(Path(self.tmp) / "duzeltme.pdf")
        export_job_pdf(job, path)
        self.assertEqual(_pdf_pages(path), 1)

    def test_bend_level_learning_and_column(self):
        job = self._job([(60.0, 90.0), (40.0, 45.0), (60.0, 0.0)])
        store = str(Path(self.tmp) / "aci2.json")
        self.assertAlmostEqual(record_angle(job, 44.4, store, bend=2), 0.6, 6)

        job.bend_corrections = learned_bend_corrections(job, store)
        self.assertEqual(set(job.bend_corrections), {2})
        self.assertAlmostEqual(job.correction_for(job.steps[0]), 0.0, 6)
        self.assertAlmostEqual(job.correction_for(job.steps[1]), 0.6, 6)

        path = str(Path(self.tmp) / "bendli.pdf")
        export_job_pdf(job, path)
        self.assertEqual(_pdf_pages(path), 1)

    def test_steps_csv_and_big_list(self):
        job = self._job([(60.0, 90.0), (40.0, 90.0), (60.0, 0.0)])
        csv = build_steps_csv(job)
        # baslik + 2 büküm + bos satir + Ponsan + Kalip + Crowning + Cevirme yonu
        self.assertEqual(len(csv.strip().splitlines()), 8)
        self.assertIn("Bukum;Kanat", csv.splitlines()[0])
        self.assertIn("1;60.0;90.0;+0.00;", csv)
        self.assertIn("Ponsan;P-1", csv)
        self.assertIn("Kalip;EU-2067", csv)
        self.assertIn("Crowning (bomba);S640 kendi hesaplar", csv)
        self.assertIn("Cevirme yonu;S640 kendi hesaplar", csv)

        listing = str(Path(self.tmp) / "liste.pdf")
        export_steps_pdf(job, listing)
        self.assertEqual(_pdf_pages(listing), 1)
        self.assertGreater(Path(listing).stat().st_size, 3000)

    def test_export_job_package(self):
        job = self._job([(60.0, 90.0), (60.0, 0.0)], width=600.0)
        folder = str(Path(self.tmp) / "paket")
        pdf, dxf = export_job(job, folder)
        self.assertTrue(pdf.endswith("esa-s640-foy.pdf"))
        self.assertTrue(dxf.endswith("esa-s640-duz-acinim.dxf"))
        for name in ("esa-s640-foy.pdf", "esa-s640-liste.pdf",
                     "esa-s640-adimlar.csv", "esa-s640-duz-acinim.dxf",
                     "OKU-BENI.txt"):
            self.assertTrue((Path(folder) / name).is_file(), name)

    def test_pdf_long_list_breaks_pages(self):
        segments = [(60.0, 90.0)] * 40 + [(60.0, 0.0)]
        job = self._job(segments)
        self.assertEqual(job.bend_count, 40)
        path = str(Path(self.tmp) / "uzun.pdf")
        export_job_pdf(job, path)
        pages = _pdf_pages(path)
        self.assertGreaterEqual(pages, 2)
        self.assertLessEqual(pages, 8)

    def test_tool_map_file_and_fallback(self):
        # Dosya yoksa, bozuksa veya sozluk degilse esleme bos sayilir.
        self.assertEqual(load_tool_map(str(Path(self.tmp) / "yok.json")), {})
        bozuk = Path(self.tmp) / "bozuk.json"
        bozuk.write_text("{bozuk", encoding="utf-8")
        self.assertEqual(load_tool_map(str(bozuk)), {})
        liste = Path(self.tmp) / "liste.json"
        liste.write_text("[1, 2]", encoding="utf-8")
        self.assertEqual(load_tool_map(str(liste)), {})

        tablo = Path(self.tmp) / "esleme.json"
        tablo.write_text(
            '{"PR-01": " P-100 ", "PR-D24": "K-24", "PR-02": 5,\n'
            ' "": "bos", "PR-03": "", "PR-04": null}', encoding="utf-8")
        eslesme = load_tool_map(str(tablo))
        self.assertEqual(eslesme, {"PR-01": "P-100", "PR-D24": "K-24",
                                   "PR-02": "5"})
        self.assertEqual(map_tool_code("PR-01", eslesme), "P-100")
        self.assertEqual(map_tool_code("PR-99", eslesme), "PR-99")
        self.assertEqual(map_tool_code("", eslesme), "")
        self.assertEqual(tool_label("PR-01", eslesme), "P-100 (PR-01)")
        self.assertEqual(tool_label("PR-99", eslesme), "PR-99")
        self.assertEqual(tool_label("PR-02", eslesme), "5 (PR-02)")
        self.assertEqual(tool_label("PR-01", {"PR-01": "PR-01"}), "PR-01")
        self.assertEqual(tool_label("", eslesme), "")

    def test_build_job_reads_default_tool_map(self):
        from unittest import mock
        tablo = Path(self.tmp) / "varsayilan.json"
        tablo.write_text('{"PR-01": "P-100"}', encoding="utf-8")
        with mock.patch("katla.tool_map.TOOL_MAP_FILE", tablo):
            job = build_job([(50.0, 90.0), (50.0, 0.0)], "S235JR", 3.0, 4.0,
                            24.0, 1000.0, punch_code="PR-01", die_code="X-1")
        self.assertEqual(job.machine_punch(), "P-100")
        self.assertEqual(job.machine_die(), "X-1")

    def _pdf_alanlari(self, job):
        """Foy izgarasi ve buyuk liste basligindaki ponsan/kalip degerlerini alir."""
        from unittest import mock
        import katla.esa_export as esa

        kv, baslik = [], []
        asil_kv, asil_header = esa._kv_grid, esa._header

        def kv_yakala(page, rows, *a, **kw):
            kv.extend(rows)
            return asil_kv(page, rows, *a, **kw)

        def header_yakala(page, title, subtitle, *a, **kw):
            baslik.append(subtitle)
            return asil_header(page, title, subtitle, *a, **kw)

        with mock.patch.object(esa, "_kv_grid", kv_yakala), \
                mock.patch.object(esa, "_header", header_yakala):
            export_job_pdf(job, str(Path(self.tmp) / "eslemeli-foy.pdf"))
            export_steps_pdf(job, str(Path(self.tmp) / "eslemeli-liste.pdf"))
        return kv, baslik

    def test_tool_map_used_in_all_outputs(self):
        job = self._job([(60.0, 90.0), (60.0, 0.0)], punch_code="PR-01",
                        die_code="PR-D24",
                        tool_map={"PR-01": "P-100", "PR-D24": "K-24"})
        dxf = build_flat_dxf(job)
        self.assertIn("Ponsan: P-100  Kalip: K-24", dxf)
        self.assertNotIn("PR-01", dxf)
        self.assertNotIn("PR-D24", dxf)

        csv = build_steps_csv(job)
        self.assertIn("Ponsan;P-100", csv)
        self.assertIn("Kalip;K-24", csv)

        kv, baslik = self._pdf_alanlari(job)
        self.assertIn(("Ponsan", "P-100 (PR-01)"), kv)
        self.assertIn(("Kalıp", "K-24 (PR-D24)"), kv)
        self.assertTrue(any("Ponsan P-100 (PR-01)" in s and
                            "Kalıp K-24 (PR-D24)" in s
                            for s in baslik), baslik)

    def test_tool_map_unmapped_code_kept(self):
        # Eslemesi olmayan kalip kodu oldugu gibi yazilir.
        job = self._job([(60.0, 90.0), (60.0, 0.0)], punch_code="PR-01",
                        die_code="EU-9999", tool_map={"PR-01": "P-100"})
        self.assertIn("Ponsan: P-100  Kalip: EU-9999", build_flat_dxf(job))
        csv = build_steps_csv(job)
        self.assertIn("Ponsan;P-100", csv)
        self.assertIn("Kalip;EU-9999", csv)

        kv, baslik = self._pdf_alanlari(job)
        self.assertIn(("Ponsan", "P-100 (PR-01)"), kv)
        # Eslemesi olmayan kalip kodu parantezsiz, oldugu gibi kalir.
        self.assertIn(("Kalıp", "EU-9999"), kv)
        self.assertTrue(any("Ponsan P-100 (PR-01)" in s and
                            "Kalıp EU-9999" in s and "(EU-9999)" not in s
                            for s in baslik), baslik)


if __name__ == "__main__":
    unittest.main()
