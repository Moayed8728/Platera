"""How firm a Phase 6 result is, with invented counts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase6_firmness as tool  # noqa: E402

RULES = {"criteria": [{"id": "M1", "metric": "namesCorrect", "at": "least", "value": 0.8}, {"id": "M2", "metric": "unsupportedAccepted", "at": "most", "value": 0.05},
                      {"id": "M3", "metric": "betterThanBestSimpleMethod"}]}


def report(right, accepted, this, other):
    met = [right >= 320, accepted <= 5, tool.better(this, other)]
    measured = [None, None, {"simple": {"onlyThis": this, "onlyOther": other}}]
    return {"methods": {"m": {"namesCorrect": {"count": right, "of": 400}, "unsupportedAccepted": {"count": accepted, "of": 100}}},
            "decisions": {"m": {"rules": [{"rule": r["id"], "met": ok, "measured": value} for r, ok, value in zip(RULES["criteria"], met, measured)]}}}


def numbers(*counts):
    return [entry["wrongAnswersToChange"] for entry in tool.firmness(RULES, report(*counts))["m"]]


def test_counts_the_wrong_answers_that_would_change_a_rule():
    assert tool.better(6, 0) and not tool.better(5, 0) and not tool.better(5, 1)
    assert numbers(320, 5, 6, 0) == [1, 1, 1]
    assert numbers(330, 0, 40, 10)[:2] == [11, 6]
    assert numbers(310, 9, 5, 5)[:2] == [10, 4]
    assert numbers(310, 9, 5, 0)[2] == 1
