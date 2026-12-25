"""Regression checks for the single fixed CNN photo-calibration operation."""
import unittest

from calibrate_ood_gate_v3 import calibrate_floor


class CalibrationRuleChecks(unittest.TestCase):
    def test_caps_tied_unknown_scores(self):
        scores = [0.999] * 10 + [0.998] * 90
        floor = calibrate_floor(scores)
        self.assertEqual(sum(score >= floor for score in scores), 0)

    def test_uses_group_count_and_has_no_known_label_input(self):
        scores = [index / 1333 for index in range(1333)]
        floor = calibrate_floor(scores)
        self.assertLessEqual(sum(score >= floor for score in scores), 66)
        self.assertGreaterEqual(floor, 0.995)

    def test_probability_one_ties_can_force_abstention(self):
        floor = calibrate_floor([1.0] * 100)
        self.assertGreater(floor, 1.0)

    def test_rejects_invalid_inputs(self):
        for scores in ([], [float("nan")], [1.1], [-2.0]):
            with self.subTest(scores=scores), self.assertRaises(ValueError):
                calibrate_floor(scores)
        with self.assertRaises(ValueError):
            calibrate_floor([0.5], 1.0)


if __name__ == "__main__":
    unittest.main()
