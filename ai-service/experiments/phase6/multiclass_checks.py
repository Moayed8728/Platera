"""Synthetic checks for offline corpus and camera decision boundaries."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from PIL import Image

from multiclass_corpus import (HashIndex, SOURCES, SUPPORTED, assign_groups, decode, fingerprint, hash_bytes, hash_file, label,
                               read_json, source_inventory, write_json)
from multiclass_dataset1_review import seal_review
from multiclass_evaluate import (application_acceptance, paired_result, protected_manifest, read_reviewed_test,
                                 summary, threshold_search)
from multiclass_external_acquire import group_for
from multiclass_external_audit import FROZEN_RECEIPTS, PROPOSAL_SCOPE, against_previous, cohort, within_external
from multiclass_external_coverage import extract_test
from multiclass_external_developer import PURPOSE, released_proposal
from multiclass_external_score import COHORTS, HISTORICAL_CHECKS, checked_approval, summarize, thresholds, truth_for


class CorpusTests(unittest.TestCase):
    def test_coverage_extraction_keeps_only_the_publisher_test_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "images.zip"
            with ZipFile(archive, "w") as file:
                file.writestr("fixture/meta.json", '{"labels":["ginger"],"split":{"test":1}}')
                file.writestr("fixture/data/test/ginger/only.png", b"test")
                file.writestr("fixture/data/train/ginger/never.png", b"train")
            result = extract_test(archive, root / "test", "fixture", "ginger", "E")
            self.assertEqual([p.name for p in (root / "test").iterdir()], ["only.png"])
            self.assertEqual(result["rows"][0]["sha256"], hash_bytes(b"test"))

    def test_external_review_requires_exact_approval_and_both_historic_evidence_records(self):
        specs = ([(name, "supported") for name in sorted(SUPPORTED) for _ in range(60)]
                 + [(group, group) for group in COHORTS[1:] for _ in range(100)])
        rows = [{"id": str(i), "sha256": str(i), "source": "fixture", "label": name, "category": group}
                for i, (name, group) in enumerate(specs)]
        proposal = {"status": "REVIEW_REQUIRED", "scope": PROPOSAL_SCOPE, "counts": {"fixture": len(rows)},
                    "rows": rows, "candidateReceipts": {k: {"receiptSha256": v} for k, v in FROZEN_RECEIPTS.items()}}
        approval = dict.fromkeys(("labelsReviewed", "exclusionsReviewed", "provenanceReviewed",
                                  "methodologyApproved", "oneRunAuthorized"), True)
        approval.update(reviewer="Omar Elnamla", approvedProposalSha256="fixture", approvalRecord="synthetic test")
        with self.assertRaisesRegex(ValueError, "both historical"):
            checked_approval(proposal, approval, "fixture")
        approval["historicalOverlapEvidence"] = dict.fromkeys(HISTORICAL_CHECKS, "synthetic test")
        with self.assertRaisesRegex(ValueError, "lead authorization"):
            checked_approval(proposal, approval, "fixture")
        approval["projectLeadAuthorization"] = {"name": "Moayed Mohamed", "approvedProposalSha256": "fixture",
                                                "authorizationRecord": "synthetic test"}
        with self.assertRaisesRegex(ValueError, "Independent review"):
            checked_approval(proposal, approval | {"reviewer": "Moayed Mohamed"}, "fixture")
        with self.assertRaisesRegex(ValueError, "exact external proposal"):
            checked_approval(proposal, approval, "other")
        self.assertEqual(checked_approval(proposal, approval, "fixture"), rows)
        proposal.update(rows=rows[1:], counts={"fixture": len(rows)-1})
        with self.assertRaisesRegex(ValueError, "Phase 6 photo minimum"):
            checked_approval(proposal, approval, "fixture")
        proposal.update(rows=rows[:-1], counts={"fixture": len(rows)-1})
        with self.assertRaisesRegex(ValueError, "Phase 6 photo minimum"):
            checked_approval(proposal, approval, "fixture")

    def test_external_metrics_distinguish_rejection_cohorts_and_photos_the_model_never_accepted(self):
        classes = ["tomato", "potato", "cabbage"]
        labels = ["tomato", "potato", "cabbage", "rainbow-pear", "dinner", "shoe"]
        groups = np.array(["supported", *COHORTS])
        rows = [{"id": name, "label": name, "category": group} for name, group in zip(labels, groups, strict=True)]
        targets = truth_for(rows, classes)
        logits = np.array([[5., 0., 0.], [0., 5., 0.], [0., 0., 5.], [0., 5., 0.], [0., 5., 0.], [5., 0., 0.]])
        accepted = np.array([True, False, False, True, False, False])
        measures = summarize(np.ones(6, dtype=bool), (logits, logits.argmax(axis=1), accepted, np.ones(6)),
                             groups, np.repeat("fixture", 6), targets, classes, {})
        self.assertEqual(measures["sixClassRecognition"]["rate"], 1)
        self.assertEqual(measures["supportedCoverage"]["rate"], .5)
        self.assertEqual(measures["falseAcceptanceByCohort"]["unseen-produce"]["rate"], 1)
        self.assertEqual(measures["falseAcceptanceByCohort"]["unfamiliar-food"]["rate"], 0)
        self.assertEqual(list(thresholds(measures).values()), [False, False, True, None])

    def test_developer_study_requires_its_release_and_rejects_an_independent_ready_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            specs = [(name, "supported") for name in SUPPORTED] + [(group, group) for group in COHORTS[1:]]
            rows = [{"id": str(i), "sha256": str(i), "source": "fixture", "category": group, "label": name}
                    for i, (name, group) in enumerate(specs)]
            counts = {"fixture": len(rows)}
            proposal = {"status": "REVIEW_REQUIRED", "scope": PROPOSAL_SCOPE, "counts": counts, "rows": rows}
            write_json(path, proposal)
            digest = hash_file(path)
            authorization = {"projectLead": "Moayed Mohamed", "purpose": PURPOSE, "manifestSha256": digest,
                             "independentAcceptanceEligible": False, "authorizationSource": "synthetic fixture"}
            with patch("multiclass_external_developer.PROPOSAL_SHA", digest), patch(
                    "multiclass_external_developer.EXPECTED_COUNTS", counts):
                self.assertEqual(released_proposal(path, authorization, digest), proposal)
                with self.assertRaisesRegex(ValueError, "developer-run authorization"):
                    released_proposal(path, authorization | {"independentAcceptanceEligible": True}, digest)
            write_json(path, proposal | {"status": "READY"})
            digest = hash_file(path)
            with patch("multiclass_external_developer.PROPOSAL_SHA", digest):
                with self.assertRaisesRegex(ValueError, "provisional roster"):
                    released_proposal(path, authorization | {"manifestSha256": digest}, digest)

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

    def test_synthetic_preflight_flags_a_known_development_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            rng = np.random.default_rng(12)
            first, second = root / "fixture-one", root / "fixture-two"
            for folder in (first, second):
                (folder / "Carrot").mkdir(parents=True)
                image = Image.fromarray(rng.integers(0, 256, (30, 30, 3), dtype=np.uint8))
                image.save(folder / "Carrot/current.png")
            overlapping = first / "Carrot/copied.png"
            Image.fromarray(rng.integers(0, 256, (30, 30, 3), dtype=np.uint8)).save(overlapping)
            data = overlapping.read_bytes()
            manifest = root / "manifest.json"
            write_json(manifest, {"rows": [fingerprint(decode(data)) | {"sha256": hash_bytes(data)}]})
            write_json(root / "quarantine.json", [])
            output = root / "review.json"
            protected_manifest(SimpleNamespace(
                dataset_1=first, dataset_2=second, development_manifest=manifest, out=output
            ))
            evidence = read_json(output)
            self.assertEqual(evidence["status"], "REVIEW_REQUIRED")
            self.assertEqual(evidence["developmentOverlap"], {"dataset-1": 1})
            self.assertEqual(evidence["counts"], {"dataset-1": 1, "dataset-2": 1})


class CameraTests(unittest.TestCase):
    def test_external_cohorts_keep_unsupported_and_unfamiliar_distinct(self):
        taxonomy = {"carrot", "banana"}
        self.assertEqual(cohort({"source": "A", "label": "carrot"}, taxonomy), "supported")
        self.assertEqual(cohort({"source": "B", "label": "banana"}, taxonomy), "trained-unsupported-produce")
        self.assertEqual(cohort({"source": "A", "label": "papaya"}, taxonomy), "unseen-produce")
        self.assertEqual(cohort({"source": "C", "rawLabel": "food"}, taxonomy), "unfamiliar-food")
        self.assertEqual(cohort({"source": "C", "rawLabel": "non-food"}, taxonomy), "non-food")

    def test_external_audit_excludes_exact_and_quarantines_visual_overlap(self):
        a = {"sha256": "equal", "pixel": "pixel-1", "dhash": 120, "mirror": 120, "colour": [1, 2, 3],
             "source": "A", "width": 70, "height": 70, "label": "carrot", "category": "supported", "id": "1"}
        b = a | {"sha256": "other", "pixel": "pixel-2", "id": "2", "source": "B"}
        c = a | {"sha256": "unique", "pixel": "pixel-3", "dhash": (1 << 64) - 1, "mirror": (1 << 64) - 1, "id": "3"}
        against_previous((a, b, c), [{"sha256": "equal", "dhash": 120, "origins": ["previous"]}])
        within_external((a, b, c))
        self.assertEqual(a["disposition"], "confirmed-prior-byte")
        self.assertEqual(b["disposition"], "quarantine-prior-perceptual")
        self.assertNotIn("disposition", c)

    def test_grouped_c_sampling_skips_training_and_keeps_augmentation_family(self):
        self.assertIsNone(group_for("food_data/train/food_images/8_aug_1.jpg"))
        self.assertEqual(group_for("food_data/test/food_images/8_aug_1.jpg"),
                         group_for("food_data/test/food_images/8_aug_4.jpg"))
        self.assertNotEqual(group_for("food_data/test/food_images/8_aug_1.jpg"),
                            group_for("food_data/test/negative_non_food/8_aug_1.jpg"))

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

    def test_single_dataset_requires_review_for_exact_proposal(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            proposal, approval, approved = (folder / name for name in ("proposal.json", "approval.json", "ready.json"))
            write_json(proposal, {"status": "REVIEW_REQUIRED", "developmentManifestSha256": "synthetic-corpus",
                                  "counts": {"dataset-1": 1},
                                  "rows": [{"source": "dataset-1", "file": "carrot/synthetic.png", "sha256": "fixture"}]})
            with self.assertRaisesRegex(ValueError, "leakage-cleared"):
                read_reviewed_test(proposal, hash_file(proposal), "synthetic-corpus", dataset1_only=True)
            unreviewed = folder / "unreviewed.json"
            write_json(unreviewed, read_json(proposal) | {"status": "READY"})
            with self.assertRaisesRegex(ValueError, "recorded review"):
                read_reviewed_test(unreviewed, hash_file(unreviewed), "synthetic-corpus", dataset1_only=True)
            write_json(approval, {"reviewer": "Omar Elnamla", "approvedProposalSha256": "wrong",
                                  "approvalRecord": "synthetic fixture only"})
            with self.assertRaisesRegex(ValueError, "proposal checksum"):
                seal_review(SimpleNamespace(proposal=proposal, approval=approval, out=approved))
            write_json(approval, {"reviewer": "Omar Elnamla", "approvedProposalSha256": hash_file(proposal),
                                  "approvalRecord": "synthetic fixture only"})
            seal_review(SimpleNamespace(proposal=proposal, approval=approval, out=approved))
            result = read_reviewed_test(approved, hash_file(approved), "synthetic-corpus", dataset1_only=True)
            self.assertEqual(result["counts"], {"dataset-1": 1})
            self.assertEqual(read_json(proposal)["status"], "REVIEW_REQUIRED")

    def test_baseline_pair_comparison_excludes_unsupported_photos(self):
        candidate = np.array([True, False, False, True])
        comparator = np.array([False, True, True, False])
        known = np.array([True, False, True, False])
        result = paired_result(candidate, comparator, known)
        self.assertEqual((result["wins"], result["losses"], result["n"]), (1, 1, 2))
        self.assertFalse(result["significantImprovement"])


if __name__ == "__main__":
    unittest.main()
