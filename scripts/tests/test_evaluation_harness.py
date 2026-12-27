"""The harness itself, on invented records with results worked out by hand."""
import copy
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evaluation_harness as harness  # noqa: E402
import protected_data_check as protected  # noqa: E402

DATASET = {"id": "invented", "version": "1", "sha256": "0" * 64}


def run(component, scenarios, function, role="CANDIDATE", **options):
    return harness.run(component, scenarios, function, **{
        "evidence": "SYNTHETIC_DEVELOPMENT", "dataset": DATASET,
        "candidate": {"id": role.lower(), "role": role, "modelVersion": "1"}, **options})


def replay(component, rows, **options):
    """rows: (id, expected, actual, measurements, feasible)"""
    answers = {row[0]: (row[2], row[3] if len(row) > 3 else {}) for row in rows}
    scenarios = [{"id": row[0], "input": row[0], "expected": row[1], "feasible": row[4] if len(row) > 4 else True}
                 for row in rows]
    return harness.score(run(component, scenarios, answers.get, **options))["metrics"]


def test_failures_are_told_apart_and_keep_no_private_text():
    def answer(value):
        if value == "slow":
            time.sleep(5)
        if value == "down":
            raise harness.IntegrationFailure("secret request text")
        if value == "crash":
            raise RuntimeError("secret request text")
        return "right" if value == "fine" else "wrong"

    scenarios = [{"id": name, "input": name, "expected": "right"} for name in ("fine", "off", "crash", "down", "slow")]
    result = run("search", scenarios, answer, seconds=0.2)
    assert [row["category"] for row in result["records"]] == [
        "OK", "MODEL_FAILURE", "MODEL_FAILURE", "INTEGRATION_FAILURE", "TIMEOUT"]
    assert "secret" not in json.dumps(result)

    report = harness.score(result)
    assert (report["cases"]["count"], report["cases"]["total"]) == (1, 5)
    assert report["latencyMs"]["cases"] == 4
    assert [row["scenario"] for row in report["failed"]] == ["off", "crash", "down", "slow"]


def test_held_out_runs_and_protected_examples_are_refused():
    case = [{"id": "a", "input": "x", "expected": "y"}]
    never = lambda value: pytest.fail("a refused run must not call the model")  # noqa: E731
    with pytest.raises(harness.Refused, match="authorised"):
        run("matching-ann", case, never, evidence="PROTECTED_HELD_OUT", study="matching")
    with pytest.raises(harness.Refused, match="closed"):
        run("image-classification", case, never, evidence="PROTECTED_HELD_OUT", study="image")
    with pytest.raises(harness.Refused, match="no accepted"):
        run("search", case, never, evidence="PROTECTED_HELD_OUT")
    for split in ("test", "ood"):
        with pytest.raises(harness.Refused, match="Protected examples"):
            run("matching-ann", [{**case[0], "split": split}], never)


def test_an_authorised_held_out_record_names_the_case_only(monkeypatch):
    monkeypatch.setitem(harness.STUDIES, "matching", lambda protocol: [])
    result = run("matching-ann", [{"id": "a", "input": "held-out name", "expected": "y"}], lambda value: "y",
                 evidence="PROTECTED_HELD_OUT", study="matching")
    assert "held-out name" not in json.dumps(result)


def test_extraction_counts_fields_and_invented_fields():
    metrics = replay("nlp-extraction", [
        ("a", {"budget": "10.00", "servings": 2}, {"budget": "10.00", "servings": 3, "allergies": ["egg"]}),
        ("b", {"budget": "5.00"}, None)])
    assert (metrics["fields"]["count"], metrics["fields"]["total"]) == (1, 3)
    assert metrics["fieldsNotInAnnotation"] == 1


def test_labels_separate_coverage_from_unknown_rejection():
    metrics = replay("image-classification", [
        ("1", "carrot", "carrot"), ("2", "carrot", "unknown"), ("3", "potato", "carrot"), ("4", "potato", "potato"),
        ("5", "unknown", "unknown"), ("6", "unknown", "potato"), ("7", "unknown", None)])
    count = lambda name: (metrics[name]["count"], metrics[name]["total"])  # noqa: E731
    assert count("knownNamedCorrectly") == (2, 4)
    assert count("knownAccepted") == (3, 4)
    assert count("correctWhenAccepted") == (2, 3)
    assert count("unknownRejected") == (1, 3)
    assert count("unknownFalselyAccepted") == (1, 3)
    assert metrics["macroF1"] == pytest.approx(0.5)  # carrot 2/(2+2), potato 2/(2+2)
    assert metrics["confusion"]["unknown"] == {"unknown": 1, "potato": 1, "(no answer)": 1}


def test_search_compares_cost_with_the_oracle_and_keeps_infeasible_cases_apart():
    metrics = replay("search", [
        ("same", "FOUND", "FOUND", {"costCents": 900, "oracleCostCents": 900, "states": 4, "hardViolations": 0}),
        ("dearer", "FOUND", "FOUND", {"costCents": 1000, "oracleCostCents": 900, "states": 8, "hardViolations": 0}),
        ("missed", "FOUND", "NO_FEASIBLE_BASKET", {"costCents": None, "oracleCostCents": 700}),
        ("none", "NO_FEASIBLE_BASKET", "NO_FEASIBLE_BASKET", {}, False),
        ("broken", "NO_FEASIBLE_BASKET", "FOUND", {"hardViolations": 1}, False)])
    assert metrics["feasibleCorrect"]["count"] == 2 and metrics["feasibleCorrect"]["total"] == 3
    assert metrics["infeasibleRecognised"]["count"] == 1 and metrics["infeasibleRecognised"]["total"] == 2
    assert metrics["costCentsVersusOracle"] == {"compared": 2, "feasibleCases": 3, "equal": 1, "betterThanOracle": 0,
                                                "meanGap": 50.0, "largestGap": 100.0}
    assert metrics["casesWithHardViolation"]["count"] == 1 and metrics["casesNotChecked"] == 2
    assert metrics["statesExplored"] == {"cases": 2, "median": 6, "largest": 8}


@pytest.mark.parametrize("component,name,oracle", [("plan-repair", "changedEntries", "oracleChangedEntries"),
                                                   ("what-if", "deltaCents", "oracleDeltaCents")])
def test_repair_and_what_if_measure_unnecessary_change(component, name, oracle):
    metrics = replay(component, [("a", "CHANGED", "CHANGED", {name: 3, oracle: 1, "hardViolations": 0}),
                                 ("b", "CHANGED", "CHANGED", {name: 0, oracle: 1, "hardViolations": 0})])
    assert metrics[f"{name}VersusOracle"]["largestGap"] == 2
    assert metrics[f"{name}VersusOracle"]["betterThanOracle"] == 1


@pytest.mark.parametrize("component", ["pantry-balance", "multi-day-planning"])
def test_quantities_must_balance_exactly(component):
    balance = {"opening": "0.1", "purchased": "0.2", "used": "0.25", "leftover": "0.05"}
    metrics = replay(component, [
        ("exact", "OK", "OK", {"balances": [balance]}),
        ("lost", "OK", "OK", {"balances": [{**balance, "leftover": "0.049"}]}),
        ("negative", "OK", "OK", {"balances": [{**balance, "used": "0.35", "leftover": "-0.05"}]})])
    assert (metrics["balancesConserved"]["count"], metrics["balancesConserved"]["total"]) == (1, 3)


def test_adaptation_is_compared_with_the_static_policy_and_never_looks_real():
    rows = [("1", "RANKED", "RANKED", {"reward": 0, "staticReward": 1, "bestReward": 1}),
            ("2", "RANKED", "RANKED", {"reward": 1, "staticReward": 0, "bestReward": 1})]
    metrics = replay("adaptive-learning", rows, evidence="SIMULATED_PREFERENCE")
    assert (metrics["meanReward"], metrics["meanStaticReward"], metrics["cumulativeRegret"]) == (0.5, 0.5, 1)
    with pytest.raises(harness.Refused):
        replay("adaptive-learning", rows, evidence="VALIDATION")


def test_a_component_that_did_not_run_has_no_numbers():
    skipped = harness.not_run("plan-repair", "Not built")
    assert harness.score(skipped) == {"component": "plan-repair", "notRun": "Not built"}
    with pytest.raises(ValueError, match="cannot carry results"):
        harness.score({**skipped, "records": []})
    assert harness.share(0, 0)["rate"] is None


def test_edited_or_ambiguous_records_are_rejected():
    result = run("search", [{"id": "a", "input": 1, "expected": "x"}], lambda value: "y")
    for change in ({"correct": True}, {"correct": True, "category": "OK"}, {"ms": -1}, {"category": "FINE"},
                   {"expected": None}):
        edited = copy.deepcopy(result)
        edited["records"][0].update(change)
        with pytest.raises(ValueError):
            harness.score(edited)
    result["records"] *= 2
    with pytest.raises(ValueError, match="unique"):
        harness.score(result)


def test_only_paired_runs_can_be_compared():
    cases = [{"id": name, "input": name, "expected": "x"} for name in "abc"]
    before = run("search", cases, {"a": "x", "b": "y", "c": "x"}.get, role="BASELINE")
    after = run("search", cases, {"a": "x", "b": "x", "c": "y"}.get)
    report = harness.compare(before, after)
    assert (report["onlyBaselineCorrect"], report["onlyCandidateCorrect"]) == (["c"], ["b"])
    with pytest.raises(harness.Refused, match="same dataset"):
        harness.compare(before, run("search", cases[:2], lambda value: "x"))
    with pytest.raises(harness.Refused, match="BASELINE"):
        harness.compare(after, before)


def test_committed_protected_data_is_intact(capsys):
    assert protected.main([]) == 0
    assert '"passed"' in capsys.readouterr().out


def test_only_a_result_under_the_signed_rules_counts_as_approved(tmp_path):
    protocol = protected.gate.load(protected.gate.PROTOCOL)
    result = tmp_path / protocol["image"]["resultFile"]
    assert protected.approved_results(protocol, tmp_path) == set()
    result.parent.mkdir(parents=True)
    result.write_text(json.dumps({"protocolSha256": protected.gate.digest(protocol, "image")}), encoding="utf-8")
    assert protected.approved_results(protocol, tmp_path) == {protocol["image"]["resultFile"]}
    protocol["signatures"]["image"]["runAuthorizedOn"] = ""
    assert protected.approved_results(protocol, tmp_path) == set()
    protocol["signatures"]["image"]["runAuthorizedOn"] = "2026-12-28"
    result.write_text(json.dumps({"protocolSha256": "0" * 64}), encoding="utf-8")
    assert protected.approved_results(protocol, tmp_path) == set()


def test_an_evaluation_photo_used_by_the_app_is_noticed(tmp_path, monkeypatch):
    picture = tmp_path / "mobile/assets/hero.webp"
    picture.parent.mkdir(parents=True)
    picture.write_bytes(b"invented")
    frozen = protected.gate.load(protected.EVALUATION / "images/ood-v3.json")
    frozen["members"][0]["sha256"] = protected.gate.sha(picture)
    load = protected.gate.load
    monkeypatch.setattr(protected.gate, "load", lambda path: frozen if path.name == "ood-v3.json" else load(path))
    checks = dict(protected.photo_checks(["mobile/assets/hero.webp"], tmp_path))
    assert checks["photos: no evaluation photo is committed or used as an app picture"] is False


def service(root, code, dockerfile="FROM python:3.12-slim"):
    (root / "ai-service/app").mkdir(parents=True)
    (root / "ai-service/app/main.py").write_text(code)
    (root / "ai-service/Dockerfile").write_text(dockerfile)
    return [passed for _, passed in protected.runtime_checks(root)]


ROUTE = '@app.post("/internal/v1/ingredient-recognitions")\n'


@pytest.mark.parametrize("parameters", ["request: Request", "photo: UploadFile", "body: bytes", "photo", "**anything",
                                        "token: Annotated[str, Depends(header)], photo: Annotated[bytes, Body()]"])
def test_a_photo_route_that_can_receive_a_photo_is_noticed(tmp_path, parameters):
    assert service(tmp_path, f"{ROUTE}async def recognise({parameters}): ...")[1] is False


def test_an_image_model_is_noticed(tmp_path):
    assert service(tmp_path, "import torch", "COPY models/ models/") == [False, True, False]


def test_a_route_that_only_answers_switched_off_is_allowed(tmp_path):
    assert all(service(tmp_path, f"{ROUTE}def gate(token: Annotated[str | None, Depends(header)]): ..."))
