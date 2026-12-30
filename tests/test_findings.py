import unittest

from tuce.findings import review
from tuce.research import report
from .test_followup import answer, evidence


def filing(*rows, note=""):
    page = "Theo QĐ số 841     Nội dung xin cấp giấy phép\n"
    doc = dict(origin="Live archive", url="https://example.org/filing.pdf",
               pages={15: page + "   ".join(r["quote"] for r in rows) + note})
    doc["analysis"] = report(doc, answer(*rows))
    return doc


def check(*docs):
    return review(dict(company="Factory", product="Shoes", retrieved="2026-01-01", documents=docs))


class Findings(unittest.TestCase):
    def test_traditional_copy_uses_its_own_labels_and_preserves_quotes(self):
        from tuce.chinese import search_terms
        self.assertEqual(search_terms("立訊精密", "耳機"), ("Luxshare", "Headphones"))
        self.assertEqual(search_terms("歌爾", "麥克風"), ("Goertek", "Microphones"))
        doc = filing(evidence(15, "20", "approved"),
                     dict(evidence(15, "24", "requested"), label_hant="修訂申請"))
        result = check(doc)
        self.assertIn("修訂申請", result["note_hant"])
        self.assertIn("4,000,000 雙", result["note_hant"])
        self.assertNotIn("修訂申請", result["note_zh"])
        self.assertEqual(result["documents"][0]["analysis"], doc["analysis"])

    def test_chinese_keeps_labels_separate_from_source_and_english(self):
        prior = dict(evidence(15, "20", "approved"), label_zh="原批复")
        change = dict(evidence(15, "25", "planned"), label_zh="扩建规划")
        doc = filing(prior, change)
        result = check(doc)
        self.assertIn("5,000,000 双", result["note_zh"])
        self.assertIn("扩建规划", result["note_zh"])
        self.assertNotIn("扩建规划", result["note"])
        self.assertIn("25 triệu đôi/năm", result["documents"][0]["analysis"]["records"][1]["quote"])
        incomplete = check(filing(change))
        self.assertIn("未找到", incomplete["note_zh"])
        self.assertNotIn("%", incomplete["note_zh"])

    def test_independent_missing_baselines(self):
        a = filing(evidence(15, "20", "approved"))
        b = filing(evidence(15, "25", "planned"))
        result = check(a, b)
        self.assertNotIn("%", result["note"])
        self.assertIn("No revised", result["note"])
        self.assertIn("No prior", result["note"])

    def test_change_is_planned_and_limited(self):
        doc = filing(evidence(15, "20", "approved"), evidence(15, "25", "planned"))
        note = check(doc)["note"]
        for phrase in ("Planned capacity", "+25.0%", "5,000,000 pairs higher", "p. 15",
                       "do not establish actual output", doc["url"]):
            self.assertIn(phrase, note)

    def test_scope_recheck_keeps_original_and_requires_note(self):
        rows = [evidence(15, "34,6", "approved"), evidence(15, "25", "requested"),
                evidence(15, "10", "approved")]
        # A second phase on the same row makes the scope ambiguous.
        doc = filing(*rows, note=" nên không nâng công suất")
        self.assertNotIn("Expansion not implemented", check(doc)["note"])
        doc["pages"][15] = doc["pages"][15].replace("10 triệu đôi/năm", "") + "\n10 triệu đôi/năm"
        note = check(doc)["note"]
        self.assertIn("Saved verdict: Needs review", note)
        self.assertIn("Expansion not implemented", note)
        self.assertIn("原批复年产能为 34,600,000 双，本次申请为 25,000,000 双", check(doc)["note_zh"])
        self.assertNotIn("resolution", doc["analysis"])
        doc["pages"][15] = doc["pages"][15].replace("không nâng công suất", "")
        self.assertNotIn("Expansion not implemented", check(doc)["note"])
