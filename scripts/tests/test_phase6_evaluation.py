"""Phase 6 test tool, on invented cases only."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_evaluation as tool  # noqa: E402

VOCABULARY = {"garlic": "garlic", "tofu": "tofu"}


def name(number, text, label, kind="alias", language="en"):
    return {"id": f"n{number}", "text": text, "label": label, "language": language, "kind": kind, "group": "g", "origin": "INVENTED"}


NAMES = [name(1, "garlic", "garlic"), name(2, "bawang putih", "garlic", language="ms"), name(3, "tauhu", "tofu", language="ms"),
         name(4, "garlic bread", None, "hard-negative"), name(5, "soap", None, "unsupported"), name(6, "white block", tool.ASK, "vague")]


def answers(*values, **extra):
    return {f"n{index}": {"id": f"n{index}", "answer": value, "ms": float(index), **extra} for index, value in enumerate(values, 1)}


def protocol(study="matching"):
    value = copy.deepcopy(tool.load(tool.PROTOCOL))
    rules = value["studies"][study]
    rules.update({"vocabulary": VOCABULARY, "quotas": {"total": 6}, "labelRecord": "invented", "receiptFile": "opened.json",
                  "scorerSha256": {"scripts/phase6_evaluation.py": tool.sha(tool.ROOT / "scripts/phase6_evaluation.py")}})
    for rule in rules["criteria"]:
        rule["status"] = "ACCEPTED"
    rules["candidates"] = [{"name": key, "study": study, "role": role, "commit": "abc", "artifactSha256": {"model": "0" * 64}, "settings": "s",
                            "trainingData": "t", "pretrained": "none", "device": "cpu"} for key, role in (("new", "CANDIDATE"), ("old", "BASELINE"))]
    return value


def sign(value, study="matching"):
    for role in ("evaluationOwner", "projectLead"):
        value["signatures"][study][role].update(acceptedOn="2027-01-14", record="invented", acceptedSha256=tool.study_digest(value, study))
    value["signatures"][study]["runAuthorization"] = "invented"
    return value


def test_matching_counts_every_kind_of_answer():
    metrics, correct = tool.score_matching(NAMES, answers("garlic", None, "garlic", "garlic", None, tool.ASK))
    assert metrics["confusion"] == {"rightIngredient": 1, "wrongIngredient": 1, "matchedWithoutOne": 1, "matchedWhenVague": 0, "missed": 1, "correctlyNone": 1}
    assert metrics["namesCorrect"]["count"] == 3 and correct == {"n1": True, "n2": False, "n3": False, "n4": False, "n5": True, "n6": True}
    assert metrics["precision"] == pytest.approx(1 / 3) and metrics["recall"] == pytest.approx(1 / 3)
    assert metrics["unsupportedAccepted"]["rate"] == 0.5 and metrics["byLanguage"]["ms"]["count"] == 0
    assert metrics["asksWhenVague"]["rate"] == 1 and metrics["latency"]["p50Ms"] == 3.5
    # Asking is a gap in coverage, never a correct match.
    asked, _ = tool.score_matching(NAMES, answers(*[tool.ASK] * 6))
    assert asked["coverage"]["count"] == 0 and asked["namesCorrect"]["count"] == 1 and asked["f1"] == 0


def test_vision_separates_naming_from_declining():
    rows = [{"id": f"n{n}", "label": label, "category": category} for n, (label, category) in enumerate(
        (("carrot", "known"), ("carrot", "known"), ("garlic", "known"), ("unknown", "kitchen-objects"), ("unknown", "packaged-food")), 1)]
    given = {f"n{n}": {"id": f"n{n}", "answer": answer, "forced": forced, "ms": 1} for n, (answer, forced) in enumerate(
        (("carrot", "carrot"), ("unknown", "carrot"), ("carrot", "carrot"), ("carrot", "carrot"), (None, "garlic")), 1)}
    metrics, _ = tool.score_vision(rows, given)
    assert metrics["knownAccuracy"]["count"] == 2 and metrics["knownCoverage"]["count"] == 2
    assert (metrics["acceptedCorrect"]["count"], metrics["acceptedCorrect"]["of"]) == (1, 2)
    assert metrics["unknownAccepted"]["rate"] == 0.5 and metrics["unknownAcceptedAs"] == {"carrot": 1}
    assert metrics["confusion"]["garlic"] == {"carrot": 1} and metrics["perClass"]["garlic"]["recall"] == 0


def test_nlp_notices_a_lost_or_reversed_restriction():
    def case(number, expected):
        return {"id": f"n{number}", "language": "en", "category": "c", "expected": expected}
    parsed = {"outcome": "PARSED", "fields": {"servings": 2, "allergies": ["egg"]}}
    rows = [case(1, parsed), case(2, parsed), case(3, {**parsed, "never": {"preferred": ["egg"]}}),
            case(4, {"outcome": "NEEDS_CLARIFICATION", "fields": {"servings": 2}, "mustAsk": True}), case(5, parsed)]
    given = {key: {"answer": {"outcome": outcome, "fields": fields}} for key, outcome, fields in (
        ("n1", "PARSED", {"servings": 2, "allergies": ["egg"]}), ("n2", "PARSED", {"servings": 2}),
        ("n3", "PARSED", {"servings": 2, "allergies": ["egg"], "preferred": ["egg"]}), ("n4", "PARSED", {"servings": 2}),
        ("n5", "NEEDS_CLARIFICATION", {"servings": 2}))}
    metrics, correct = tool.score_nlp(rows, given)
    assert metrics["unsafeReadings"]["count"] == 3 and metrics["fieldsInvented"] == 1  # asking back (n5) is wrong but safe
    assert [key for key, value in correct.items() if value] == ["n1"]
    assert (metrics["fieldsMissed"], metrics["fieldsWrong"], metrics["fieldsCorrect"]["count"]) == (2, 0, 7)
    assert metrics["askedWhenNeeded"]["count"] == 0 and metrics["askedWithoutNeed"]["count"] == 1
    assert metrics["outcomes"]["PARSED"] == {"NEEDS_CLARIFICATION": 1, "PARSED": 3}


def test_both_request_parsers_answer_blind_sentences(tmp_path):
    from phase6_request_run import METHODS, run
    (tmp_path / "inputs.jsonl").write_text('{"id": "a", "text": "RM20 for 2 people"}\n', encoding="utf-8")
    run(tmp_path)
    for name in METHODS:
        given = tool.read_predictions(tmp_path / f"{name}.jsonl", [{"id": "a"}])["a"]
        assert given["answer"]["outcome"] == "PARSED" and given["answer"]["fields"]["servings"] == 2
    (tmp_path / "inputs.jsonl").write_text('{"id": "a", "text": "x", "expected": {}}\n', encoding="utf-8")
    with pytest.raises(ValueError):
        run(tmp_path)


def test_better_needs_more_than_a_few_names():
    many = {str(n): True for n in range(20)}
    assert tool.paired(many, {**many, "0": False, "1": False})["betterThanOther"] is False
    assert tool.paired(many, {**many, **{str(n): False for n in range(8)}})["betterThanOther"] is True
    assert tool.paired(many, many)["pValue"] == 1


def test_one_missed_rule_keeps_the_model_off():
    rules = protocol()["studies"]["matching"]
    perfect, poor = answers("garlic", "garlic", "tofu", None, None, tool.ASK), answers(*[None] * 6)
    decision = tool.evaluate(rules, "matching", NAMES, {"new": perfect, "old": poor})["decisions"]["new"]
    assert [item["met"] for item in decision["rules"]] == [True, True, False] and decision["recommendation"] == "KEEP_OFF"
    rows = [name(n, f"garlic {n}", "garlic") for n in range(1, 21)] + [name(21, "soap", None)]
    report = tool.evaluate(rules, "matching", rows, {"new": answers(*["garlic"] * 20, None), "old": answers(*[None] * 21)})
    assert report["decisions"]["new"]["recommendation"] == "MAY_BE_CONSIDERED" and "old" not in report["decisions"]
    with pytest.raises(tool.Refused):
        tool.evaluate(rules, "matching", NAMES, {"new": perfect})


def test_the_committed_protocol_needs_both_signatures_and_the_frozen_data(tmp_path, capsys):
    draft = tool.load(tool.PROTOCOL)
    for study in tool.STUDIES:
        problems, current = tool.conditions(draft, study), tool.study_digest(draft, study)
        assert not any("proposal" in item or "differs from the frozen" in item for item in problems)
        signed = [draft["signatures"][study][role]["acceptedSha256"] == current for role in ("evaluationOwner", "projectLead")]
        receipt = tool.ROOT / draft["studies"][study]["receiptFile"]
        assert problems or all(signed)
        assert not receipt.exists() or all(signed) and tool.load(receipt)["studySha256"] == current
        # Whatever its state, a study is not opened, and its one run not used, without the frozen data.
        before = receipt.exists()
        (tmp_path / "cases.json").write_text("[]", encoding="utf-8")
        assert tool.main(["open", study, "--data", str(tmp_path), "--work", str(tmp_path / "work")]) == 1
        assert "closed" in capsys.readouterr().err and not (tmp_path / "work").exists() and receipt.exists() == before


def test_agreed_rules_are_the_ones_that_failed_the_phase_5_models():
    studies = tool.load(tool.PROTOCOL)["studies"]
    existing = {rule["id"]: rule["value"] for study in studies.values() for rule in study["criteria"] if rule["status"] == "EXISTING"}
    assert existing == {"M1": 0.8, "V1": 0.05, "N1": 0.8}


def test_signatures_cover_exactly_the_rules_that_were_read(tmp_path):
    value = protocol()
    value["studies"]["matching"]["dataSha256"] = "0" * 64
    sign(value)
    (tmp_path / "scripts").mkdir()
    script = tmp_path / "scripts/phase6_evaluation.py"
    script.write_bytes((tool.ROOT / "scripts/phase6_evaluation.py").read_bytes())
    assert tool.conditions(value, "matching", tmp_path) == []
    value["studies"]["matching"]["criteria"][0]["value"] = 0.5
    assert len(tool.conditions(value, "matching", tmp_path)) == 2
    value["studies"]["matching"]["criteria"][0]["value"] = 0.8
    script.write_text("changed", encoding="utf-8")
    assert any("scoring code" in item for item in tool.conditions(value, "matching", tmp_path))


def test_a_test_opens_once_without_answers_and_is_scored_once(tmp_path, monkeypatch, capsys):
    data, work = tmp_path / "private", tmp_path / "work"
    data.mkdir()
    (data / "cases.json").write_text(tool.render(NAMES), encoding="utf-8")
    value = protocol()
    value["studies"]["matching"]["dataSha256"] = tool.data_digest(NAMES)
    sign(value)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/phase6_evaluation.py").write_bytes((tool.ROOT / "scripts/phase6_evaluation.py").read_bytes())
    monkeypatch.setattr(tool, "ROOT", tmp_path)
    monkeypatch.setattr(tool, "conditions", lambda *args, original=tool.conditions: original(*args[:2], tmp_path))
    monkeypatch.setattr(tool, "load", lambda path, original=tool.load: value if path == tool.PROTOCOL else original(path))
    arguments = ["matching", "--data", str(data), "--work", str(work)]
    assert tool.main(["open", *arguments]) == 0
    shown = [json.loads(line) for line in (work / "inputs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {key for row in shown for key in row} == {"id", "text"} and len(shown) == 6
    assert tool.main(["open", "matching", "--data", str(data), "--work", str(tmp_path / "again")]) == 1
    assert "already opened" in capsys.readouterr().err
    for method in ("new", "old"):
        (work / f"{method}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in answers(*[None] * 6).values()), encoding="utf-8")
    score = ["score", *arguments, "--out", str(tmp_path / "result.json")]
    assert tool.main(score) == 0 and tool.main(score) == 1
    result = (tmp_path / "result.json").read_text(encoding="utf-8")
    assert "KEEP_OFF" in result and "bawang" not in result
    (work / "new.jsonl").write_text(json.dumps({"id": "n1", "answer": None}) + "\n", encoding="utf-8")
    assert tool.main([*score[:-1], str(tmp_path / "other.json")]) == 1  # a missing answer is not a smaller test


def test_leaks_find_the_same_and_nearly_the_same_text(tmp_path):
    (tmp_path / "train.jsonl").write_text('{"mention": "Bawang  Putih!", "label": 1}\n', encoding="utf-8")
    (tmp_path / "aliases.csv").write_text("tauhuu,tofu\n", encoding="utf-8")
    found = tool.text_leaks(NAMES, tool.development_texts([tmp_path]))
    assert found == {"same": ["n2"], "near": ["n3"]}
    with pytest.raises(tool.Refused):
        (tmp_path / "empty").mkdir()
        tool.development_texts([tmp_path / "empty"])


def test_data_that_is_too_small_repeated_or_mislabelled_is_refused(tmp_path):
    rows = [*NAMES[:4], name(5, "Garlic", "ham"), name(6, "x", None)]
    (tmp_path / "cases.json").write_text(tool.render(rows), encoding="utf-8")
    _, problems = tool.data_problems(tmp_path, "matching", {"quotas": {"total": 7, "language": {"ms": 3}}, "vocabulary": VOCABULARY})
    assert problems == ["6 cases, 7 needed", "language ms: 2 cases, 3 needed", "2 cases have the same text", "n5: the answer is not in the frozen vocabulary"]
