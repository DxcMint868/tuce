import unittest

from tuce.filing_figures import figures


class FilingFigures(unittest.TestCase):
    def test_processes_only_appear_for_the_reviewed_product_and_exact_edition(self):
        doc = {"digest": "dc6bb45f8f87ac183a7c323849f7b7e5663de8d616ab1c94e3b98f6c077eae93"}
        self.assertEqual([f["page"] for f in figures(doc, "Tai nghe")], [139, 21])
        self.assertEqual([f["kind"] for f in figures(doc, "Cables")], ["map"])
        self.assertEqual(figures({"digest": "0" * 64}, "Headphones"), [])
