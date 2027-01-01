import importlib.util
import json
import pathlib
import unittest

_spec = importlib.util.spec_from_file_location(
    "update_months", pathlib.Path(__file__).parent.parent / "scripts" / "update-months.py"
)
um = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(um)


def release(tag, assets, draft=False, published="2027-01-01T00:25:41Z"):
    return {"tag": tag, "draft": draft, "published_at": published, "url": f"https://x/{tag}", "assets": [{"name": n, "size": s} for n, s in assets]}


R1 = release("2026-12", [("A.zip", 1_000_000_000), ("E0.zip.part-aa", 1_900_000_000), ("E0.zip.part-ab", 454_000_000), ("checksums.sha256", 3000)])


class SummaryTest(unittest.TestCase):
    def test_parts_count_as_one_file_and_checksums_are_ignored(self):
        self.assertEqual(um.summarize(R1), (2, 3_354_000_000))


class RenderTest(unittest.TestCase):
    def test_row_format(self):
        table = um.render([R1])
        self.assertIn("| 2026-12 | 2027-01-01 | 2 | 3,35 GB | [2026-12](https://x/2026-12) |", table)

    def test_newest_first_and_drafts_and_other_tags_skipped(self):
        rels = [R1, release("2026-11", [("A.zip", 5)]), release("2027-01", [("A.zip", 5)], draft=True), release("v1", [("A.zip", 5)])]
        rows = [ln.split("|")[1].strip() for ln in um.render(rels).splitlines()[2:]]
        self.assertEqual(rows, ["2026-12", "2026-11"])

    def test_empty(self):
        self.assertIn("nenhum ainda", um.render([]))


class PagesTest(unittest.TestCase):
    def test_concatenated_pages(self):
        text = json.dumps([R1]) + "\n" + json.dumps([release("2026-11", [])])
        self.assertEqual([r["tag"] for r in um.load_pages(text)], ["2026-12", "2026-11"])


class ReplaceTest(unittest.TestCase):
    README = "intro\n<!-- months:start -->\nold table\n<!-- months:end -->\noutro\n"

    def test_only_the_block_changes(self):
        out = um.replace_block(self.README, "NEW")
        self.assertEqual(out, "intro\n<!-- months:start -->\nNEW\n<!-- months:end -->\noutro\n")

    def test_idempotent(self):
        once = um.replace_block(self.README, "NEW")
        self.assertEqual(um.replace_block(once, "NEW"), once)

    def test_missing_markers_fail(self):
        with self.assertRaises(SystemExit):
            um.replace_block("no markers", "NEW")


if __name__ == "__main__":
    unittest.main()
