import importlib.util
import pathlib
import unittest

_spec = importlib.util.spec_from_file_location(
    "merge_checksums", pathlib.Path(__file__).parent.parent / "scripts" / "merge-checksums.py"
)
mc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mc)

MATRIX = {"include": [{"name": "A.zip", "size": 1}, {"name": "B.zip", "size": 2}, {"name": "E0.zip", "size": 3}]}


class MergeTest(unittest.TestCase):
    def test_sidecars_only(self):
        side = {"A.zip": ["aa  A.zip"], "B.zip": ["bb  B.zip"], "E0.zip": ["ee  E0.zip", "e1  E0.zip.part-aa"]}
        lines, missing = mc.merge(MATRIX, side, [])
        self.assertEqual(missing, [])
        self.assertEqual(lines, ["aa  A.zip", "bb  B.zip", "ee  E0.zip", "e1  E0.zip.part-aa"])

    def test_skipped_files_keep_their_existing_lines(self):
        existing = ["aa  A.zip", "bb  B.zip", "ee  E0.zip", "e1  E0.zip.part-aa", "e2  E0.zip.part-ab"]
        lines, missing = mc.merge(MATRIX, {"B.zip": ["b2  B.zip"]}, existing)
        self.assertEqual(missing, [])
        self.assertEqual(lines[0:2], ["aa  A.zip", "b2  B.zip"])   # B replaced
        self.assertIn("e2  E0.zip.part-ab", lines)                # split file kept whole

    def test_reprocessed_split_file_drops_old_parts(self):
        existing = ["ee  E0.zip", "e1  E0.zip.part-aa", "e2  E0.zip.part-ab", "aa  A.zip", "bb  B.zip"]
        side = {"E0.zip": ["en  E0.zip", "n1  E0.zip.part-aa"]}
        lines, _ = mc.merge(MATRIX, side, existing)
        self.assertNotIn("e2  E0.zip.part-ab", lines)
        self.assertIn("n1  E0.zip.part-aa", lines)

    def test_gap_is_reported(self):
        lines, missing = mc.merge(MATRIX, {"A.zip": ["aa  A.zip"]}, [])
        self.assertEqual(missing, ["B.zip", "E0.zip"])

    def test_lines_of_files_outside_the_matrix_are_dropped(self):
        lines, _ = mc.merge({"include": [{"name": "A.zip", "size": 1}]}, {}, ["aa  A.zip", "zz  Old.zip"])
        self.assertEqual(lines, ["aa  A.zip"])


if __name__ == "__main__":
    unittest.main()
