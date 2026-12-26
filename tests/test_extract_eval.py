import copy
import json
import shutil
import unittest

from tuce.extract_eval import score
from tuce.ingest import ingest
from tuce.sources import DEFAULT_CACHE, raw_path
from tests.helpers import ROOT, case, sources

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "luxshare-extraction-synthetic.json").read_text(encoding="utf-8"))
SRC = sources()["nghean-gpmt-luxshare-ict-nghean-2"]


class Score(unittest.TestCase):
    def test_focused_score_preserves_full_case_and_counts_missing_targets(self):
        reduced = case()
        reduced.facts = [f for f in reduced.facts if f["product_key"] in
                         ("headphones_audio_components", "_all_products")]
        label = "Tai nghe, cấu kiện âm thanh"
        focused = score(reduced, case(), product=label)
        self.assertEqual((focused.matched, focused.reviewed), (9, 9))
        self.assertEqual(score(reduced, case()).reviewed, 16)
        reduced.facts.pop()
        self.assertEqual(score(reduced, case(), product=label).matched, 8)

    def test_reviewed_against_itself_is_perfect(self):
        s = score(case(), case())
        self.assertEqual((s.matched, s.reviewed), (16, 16))
        self.assertTrue(s.ok)

    @unittest.skipIf(not raw_path(SRC).exists() or shutil.which("pdftotext") is None, "permit PDF not cached")
    def test_partial_extraction_reports_missing_and_mismatch(self):
        raw = copy.deepcopy(FIXTURE)
        raw["facts"][4]["value_printed"] = "20"          # D9 factory_after: 30 -> 20 (anchor still says 30)
        ing = ingest(raw, SRC, DEFAULT_CACHE)
        s = score(ing.to_case("x"), case())
        self.assertFalse(s.ok)
        # the edited fact is rejected (20 is not in its anchor), so it shows as missing, not as a wrong value
        self.assertTrue(any(m["key"][1] == "Nhà xưởng D9" for m in s.missing))
        # accessories rows were never extracted in the fixture
        self.assertTrue(any("phụ kiện" in m["key"][2] for m in s.missing))
        self.assertEqual([c for c in s.entity_checks if c[1] != c[2]], [])


if __name__ == "__main__":
    unittest.main()
