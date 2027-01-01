import importlib.util
import pathlib
import unittest

_spec = importlib.util.spec_from_file_location(
    "check_assets", pathlib.Path(__file__).parent.parent / "scripts" / "check-assets.py"
)
ca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ca)


def a(name, size):
    return {"name": name, "size": size}


class StatusTest(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(ca.status([], "Cnaes.zip", 10), "missing")

    def test_ok_with_sidecar(self):
        assets = [a("Cnaes.zip", 10), a("Cnaes.zip.sha256", 80)]
        self.assertEqual(ca.status(assets, "Cnaes.zip", 10), "ok")

    def test_ok_with_combined_checksums(self):
        assets = [a("Cnaes.zip", 10), a("checksums.sha256", 999)]
        self.assertEqual(ca.status(assets, "Cnaes.zip", 10), "ok")

    def test_nosum(self):
        self.assertEqual(ca.status([a("Cnaes.zip", 10)], "Cnaes.zip", 10), "nosum")

    def test_size_changed_at_source(self):
        assets = [a("Cnaes.zip", 10), a("Cnaes.zip.sha256", 80)]
        self.assertEqual(ca.status(assets, "Cnaes.zip", 11), "mismatch")

    def test_split_file_parts_add_up(self):
        assets = [a("E0.zip.part-aa", 6), a("E0.zip.part-ab", 4), a("E0.zip.sha256", 1)]
        self.assertEqual(ca.status(assets, "E0.zip", 10), "ok")

    def test_split_file_incomplete(self):
        assets = [a("E0.zip.part-aa", 6), a("E0.zip.sha256", 1)]
        self.assertEqual(ca.status(assets, "E0.zip", 10), "mismatch")

    def test_similar_names_do_not_mix(self):
        # Socios1.zip must not pick up Socios10.zip.part-aa
        assets = [a("Socios10.zip.part-aa", 5)]
        self.assertEqual(ca.status(assets, "Socios1.zip", 5), "missing")


class SummaryTest(unittest.TestCase):
    def test_summary(self):
        matrix = {"include": [a("A.zip", 1), a("B.zip", 2), a("C.zip", 3)]}
        assets = [a("A.zip", 1), a("B.zip", 9), a("checksums.sha256", 5)]
        self.assertEqual(
            ca.summary(assets, matrix),
            {"missing": ["C.zip"], "mismatch": ["B.zip"], "has_checksums": True},
        )


if __name__ == "__main__":
    unittest.main()
