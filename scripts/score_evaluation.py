"""Compare a complete prediction file with the synthetic evaluation fixture."""
import argparse
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def indexed(rows, label):
    entries = {row["id"]: row for row in rows}
    if len(entries) != len(rows):
        raise ValueError(f"Duplicate case IDs in {label}")
    return entries


def count_annotations(expected, observed):
    return sum(observed.get(key) == value for key, value in expected.items())


def score(cases, predictions):
    if cases.keys() != predictions.keys():
        missing = sorted(cases.keys() - predictions.keys())
        extra = sorted(predictions.keys() - cases.keys())
        raise ValueError(f"Prediction IDs differ. Missing: {missing}; extra: {extra}")

    counts = {name: [0, 0] for name in ("extraction", "matching", "basketValidity", "suitability")}
    failed = []
    for case_id, case in cases.items():
        prediction = predictions[case_id]
        for annotation, metric in (("fields", "extraction"), ("matches", "matching")):
            expected = case.get(annotation, {})
            counts[metric][0] += count_annotations(expected, prediction.get(annotation, {}))
            counts[metric][1] += len(expected)
        outcome_agrees = prediction["outcome"] == case["expectedOutcome"]
        basket_agrees = prediction["basket"] == case["expectedBasket"]
        if case_id.startswith("B"):
            counts["basketValidity"][0] += outcome_agrees and basket_agrees
            counts["basketValidity"][1] += 1
        top = prediction["topRecipeId"]
        acceptable = case["suitableRecipeIds"]
        suitable = outcome_agrees and (top in acceptable if acceptable else top is None)
        counts["suitability"][0] += suitable
        counts["suitability"][1] += 1
        if not all((outcome_agrees, basket_agrees, suitable)):
            failed.append(case_id)

    results = {
        metric: {"correct": passed, "total": total, "rate": passed / total if total else None}
        for metric, (passed, total) in counts.items()
    }
    return {"metrics": results, "outcomeBasketOrSuitabilityFailures": failed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("predictions")
    args = parser.parse_args()
    try:
        result = score(indexed(load(args.dataset)["cases"], "dataset"),
                       indexed(load(args.predictions), "predictions"))
    except (OSError, KeyError, ValueError, TypeError) as error:
        parser.exit(2, f"Invalid evaluation input: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
