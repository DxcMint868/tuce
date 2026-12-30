import unittest
from xml.etree import ElementTree

from tuce.pdf_evidence import locate


class EvidenceLocations(unittest.TestCase):
    def test_equal_amounts_on_two_rows_use_product_context(self):
        page = ElementTree.fromstring("""<page width="100" height="100">
          <word xMin="10" yMin="5" xMax="30" yMax="10">Casings</word>
          <word xMin="10" yMin="25" xMax="30" yMax="30">Headphones</word>
          <word xMin="40" yMin="5" xMax="50" yMax="10">12.000</word>
          <word xMin="40" yMin="25" xMax="50" yMax="30">12.000</word>
          <word xMin="70" yMin="5" xMax="80" yMax="10">12.000</word>
          <word xMin="70" yMin="25" xMax="80" yMax="30">12.000</word>
        </page>""")
        record = dict(quote="12.000   12.000", page=1, value="12.000")
        self.assertEqual(locate(page, record), [])
        sibling = dict(record, quote="Headphones 12.000")
        boxes = locate(page, record, [sibling])
        self.assertEqual(boxes, [[.4, .25, .1, .05], [.7, .25, .1, .05]])

    def test_number_alone_cannot_match_a_different_quote(self):
        page = ElementTree.fromstring("""<page width="100" height="100">
          <word xMin="2" yMin="4" xMax="12" yMax="10">500.000</word>
          <word xMin="14" yMin="4" xMax="24" yMax="10">units,</word>
        </page>""")
        self.assertEqual(locate(page, dict(value="500.000", quote="500.000 pairs")), [])
        self.assertEqual(len(locate(page, dict(value="500.000", quote="500.000 units"))), 1)
