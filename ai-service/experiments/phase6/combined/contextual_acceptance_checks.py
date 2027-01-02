"""Focused invariants for offline acceptance optimization."""

import numpy as np

from combined_features import Lexicon
from contextual_acceptance import TitleAgreement, accepted, calibrated, choose_threshold, fit_score, risks
from contextual_acceptance_study import controls, fold


def test_whole_title_proof_consumes_packaging_and_preserves_product_forms():
    lex = Lexicon({"concepts": [
        {"id": "sesame", "canonical_name": "sesame seeds", "aliases": {"ms": ["biji bijan"]},
         "status": "supported"},
        {"id": "sesame-oil", "canonical_name": "sesame oil", "aliases": {"ms": ["minyak bijan"]},
         "status": "supported"},
    ]})
    agreement = TitleAgreement(lex)
    fraction, proof = agreement.measure("plain sesame seeds in a reusable pouch", 0)
    assert 0 < fraction < 1 and proof
    assert agreement.measure("biji bijan dibungkus vakum", 0)[1]
    assert agreement.measure("sesame seeds oil extract in a bottle", 0)[1] is False
    assert agreement.measure("sesame seeds frozen cookie dough", 0)[1] is False
    assert agreement.measure("minyak bijan dressing", 1)[1] is False


def test_rescue_and_regate_leave_ask_and_hard_veto_unchanged():
    size = 5
    base = np.array([size, size + 1, size, 1, size])
    ids = np.array([3, 1, 0, 1, 4])
    allowed = np.array([True, False, False, True, True])
    score = np.array([.8, 1., 1., .3, .4])
    assert accepted(base, ids, allowed, score, .7, size, "rescue").tolist() == [3, 6, 5, 1, 5]
    assert accepted(base, ids, allowed, score, .7, size, "regate").tolist() == [3, 6, 5, 5, 5]


def test_risk_counts_each_negative_group_once_and_rejects_unsafe_cutoff():
    size = 5
    gold = np.array([0, 1, size, size, size, size])
    ids = np.array([0, 2, 3, 4, 3, 4])
    baseline = np.full(len(ids), size)
    groups = np.array(["known", "wrong", "A", "A", "B", "B"])
    allowed = np.ones(len(ids), dtype=bool)
    score = np.array([.95, .9, .8, .8, .6, .2])
    threshold = choose_threshold(score, baseline, ids, allowed, gold, groups, size, "regate")
    assert threshold == .95
    result = accepted(baseline, ids, allowed, score, .7, size, "regate")
    assert risks(result, gold, groups, size)["false_groups"] == 1
    assert risks(result, gold, groups, size)["false_rows"] == 2


def test_class_aware_fit_is_portable_and_pools_sparse_parents():
    rng = np.random.default_rng(2352)
    values = rng.normal(size=(48, 9))
    exact = values[:, 0] > 0
    parents = np.array(["produce"] * 28 + ["dairy"] * 16 + ["rare"] * 4)
    fit = np.arange(48) < 46
    frozen = fit_score(values, parents, exact, fit, True)
    assert frozen["parents"] == ["dairy", "produce"]
    score = calibrated(frozen, values, parents)
    assert np.isfinite(score).all()
    assert score[exact].mean() > score[~exact].mean()


def test_fresh_controls_keep_ingredient_cards_and_hard_negatives_grouped():
    cal, evaluation = (controls(part) for part in ("calibration", "evaluation"))
    assert {r["group"] for r in cal}.isdisjoint(r["group"] for r in evaluation)
    for rows in (cal, evaluation):
        known = {r["group"] for r in rows if r["decision"] == "MATCH"}
        assert len(known) >= 100
        assert sum(r["decision"] == "NO_MATCH" for r in rows) == 2 * len(known)
    assert {fold(r["group"]) for r in cal} == {"fit", "select"}
