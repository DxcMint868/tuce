"""Independent filing excerpts. These expectations are not sent to the model."""
import unittest

from tuce.research import rank_pages, report
from tuce.sources import SourceError


def row(page, stage, value, unit, quote):
    return dict(page=page, stage=stage, value=value, unit=unit, quote=quote, label=stage)


def check(pages, rows):
    return report({"pages": pages, "url": "https://datafiles.nghean.gov.vn/test.pdf"},
                  {"output": {"records": rows}})


class PermitEvidence(unittest.TestCase):
    def test_goertek_design_capacity_not_output(self):
        pages = {12: "(Microphone): 356.750.000 sản phẩm/năm.",
                 13: "500.000.000 sản phẩm/năm"}
        rows = [row(12, "approved", "356.750.000", "sản phẩm/năm", pages[12]),
                row(13, "requested", "500.000.000", "sản phẩm/năm", pages[13])]
        self.assertEqual(check(pages, rows)["delta"], 143_250_000)
        missing = check({12: pages[12]}, rows)
        self.assertIsNone(missing["delta"])
        self.assertEqual(missing["rejected"], 1)

    def test_viet_glory_multiple_phases_require_review(self):
        pages = {15: "25 triệu đôi/năm và 10.000 công",
                 18: "Công suất 25 triệu đôi/năm ... lên 34,6 triệu đôi/năm"}
        rows = [row(18, "approved", "25", "triệu đôi/năm", "Công suất 25 triệu đôi/năm"),
                row(18, "approved", "34,6", "triệu đôi/năm", "lên 34,6 triệu đôi/năm"),
                row(15, "requested", "25", "triệu đôi/năm", pages[15])]
        result = check(pages, rows)
        self.assertEqual(result["records"][1]["annual"], 34_600_000)
        self.assertIsNone(result["delta"])
        self.assertEqual(result["verdict"], "Needs review")

    def test_page_ranker_requires_company_and_product(self):
        pages = "Other factory Microphone 500.000.000 sản phẩm/năm\fGoertek Microphone 356.750.000 sản phẩm/năm"
        self.assertEqual(list(rank_pages(pages, "Goertek", "Microphones")), [2])
        with self.assertRaises(SourceError):
            rank_pages(pages, "Goertek", "Footwear")
