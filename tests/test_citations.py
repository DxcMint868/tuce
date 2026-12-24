"""Check citations against the original pages. Needs the cached PDFs and pdftotext;
skips (and says so) when they are missing. Run `python3 -m tuce fetch` first."""

import shutil
import unittest

from tuce.citations import check_citations
from tuce.sources import raw_path
from tests.helpers import case, sources

SRC = sources()
MISSING = [s.id for s in SRC.values() if not raw_path(s).exists()]
SKIP = MISSING or shutil.which("pdftotext") is None


@unittest.skipIf(SKIP, f"source PDFs not cached ({MISSING}) or pdftotext missing")
class Citations(unittest.TestCase):
    def test_every_anchor_on_its_cited_page(self):
        bad = [r for r in check_citations(case(), SRC) if not r.ok]
        self.assertEqual(bad, [])

    def test_wrong_page_fails(self):
        c = case()
        c.fact("t118-d9-hp-adjusted")["citation"]["printed_page"] = 133
        bad = [r for r in check_citations(c, SRC) if not r.ok]
        self.assertTrue(bad)

    def test_invented_wording_fails(self):
        c = case()
        c.fact("t11-hp-cert5")["citation"]["anchors"] = ["Tai nghe/cấu kiện âm thanh 12.000.000 18.000.000"]
        bad = [r for r in check_citations(c, SRC) if not r.ok]
        self.assertEqual(len(bad), 1)


if __name__ == "__main__":
    unittest.main()
