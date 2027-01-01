import importlib.util
import pathlib
import unittest
from datetime import datetime, timezone

_spec = importlib.util.spec_from_file_location(
    "detect_month", pathlib.Path(__file__).parent.parent / "scripts" / "detect-month.py"
)
dm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dm)


def xml(entries):
    """entries: (href, size or None, modified string)"""
    out = ['<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">']
    for href, size, mod in entries:
        length = f"<d:getcontentlength>{size}</d:getcontentlength>" if size is not None else ""
        out.append(
            f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>"
            f"<d:getlastmodified>{mod}</d:getlastmodified>{length}</d:prop></d:propstat></d:response>"
        )
    out.append("</d:multistatus>")
    return "".join(out).encode()


MOD = "Sun, 13 Dec 2026 18:33:54 GMT"
ROOT = dm.parse_propfind(
    xml(
        [
            ("/dav/", None, MOD),
            ("/dav/2026-10/", None, "Tue, 13 Oct 2026 22:09:31 GMT"),
            ("/dav/2026-11/", None, "Mon, 16 Nov 2026 10:10:13 GMT"),
            ("/dav/2026-12/", None, MOD),
            ("/dav/cnpj.tar.gz", 5, MOD),
        ]
    )
)


def files(n):
    return [{"name": f"F{i}.zip", "size": i} for i in range(n)]


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


class ParseTest(unittest.TestCase):
    def test_entries(self):
        self.assertEqual([e["name"] for e in ROOT][1:4], ["2026-10", "2026-11", "2026-12"])
        self.assertTrue(ROOT[1]["is_dir"])
        self.assertFalse(ROOT[4]["is_dir"])
        self.assertEqual(ROOT[4]["size"], 5)

    def test_not_xml_is_a_parse_error(self):
        import xml.etree.ElementTree as ET

        with self.assertRaises(ET.ParseError):
            dm.parse_propfind(b"<html><body>Service unavailable")

    def test_zip_files_sorted_and_zip_only(self):
        e = dm.parse_propfind(xml([("/d/B.zip", 2, MOD), ("/d/A.zip", 1, MOD), ("/d/readme.txt", 9, MOD), ("/d/sub/", None, MOD)]))
        self.assertEqual(dm.zip_files(e), [{"name": "A.zip", "size": 1}, {"name": "B.zip", "size": 2}])


class MonthsTest(unittest.TestCase):
    def test_newest_first_ignoring_files(self):
        self.assertEqual(dm.all_months(ROOT), ["2026-12", "2026-11", "2026-10"])

    def test_fresh_month_is_not_mature(self):
        self.assertEqual(dm.mature_months(ROOT, 6, at(13, 19)), ["2026-11", "2026-10"])

    def test_month_becomes_mature(self):
        self.assertEqual(dm.mature_months(ROOT, 6, at(14, 1)), ["2026-12", "2026-11", "2026-10"])


class ChooseTest(unittest.TestCase):
    def listing(self, counts):
        return lambda m: files(counts[m])

    def test_newest_complete_month(self):
        m, f, w = dm.choose_month(ROOT, self.listing({"2026-12": 37, "2026-11": 37, "2026-10": 37}), 6, at(14, 1))
        self.assertEqual((m, len(f), w), ("2026-12", 37, []))

    def test_month_with_fewer_files_is_skipped(self):
        m, _, w = dm.choose_month(ROOT, self.listing({"2026-12": 30, "2026-11": 37, "2026-10": 37}), 6, at(14, 1))
        self.assertEqual(m, "2026-11")
        self.assertIn("skipped as incomplete", w[0])

    def test_more_files_is_accepted_with_a_warning(self):
        m, f, w = dm.choose_month(ROOT, self.listing({"2026-12": 38, "2026-11": 37, "2026-10": 37}), 6, at(14, 1))
        self.assertEqual((m, len(f)), ("2026-12", 38))
        self.assertIn("file set changed", w[0])

    def test_immature_month_is_not_chosen(self):
        m, _, _ = dm.choose_month(ROOT, self.listing({"2026-12": 37, "2026-11": 37, "2026-10": 37}), 6, at(13, 19))
        self.assertEqual(m, "2026-11")

    def test_nothing_complete_raises(self):
        with self.assertRaises(dm.DetectError):
            dm.choose_month(ROOT, self.listing({"2026-12": 0, "2026-11": 0, "2026-10": 0}), 6, at(14, 1))


class CasaDosDadosTest(unittest.TestCase):
    HTML = '<a href="2026-11-16/">x</a><a href="2026-12-13/">x</a><a href="2026-12-20/">y</a>'

    def test_finds_latest_dir_of_the_month(self):
        self.assertEqual(dm.find_cd_dir(self.HTML, "2026-12"), "2026-12-20")

    def test_missing_month(self):
        self.assertEqual(dm.find_cd_dir(self.HTML, "2027-01"), "")

    def test_month_prefix_must_match_exactly(self):
        self.assertEqual(dm.find_cd_dir('<a href="2026-120-01/">', "2026-12"), "")


class UserAgentTest(unittest.TestCase):
    def test_user_agent_is_not_the_python_default(self):
        # Casa dos Dados rejects "Python-urllib" with HTTP 403
        self.assertNotIn("python", dm.USER_AGENT.lower())
        self.assertIn("cnpj-mirror", dm.USER_AGENT)


class DetectValidationTest(unittest.TestCase):
    def test_bad_manual_month_is_rejected_before_any_request(self):
        def no_network(*a, **k):
            raise AssertionError("a request was made")

        orig = dm.propfind
        dm.propfind = no_network
        try:
            for bad in ["2026-13", "../x", "2026-12;id", "2026-1", "2026-12/../x"]:
                with self.subTest(bad=bad), self.assertRaises(dm.DetectError):
                    dm.detect(bad, 0)
        finally:
            dm.propfind = orig


if __name__ == "__main__":
    unittest.main()
