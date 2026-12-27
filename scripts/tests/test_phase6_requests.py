"""The request generator writes answers that follow from the sentence."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import phase6_requests as requests  # noqa: E402

PATTERNS = json.loads((ROOT / "docs/evaluation/phase6/request-patterns-development.json").read_text(encoding="utf-8"))


def test_every_stated_fact_is_in_the_sentence():
    rows = requests.cases(PATTERNS, 6, 2)
    assert len({row["text"] for row in rows}) == len(rows) and rows == requests.cases(PATTERNS, 6, 2)
    for row in rows:
        fields, words = row["expected"]["fields"], PATTERNS["foods"]
        if "budget" in fields:
            assert fields["budget"].removesuffix(".00") in row["text"]
        if "servings" in fields:
            assert str(fields["servings"]) in row["text"]
        for name in ("preferred_ingredients", "excluded_ingredients", "allergies"):
            for food in fields.get(name, []):
                assert words[food]["ms" if row["language"] == "ms" else "en"] in row["text"]


def test_the_parser_never_loses_or_reverses_a_restriction_silently():
    metrics, _ = requests.score_nlp(rows := requests.cases(PATTERNS, 6, 4), requests.parse(PATTERNS, rows))
    assert metrics["unsafeReadings"]["count"] == 0


def test_the_printed_report_contains_no_request(capsys):
    assert requests.main(["--patterns", str(ROOT / "docs/evaluation/phase6/request-patterns-development.json"), "--each", "1"]) == 0
    report = capsys.readouterr().out
    assert json.loads(report)["patterns"] == 48 and "orang" not in report and "R001" not in report
