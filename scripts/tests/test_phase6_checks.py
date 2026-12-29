"""The lighter answer checks of amendment 1, with invented names and photo ids only."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_checks as tool  # noqa: E402

SAID = {**dict.fromkeys(tool.STATEMENT, True), "date": "2027-01-10", "remark": ""}


def name(key, text, label, origin="PUBLIC_DATABASE", **more):
    return {"id": key, "text": text, "label": label, "language": "en", "kind": "alias", "group": "g", "origin": origin, **more}


VOCABULARY = {"garlic": "garlic", "tofu": "tofu"}
NAMES = [name("a", "clove bulb", "garlic"), name("b", "white block", "tofu"), name("c", "something", "?", "WRITTEN_BY_ASSISTANT"),
         name("d", "grlic", "garlic", "MACHINE_MADE", base="garlic"), name("e", "organic white block", "tofu", "MACHINE_MADE", base="white block"),
         name("f", "bean cake 1 kg", "tofu", "MACHINE_MADE", base="bean cake")]


def test_variants_follow_their_original_and_a_proposal_is_no_vote():
    people = tool.names_to_check(NAMES, VOCABULARY)
    assert [row["id"] for row in people] == ["a", "b", "c", "B-f"]  # d needs nobody, e follows b, f needs its original
    first = {"a": "garlic", "b": None, "c": "?", "B-f": "tofu"}
    needed = [row["id"] for row in tool.second_names(people, first)]
    assert {"b", "c"} <= set(needed)
    second = {**{key: first[key] for key in needed}, "b": None, "c": None}
    final, record = tool.merge_names(NAMES, VOCABULARY, first, second)
    labels = {row["id"]: row["label"] for row in final}
    assert labels == {"a": "garlic", "b": None, "d": "garlic", "e": None, "f": "tofu"}  # two people outvote the source, also for e
    assert record["noMajority"] == 1 and record["answersFromOriginalName"] == 3
    with pytest.raises(tool.Refused):
        tool.merge_names(NAMES, VOCABULARY, first, {})


def test_not_knowing_is_no_vote_and_two_of_them_do_not_agree(tmp_path, monkeypatch):
    monkeypatch.setattr(tool.blind, "possible_answers", lambda study: VOCABULARY)
    people = tool.names_to_check(NAMES, VOCABULARY)
    first = {"a": tool.DONT_KNOW, "b": tool.DONT_KNOW, "c": tool.DONT_KNOW, "B-f": "tofu"}
    needed = {row["id"] for row in tool.second_names(people, first)}
    assert {"a", "b", "c"} <= needed
    second = {**{key: first[key] for key in needed}, "a": "garlic", "b": tool.DONT_KNOW, "c": tool.DONT_KNOW}
    final, record = tool.merge_names(NAMES, VOCABULARY, first, second)
    assert {row["id"]: row["label"] for row in final} == {"a": "garlic", "d": "garlic", "f": "tofu"}  # b, c and the variant e are left out
    assert record["noMajority"] == 2 and record["notKnown"] == [3, 2]

    page = tool.names_page(people, "A", True)
    assert page.count('id="dk"') == 1 and "lookup" not in tool.names_page(people, "A", False)
    said = {**dict.fromkeys(tool.blind.STATEMENT, True), "date": "2027-01-10"}
    answers = {"study": "matching", "person": "A", "sheetSha256": tool.digest(tool.blind.items("matching", people)), "statement": said,
               "labels": {"a": "?", "b": "?", "c": None, "B-f": "tofu"}, "notes": {"a": tool.DONT_KNOW, "b": "too general"}}
    path = tmp_path / "a.json"
    path.write_text(json.dumps(answers), encoding="utf-8")
    with pytest.raises(tool.Refused, match="lookedUpAsAllowed"):
        tool.read_names(path, people, True)
    path.write_text(json.dumps({**answers, "statement": {**said, "lookedUpAsAllowed": True}}), encoding="utf-8")
    assert tool.read_names(path, people, True) == {"a": tool.DONT_KNOW, "b": "?", "c": None, "B-f": "tofu"}


def photo(number, label, category):
    return {"id": f"{label}-{category}-{number}", "file": f"images/{label}-{category}-{number}.jpg", "sha256": "0", "label": label, "category": category,
            "group": str(number), "source": "s", "licence": "l"}


PHOTOS = [photo(n, "garlic", "known") for n in range(90)] + [photo(n, "unknown", "food") for n in range(70)]
BAD = {"garlic-known-3", "garlic-known-7", "unknown-food-5"}  # not garlic; and garlic in the background


def look(rows, person, second=None, careless=False):
    """A person who sees what is there. A careless one clicks everything in the garlic part and nothing in the other."""
    sheet, seen, clicks = tool.sheet_of(rows, person, second), [], []
    for g, group in enumerate(sheet["groups"]):
        shown, good = [], 0
        for item in group["items"]:
            has = item["id"].startswith("garlic") != (item["id"] in BAD)
            click = bool(group["ask"]) if careless else has
            shown.append(item["id"])
            clicks += [[g, item["id"]]] if click else []
            good += click == bool(group["ask"])
            if group["wanted"] and good >= group["wanted"]:
                break
        seen.append(shown)
    return {"study": "vision", "person": person, "sheetSha256": tool.digest(sheet["groups"]), "statement": SAID, "seen": seen, "clicks": clicks}


def run(tmp_path, first, second):
    (tmp_path / "images").mkdir(exist_ok=True)
    for row in PHOTOS:
        (tmp_path / row["file"]).write_bytes(b"x")
    for key, value in (("cases", PHOTOS), ("a", first), ("b", second)):
        (tmp_path / f"{key}.json").write_text(json.dumps(value), encoding="utf-8")
    code = tool.main(["merge", "vision", "--data", str(tmp_path), "--first", str(tmp_path / "a.json"), "--second", str(tmp_path / "b.json"),
                      "--out", str(tmp_path / "out")])
    return code, tmp_path / "out"


def kept(found):
    return {key for key, value in tool.by_group(found, PHOTOS)[0].items() if value}


def test_photos_that_do_not_fit_are_left_out(tmp_path):
    first = look(PHOTOS, "A")
    code, out = run(tmp_path, first, look(PHOTOS, "B", kept(first)))
    ids = {row["id"] for row in json.loads((out / "cases.json").read_text())}
    assert code == 0 and not ids & BAD and sum(key.startswith("garlic") for key in ids) >= 60 and len(list((out / "images").iterdir())) == len(ids)


@pytest.mark.parametrize("who", ["first", "second"])
def test_careless_clicking_is_noticed_by_the_control_photos(tmp_path, who):
    first = look(PHOTOS, "A", careless=who == "first")
    code, out = run(tmp_path, first, look(PHOTOS, "B", kept(first), careless=who == "second"))
    assert code == 1 and "control photos" in (out / "record.json").read_text() and not (out / "cases.json").exists()


def test_unfinished_unsigned_or_double_answers_are_refused(tmp_path, capsys):
    first = look(PHOTOS, "A")
    second = look(PHOTOS, "B", kept(first))
    for number, (one, two, reason) in enumerate((({**first, "seen": [first["seen"][0][:12], *first["seen"][1:]]}, second, "not finished"),
                                                 (first, {**second, "statement": {**SAID, "doNotDevelopModels": False}}, "statement"),
                                                 (first, {**second, "person": "a"}, "different people"))):
        (tmp_path / str(number)).mkdir()
        assert run(tmp_path / str(number), one, two)[0] == 1 and reason in capsys.readouterr().err


def test_the_photo_page_does_not_show_what_is_a_control():
    page = tool.photo_page(PHOTOS, "someone")
    sheet = json.loads(page.split("const sheet=")[1].split(",key=")[0])
    assert page.count("</script>") == 1 and "__" not in page
    assert set(sheet["groups"][0]) == {"ask", "wanted", "items"} and set(sheet["groups"][0]["items"][0]) == {"id", "file"}
