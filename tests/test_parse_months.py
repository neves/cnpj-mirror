import importlib.util
import pathlib
import unittest
from datetime import datetime, timezone

_spec = importlib.util.spec_from_file_location(
    "parse_months", pathlib.Path(__file__).parent.parent / "scripts" / "parse-months.py"
)
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)

XML = """<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:">
  <d:response><d:href>/dav/</d:href><d:propstat><d:prop>
    <d:getlastmodified>Sun, 13 Dec 2026 18:33:54 GMT</d:getlastmodified></d:prop></d:propstat></d:response>
  <d:response><d:href>/dav/2026-11/</d:href><d:propstat><d:prop>
    <d:getlastmodified>Mon, 16 Nov 2026 10:10:13 GMT</d:getlastmodified></d:prop></d:propstat></d:response>
  <d:response><d:href>/dav/2026-12/</d:href><d:propstat><d:prop>
    <d:getlastmodified>Sun, 13 Dec 2026 18:33:54 GMT</d:getlastmodified></d:prop></d:propstat></d:response>
  <d:response><d:href>/dav/cnpj.tar.gz</d:href><d:propstat><d:prop>
    <d:getlastmodified>Wed, 28 Jan 2026 15:22:29 GMT</d:getlastmodified></d:prop></d:propstat></d:response>
</d:multistatus>"""


def at(h, m=0, day=13):
    return datetime(2026, 12, day, h, m, tzinfo=timezone.utc)


class ListMonthsTest(unittest.TestCase):
    def test_newest_first_and_ignores_non_months(self):
        self.assertEqual(pm.list_months(XML, now=at(20)), ["2026-12", "2026-11"])

    def test_recent_month_is_skipped(self):
        # modified 18:33:54; one hour later it is still too fresh for 6h
        self.assertEqual(pm.list_months(XML, 6, now=at(19, 33)), ["2026-11"])

    def test_month_still_too_fresh_just_before_the_limit(self):
        self.assertEqual(pm.list_months(XML, 6, now=at(0, 30, day=14)), ["2026-11"])

    def test_month_accepted_once_old_enough(self):
        self.assertEqual(pm.list_months(XML, 6, now=at(0, 35, day=14)), ["2026-12", "2026-11"])

    def test_zero_disables_the_check(self):
        self.assertEqual(pm.list_months(XML, 0, now=at(18, 34)), ["2026-12", "2026-11"])


if __name__ == "__main__":
    unittest.main()
