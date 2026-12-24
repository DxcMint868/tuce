import copy
import json
import unittest

from tuce.compare import analyse
from tests.helpers import ROOT, case, question

EXPECTED = json.loads((ROOT / "benchmarks" / "luxshare-nghean-2" / "expected.json").read_text(encoding="utf-8"))


def buildings(a):
    return {b.building: [b.before, b.after] for b in a.buildings}


class CompleteCase(unittest.TestCase):
    def setUp(self):
        self.a = analyse(case(), question())
        self.exp = EXPECTED["complete"]

    def test_verdict_and_capacity(self):
        self.assertEqual(self.a.verdict, self.exp["verdict"])
        self.assertEqual(self.a.capacity["before"], self.exp["capacity"]["before"])
        self.assertEqual(self.a.capacity["after"], self.exp["capacity"]["after"])

    def test_site_totals_are_context_not_product_capacity(self):
        t = self.a.all_products_capacity
        self.assertEqual([t["before"], t["after"]], [self.exp["all_products_capacity"]["before"],
                                                     self.exp["all_products_capacity"]["after"]])
        self.assertNotEqual(self.a.capacity["after"], t["after"])

    def test_building_lines(self):
        self.assertEqual(buildings(self.a), self.exp["buildings"])

    def test_transfer_counted_once(self):
        self.assertEqual(self.a.site_lines["before"], self.exp["site_lines"]["before"])
        self.assertEqual(self.a.site_lines["after"], self.exp["site_lines"]["after"])
        got = [{k: t[k] for k in ("from", "to", "lines", "status")} for t in self.a.transfers]
        self.assertEqual(got, self.exp["transfers"])

    def test_actual_output_left_open(self):
        self.assertTrue(any("Actual output" in g.what for g in self.a.gaps))

    def test_skipped_rows_and_amendment_flagged(self):
        text = " ".join(g.what for g in self.a.gaps)
        self.assertIn("1.6", text)
        self.assertIn("2025-05-15 #4", text)


class MissingEvidence(unittest.TestCase):
    def test_removing_capacity_table_makes_capacity_unverified(self):
        a = analyse(case().without(tables=("Bảng 1.1",)), question())
        exp = EXPECTED["without_capacity_table"]
        self.assertEqual(a.verdict, exp["verdict"])
        self.assertIsNone(a.capacity)
        # line counts stay visible
        self.assertEqual(a.site_lines["after"], exp["site_lines"]["after"])

    def test_only_d9_rows(self):
        a = analyse(case().without(buildings=("Nhà xưởng D4",)), question())
        exp = EXPECTED["only_d9_rows"]
        self.assertEqual(buildings(a), exp["buildings"])
        self.assertIsNone(a.site_lines)
        self.assertEqual(a.transfers[0]["status"], exp["transfer_status"])

    def test_shipments_not_estimated(self):
        a = analyse(case(), question(measure="shipments"))
        self.assertEqual(a.verdict, EXPECTED["shipments_question"]["verdict"])
        self.assertTrue(any("shipments records" in g.next_record for g in a.gaps))


class ConflictsAndScope(unittest.TestCase):
    def test_conflicting_columns_cited_both(self):
        a = analyse(case(), question(product="audio_accessories_housings"))
        exp = EXPECTED["accessories_conflict"]
        self.assertEqual(len(a.conflicts), 1)
        c = a.conflicts[0]
        self.assertEqual(c["building"], exp["conflict_building"])
        self.assertEqual(sorted(v["value"] for v in c["values"]), exp["conflict_values"])
        self.assertEqual(a.site_lines, exp["site_lines"])

    def test_other_project_not_merged(self):
        c = case()
        stray = copy.deepcopy(c.fact("t118-d9-hp-adjusted"))
        stray.update(id="synthetic-other-project", project_id="9999999999", value=99, transfer=None)
        c.facts.append(stray)
        a = analyse(c, question())
        self.assertIn("synthetic-other-project", a.out_of_scope)
        self.assertEqual(a.site_lines["after"], EXPECTED["complete"]["site_lines"]["after"])

    def test_matching_counts_without_note_is_not_a_transfer(self):
        c = case()
        for f in c.facts:
            f.pop("transfer", None)
        a = analyse(c, question())
        self.assertEqual(a.transfers, [])
        self.assertTrue(any("do not establish relocation" in g.what for g in a.gaps))

    def test_benchmark_not_imported_by_runtime(self):
        import pathlib
        pkg = pathlib.Path(__file__).resolve().parent.parent / "tuce"
        for py in pkg.glob("*.py"):
            self.assertNotIn("benchmarks", py.read_text(encoding="utf-8"), py.name)


if __name__ == "__main__":
    unittest.main()
