"""Bounded synthetic tests. These neither load E5 nor open protected data."""

from collections import Counter
from dataclasses import replace
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest

import numpy as np
import torch

from resource_guard import GIB, ResourceStop, Sample, csv_cpu_temperature, safety
from semantic_data import authored_rows, indexed_filter, usda_label
from semantic_ranker import Ranker, calibrate, decide, features, negatives, ranking_loss
from semantic_train import compare, fit_one
from semantic_multilingual import multilingual_rows
from semantic_hybrid import alternatives, check


class RecoveryChecks(unittest.TestCase):
    def test_hybrid_distinguishes_product_role_and_explicit_ingredient_alternatives(self):
        catalog = [{"id": "garlic", "name": "garlic", "aliases": ["bawang putih"]},
                   {"id": "breast", "name": "chicken breast", "aliases": ["dada ayam"]},
                   {"id": "thigh", "name": "chicken thigh", "aliases": ["paha ayam"]},
                   {"id": "stock", "name": "chicken stock", "aliases": ["stok ayam"]}]
        phrases = alternatives(catalog)
        self.assertEqual(check("garlic scented shampoo", phrases), "NO_MATCH")
        self.assertIsNone(check("garlic for chips", phrases))
        self.assertEqual(check("dada ayam atau paha ayam", phrases), "ASK")
        self.assertEqual(check("stok ayam cecair atau kiub", phrases), "ASK")
        self.assertIsNone(check("dada ayam untuk goreng", phrases))

    def test_acpi_fallback_preserves_missing_package_and_stops_on_platform_throttling(self):
        sample = Sample(None, 10., 10*GIB, 51, 0, 0, 4096, (),
                        ({"name": "zone", "celsius": 49., "passiveLimit": 100, "throttleReasons": 0},))
        self.assertIsNone(sample.cpu_c)
        self.assertEqual(safety(sample, platform_mode=True, gpu_work=True, entering=True), (False, False))
        throttled = replace(sample, platform_zones=({"name": "zone", "celsius": 61.,
                                                    "passiveLimit": 95, "throttleReasons": 1},))
        self.assertTrue(safety(throttled, platform_mode=True, gpu_work=True, entering=False)[0])
        occupied = replace(sample, other_compute=(88312,))
        self.assertTrue(safety(occupied, platform_mode=True, gpu_work=True, entering=True)[0])

    def test_wordnet_culinary_crosswalk_excludes_unmapped_senses_and_groups_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"terms.tab"
            path.write_text("07714990-n\tzsm:lemma\tbrokoli\n07714990-n\tzsm:lemma\tbrokoli salah\n"
                            "13385216-n\tzsm:lemma\tkubis\n", encoding="utf-8")
            rows = list(multilingual_rows(path))
        terms = [row for row in rows if row["origin"] == "WORDNET_BAHASA"]
        self.assertEqual([row["text"] for row in terms], ["brokoli"])
        groups = {}
        for row in rows:
            self.assertEqual(groups.setdefault(row["group"], row["split"]), row["split"])
        self.assertTrue(any(row["split"] == "benchmark" and row["language"] == "mixed" for row in rows))

    def test_source_labels_do_not_infer_a_match_from_a_product_mention(self):
        self.assertEqual(usda_label("Garlic, raw"), "garlic")
        self.assertEqual(usda_label("Garlic bread, frozen"), "NO_MATCH")
        self.assertEqual(usda_label("Milk chocolate, bar"), "NO_MATCH")
        self.assertIsNone(usda_label("Tomatoes, raw, with sauce"))

    def test_filter_removes_cross_split_near_duplicates_and_label_conflicts(self):
        row = {"label": "garlic", "split": "train", "identity": "retail garlic pack whole bulb"}
        data = [row, row | {"split": "benchmark", "identity": "retail garlic pack whole bulbs"},
                row | {"identity": "rice ground", "label": "white-rice"}, row | {"identity": "rice ground", "label": None}]
        audit = Counter()
        self.assertEqual([r["identity"] for r in indexed_filter(data, audit)], [row["identity"]])
        self.assertEqual(audit, {"nearCrossSplitExcluded": 1, "exactConflicts": 1})
        controlled = list(authored_rows())
        self.assertEqual({x["split"] for x in controlled if x["label"] == "?"}, {"train", "select", "calibrate", "benchmark"})
        self.assertEqual({x["language"] for x in controlled}, {"en", "ms", "mixed"})

    def test_slot_level_listwise_targets_and_train_only_mining(self):
        catalog = [{"id": "a", "name": "rice", "aliases": [], "family": "grain"},
                   {"id": "b", "name": "flour", "aliases": ["tepung"], "family": "grain"}]
        pair, context, retrieval = features(["fresh rice", "glue"], catalog, np.eye(2, dtype="float32"),
                                            np.array([[1, 0], [0, 1], [0, 1]], dtype="float32"))
        gold = np.array([0, 2])
        mined = negatives(retrieval, gold, catalog)
        self.assertEqual(mined.tolist(), [[False, True], [True, True]])
        for name in ("ann-48", "dnn-64"):
            model = Ranker(pair.shape[-1], context.shape[-1], name)
            output = model(torch.from_numpy(pair), torch.from_numpy(context))
            self.assertEqual(output.shape, (2, 4))
            loss = ranking_loss(output, torch.from_numpy(gold), torch.from_numpy(mined), torch.ones(4))
            self.assertTrue(torch.isfinite(loss))
            loss.backward()

    def test_calibration_respects_unsupported_cap_and_keeps_ask_separate(self):
        scores = np.array([[.9, .05, .04, .01], [.55, .1, .3, .05], [.1, .1, .2, .6]])
        truth = np.array([0, 2, 3])
        cut, margin = calibrate(scores, truth, 2)
        np.testing.assert_array_equal(decide(scores, 2, cut, margin), truth)

    def test_held_development_comparison_exports_calibration_and_exact_decisions(self):
        catalog = [{"id": "rice", "name": "rice", "aliases": [], "family": "grain"},
                   {"id": "tofu", "name": "tofu", "aliases": [], "family": "soy"}]
        rows = [{"label": label, "text": text, "language": "en", "origin": "fixture", "kind": "fixture"}
                for label, text in (("rice", "rice"), (None, "nail"), ("?", "either")) * 2]
        score = np.array([[.95,.01,.02,.02], [.10,.05,.75,.10], [.15,.10,.10,.65]] * 2)
        results = compare({"catalog": catalog, "rows": rows}, {}, {"ann-48": score}, {},
                          {"calibrate": np.arange(3), "benchmark": np.arange(3, 6)})
        candidate = results["methods"]["ann-48"]
        self.assertEqual(candidate["benchmark"]["correct"], 3)
        self.assertEqual(candidate["benchmark"]["unsupportedAccepted"], 0)
        self.assertEqual(candidate["retrieval"]["top1"], 1.)
        self.assertEqual(sum(row["count"] for row in candidate["reliability10Bins"]), 3)

    def test_synthetic_resume_preserves_the_first_completed_epoch(self):
        torch.set_num_threads(1)
        with tempfile.TemporaryDirectory() as folder:
            rng = np.random.default_rng(19)
            arrays = (rng.standard_normal((12, 3, 4), dtype=np.float32),
                      rng.standard_normal((12, 2), dtype=np.float32))
            labels = np.tile([0, 3, 4], 4)
            masks = np.ones((12, 3), dtype=bool)
            masks[::3, 0] = False
            splits = (np.arange(9), np.arange(9, 12))
            lock = SimpleNamespace(check=lambda: None)
            args = SimpleNamespace(out=Path(folder), epochs=1, patience=4, batch=3, accumulate=2, seed=14, device="cpu")
            _, first, _ = fit_one("ann-48", arrays, labels, masks, splits, args, lock)
            args.epochs = 2
            _, resumed, _ = fit_one("ann-48", arrays, labels, masks, splits, args, lock)
            self.assertEqual(resumed[0], first[0])
            self.assertEqual([row["epoch"] for row in resumed], [1, 2])

    def test_cpu_sensor_preflight_rejects_unknown_or_stale_sensor(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sensors.csv"
            path.write_text("Date;CPU (Tctl/Tdie) [°C];Other\n1;61,5;3\n", encoding="utf-8")
            self.assertEqual(csv_cpu_temperature(path, "CPU (Tctl/Tdie) [°C]"), 61.5)
            with self.assertRaisesRegex(ResourceStop, "verified CPU"):
                csv_cpu_temperature(path, "Motherboard")
            then = time.time() - 180
            os.utime(path, (then, then))
            with self.assertRaisesRegex(ResourceStop, "stale"):
                csv_cpu_temperature(path, "CPU (Tctl/Tdie) [°C]")


if __name__ == "__main__":
    unittest.main()
