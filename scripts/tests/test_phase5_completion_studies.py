"""Synthetic unit checks of the new offline study, not protected evaluation or approvals."""
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase5_completion_studies as studies  # noqa: E402
import phase5_completion_verify as independent  # noqa: E402


@pytest.mark.parametrize("scene", list(studies.SCENES))
def test_declarative_safety_cases_have_expected_decisions(scene):
    source = {"model": "invented", "version": "test", "index": 0, "actual": "invented-match", "proposalPresent": True}
    case = studies.ablation_case(source, scene)
    result = studies.ablation(case)
    assert result["rulesOnDecision"] == studies.SCENES[scene][0]
    assert result["rulesOffAccepted"] is True
    assert result["rulesOnAccepted"] is (case["declaredDecision"] == "PASS")


def test_neither_arm_invents_a_proposal_after_abstention():
    source = {"model": "invented", "index": 0, "actual": "unknown", "proposalPresent": False}
    result = studies.ablation(studies.ablation_case(source, "reviewed-match"))
    assert result["rulesOnDecision"] == "ABSTAIN"
    assert not result["rulesOnAccepted"] and not result["rulesOffAccepted"]


@pytest.mark.parametrize("value", (0, .2, .35, .5, .65, .8, 1))
def test_nominal_memberships_match_existing_fuzzy_definitions(value):
    for label in ("low", "medium", "high"):
        assert studies.membership(value, label, (.2, .5, .8)) == pytest.approx(studies.ranking.membership(value, label))


def test_membership_intervention_cannot_relax_hard_controls_or_escape_context():
    original = studies.ranking.membership
    case = studies.menu(999, random.Random(73))
    rows = studies.ranking_rows(case, [studies.CONFIGS[0], studies.CONFIGS[-1]])
    assert studies.ranking.membership is original
    for row in rows:
        assert set(row["order"]) == set(case["declaredValid"])
        assert set(row["rejected"]) == set(case["declaredInvalid"])
        assert all(0 <= x["fuzzy"] <= 100 for x in row["scores"].values())


def test_cache_reader_uses_only_declared_training_proposals_and_no_labels(tmp_path, monkeypatch):
    path = tmp_path / "cache.json"
    records = [{"actual": "candidate", "error": None, "expected": "DO_NOT_COPY", "input": "DO_NOT_COPY"}] * 12
    records += [{"actual": "unknown", "error": None}] * 4
    payload = [{"component": "matching-" + model, "candidate": {"modelVersion": "fake"},
                "dataset": {"id": "fixture/train"}, "evidence": "SYNTHETIC_DEVELOPMENT", "records": records}
               for model in ("ann", "dnn")]
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(studies, "CACHE", str(path))
    result = studies.cached_proposals()
    assert len(result) == 32 and "DO_NOT_COPY" not in json.dumps(result)
    payload[0]["dataset"]["id"] = "fixture/test"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="TRAINING"):
        studies.cached_proposals()


def test_used_run_receipt_refuses_before_reading_input(tmp_path, monkeypatch):
    monkeypatch.setattr(studies, "verify", lambda *args, **kwargs: None)
    (tmp_path / "run-receipt.json").write_text("{}", encoding="utf-8")
    with pytest.raises(FileExistsError):
        studies.run(tmp_path)
    assert not (tmp_path / "results.json").exists()


def test_existing_output_folder_is_preserved(tmp_path):
    sentinel = tmp_path / "sentinel"
    sentinel.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError):
        studies.prepare(tmp_path)
    assert sentinel.read_text(encoding="utf-8") == "preserve"


def test_saved_study_metrics_and_source_receipts_are_consistent_without_inference():
    folder = Path(__file__).resolve().parents[2] / "docs/evaluation/phase5/completion-study-v1"
    assert studies.audit(folder)["rankingRows"] == 780
    assert independent.verify(folder)["ablationCases"] == 512
