"""Validation of model extractions. Uses a synthetic, hand-written fixture
(tests/fixtures/luxshare-extraction-synthetic.json) with deliberate errors."""

import copy
import json
import shutil
import unittest

from tuce.compare import Question, analyse
from tuce.ingest import _row_gaps, building_label, ingest, parse_vi_number, product_key
from tuce.sources import DEFAULT_CACHE, raw_path
from tests.helpers import PROJECT, ROOT, sources

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "luxshare-extraction-synthetic.json").read_text(encoding="utf-8"))
SRC = sources()["nghean-gpmt-luxshare-ict-nghean-2"]
SKIP = not raw_path(SRC).exists() or shutil.which("pdftotext") is None


class Helpers(unittest.TestCase):
    def test_product_key_aligns_punctuation_only(self):
        self.assertEqual(product_key("Tai nghe, cấu kiện âm thanh"), product_key("Tai nghe/cấu kiện âm thanh"))
        self.assertNotEqual(product_key("Vỏ tai nghe"), product_key("Phụ kiện âm thanh, vỏ tai nghe"))

    def test_numbers(self):
        self.assertEqual(parse_vi_number("12.000.000"), 12_000_000)
        self.assertEqual(parse_vi_number("0"), 0)
        self.assertIsNone(parse_vi_number("60.0000"))
        self.assertIsNone(parse_vi_number("1,5"))

    def test_row_gaps(self):
        self.assertEqual(_row_gaps(["1.1", "1.2", "1.3", "1.4", "1.5", "1.10", "1.11", "1.12"]),
                         ["1.6", "1.7", "1.8", "1.9"])
        self.assertEqual(_row_gaps(["1", "2", "3"]), [])

    def test_building_label(self):
        self.assertEqual(building_label("nhà xưởng D4"), "Nhà xưởng D4")


@unittest.skipIf(SKIP, "permit PDF not cached or pdftotext missing; run `python3 -m tuce fetch`")
class Ingest(unittest.TestCase):
    def setUp(self):
        self.ing = ingest(copy.deepcopy(FIXTURE), SRC, DEFAULT_CACHE)

    def test_errors_rejected_with_reasons(self):
        reasons = [r["reason"] for r in self.ing.rejected]
        self.assertEqual(len(reasons), 3, reasons)
        self.assertTrue(any("anchor not on printed page" in r for r in reasons))
        self.assertTrue(any("not in anchors" in r for r in reasons))
        self.assertTrue(any("ambiguous printed number" in r for r in reasons))

    def test_entities_and_amendments(self):
        project = next(e for e in self.ing.entities if e["role"] == "project")
        self.assertEqual(project["identifiers"]["vn_investment_project_code"], PROJECT)
        self.assertIn("2025-05-15 #4", project["attributes"]["investment_certificate_amendments"])

    def test_coverage_and_gaps(self):
        cov = next(c for c in self.ing.coverage if c["product_key"] == product_key("Tai nghe, cấu kiện âm thanh"))
        self.assertEqual(cov["buildings"], ["Nhà xưởng D4", "Nhà xưởng D9"])
        self.assertEqual(cov["row_numbers_absent"], ["1.6", "1.7", "1.8", "1.9"])

    def test_extracted_case_reproduces_comparison(self):
        case = self.ing.to_case("luxshare-extracted")
        a = analyse(case, Question(project_id=PROJECT, product_key=product_key("Tai nghe, cấu kiện âm thanh")))
        self.assertEqual(a.verdict, "unchanged")
        self.assertEqual((a.site_lines["before"], a.site_lines["after"]), (30, 30))
        self.assertEqual(a.transfers[0]["status"], "matched by origin decrease")
        self.assertTrue(any("2025-05-15 #4" in g.what for g in a.gaps))

    def test_rejected_fact_withholds_coverage(self):
        raw = copy.deepcopy(FIXTURE)
        raw["facts"][0]["anchors"] = ["+ Tai nghe, cấu kiện âm thanh (11 dây chuyền)."]
        ing = ingest(raw, SRC, DEFAULT_CACHE)
        key = product_key("Tai nghe, cấu kiện âm thanh")
        self.assertFalse([c for c in ing.coverage if c["product_key"] == key])
        a = analyse(ing.to_case("x"), Question(project_id=PROJECT, product_key=key))
        self.assertIsNone(a.site_lines)

    def test_unsupported_transfer_keeps_counts_without_explaining_them(self):
        for amount in (None, 7):
            raw = copy.deepcopy(FIXTURE)
            for f in raw["facts"]:
                if f["transfer"]["direction"] == "in":
                    f["transfer"]["lines"] = amount
            case = ingest(raw, SRC, DEFAULT_CACHE).to_case("test")
            a = analyse(case, Question(PROJECT, product_key("Tai nghe, cấu kiện âm thanh")))
            self.assertFalse(a.transfers)
            self.assertEqual(a.site_lines["after"], 30)
            self.assertTrue(any("Matching counts alone" in gap.what for gap in a.gaps))


if __name__ == "__main__":
    unittest.main()
