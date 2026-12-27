"""Blind labelling, with invented names only."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_labels as tool  # noqa: E402

ROWS = [{"id": f"n{n}", "text": text, "label": label, "language": "en", "kind": "alias", "group": "g", "origin": "INVENTED"}
        for n, (text, label) in enumerate((("</script><b>garlic", "garlic"), ("white block", "tofu"), ("soap", None)), 1)]


def answers(person, labels, **changes):
    statement = {**dict.fromkeys(tool.STATEMENT, True), "date": "2027-01-10", "remark": "", **changes}
    return {"study": "matching", "person": person, "sheetSha256": tool.digest(tool.items("matching", ROWS)), "statement": statement,
            "labels": dict(zip(("n1", "n2", "n3"), labels)), "notes": {}}


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "cases.json").write_text(json.dumps(ROWS), encoding="utf-8")

    def save(name, value):
        (tmp_path / name).write_text(json.dumps(value), encoding="utf-8")
        return str(tmp_path / name)
    return tmp_path, save


def test_the_page_shows_no_proposal_and_a_name_cannot_break_it():
    page = tool.page("matching", ROWS, "someone")
    assert page.count("</script>") == 1 and "INVENTED" not in page and '"label"' not in page and "__" not in page
    assert set(json.loads(page.split("const sheet=")[1].split(",key=")[0])["items"][0]) == {"id", "text"}


def test_agreement_decides_and_differences_wait_for_a_third_person(folder, capsys):
    path, save = folder
    arguments = ["merge", "matching", "--data", str(path), "--first", save("a.json", answers("A", ["garlic", "tofu", "tofu"])),
                 "--second", save("b.json", answers("B", ["garlic", "?", "tofu"]))]
    assert tool.main([*arguments, "--out", str(path / "one")]) == 0
    assert not (path / "one/cases.json").exists() and len(json.loads((path / "one/to-settle.json").read_text())["cases"]) == 1
    settled = save("c.json", {"person": "C", "labels": {"n2": "?"}})
    assert tool.main([*arguments, "--settled", settled, "--out", str(path / "two")]) == 0
    assert [row["label"] for row in json.loads((path / "two/cases.json").read_text())] == ["garlic", "?", "tofu"]
    record = json.loads((path / "two/record.json").read_text())
    assert record["differentFromTheProposal"] == 2 and record["agreed"] == 2 and "soap" not in capsys.readouterr().out
    settled = save("d.json", {"person": "A", "labels": {"n2": "?"}})
    assert tool.main([*arguments, "--settled", settled, "--out", str(path / "three")]) == 1


@pytest.mark.parametrize("change", [{"choseEveryAnswerMyself": False}, {"sawNoAnswers": None}, {"date": ""}])
def test_an_incomplete_statement_is_refused(folder, capsys, change):
    path, save = folder
    assert tool.main(["merge", "matching", "--data", str(path), "--first", save("a.json", answers("A", ["garlic", "tofu", None], **change)),
                      "--second", save("b.json", answers("B", ["garlic", "tofu", None])), "--out", str(path / "out")]) == 1
    assert "statement" in capsys.readouterr().err and not (path / "out").exists()


def test_one_person_cannot_be_both(folder):
    with pytest.raises(tool.Refused):
        tool.merge("matching", ROWS, answers("A", ["garlic"] * 3), answers("a ", ["garlic"] * 3))


def test_photos_that_are_unclear_are_left_out():
    rows = [{"id": f"n{n}", "file": f"images/{n}.jpg", "sha256": str(n), "label": "carrot"} for n in (1, 2, 3)]
    final, _, record = tool.merge("vision", rows, answers("A", ["carrot", None, "?"]), answers("B", ["carrot", None, "?"]))
    assert [row["label"] for row in final] == ["carrot", "unknown"] and record["leftOut"] == 1
