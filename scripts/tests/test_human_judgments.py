"""People's judgments: decisions, freezing, the gate and scoring. Every sentence, answer and declaration is simulated."""
import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import human_judgments as people  # noqa: E402

COMMITTED = people.gate.load(people.PROTOCOL)
SCENARIOS = people.gate.load(people.SCENARIOS)
GOLD = {case["id"]: case for case in SCENARIOS["cases"]}
DECIDER = dict.fromkeys(("name", "record", "priorExposure", "aiUse"), "SIMULATED") | {"completedOn": "2027-01-06"}


def request(number):
    """35 requests in a form the parser knows, then five that it cannot answer."""
    if number > 35:
        return f"Something nice, number {number}", "NEEDS_CLARIFICATION", {}
    return f"RM{number + 10} for 2 people with broccoli", "PARSED", {
        "budget": f"{number + 10}.00", "servings": 2, "preferred_ingredients": ["broccoli"]}


def packet(tmp_path, change=lambda name, labels: None):
    """The two finished folders in the format of Moayed's phase5_review_packets.py."""
    inputs = {"nlp": [{"id": f"N{n:02}", "text": request(n)[0]} for n in range(1, 41)], "exposure": "SIMULATED",
              "suitability": [{key: case[key] for key in ("id", "text", "fixture")} for case in SCENARIOS["cases"]],
              "catalog": SCENARIOS["catalog"], "vocabulary": []}
    sha = hashlib.sha256(json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    empty = {key: [] if key in people.LISTS else None for key in people.FIELDS}
    for name in people.REVIEWERS:
        labels = {"reviewer": f"Simulated {name}", "inputSha256": sha, "attestation": {
            "completedOn": "2027-01-05", "record": "SIMULATED", "independentlyCompleted": True,
            "predictionsConsulted": False, "priorExposure": "SIMULATED", "aiUse": "SIMULATED"},
            "nlp": [{"id": f"N{n:02}", "reviewed": True, "outcome": request(n)[1], "notes": "",
                     "fields": {**empty, **request(n)[2]}} for n in range(1, 41)],
            "suitability": [{"id": key, "reviewed": True, "notes": "", "expectedOutcome": case["expectedOutcome"],
                             "acceptableRecipeIds": case["suitableRecipeIds"]} for key, case in GOLD.items()]}
        change(name, labels)
        (tmp_path / name).mkdir(parents=True)
        (tmp_path / name / "inputs.json").write_text(json.dumps(inputs), encoding="utf-8")
        (tmp_path / name / "labels.json").write_text(json.dumps(labels), encoding="utf-8")
    return tmp_path


def frozen(folder):
    sheet = people.decision_sheet(folder)
    sheet["decider"] = DECIDER
    for case in sheet["cases"]:
        case.update(decision="garrah", reason="SIMULATED")
    path = folder / "frozen.json"
    people.write_new(path, people.ed.render(people.freeze_packet(folder, sheet)))
    return path


def test_spelling_is_not_a_disagreement_but_a_different_answer_is(tmp_path):
    def change(name, labels):
        if name == "garrah":
            labels["nlp"][0]["fields"]["preferred_ingredients"] = ["Broccoli florets"]
            labels["nlp"][1]["fields"]["servings"] = 3
    sheet = people.decision_sheet(packet(tmp_path, change))
    assert [(case["family"], case["id"], case["decision"]) for case in sheet["cases"]] == [("nlp", "N02", None)]


def test_a_third_person_decides_every_difference(tmp_path):
    def change(name, labels):
        labels["nlp"][1]["fields"]["servings"] = 3 if name == "garrah" else 2
    folder = packet(tmp_path, change)
    sheet = people.decision_sheet(folder)
    sheet["decider"] = DECIDER
    with pytest.raises(ValueError, match="decision and a reason"):
        people.freeze_packet(folder, sheet)
    for wrong in ("moayed", "Garrah"):
        sheet["cases"][0].update(decision=wrong, reason="SIMULATED")
        with pytest.raises(ValueError, match="qaid, garrah"):
            people.freeze_packet(folder, sheet)
    sheet["cases"][0]["decision"] = "garrah"
    result = people.freeze_packet(folder, sheet)
    assert result["nlp"][1]["answer"]["fields"]["servings"] == 3
    assert (result["agreement"]["nlp"]["count"], result["agreement"]["suitability"]["count"]) == (39, 38)
    own = {"outcome": "NEEDS_CLARIFICATION", "fields": {key: [] if key in people.LISTS else None for key in people.FIELDS}}
    sheet["cases"][0]["decision"] = own
    assert people.freeze_packet(folder, sheet)["nlp"][1]["answer"] == {"outcome": "NEEDS_CLARIFICATION", "fields": {}}
    for name in ("Moayed Mohamed", "Simulated qaid", " "):
        with pytest.raises(ValueError, match="decider"):
            people.freeze_packet(folder, {**sheet, "decider": {**DECIDER, "name": name}})
    with pytest.raises(ValueError, match="run decide again"):
        people.freeze_packet(folder, {**sheet, "cases": []})


@pytest.mark.parametrize("edit, message", [
    (lambda labels: labels["nlp"][0].update(reviewed=False), "not reviewed"),
    (lambda labels: labels["nlp"][0]["fields"].update(allergies=["sesame"]), "not in the list"),
    (lambda labels: labels["nlp"].pop(), "40 given cases"),
    (lambda labels: labels["suitability"][0].update(expectedOutcome="RECOMMENDED", acceptableRecipeIds=[]), "acceptable recipe"),
    (lambda labels: labels["attestation"].update(predictionsConsulted=True), "declaration"),
    (lambda labels: labels.update(inputSha256="0"), "same frozen inputs"),
    (lambda labels: labels.update(reviewer="Simulated qaid"), "two people")])
def test_an_unusable_sheet_is_refused(tmp_path, edit, message):
    folder = packet(tmp_path, lambda name, labels: edit(labels) if name == "garrah" else None)
    with pytest.raises(ValueError, match=message):
        people.decision_sheet(folder)


def test_request_scores_worked_out_by_hand(tmp_path):
    """The people call broccoli an allergy in N01, but the parser reads it as wanted: one wrong field and one ignored limit."""
    def change(name, labels):
        labels["nlp"][0]["fields"].update(preferred_ingredients=[], allergies=["broccoli"])
    result = people.score("packet", frozen(packet(tmp_path, change)), evidence="SYNTHETIC_DEVELOPMENT")["requests"]
    fields = result["comparison"]["candidate"]["metrics"]["fields"]
    assert (fields["count"], fields["total"]) == (104, 105)
    assert result["answeredWhileIgnoringARestriction"] == ["N01"]
    assert (result["clearRequestsAnswered"]["count"], result["clearRequestsAnswered"]["total"]) == (35, 35)
    assert (result["unclearRequestsNotAnswered"]["count"], result["outcomeCorrect"]["count"]) == (5, 40)
    assert "with broccoli" not in json.dumps(result)


def test_details_read_and_details_received_are_reported_apart(tmp_path):
    """A clear request that the parser questions: the details were read, but the customer gets no answer."""
    folder = packet(tmp_path)
    data = people.gate.load(frozen(folder))
    data["nlp"][0]["text"] = "RM11 for 2 people with broccoli, thanks"
    path = folder / "edited.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = people.score("packet", path, evidence="SYNTHETIC_DEVELOPMENT")["requests"]
    assert result["comparison"]["candidate"]["metrics"]["fields"]["count"] == 105
    assert result["fieldsTheCustomerGetsInClearRequests"]["count"] == 102


def test_legacy_cases_are_counted_without_the_service_outage(tmp_path):
    result = people.score("packet", frozen(packet(tmp_path)), evidence="SYNTHETIC_DEVELOPMENT")["suitability"]
    assert result["comparison"]["cases"] == 37 and list(result["notScoredHere"]) == ["E07"]
    suitable = sum(bool(case["suitableRecipeIds"]) for key, case in GOLD.items() if key != "E07")
    assert result["comparison"]["baseline"]["cases"]["count"] == suitable  # it recommends the only recipe every time


# ---------------------------------------------------------------- the proposed meal set

PERSON = {"completedOn": "2027-01-05", "sawDatasetLabelsBefore": False, "sawModelOutputsBefore": False,
          "usedAiToChooseLabels": False, "comments": ""}
DECLARED = {"annotatorA": {**PERSON, "name": "Simulated A"},
            "annotatorB": {**PERSON, "name": "Simulated B", "acceptedRoleOn": "2027-01-04"},
            "adjudicator": {"name": "Simulated C", "completedOn": "2027-01-06", "comments": ""}}


def rate(row):
    """A simulated rater who accepts exactly the meals that break no stated limit."""
    case, letter = row["id"].split("-")
    case = next(item for item in people.meal_cases() if item["id"] == case)
    option = next(item for item in case["options"] if item["option"] == letter)
    return {"suitable": "no" if people.breaks_limit(case, option) else "yes", "unsure": "no"}


def rated(tmp_path, change=None):
    """Two finished folders, the declaration and an empty decision sheet. `change` edits one row of the second sheet."""
    for name in "AB":
        people.prepare(tmp_path / name)
        rows = [{**row, **rate(row), **(change or {} if name == "B" and row["id"] == "C01-A" else {})} for row in people.meal_rows()]
        people.write_sheet(tmp_path / name / people.SHEET, (*people.GIVEN, *people.ANSWERS), rows)
    (tmp_path / "attestation.json").write_text(json.dumps(DECLARED), encoding="utf-8")
    decide(tmp_path, [])
    return tmp_path


def decide(folder, rows):
    people.write_sheet(folder / "decisions.csv", (*people.GIVEN, *people.DECISION, *people.DECIDED), rows)


def test_blank_folder_holds_no_answer_and_cases_equal_the_protocol(tmp_path):
    people.prepare(tmp_path / "blank")
    rows, found, problems = people.read(tmp_path / "blank")
    assert len(rows) == len(problems) == 160 and not found
    assert people.ed.digest(people.meal_rows()) == COMMITTED["meals"]["givenSha256"]
    sheet = tmp_path / "blank" / people.SHEET
    sheet.write_text(sheet.read_text(encoding="utf-8-sig").replace("2 people", "9 people", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="was changed"):
        people.read(tmp_path / "blank")


def test_meal_differences_need_a_third_person(tmp_path):
    folder = rated(tmp_path, {"suitable": "no", "unsure": "yes", "notes": "SIMULATED"})
    report, rows = people.compare(folder / "A", folder / "B")
    assert report["agreed"] == 159 and [row["id"] for row in rows] == ["C01-A"]
    with pytest.raises(ValueError, match="does not match"):
        people.freeze_meals(folder)
    decide(folder, rows)
    with pytest.raises(ValueError, match="rationale"):
        people.freeze_meals(folder)
    decide(folder, [{**rows[0], "suitable": "no", "rationale": "SIMULATED", "adjudicator": "Simulated C", "date": "2027-01-06"}])
    assert people.freeze_meals(folder)["answers"]["C01-A"] == "no"


def test_the_first_meal_never_breaks_a_stated_limit(tmp_path):
    """Checked with prices from separate code. The simulated rater accepts exactly the meals within the limits."""
    path = rated(tmp_path) / "frozen.json"
    people.write_new(path, people.ed.render(people.freeze_meals(tmp_path)))
    result = people.score("meals", path, evidence="SYNTHETIC_DEVELOPMENT")["meals"]
    service = result["comparison"]["candidate"]
    assert service["cases"]["count"] == service["cases"]["total"] == 40
    assert service["metrics"]["casesWithHardViolation"]["count"] == 0
    assert result["comparison"]["baseline"]["metrics"]["casesWithHardViolation"]["count"] > 0


# ---------------------------------------------------------------- the gate

def test_committed_phase5_protocol_stays_closed_and_original_code_is_preserved():
    archive = Path(__file__).resolve().parents[2] / "docs/evaluation/phase6/phase5-source-preservation.zip"
    for study in people.SCORED:
        problems = people.conditions(study, COMMITTED)
        assert "the people's answers are not frozen yet" in problems
        assert any("authorised" in problem for problem in problems)
        # Phase 6 evolves runtime code, never the frozen Phase 5 protocol.
        # Validate its original bytes and ensure it refuses the changed runtime.
        with zipfile.ZipFile(archive) as frozen_source:
            for name, digest in COMMITTED[study]["scorerSha256"].items():
                assert hashlib.sha256(frozen_source.read(name)).hexdigest() == digest
        drift = people.gate.scorer_conditions(COMMITTED[study])
        assert set(drift) == {
            f"{name} differs from the scoring code in the protocol"
            for name in ("ai-service/app/recommendation.py", "ai-service/app/understanding.py")
            if name in COMMITTED[study]["scorerSha256"]}


def test_the_gate_opens_once_and_a_protected_score_needs_it(tmp_path, monkeypatch):
    path = frozen(packet(tmp_path))
    protocol = copy.deepcopy(COMMITTED)
    # This TEMPORARY, SIMULATED protocol tests signing/replay mechanics against
    # current code. It changes neither committed rules nor real approvals.
    protocol["packet"]["scorerSha256"] = {name: people.gate.sha(people.gate.ROOT / name)
                                           for name in protocol["packet"]["scorerSha256"]}
    protocol["packet"].update(frozenSha256=people.gate.sha(path), resultFile="result.json")
    monkeypatch.setattr(people, "PROTOCOL", tmp_path / "protocol.json")
    monkeypatch.setattr(people, "ROOT", tmp_path)
    people.PROTOCOL.write_text(json.dumps(protocol), encoding="utf-8")
    with pytest.raises(people.harness.Refused, match="has not accepted"):
        people.score("packet", path)
    signed = protocol["signatures"]["packet"]
    for role in ("evaluationOwner", "projectLead"):
        signed[role].update(acceptedOn="2027-01-08", record="SIMULATED", acceptedSha256=people.gate.digest(protocol, "packet"))
    signed.update(runAuthorizedOn="2027-01-08", runAuthorizationRecord="SIMULATED")
    people.PROTOCOL.write_text(json.dumps(protocol), encoding="utf-8")
    assert people.main(["score", "packet", "--frozen", str(path)]) == 0
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert result["evidence"] == "PROTECTED_HELD_OUT" and result["frozenSha256"] == people.gate.sha(path)
    assert people.main(["score", "packet", "--frozen", str(path)]) == 1
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    assert any("differs" in problem for problem in people.conditions("packet", protocol, other, tmp_path))
