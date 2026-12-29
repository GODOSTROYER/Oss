"""Synthetic tests for the 05b verifier. No Vortex build or measurements needed."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from verify_pairs import distinct_fields, fixtures, labels, validate


class CheckPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(fixtures())
        names = labels(cls.cases)
        cls.data = {"rows": [], "summary": {}}
        for i in range(6):
            sides = ("after", "base") if i % 2 else ("base", "after")
            regular = {"base": 1 if i < 3 else 16, "after": i + 1}
            staged = {"base": i + 1, "after": 2 * (i + 1)}
            cls.data["rows"].append({
                side: {k: (staged if k.endswith("_staged") else regular)[side] for k in names}
                for side in sides
            })
        for k in names:
            cls.data["summary"][k] = (
                dict(base=3.5, after=7, ratio=2, min=2, max=2, higher=6)
                if k.endswith("_staged") else
                dict(base=8.5, after=3.5, ratio=0.6875, min=0.25, max=3, higher=2)
            )

    def test_exact_deferrals(self):
        # List individual expected decisions without reusing the classifier.
        names = [
            "for_16x", "for_16x_valid", "for_16x_dense", "for_16x_both_nulls",
            "zigzag_16x", "alp_16x", "alp_patched_16x",
            "for_plus1", "zigzag_plus1", "alp_plus1", "alp_patched_plus1",
        ]
        expected = {"for_2x"} | {p + k for k in names for p in ("", "small_")}
        counts = Counter(r["ordinary_expected"] for r in self.cases)
        self.assertEqual(counts, {"defer": 23, "unchanged": 29})
        self.assertEqual({r["name"] for r in self.cases if r["ordinary_expected"] == "defer"}, expected)
        packed = [r for r in self.cases if r["name"].endswith("_nn")]
        self.assertEqual(len(packed), 18)
        self.assertTrue(all(r["ordinary_expected"] == "unchanged" for r in packed))
        self.assertTrue(all(r["staged_block_eligible"] for r in packed))

    def test_repeated_keys_and_nulls(self):
        by_name = {r["name"]: r for r in self.cases}
        for prefix, distinct in [("", 20668), ("small_", 37)]:
            for shape in ("equal", "plus1"):
                self.assertEqual(by_name[prefix + "for_" + shape]["distinct_codes"], distinct)
        self.assertEqual(by_name["for_16x_both_nulls"]["value_null_hits"], 14)
        self.assertEqual(by_name["small_alp_patched_plus1"]["alp_outlier_hits"], 4)
        self.assertEqual(by_name["small_for_16x_valid"]["null_codes"], 0)

    def test_staged_and_ordinary_are_independent(self):
        checked = validate(self.data, deepcopy(self.cases), 6)
        self.assertEqual(len(checked), 52)
        self.assertEqual(checked[-1]["ordinary_ratio"], 0.6875)
        self.assertEqual(checked[-1]["staged_higher"], 6)

    def test_reject_mutations(self):
        for name, mutate in {
            "lost staged": lambda d: d["rows"][0]["base"].pop("for_16x_staged"),
            "missing both sides": lambda d: [v.pop("small_for_equal") for r in d["rows"] for v in r.values()],
            "wrong order": lambda d: d["rows"].reverse(),
            "short": lambda d: d["rows"].pop(),
            "NaN": lambda d: d["rows"][0]["base"].update(for_16x=float("nan")),
            "boolean time": lambda d: d["rows"][0]["base"].update(for_16x=True),
            "zero": lambda d: d["rows"][0]["base"].update(for_16x=0),
            "ratio of medians": lambda d: d["summary"]["for_16x"].update(ratio=3.5 / 8.5),
            "staged count": lambda d: d["summary"]["small_for_equal_nn_staged"].update(higher=5),
            "boolean summary": lambda d: d["summary"]["for_16x_staged"].update(min=True),
        }.items():
            with self.subTest(name=name):
                data = deepcopy(self.data)
                mutate(data)
                with self.assertRaises(ValueError):
                    validate(data, deepcopy(self.cases), 6)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            json.loads('{"summary":{"a":4,"a":3}}', object_pairs_hook=distinct_fields)


if __name__ == "__main__":
    unittest.main()
