"""The published summary holds no held-out name and applies the signed rules. All results here are simulated."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import final_test_gate as gate  # noqa: E402
import phase5_results as results  # noqa: E402

PROTOCOL = gate.load(gate.PROTOCOL)
SECRET = "SIMULATED-HELD-OUT-NAME"


def raw_matching(correct):
    def method(count):
        return {"test": {"mention": {"mentions": 43, "correct": count, "accuracy": count / 43, "wilson95": [count / 43 - .1, count / 43 + .1]},
                         "pair": {"pairs": 225, "accuracy": .9, "precision": .8, "recall": .7, "f1": .75, "falseNames": [SECRET],
                                  "confusion": {"tp": 1, "fp": 2, "fn": 3, "tn": 4}},
                         "errorRates": {}, "mentionSlices": {}, "breakdown": {}, "latencyPerPair": {"p50_us": 1.0},
                         "failures": {"wrongMentions": [{"mention": SECRET}]}},
                "testProposals": {"byKind": {}, "wrong": [SECRET]}}
    return {"protocol": PROTOCOL["protocol"], "testScored": True, "splitSha256": PROTOCOL["matching"]["splitSha256"],
            "methods": {name: method(correct if name in ("ann", "dnn") else 20) for name in PROTOCOL["matching"]["methods"]}}


def raw_image(accepted, scenes=200):
    scored = {"accuracy": .9, "macroF1": .9}
    return {"protocolSha256": gate.digest(PROTOCOL, "image"), "testScored": True, "oodScored": True, "modelVersion": "simulated",
            "knownTest": {"unreadable": 0, "withoutRejection": scored, "withRejection": {"accepted": {"count": 1, "of": 2}},
                          "latencyPerImage": {"p50_us": 1.0}},
            "unknown": {"photos": 200, "unreadable": 0, "photosAccepted": accepted, "acceptedAs": {}, "perCategory": {},
                        "scenesAccepted": {"count": accepted, "of": scenes}, "acceptedScenes": [SECRET]},
            "baselinesWithoutRejection": {"majority": {"test": scored}}}


def summary(tmp_path, matching=None, image=None):
    for name, raw in (("matching", matching), ("image", image)):
        if raw is not None:
            path = tmp_path / PROTOCOL[name]["resultFile"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(raw if isinstance(raw, str) else json.dumps(raw), encoding="utf-8")
    return results.summarise(PROTOCOL, tmp_path)


@pytest.mark.parametrize("correct, expected", [(34, results.KEEP_OFF), (35, results.CONSIDER)])
def test_a_neural_model_needs_80_percent_of_names(tmp_path, correct, expected):
    decisions = summary(tmp_path, raw_matching(correct))["decisions"]
    assert {decisions[name]["recommendation"] for name in ("ann", "dnn")} == {expected}


@pytest.mark.parametrize("accepted, expected", [(10, results.CONSIDER), (11, results.KEEP_OFF)])
def test_the_cnn_may_accept_at_most_10_unknown_scenes(tmp_path, accepted, expected):
    assert summary(tmp_path, image=raw_image(accepted))["decisions"]["cnn"]["recommendation"] == expected


def test_no_held_out_name_is_published(tmp_path):
    report = summary(tmp_path, raw_matching(30), raw_image(5))
    assert SECRET not in json.dumps(report) + results.table(report)
    assert set(report["rawResultSha256"]) == {"matching", "image"}


def test_a_better_claim_needs_separate_intervals(tmp_path):
    assert set(summary(tmp_path, raw_matching(24))["decisions"]["ann"]["againstSimpleMethods"].values()) == {"no clear difference"}
    assert set(summary(tmp_path, raw_matching(43))["decisions"]["ann"]["againstSimpleMethods"].values()) == {"better"}
    assert set(summary(tmp_path, raw_matching(5))["decisions"]["ann"]["againstSimpleMethods"].values()) == {"worse"}


def test_missing_and_unfinished_runs_are_reported_without_a_decision(tmp_path):
    report = summary(tmp_path, matching="")
    assert report["matching"].startswith("STARTED_BUT_NOT_FINISHED") and report["image"] == "NOT_RUN" and not report["decisions"]
    assert "NOT_RUN" in results.table(report)


@pytest.mark.parametrize("change", [{"testScored": False}, {"splitSha256": {}}, {"methods": {}}])
def test_another_matching_result_is_refused(tmp_path, change):
    with pytest.raises(ValueError):
        summary(tmp_path, {**raw_matching(30), **change})


def test_another_image_result_is_refused(tmp_path):
    with pytest.raises(ValueError):
        summary(tmp_path, image={**raw_image(1), "protocolSha256": "0" * 64})
    with pytest.raises(ValueError):
        summary(tmp_path, image=raw_image(1, scenes=150))
