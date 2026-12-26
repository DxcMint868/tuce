import unittest

from tuce.compare import analyse
from tuce.report import render
from tests.helpers import case, question, sources


class Report(unittest.TestCase):
    def test_missing_origin_cannot_prove_zero_net_change(self):
        c = case().without(buildings=("Nhà xưởng D4",))
        md = render(c, sources(), analyse(c, question()))
        self.assertIn("Transfer reconciliation unresolved", md)
        self.assertNotIn("net new lines from the transfer: 0", md)

    def test_complete_report(self):
        c = case()
        md = render(c, sources(), analyse(c, question()))
        self.assertIn("keeps planned annual capacity", md)
        self.assertIn("12,000,000", md)
        self.assertIn("chuyển 10 dây chuyền từ nhà xưởng D4 qua", md)
        self.assertIn("#page=144", md)
        self.assertIn("## What to ask next", md)

    def test_missing_capacity_report(self):
        c = case().without(tables=("Bảng 1.1",))
        md = render(c, sources(), analyse(c, question()))
        self.assertIn("**unverified**", md)
        self.assertNotIn("keeps planned annual capacity", md)
        self.assertIn("Evidence withheld for this replay", md)


if __name__ == "__main__":
    unittest.main()
