import unittest
from unittest.mock import patch

from tuce.discovery import search, SourceError


class Discovery(unittest.TestCase):
    @patch("tuce.discovery.download")
    def test_live_notice_from_company_without_catalog(self, download):
        download.side_effect = [
            b'<a href="/cong-khai-bao-cao-de-xuat-cap-giay-phep-moi-truong/nha-may-viet-glory-123">notice</a>',
            b'<a href="https://evil.example/fake.pdf">fake</a>'
            b'<iframe src="https://datafiles.nghean.gov.vn/test file.pdf"></iframe>',
        ]
        results = search("Việt Glory", lambda s: None, [])
        self.assertEqual([r["url"] for r in results], ["https://datafiles.nghean.gov.vn/test%20file.pdf"])

    @patch("tuce.discovery.listings", side_effect=OSError)
    def test_archive_failure_is_visible(self, _):
        log = []
        self.assertEqual(search("Goertek", log.append)[0]["origin"], "Indexed filing")
        self.assertIn("incomplete", log[0])
        with self.assertRaises(SourceError):
            search("Unlisted", log.append)
