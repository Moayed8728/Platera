"""Synthetic checks for offline corpus and camera decision boundaries."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from multiclass_corpus import HashIndex, assign_groups, label, source_inventory, SOURCES
from multiclass_evaluate import application_acceptance, summary, threshold_search


class CorpusTests(unittest.TestCase):
    def test_aliases_keep_distinct_label_families(self):
        self.assertEqual(label("Brinjal"), "eggplant")
        self.assertEqual(label("Chilli Peper"), label("chilli"))
        self.assertEqual(label("Raddish"), "radish")
        self.assertNotEqual(label("Corn"), label("Sweetcorn"))
        self.assertNotEqual(label("Paprika"), label("Capsicum"))
        self.assertNotEqual(label("Jalepeno"), label("Chilli Peper"))

    def test_hash_lookup_matches_three_flipped_bits(self):
        table = HashIndex()
        table.add(0, 2)
        table.add((1 << 64) - 1, 3)
        self.assertEqual(table.matches(1 | (1 << 20) | (1 << 33)), {2})
        self.assertEqual(table.matches(1 | (1 << 20) | (1 << 33) | (1 << 48)), set())

    def test_groups_are_stratified_without_splitting_small_categories(self):
        rows = [{"label": "rare", "source": "mendeley"} for _ in range(8)]
        groups = {0: [0, 1, 2, 3, 4], 5: [5], 6: [6], 7: [7]}
        partitions = assign_groups(groups, rows, 260630)
        self.assertEqual(set(partitions), set(groups))
        self.assertEqual(set(partitions.values()), {"train", "validation", "calibration"})
        self.assertEqual(partitions[0], "train")
        self.assertEqual(partitions, assign_groups(groups, rows, 260630))

    def test_source_inventory_never_lists_new_source_test_folders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for prefix, splits in SOURCES.values():
                for split in (*splits, "protected"):
                    directory = root / prefix / split / "Carrot"
                    directory.mkdir(parents=True)
                    (directory / "synthetic.gif").touch()
            results = list(source_inventory(root))
            self.assertEqual(len(results), 6)
            self.assertNotIn("protected", {r["originalPartition"] for _, r in results})


class CameraTests(unittest.TestCase):
    def test_expanded_taxonomy_does_not_mutate_application_support(self):
        classes = ["apple", "eggplant", "potato"]
        choices = np.array([0, 1, 2])
        seen = application_acceptance(choices, np.array([.99, .91, .55]), classes, .8)
        self.assertEqual(seen.tolist(), [False, True, False])

    def test_application_measurements_keep_denominators_distinct(self):
        classes = ["apple", "eggplant", "potato"]
        targets = np.array([1, 2, 0, -1])
        predicted = np.array([1, 1, 0, 2])
        accepted = np.array([True, True, False, True])
        measured, correct = summary(targets, predicted, accepted, classes)
        self.assertEqual(measured["acceptedAccuracy"]["rate"], .5)
        self.assertEqual(measured["coverage"]["rate"], 1.)
        self.assertEqual(measured["trainedUnsupportedFalseAcceptance"]["rate"], 0.)
        self.assertEqual(measured["unfamiliarFalseAcceptance"]["rate"], 1.)
        self.assertEqual(correct.tolist(), [True, False, True, False])

    def test_calibration_chooses_coverage_without_admitting_unfamiliar_images(self):
        classes = ["apple", "eggplant", "potato"]
        targets = np.array([1, 2, 0, -1])
        predicted = np.array([1, 2, 1, 2])
        signal = np.array([.96, .92, .45, .5])
        rank, threshold = threshold_search(targets, predicted, signal, classes)
        self.assertTrue(rank[0])
        self.assertEqual(threshold, .92)

    def test_failed_calibration_does_not_relax_criteria(self):
        rank, _ = threshold_search(np.array([1, -1]), np.array([1, 1]),
                                   np.array([.9, .99]), ["apple", "eggplant"])
        self.assertFalse(rank[0])


if __name__ == "__main__":
    unittest.main()
