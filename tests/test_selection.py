import json
import unittest

from tests.helpers import CASE_DIR
from tests.test_extract import HAVE_PDF, SRC
from tuce.selection import discover, select_pages
from tuce.sources import DEFAULT_CACHE, SourceError


class Selection(unittest.TestCase):
    def test_relocated_pages_and_unrelated_product(self):
        pages = {
            7: "Mã số dự án 123. Mã số doanh nghiệp 456.",
            8: "Công suất sản phẩm/năm: 12.000. Công suất mới 24.000.",
            9: "Công suất CNĐT\nLoa/micro   12.000   24.000",
            42: "Nhà xưởng X7: Loa, micro (10 dây chuyền)",
            43: "Nhà xưởng Y3: chi tiết 5 dây chuyền",
            55: "Nhà xưởng Z9: 10 dây chuyền Lò sưởi",
        }
        self.assertEqual(list(select_pages(pages, "Loa, micro", "123")), [7, 9, 42, 43])
        with self.assertRaisesRegex(SourceError, "identifiers"):
            select_pages(pages, "Loa", "999")
        with self.assertRaisesRegex(SourceError, "no table"):
            select_pages(pages, "Bếp", "123")

    @unittest.skipUnless(HAVE_PDF, "fetch permit and install Poppler")
    def test_luxshare_from_question_only(self):
        question = json.loads((CASE_DIR / "question.json").read_text())
        self.assertEqual(list(discover(SRC, question, DEFAULT_CACHE)), [1, 4, 5, 133, 134, 135])
