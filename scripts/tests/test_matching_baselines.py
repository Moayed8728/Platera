"""Metric, threshold and held-out discipline checks for the EVAL-002 matching baselines."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import matching_baselines as mb  # noqa: E402


def test_binary_metrics_and_confusion():
    result = mb.binary_metrics([1, 1, 0, 0, 1], [True, False, True, False, True])
    assert result["confusion"] == {"tp": 2, "fp": 1, "fn": 1, "tn": 1}
    assert result["accuracy"] == pytest.approx(0.6)
    assert result["precision"] == pytest.approx(2 / 3) and result["recall"] == pytest.approx(2 / 3)
    assert result["f1"] == pytest.approx(2 / 3)
    assert mb.binary_metrics([0, 0], [False, False])["f1"] == 0.0


def test_threshold_maximises_f1_and_breaks_ties_conservatively():
    assert mb.choose_threshold([1, 0], [0.8, 0.3]) == 0.8
    assert mb.choose_threshold([1, 1, 0], [0.9, 0.6, 0.7]) == 0.6


def test_string_scorers_normalise_text():
    assert mb.exact_score("Chicken  Breast!", "chicken breast") == 1.0
    assert mb.exact_score("chicken breasts", "chicken breast") == 0.0
    assert mb.keyword_score("boneless chicken breast", "chicken breast") == 1.0
    assert mb.keyword_score("chicken nuggets", "chicken breast") == 0.5
    assert 0.0 <= mb.fuzzy_score("chiken breast", "chicken breast", "ratio") <= 1.0


def test_mention_level_predicts_no_match_below_threshold():
    pairs = [{"mentionId": "a", "mention": "x", "candidateId": "c1", "label": 1},
             {"mentionId": "a", "mention": "x", "candidateId": "c2", "label": 0},
             {"mentionId": "b", "mention": "y", "candidateId": "c1", "label": 0}]
    summary, rows = mb.mention_level(pairs, [0.9, 0.2, 0.4], threshold=0.5)
    assert summary == {"mentions": 2, "correct": 2, "accuracy": 1.0}
    assert [row["predicted"] for row in rows] == ["c1", None]


def test_evaluation_reports_intervals_error_rates_and_slices():
    pairs = [{"pairId": key, "mentionId": key, "mention": key, "candidateId": "c1", "candidate": "one", "label": label,
              "negativeType": None if label else "misleading"} for key, label in (("x", 1), ("y", 0), ("z", 1))]
    method = {"threshold": 0.5, "score": lambda pair: {"x": 0.9, "y": 0.8, "z": 0.1}[pair["mention"]]}
    result = mb.evaluate(method, pairs, {"x": "alias", "y": "flavoured", "z": "alias"}, {"z"})
    assert result["mention"]["correct"] == 1 and result["mention"]["wilson95"][0] < 1 / 3 < result["mention"]["wilson95"][1]
    assert (result["errorRates"]["falsePositive"]["count"], result["errorRates"]["falsePositive"]["of"]) == (1, 1)
    assert (result["errorRates"]["falseNegative"]["count"], result["errorRates"]["falseNegative"]["of"]) == (1, 2)
    assert {key: (row["count"], row["of"]) for key, row in result["mentionSlices"].items()} == {
        "alias": (1, 2), "flavoured": (0, 1), "marked uncertain": (0, 1)}


def test_relational_features_have_a_fixed_width_and_no_identities():
    first = mb.pair_features("chicken-flavoured instant noodles", "chicken stock")
    second = mb.pair_features("santan", "coconut milk")
    assert len(first) == len(second) == 11 + mb.HASH_BUCKETS


def test_default_run_never_scores_the_held_out_test_split(tmp_path):
    pytest.importorskip("sklearn")
    out = tmp_path / "validation.json"
    assert mb.main(["--out", str(out)]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["testScored"] is False
    assert set(report["methods"]) == {"exact", "keyword", "rapidfuzz", "logistic_regression"}
    assert all("test" not in entry for entry in report["methods"].values())


def test_neural_models_cannot_be_scored_on_the_held_out_split_while_the_gate_is_closed(tmp_path, capsys):
    with pytest.raises(SystemExit):
        mb.main(["--neural", str(tmp_path), "--final"])
    assert "final matching test is closed" in capsys.readouterr().err


def test_an_open_gate_still_requires_the_declared_run(tmp_path, monkeypatch, capsys):
    protocol = mb.gate.load(mb.gate.PROTOCOL)
    protocol["matching"].update(datasetDirectory="elsewhere", resultFile="elsewhere/result.json")
    monkeypatch.setattr(mb.gate, "load", lambda path: protocol)
    monkeypatch.setattr(mb.gate, "matching_conditions", lambda value: [])
    with pytest.raises(SystemExit):
        mb.main(["--neural", str(tmp_path), "--final", "--out", str(tmp_path / "other.json")])
    assert "declared dataset" in capsys.readouterr().err


def test_rehearsal_of_the_complete_matching_run_on_invented_names(tmp_path, monkeypatch):
    """The real command and exported models. The names are invented, so the numbers mean nothing."""
    pytest.importorskip("sklearn")
    words = ("zorb", "quill", "mavro", "tindle", "plasket", "wember", "dryla", "fonsk", "gribble")
    families = [{"id": f"f{n}", "ingredients": [
        {"id": f"{word}-{kind}", "canonical": f"{word} {kind}", "mentions": [
            [f"{word} {kind}", "canonical"], [f"fresh {word} {kind}", "descriptive"], [f"{word}{kind}", "alias", "unclear"]]}
        for kind in ("root", "leaf")], "decoys": [[f"{word} root crackers", "flavoured", f"{word}-root"]]}
        for n, word in enumerate(words)]
    dataset = {"dataset": "invented", "version": "9.0.0", "seed": "invented", "status": "HUMAN_REVIEWED_TEST",
               "targetFractions": {"train": 0.6, "validation": 0.2, "test": 0.2}, "families": families,
               "unknownGroups": [{"id": f"u{n}", "mentions": [[f"{word} soap", "out-of-scope"]]} for n, word in enumerate(words[:3])]}
    (tmp_path / "dataset.json").write_text(json.dumps(dataset), encoding="utf-8")
    service = mb.gate.ROOT / "ai-service"
    out = tmp_path / "new" / "result.json"
    protocol = mb.gate.load(mb.gate.PROTOCOL)
    protocol["matching"].update(datasetDirectory=str(tmp_path), resultFile=str(out),
                                neuralDirectory="ai-service/models/matching-v0.1/experiment")
    load = mb.gate.load
    monkeypatch.setattr(mb.gate, "load", lambda path: protocol if path == mb.gate.PROTOCOL else load(path))
    monkeypatch.setattr(mb.gate, "matching_conditions", lambda value: [])
    arguments = ["--dir", str(tmp_path), "--neural", str(service), "--final", "--out", str(out)]
    assert mb.main(arguments) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["protocol"] == protocol["protocol"] and report["testScored"] is True
    assert set(report["methods"]) == set(protocol["matching"]["methods"])
    assert len({entry["test"]["pair"]["pairs"] for entry in report["methods"].values()}) == 1
    assert all("wilson95" in entry["test"]["mention"] and "marked uncertain" in entry["test"]["mentionSlices"]
               for entry in report["methods"].values())
    assert "byKind" in report["methods"]["ann"]["testProposals"]
    with pytest.raises(FileExistsError):
        mb.main(arguments)


def test_proposals_count_right_wrong_and_asked():
    class Model:
        def propose(self, mention, candidates):
            chosen = {"x": "c1", "y": "c1", "z": None}[mention]
            return type("Proposal", (), {"candidate_id": chosen})()

    pairs = [{"mentionId": key, "mention": key, "candidateId": "c1", "candidate": "one", "label": label}
             for key, label in (("x", 1), ("y", 0), ("z", 1))]
    result = mb.proposals(Model(), pairs, {"x": "alias", "y": "decoy", "z": "alias"})
    assert result["byKind"] == {"alias": {"right": 1, "wrong": 0, "asked": 1, "hasMatch": 2},
                                "decoy": {"right": 0, "wrong": 1, "asked": 0, "hasMatch": 0}}
    assert result["wrong"] == [{"mention": "y", "proposed": "c1", "gold": None}]
