import json
from pathlib import Path


def test_development_annotations_use_catalog_knowledge_and_unique_cases():
    fixtures = Path(__file__).parent / "fixtures"
    dataset = json.loads((fixtures / "phase2_development_cases.json").read_text(encoding="utf-8"))
    snapshot = json.loads((fixtures / "phase2_snapshot.json").read_text(encoding="utf-8"))
    names = {item["name"] for item in snapshot["ingredients"]}
    cases = dataset["cases"]
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["expectedFeasibility"] for case in cases} == {
        "FEASIBLE", "INFEASIBLE", "NEEDS_CLARIFICATION",
    }
    assert dataset["referenceTime"] == snapshot["referenceTime"]
    for case in cases:
        assert case["text"] and case["catalogCondition"]
        assert case["expectedFields"]["servings"] > 0
        assert set(case["expectedMatches"].values()) <= names
