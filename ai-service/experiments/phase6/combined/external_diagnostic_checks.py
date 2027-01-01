"""Explicit checks for the owner-authorized offline diagnostic tooling."""

import numpy as np
import pytest

from external_diagnostic import holm, metrics, pair_accuracy, verify_archive


def test_outcome_confusion_preserves_wrong_canonical_match_and_ask_denominator():
    size = 4
    gold = np.array([0, 1, 4, 4, 5, 5])
    pred = np.array([0, 0, 1, 4, 4, 4])
    chance = np.array([[.7, .2, .1]] * len(gold))
    result = metrics(gold, pred, chance, size)
    assert result["exact_correct"] == 2
    assert result["confusion"] == [[2, 0, 0], [1, 1, 0], [0, 2, 0]]
    assert result["exact_ingredient_recall"] == .5
    assert result["unsupported_false_acceptance"] == .5
    assert result["ask_precision"] is None and result["ask_recall"] == 0
    assert result["native_outcome_log_loss"] == pytest.approx(-np.log([.7,.7,.2,.2,.1,.1]).mean())
    assert metrics(gold, pred, None, size)["native_outcome_log_loss"] is None


def test_paired_test_uses_shared_rows_and_holm_is_monotonic():
    gold = np.array([1, 1, 2, 2, 3, 3])
    candidate = np.array([1, 1, 0, 2, 3, 3])
    hybrid = np.array([0, 1, 2, 0, 3, 3])
    result = pair_accuracy(gold, candidate, hybrid, ["a","a","b","b","c","c"])
    assert (result["wins"], result["losses"], result["analysis_families"]) == (2, 1, 3)
    assert result["absolute_accuracy_delta"] == pytest.approx(1/6)
    comparisons = {"b":{"exact_two_sided_p": .03}, "a":{"exact_two_sided_p": .02}}
    holm(comparisons)
    assert comparisons["a"]["holm_adjusted_p"] == comparisons["b"]["holm_adjusted_p"] == .04


def test_reject_any_archive_outside_owner_diagnostic_scope(tmp_path):
    other = tmp_path/"archived.zip"
    other.write_bytes(b"local fixture")
    with pytest.raises(ValueError, match="owner-authorized"):
        verify_archive(other)
