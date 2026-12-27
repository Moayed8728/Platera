"""The people's judgments: blank packs, checks, decisions, the gate and scoring. Every answer here is simulated."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import human_judgments as people  # noqa: E402

COMMITTED = people.gate.load(people.PROTOCOL)
PERSON = {"completedOn": "2027-01-05", "sawDatasetLabelsBefore": False, "sawModelOutputsBefore": False,
          "usedAiToChooseLabels": False, "comments": ""}
DECLARED = {"annotatorA": {**PERSON, "name": "Simulated A"},
            "annotatorB": {**PERSON, "name": "Simulated B", "acceptedRoleOn": "2027-01-04"},
            "adjudicator": {"name": "Simulated C", "completedOn": "2027-01-06", "comments": ""}}


def fill(folder, answer):
    """Complete a sheet with `answer(row) -> columns`."""
    package = people.gate.load(folder / "package.json")
    rows = [{**row, **answer(row)} for row in package["given"]]
    given, columns = people.STUDIES[package["study"]]
    people.write_sheet(folder / people.SHEET, (*given, *columns), rows)
    return folder


def sentence(row):
    number = int(row["id"][1:])
    return {"text": f"RM{number + 10} for 2 people with broccoli" if number <= 44 else f"Something nice, number {number}"}


def label(row):
    number = int(row["id"][1:])
    clear = {"clear": "yes", "budget": str(number + 10), "people": "2", "wants": "broccoli"}
    return {**(clear if number <= 44 else {"clear": "no"}), "unsure": "no"}


def rate(row):
    """A simulated rater who accepts exactly the meals that break no stated limit."""
    case, letter = row["id"].split("-")
    case = next(item for item in people.suitability_cases() if item["id"] == case)
    option = next(item for item in case["options"] if item["option"] == letter)
    return {"suitable": "no" if people.breaks_limit(case, option) else "yes", "unsure": "no"}


def folders(study, tmp_path, answer):
    rows = people.suitability_rows() if study == "suitability" else [
        {"id": row["id"], **sentence(row)} for row in people.writer_rows()]
    for name in "AB":
        people.pack(tmp_path / name, study, rows)
        fill(tmp_path / name, answer)
    return tmp_path / "A", tmp_path / "B"


def frozen(study, tmp_path, answer):
    first, second = folders(study, tmp_path, answer)
    _, decide = people.compare(study, first, second)
    people.write_sheet(tmp_path / "decisions.csv", people.decision_columns(study), decide)
    (tmp_path / "attestation.json").write_text(json.dumps(DECLARED), encoding="utf-8")
    path = tmp_path / "frozen.json"
    people.write_new(path, people.ed.render(people.freeze(study, tmp_path)))
    return path


def test_blank_packs_hold_no_answer(tmp_path):
    people.pack(tmp_path / "w", "requests-writer", people.writer_rows())
    people.pack(tmp_path / "s", "suitability", people.suitability_rows())
    for name, total in (("w", 52), ("s", 160)):
        _, rows, found, problems = people.read(tmp_path / name)
        assert len(rows) == len(problems) == total and not found
    with pytest.raises(ValueError, match="already exists"):
        people.pack(tmp_path / "s", "suitability", people.suitability_rows())


def test_cases_are_repeatable_and_equal_the_protocol():
    assert people.ed.digest(people.suitability_rows()) == COMMITTED["suitability"]["givenSha256"]
    cases = people.suitability_cases()
    assert len(cases) == 40 and all(len(case["options"]) == 4 for case in cases)
    assert sum(all(people.breaks_limit(case, option) for option in case["options"]) for case in cases) >= 8


def test_writer_may_not_copy_a_public_sentence_or_repeat_one(tmp_path):
    people.pack(tmp_path / "w", "requests-writer", people.writer_rows())
    public = people.gate.load(people.EXPOSED[0])["cases"][0]["text"]
    fill(tmp_path / "w", lambda row: {"text": public.upper() if row["id"] == "N01" else "same"
                                      if row["id"] in ("N02", "N03") else sentence(row)["text"]})
    assert [problem[:3] for problem in people.read(tmp_path / "w")[3]] == ["N01", "N03"]


@pytest.mark.parametrize("change", [
    {"clear": "maybe"}, {"budget": "RM20"}, {"budget": "NaN"}, {"budget": "0"}, {"budget": "1.005"}, {"people": "2.5"},
    {"people": ""}, {"wants": "sesame"}, {"wants": "egg; egg"}, {"diet": "keto"}, {"unsure": ""}, {"unsure": "yes"}])
def test_an_invalid_label_is_reported(tmp_path, change):
    first, _ = folders("requests", tmp_path, lambda row: {**label(row), **(change if row["id"] == "N01" else {})})
    problems = people.read(first)[3]
    assert len(problems) == 1 and problems[0].startswith("N01")
    with pytest.raises(ValueError, match="unfinished"):
        people.finished(first, "requests")


def test_changed_questions_are_refused(tmp_path):
    first, _ = folders("suitability", tmp_path, rate)
    sheet = first / people.SHEET
    sheet.write_text(sheet.read_text(encoding="utf-8-sig").replace("2 people", "9 people", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="was changed"):
        people.read(first)


def test_differences_need_a_third_person(tmp_path):
    first, second = folders("suitability", tmp_path, rate)
    fill(second, lambda row: {**rate(row), **({"suitable": "yes" if rate(row)["suitable"] == "no" else "no"}
                                             if row["id"] == "C01-A" else {})})
    report, decide = people.compare("suitability", first, second)
    assert report["agreementBeforeDecisions"]["agreed"] == 159 and [row["id"] for row in decide] == ["C01-A"]
    assert report["agreementBeforeDecisions"]["casesWithTheSameSuitableMeals"] == 39
    columns = people.decision_columns("suitability")
    (tmp_path / "attestation.json").write_text(json.dumps(DECLARED), encoding="utf-8")
    people.write_sheet(tmp_path / "decisions.csv", columns, decide)
    with pytest.raises(ValueError, match="rationale"):
        people.freeze("suitability", tmp_path)
    done = {**decide[0], "suitable": "no", "rationale": "Simulated", "adjudicator": "Simulated C", "date": "2027-01-06"}
    people.write_sheet(tmp_path / "decisions.csv", columns, [done])
    result = people.freeze("suitability", tmp_path)
    assert result["items"][0]["answer"] == "no" and result["decided"] == 1
    people.write_sheet(tmp_path / "decisions.csv", columns, [])
    with pytest.raises(ValueError, match="does not match"):
        people.freeze("suitability", tmp_path)


@pytest.mark.parametrize("role, change", [("annotatorA", {"name": ""}), ("annotatorB", {"usedAiToChooseLabels": True}),
                                          ("adjudicator", {"name": "Simulated A"})])
def test_a_missing_or_dishonest_declaration_stops_the_freeze(tmp_path, role, change):
    path = frozen("suitability", tmp_path, rate)
    assert people.gate.load(path)["attestation"]["annotatorA"]["name"] == "Simulated A"
    declared = copy.deepcopy(DECLARED)
    declared[role].update(change)
    (tmp_path / "attestation.json").write_text(json.dumps(declared), encoding="utf-8")
    with pytest.raises(ValueError, match="Attestation"):
        people.freeze("suitability", tmp_path)


def test_too_few_clear_requests_are_refused(tmp_path):
    with pytest.raises(ValueError, match="Fewer than 40"):
        frozen("requests", tmp_path, lambda row: {**label(row), **({"clear": "no"} if row["id"] < "N06" else {})})


def test_request_scores_worked_out_by_hand(tmp_path):
    """44 clear sentences in a form the parser knows. One label is made different on purpose."""
    def answer(row):
        return {**label(row), **({"allergies": "broccoli", "wants": ""} if row["id"] == "N01" else {})}
    result = people.score("requests", frozen("requests", tmp_path, answer), evidence="SYNTHETIC_DEVELOPMENT")
    parser = result["comparison"]["candidate"]
    assert (parser["metrics"]["fields"]["count"], parser["metrics"]["fields"]["total"]) == (131, 132)
    assert (parser["cases"]["count"], parser["cases"]["total"]) == (43, 44)
    assert result["more"]["answeredWhileIgnoringARestriction"] == ["N01"]
    assert result["more"]["unclearRequestsQuestioned"]["count"] == 8
    assert "with broccoli" not in json.dumps(result)


def test_the_first_meal_never_breaks_a_stated_limit(tmp_path):
    """Checked with prices from separate code. The simulated rater accepts exactly the meals within the limits."""
    result = people.score("suitability", frozen("suitability", tmp_path, rate), evidence="SYNTHETIC_DEVELOPMENT")
    service = result["comparison"]["candidate"]
    assert service["cases"]["count"] == service["cases"]["total"] == 40
    assert service["metrics"]["casesWithHardViolation"]["count"] == 0
    assert result["comparison"]["baseline"]["metrics"]["casesWithHardViolation"]["count"] > 0
    assert result["more"]["mealsPeopleAcceptedAgainstAStatedLimit"] == 0


def test_committed_protocol_is_closed_unsigned_and_names_the_current_code():
    for study in people.SCORERS:
        problems = people.conditions(study, COMMITTED)
        assert "the people's answers are not frozen yet" in problems
        assert any("authorised" in problem for problem in problems)
        assert people.gate.scorer_conditions(COMMITTED[study]) == []


def test_the_gate_opens_once_and_a_protected_score_needs_it(tmp_path, monkeypatch):
    path = frozen("suitability", tmp_path, rate)
    protocol = copy.deepcopy(COMMITTED)
    protocol["suitability"].update(frozenSha256=people.gate.sha(path), resultFile="result.json")
    monkeypatch.setattr(people, "PROTOCOL", tmp_path / "protocol.json")
    monkeypatch.setattr(people, "ROOT", tmp_path)
    people.PROTOCOL.write_text(json.dumps(protocol), encoding="utf-8")
    with pytest.raises(people.harness.Refused, match="has not accepted"):
        people.score("suitability", path)
    signed = protocol["signatures"]["suitability"]
    for role in ("evaluationOwner", "projectLead"):
        signed[role].update(acceptedOn="2027-01-08", record="SIMULATED",
                            acceptedSha256=people.gate.digest(protocol, "suitability"))
    signed.update(runAuthorizedOn="2027-01-08", runAuthorizationRecord="SIMULATED")
    people.PROTOCOL.write_text(json.dumps(protocol), encoding="utf-8")
    assert people.conditions("suitability", protocol, path, tmp_path) == []
    assert people.main(["score", "suitability", "--frozen", str(path)]) == 0
    result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert result["evidence"] == "PROTECTED_HELD_OUT" and result["frozenSha256"] == people.gate.sha(path)
    assert people.main(["score", "suitability", "--frozen", str(path)]) == 1
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    assert any("differs" in problem for problem in people.conditions("suitability", protocol, other, tmp_path))
