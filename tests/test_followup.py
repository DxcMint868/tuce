import unittest
from unittest.mock import patch

from tuce.followup import investigate_filings, reconcile
from tuce.research import report


def evidence(page, value, stage):
    return dict(page=page, value=value, stage=stage, label=stage,
                unit="triệu đôi/năm", quote=f"{value} triệu đôi/năm")


def answer(*records):
    return {"output": {"records": list(records)}}


class FollowUp(unittest.TestCase):
    def test_scope_note_is_required_and_does_not_imply_production_delta(self):
        header = "Theo QĐ số 841/QĐ-UBND    Nội dung xin cấp giấy phép môi trường\n"
        line = "34,6 triệu đôi/năm và 16.000    25 triệu đôi/năm và 10.000 công"
        doc = {"url": "https://example.org/test.pdf", "pages": {15: header + line, 18: "10 triệu đôi/năm"}}
        doc["analysis"] = report(doc, answer(evidence(15, "34,6", "approved"),
                                              evidence(15, "25", "requested"), evidence(18, "10", "approved")))
        self.assertFalse(reconcile(doc))
        self.assertEqual(doc["analysis"]["verdict"], "Needs review")
        doc["pages"][15] += " nên không nâng công suất sản xuất;"
        self.assertTrue(reconcile(doc))
        self.assertEqual(doc["analysis"]["resolution"]["page"], 15)
        self.assertIsNone(doc["analysis"]["delta"])

    def setUp(self):
        self.search = self.enterContext(patch("tuce.followup.search"))
        self.find = self.enterContext(patch("tuce.followup.find"))
        self.more = self.enterContext(patch("tuce.followup.additional_pages", return_value={}))
        self.ask = self.enterContext(patch("tuce.followup.request_records"))
        self.search.return_value = [{"url": "a"}]
        self.find.return_value = {"documents": [{"url": "a", "pages": {1: "25 triệu đôi/năm"}}]}
        self.events = []

    def run_case(self):
        return investigate_filings("Example", "Footwear", self.events.append)

    def test_same_document_recovers_missing_revision_then_stops(self):
        self.more.return_value = {7: "35 triệu đôi/năm"}
        self.ask.side_effect = [answer(evidence(1, "25", "approved"), evidence(7, "35", "requested")),
                                answer(evidence(7, "35", "requested"))]
        result = self.run_case()
        a = result["documents"][0]["analysis"]
        self.assertEqual(a["delta"], 10_000_000)
        self.assertEqual(a["rejected"], 1)  # Initial response cited a page it never received.
        self.assertEqual(result["model_calls"], 2)
        self.assertEqual(self.search.call_count, 1)

    def test_broadens_search_without_combining_different_filings(self):
        self.search.side_effect = [[{"url": "a"}], [{"url": "b"}]]
        self.find.side_effect = [self.find.return_value, {"documents": [{"url": "b", "pages": {2: "35 triệu đôi/năm"}}]}]
        self.ask.side_effect = [answer(evidence(1, "25", "approved")), answer(evidence(2, "35", "requested"))]
        result = self.run_case()
        self.assertEqual(self.search.call_args.kwargs["related"], "giày dép")
        self.assertEqual([d["analysis"]["delta"] for d in result["documents"]], [None, None])

    def test_budget_stops_incomplete_search(self):
        self.search.return_value = [{"url": str(n)} for n in range(10)]
        self.ask.return_value = answer()
        self.assertEqual(self.run_case()["model_calls"], 4)
        self.assertEqual(self.ask.call_count, 4)
