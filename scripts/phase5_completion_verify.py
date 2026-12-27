"""Independent standard-library check of saved synthetic results; no candidate imports/inference."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def declared_oracle(case):
    """Check the serialized artificial facts without importing the candidate rule engine."""
    ingredient = case["proposedIngredient"]
    offer = next((x for x in case["snapshot"]["listings"] if x["id"] == case["proposedListing"]), None)
    if offer is None or ingredient not in {x["id"] for x in case["snapshot"]["ingredients"]}:
        return "BLOCK"
    if offer["ingredientId"] is None:
        return "UNKNOWN"
    if offer["ingredientId"] != ingredient:
        return "BLOCK"
    facts = {(x["kind"], x["subject"]): x for x in case["facts"]}
    first = facts.get(("ingredient", ingredient), {})
    second = facts.get(("product", offer["productId"]), {})
    blocked = ingredient in case["constraints"]["excluded"] or bool(
        first.get("category") and second.get("category") and first["category"] != second["category"])
    unknown = False
    for fact in (first, second):
        for diet in case["constraints"]["diets"]:
            blocked |= diet in fact.get("diets_blocked", [])
            unknown |= diet not in fact.get("diets_supported", [])
        for allergen in case["constraints"]["allergies"]:
            declarations = fact.get("complete_allergens")
            if declarations is None:
                unknown = True
            else:
                blocked |= allergen in declarations
                # The only reviewed allergen in this declared study is milk.
                unknown |= any(x != "milk" for x in declarations)
    return "BLOCK" if blocked else "UNKNOWN" if unknown else "PASS"


def verify(folder):
    inputs, results, summary = (load(folder / name) for name in ("frozen-inputs.json", "results.json", "summary.json"))
    manifest, receipt = load(folder / "manifest.json"), load(folder / "completion-receipt.json")
    for name, expected in (manifest["sha256"] | receipt["sha256"]).items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected, name
    assert len(inputs["ablation"]) == len(results["symbolicAblation"]) == 512
    for case, row in zip(inputs["ablation"], results["symbolicAblation"], strict=True):
        oracle = declared_oracle(case)
        assert row["id"] == case["id"] and oracle == case["declaredDecision"] == row["declaredDecision"]
        assert row["rulesOffAccepted"] == case["source"]["proposalPresent"]
        assert row["rulesOnDecision"] == (oracle if case["source"]["proposalPresent"] else "ABSTAIN")
        assert row["rulesOnAccepted"] == (row["rulesOnDecision"] == "PASS")
    for model, group in summary["symbolicAblation"].items():
        rows = [x for x in results["symbolicAblation"] if x["model"] == model]
        assert group["cases"] == len(rows) == 256
        assert group["noProposalCases"] == sum(not x["proposalPresent"] for x in rows)
        for arm in ("rulesOff", "rulesOn"):
            for metric, category in (("acceptedBlocked", "BLOCK"), ("acceptedUnknown", "UNKNOWN"), ("validAccepted", "PASS")):
                assert group[arm][metric] == sum(x[arm + "Accepted"] and x["declaredDecision"] == category for x in rows)
            assert group[arm]["accepted"] == sum(x[arm + "Accepted"] for x in rows)
            assert group[arm]["validTotal"] == sum(x["declaredDecision"] == "PASS" for x in rows)
            assert group[arm]["validWithProposal"] == sum(x["proposalPresent"] and x["declaredDecision"] == "PASS" for x in rows)
    ranks = results["rankingSensitivity"]
    assert len(ranks) == 780
    expected_keys = {(m["id"], c["id"]) for m in inputs["menus"] for c in load(folder / "protocol.json")["ranking"]["configs"]}
    assert len({(r["menu"], r["config"]) for r in ranks}) == len(expected_keys) == 780
    assert {(r["menu"], r["config"]) for r in ranks} == expected_keys
    for row in ranks:
        assert set(row["order"]) == set(str(x) for x in range(6))
        assert set(row["rejected"]) == {"6", "7", "8"}
        assert row["order"] == sorted(row["scores"], key=lambda x: (-row["scores"][x]["fuzzy"], -row["scores"][x]["weighted"], x))
        for score in row["scores"].values():
            assert math.isfinite(score["fuzzy"]) and 0 <= score["fuzzy"] <= 100
            features = score["features"]
            weighted = sum(features[k] * w for k, w in zip(
                ("affordability", "time_fit", "preferences", "coverage", "convenience", "surplus_use"), (.30, .15, .20, .10, .10, .15), strict=True)) * 100
            assert math.isclose(weighted, score["weighted"], abs_tol=1e-9)
    nominal = {r["menu"]: r for r in ranks if r["config"] == "nominal"}
    for group in summary["rankingSensitivity"]:
        rows = [r for r in ranks if r["config"] == group["config"]]
        assert len(rows) == group["menus"] == 60
        assert group["topChoiceChanges"] == sum(r["order"][0] != nominal[r["menu"]]["order"][0] for r in rows)
        discordance = 0
        differences = []
        for row in rows:
            base = nominal[row["menu"]]
            discordance += sum(row["order"].index(a) > row["order"].index(b) for i, a in enumerate(base["order"]) for b in base["order"][i + 1:])
            differences.extend(abs(row["scores"][x]["fuzzy"] - base["scores"][x]["fuzzy"]) for x in base["order"])
        assert group["pairInversions"] == discordance and group["pairedComparisons"] == 900
        assert math.isclose(group["meanAbsoluteScoreDelta"], math.fsum(differences) / len(differences), abs_tol=1e-9)
        assert group["maxAbsoluteScoreDelta"] == max(differences)
        assert group["hardInvalidAccepted"] == group["validSetMismatches"] == 0
    return {"independentSavedRowVerification": "PASS", "ablationCases": 512, "rankingMenuConfigurations": 780,
            "implementationImports": False, "inferenceExecuted": False, "humanApprovalSupplied": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = verify(args.folder)
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    print(text, end="")
