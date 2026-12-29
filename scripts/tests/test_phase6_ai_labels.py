"""Claude's blind answers and the human checks of amendment 2, with invented cases and an invented Claude."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_ai_labels as tool  # noqa: E402

VOCABULARY = {"garlic": "garlic", "tofu": "tofu"}
SAID = {**dict.fromkeys(tool.checks.STATEMENT, True), "date": "2027-01-10"}


def name(key, label, origin="PUBLIC_DATABASE", **more):
    return {"id": key, "text": f"food {key}", "label": label, "language": "ms", "kind": "alias", "group": "g", "origin": origin, **more}


NAMES = [name(f"g{n}", "garlic") for n in range(40)] + [name(f"n{n}", None) for n in range(40)] + [name("v", "?", "WRITTEN_BY_ASSISTANT"),
         name("m", "garlic", "MACHINE_MADE", base="food g0")]
PEOPLE = tool.checks.names_to_check(NAMES, VOCABULARY)
TRUE = {row["id"]: row["label"] for row in PEOPLE}


def merged(ai, first=None, second=None):
    first = {**{row["id"]: TRUE[row["id"]] for row in tool.names_for(PEOPLE, ai)}, **(first or {})}
    second = {**{row["id"]: TRUE[row["id"]] for row in tool.names_for(PEOPLE, ai, first)}, **(second or {})}
    final, record, problems = tool.merge_names(NAMES, VOCABULARY, ai, first, second)
    return {row["id"]: row["label"] for row in final}, record, problems


def test_claude_never_outvotes_a_person():
    ai = {**TRUE, "g0": "tofu", "g1": tool.UNSURE, "g2": None}
    labels, record, problems = merged(ai, {"g2": None}, {"g2": "garlic"})
    assert labels["g0"] == labels["g1"] == labels["g2"] == labels["m"] == "garlic" and problems == []
    assert record["claudeQuestioned"] == 3 and record["sample"] == 60 and record["checkedBySecond"] == 2  # the vague name and g2
    labels, record, _ = merged(ai, {"g0": "tofu"}, {"g0": "tofu"})
    assert labels["g0"] == labels["m"] == "tofu" and record["changedFromDatabase"] == 1  # two people do outvote the database
    labels, _, _ = merged(ai, {"g0": tool.checks.DONT_KNOW}, {"g0": tool.checks.DONT_KNOW})
    assert "g0" not in labels and "m" not in labels


def test_claude_is_no_vote_for_vague_names_and_too_many_differences_stop_the_merge():
    assert "v" not in merged(TRUE, {"v": "?"}, {"v": None})[0]
    sample = [row["id"] for row in tool.name_parts(PEOPLE, TRUE)[1]]
    assert merged(TRUE, dict.fromkeys(sample[:6], "?"))[2] == []
    assert "all names" in merged(TRUE, dict.fromkeys(sample[:7], "?"))[2][0]


def photo(number, label, category):
    return {"id": f"{label}-{category}-{number}", "file": f"images/{label}-{category}-{number}.jpg", "sha256": "0", "label": label, "category": category,
            "group": str(number), "source": "s", "licence": "l"}


PHOTOS = [photo(n, kind, "known") for kind in ("garlic", "carrot") for n in range(90)] + [photo(n, "unknown", kind) for kind in ("food", "tools") for n in range(70)]
SEES = {**{row["id"]: row["label"] for row in PHOTOS}, "garlic-known-3": "unknown", "unknown-food-5": "garlic", "unknown-food-6": tool.UNSURE}


def look(ai, wrong=(), earlier=None):
    groups, controls = tool.photo_sheet(PHOTOS, ai, earlier)
    clicks = [[g, item["id"]] for g, group in enumerate(groups) for item in group["items"]
              if (item["id"].startswith(group["ask"]) if group["ask"] else not item["id"].startswith("unknown")) != (item["id"] in wrong)]
    return {"study": "vision", "person": "A", "sheetSha256": tool.digest(groups), "statement": SAID, "clicks": clicks,
            "seen": [[item["id"] for item in group["items"]] for group in groups]}, controls


def test_hard_photos_go_to_a_person_and_a_failed_page_only_adds_checks():
    parts = {part["name"]: part for part in tool.photo_parts(PHOTOS, SEES)}
    assert len(parts["garlic"]["usable"]) == 66 and "garlic-known-3" not in {row["id"] for row in parts["garlic"]["usable"]}
    decided = {row["id"] for row in parts["food"]["decide"]}
    final, record, problems = tool.merge_photos(PHOTOS, SEES, look(SEES)[0])
    ids = {row["id"] for row in final}
    assert problems == [] and decided <= ids and record["controls"] == 40 and record["controlsMissed"] == 0 and record["perGroup"]["carrot"] == 66
    doubt = parts["carrot"]["usable"][0]["id"]
    page, _ = look(SEES, earlier={doubt: False})
    assert doubt in page["seen"][0] and tool.merge_photos(PHOTOS, SEES, page, {doubt: False})[2] == []


def test_controls_and_the_photo_sample_have_limits():
    _, controls = look(SEES)
    assert tool.merge_photos(PHOTOS, SEES, look(SEES, {key for _, key in controls[:2]})[0])[2] == []
    assert "control photos" in tool.merge_photos(PHOTOS, SEES, look(SEES, {key for _, key in controls[:3]})[0])[2][0]
    sample = [row["id"] for part in tool.photo_parts(PHOTOS, SEES) for row in part["sample"]]
    assert "all usable photos" in tool.merge_photos(PHOTOS, SEES, look(SEES, set(sample[:len(sample) // 10]))[0])[2][0]
    page = json.loads(tool.photo_page(PHOTOS, SEES, "A").split("const sheet=")[1].split(",key=")[0])
    assert set(page["groups"][0]["items"][0]) == {"id", "file"}


def test_a_session_sees_no_source_answer_and_no_batch_is_asked_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(tool.blind, "possible_answers", lambda study: VOCABULARY)
    (tmp_path / "cases.json").write_text(json.dumps(NAMES), encoding="utf-8")
    asked = []

    def claude(parts):
        asked.append(parts[0]["text"])
        if len(asked) == 2:
            raise ConnectionError("busy")
        return {"text": 'Here: {"1": "garlic", "2": "NONE", "3": "VAGUE", "4": "chives"}', "models": ["invented"]}
    monkeypatch.setattr(tool, "SESSIONS", 1)
    command = ["ask", "matching", "--data", str(tmp_path), "--out", str(tmp_path / "ai")]
    assert tool.main(command, claude) == 1 and not (tmp_path / "ai/answers.json").exists()
    assert tool.main(command, claude) == 0 and len(asked) == 4  # three batches, and the one without an answer again
    assert not any(word in text for text in asked for word in ("PUBLIC_DATABASE", "WRITTEN_BY_ASSISTANT", "g0:", "alias"))
    answers = json.loads((tmp_path / "ai/answers.json").read_text())["answers"]
    order = [row["id"] for row in tool.mixed(PEOPLE, "matching")]
    assert [answers[key] for key in order[:5]] == ["garlic", None, "?", tool.UNSURE, tool.UNSURE]
    monkeypatch.setattr(tool, "EFFORT", "low")
    assert tool.main(command, claude) == 1  # other settings cannot continue the same answers


def test_without_people_a_source_answer_stays_or_the_case_is_left_out(tmp_path, monkeypatch):
    one = {**TRUE, "g0": "tofu", "g1": "tofu", "v": "?"}
    final, record = tool.names_by_ai(NAMES, VOCABULARY, one, {**TRUE, "g0": "tofu", "v": None})
    labels = {row["id"]: row["label"] for row in final}
    assert labels["g1"] == "garlic" and not {"g0", "m", "v"} & labels.keys() and record["answersChanged"] == 0  # both say tofu: left out, not changed

    ids = {kind: [row["id"] for row in group["items"]] for group in tool.plain_groups(PHOTOS) for kind in [group["name"]]}
    first = {row["id"]: row["label"] for row in PHOTOS}
    second = {**first, **dict.fromkeys(ids["garlic"][:40], tool.UNSURE), **dict.fromkeys(ids["food"][:3], "garlic")}
    second[ids["carrot"][1]] = "unknown"
    doubt = {ids["carrot"][0]: False, ids["garlic"][0]: False, ids["tools"][0]: False}
    photos, record = tool.photos_by_ai(PHOTOS, {**first, ids["food"][0]: "garlic"}, second, doubt)
    used = {row["id"] for row in photos}
    assert record["perGroup"]["garlic"] == {"photos": 90, "used": 60, "usedWithOneSession": 10, "doubtedByPerson": 1}
    assert record["perGroup"]["carrot"]["used"] == 66 and ids["carrot"][1] not in used and not used & doubt.keys()
    assert ids["food"][0] not in used and {ids["food"][1], ids["food"][2]} <= used

    (tmp_path / "cases.json").write_text(json.dumps(NAMES), encoding="utf-8")
    monkeypatch.setattr(tool.blind, "possible_answers", lambda study: VOCABULARY)
    for name, model in (("a", tool.MODEL), ("b", tool.MODEL)):
        (tmp_path / f"{name}.json").write_text(json.dumps({"study": "matching", "answeredBy": "AI", "model": model, "answers": TRUE,
                                                            "cases": tool.digest([row["id"] for row in tool.cases_of("matching", tmp_path)])}), encoding="utf-8")
    command = ["merge-ai", "matching", "--data", str(tmp_path), "--ai", str(tmp_path / "a.json"), "--second-ai", str(tmp_path / "b.json"), "--out", str(tmp_path / "out")]
    assert tool.main(command) == 1 and not (tmp_path / "out").exists()  # the same model twice is no second opinion


def test_a_malay_sentence_with_another_reading_needs_a_reference(tmp_path):
    foods = {"garlic": {"en": "garlic", "ms": "bawang putih"}, "tofu": {"en": "tofu", "ms": "tauhu"}}
    (tmp_path / "foods.json").write_text(json.dumps(foods), encoding="utf-8")
    rows = [{"id": f"R00{n}-1", "text": "t", "language": "ms", "category": "c", "origin": "o",
             "expected": {"outcome": "PARSED", "fields": {"budget": "20.00", "servings": 2, "allergies": ["garlic"]}}} for n in (1, 2)]
    (tmp_path / "cases.json").write_text(json.dumps(rows), encoding="utf-8")
    good = {"facts": {"budget": 20, "servings": 2, "allergies": ["Garlic"]}, "ask": False, "natural": "yes", "comment": ""}
    bad = {**good, "facts": {**good["facts"], "allergies": [], "excluded_ingredients": ["garlic"]}, "natural": "unsure"}
    differ, words = tool.malay_report(tmp_path, {"messages": {"R001-1": good, "R002-1": bad}, "words": {"bawang putih": "garlic", "tauhu": "bean"}})
    assert list(differ) == ["R002-1"] and len(differ["R002-1"]["why"]) == 3 and list(words) == ["tauhu"]


@pytest.mark.parametrize("value", ["", None, "Garlic maybe", 3])
def test_an_unclear_answer_is_unsure(value):
    assert tool.read_answer("matching", value) == tool.UNSURE
