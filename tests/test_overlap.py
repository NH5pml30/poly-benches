import unittest
from collections import Counter
from itertools import product
from pathlib import Path

from benchgen import catalog
from suites.overlap.workload import KINDS, intersects


class OverlapTest(unittest.TestCase):
    def test_inclusive_boundaries_and_disjoint_shapes_in_both_orders(self):
        square = ("rect", (0, 0, 4, 4))
        for a, b, expected in (
            (square, ("disk", (7, 8, 5)), True),     # tangent at a corner
            (square, ("disk", (7, 8, 4)), False),    # near corner but disjoint
            (square, ("disk", (2, 2, 1)), True),     # center inside square
            (square, ("rect", (4, 1, 7, 3)), True),  # shared edge
            (square, ("rect", (5, 1, 7, 3)), False),
            (square, ("point", (4, 4)), True),
            (square, ("point", (5, 4)), False),
            (("disk", (0, 0, 2)), ("disk", (5, 0, 3)), True),
            (("disk", (0, 0, 2)), ("disk", (6, 0, 3)), False),
            (("disk", (0, 0, 5)), ("point", (3, 4)), True),
            (("disk", (0, 0, 5)), ("point", (4, 4)), False),
            (("point", (-1, 0)), ("point", (-1, 0)), True),
            (("point", (-1, 0)), ("point", (0, -1)), False),
            (("hsegment", (0, 4, 4)), square, True),
            (("hsegment", (5, 8, 4)), square, False),
            (("hsegment", (0, 4, 4)), ("vsegment", (4, 4, 8)), True),
            (("hsegment", (0, 4, 4)), ("vsegment", (4, 5, 8)), False),
            (("hsegment", (0, 4, 4)), ("hsegment", (4, 7, 4)), True),
            (("vsegment", (4, 4, 8)), ("vsegment", (4, 9, 12)), False),
            (("vsegment", (5, -1, 1)), ("disk", (0, 0, 5)), True),
            (("vsegment", (5, 1, 3)), ("disk", (0, 0, 5)), False),
            (("vsegment", (5, -1, 1)), ("point", (5, 1)), True),
        ):
            with self.subTest(a=a, b=b):
                self.assertEqual(intersects(a, b), expected)
                self.assertEqual(intersects(b, a), expected)

    def test_fixed_batch_balances_up_to_64_ordered_type_combinations(self):
        cases = catalog.load(Path(__file__).resolve().parents[1])
        overlap = [case for case in cases.values() if case.suite == "overlap"]
        self.assertEqual({case.axes["batch_size"] for case in overlap}, {256})
        self.assertEqual(len(overlap), 16)
        batch_size = 256
        for arity, alternatives in product(range(2, 6), repeat=2):
            with self.subTest(arity=arity, alternatives=alternatives):
                case = cases[f"overlap-{arity}x{alternatives}"]
                tags = [line.split()[0] for line in case.stdin.splitlines()]
                self.assertEqual(len(tags), batch_size * arity)
                composition = Counter(zip(*(iter(tags),) * arity, strict=True))
                kinds = {kind.tag for kind in KINDS[:alternatives]}
                self.assertEqual(len(composition), min(64, alternatives**arity))
                self.assertLessEqual(max(composition.values()) - min(composition.values()), 1)
                for index in range(arity):
                    counts = Counter(signature[index] for signature in composition)
                    self.assertEqual(set(counts), kinds)
                    self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)
                scores = case.expected.splitlines()
                self.assertEqual(len(scores), batch_size + 1)
                self.assertEqual(scores[-1], f"total {case.checksum_per_iter}")
                self.assertIn("0", scores[:-1])
                self.assertTrue(any(int(score) > 0 for score in scores[:-1]))


if __name__ == "__main__":
    unittest.main()
