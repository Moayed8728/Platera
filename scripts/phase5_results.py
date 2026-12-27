"""Turn the raw final results into a summary that is safe to publish. Standard library only.

    python scripts/phase5_results.py --out docs/evaluation/phase5/final-results.json

The raw matching result lists held-out names with their answers, so keep it out of Git and share this summary instead.
Only the fields named here are copied: counts, metrics, intervals and latency. The pass rules are the signed ones in
final-test-protocol.json. A pass never switches a model on; that needs a separate written decision by the project lead.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import final_test_gate as gate  # noqa: E402

MINIMUM_NAMES = 0.80
TEAM_TARGET = 0.85
MOST_UNKNOWN_SCENES = 10
UNKNOWN_SCENES = 200
KEEP_OFF = "KEEP_OFF"
CONSIDER = "MAY_BE_CONSIDERED"


def pick(value, *names):
    return {name: value[name] for name in names}


def overlap(first, second):
    return first[0] <= second[1] and second[0] <= first[1]


def matching(raw, protocol):
    study = protocol["matching"]
    if raw["testScored"] is not True or raw["protocol"] != protocol["protocol"] or raw["splitSha256"] != study["splitSha256"]:
        raise ValueError("This is not the declared final matching result")
    if sorted(raw["methods"]) != sorted(study["methods"]):
        raise ValueError("The matching result does not hold exactly the declared methods")
    methods = {}
    for name in study["methods"]:
        test = raw["methods"][name]["test"]
        methods[name] = {"names": pick(test["mention"], "correct", "mentions", "accuracy", "wilson95"),
                         "pairs": pick(test["pair"], "pairs", "accuracy", "precision", "recall", "f1", "confusion"),
                         "errorRates": test["errorRates"], "namesByKind": test["mentionSlices"],
                         "latencyPerPair": test["latencyPerPair"]}
    decisions = {}
    for name in ("ann", "dnn"):
        methods[name]["proposalsByKind"] = raw["methods"][name]["testProposals"]["byKind"]
        names = methods[name]["names"]
        decisions[name] = {
            "criterion": "At least 80% of names answered correctly", "criterionMet": names["accuracy"] >= MINIMUM_NAMES,
            "teamTarget85Met": names["accuracy"] >= TEAM_TARGET,
            "recommendation": CONSIDER if names["accuracy"] >= MINIMUM_NAMES else KEEP_OFF,
            "againstSimpleMethods": {
                other: "no clear difference" if overlap(names["wilson95"], methods[other]["names"]["wilson95"])
                else "better" if names["accuracy"] > methods[other]["names"]["accuracy"] else "worse"
                for other in study["methods"] if other not in ("ann", "dnn")}}
    return {"protocolSha256": gate.digest(protocol, "matching"), "methods": methods}, decisions


def image(raw, protocol):
    study = protocol["image"]
    if (raw["testScored"], raw["oodScored"]) != (True, True) or raw["protocolSha256"] != gate.digest(protocol, "image"):
        raise ValueError("This is not the declared final image result")
    unknown, known = raw["unknown"], raw["knownTest"]
    scenes = unknown["scenesAccepted"]
    if scenes["of"] != UNKNOWN_SCENES:
        raise ValueError("The image result does not cover the 200 declared unknown scenes")
    summary = {"protocolSha256": raw["protocolSha256"], "modelVersion": raw["modelVersion"],
               "manifestSha256": study["manifestSha256"],
               "known": pick(known, "unreadable", "withoutRejection", "withRejection", "latencyPerImage"),
               "unknown": pick(unknown, "photos", "unreadable", "photosAccepted", "acceptedAs", "scenesAccepted", "perCategory"),
               "baselinesWithoutRejection": {name: entry["test"] for name, entry in raw["baselinesWithoutRejection"].items()}}
    met = scenes["count"] <= MOST_UNKNOWN_SCENES
    return summary, {"cnn": {"criterion": "At most 10 of 200 unknown scenes accepted", "criterionMet": met,
                             "recommendation": CONSIDER if met else KEEP_OFF}}


def summarise(protocol, root=ROOT):
    report = {"protocol": protocol["protocol"], "activation": "None. Only a separate written decision by the project lead switches a model on.",
              "rawResultSha256": {}, "decisions": {}}
    for name, reader in (("matching", matching), ("image", image)):
        path = root / protocol[name]["resultFile"]
        if not path.is_file():
            report[name] = "NOT_RUN"
            continue
        if not path.stat().st_size:
            report[name] = "STARTED_BUT_NOT_FINISHED: the one run is used and there is no result"
            continue
        report[name], decisions = reader(gate.load(path), protocol)
        report["rawResultSha256"][name] = gate.sha(path)
        report["decisions"].update(decisions)
    return report


def table(report):
    lines = []
    if isinstance(report["matching"], dict):
        lines += ["| Method | Names correct (95% interval) | Accuracy | Precision | Recall | F1 | TP / FP / FN / TN | Median time |",
                  "|---|---|---|---|---|---|---|---|"]
        for name, entry in report["matching"]["methods"].items():
            names, pairs, counts = entry["names"], entry["pairs"], entry["pairs"]["confusion"]
            low, high = names["wilson95"]
            lines.append(f"| {name} | {names['correct']} of {names['mentions']} ({low:.0%}–{high:.0%}) | "
                         + " | ".join(f"{pairs[key]:.3f}" for key in ("accuracy", "precision", "recall", "f1"))
                         + f" | {counts['tp']} / {counts['fp']} / {counts['fn']} / {counts['tn']} | {entry['latencyPerPair']['p50_us']} us |")
        lines.append("")
    if isinstance(report["image"], dict):
        known, unknown = report["image"]["known"], report["image"]["unknown"]["scenesAccepted"]
        lines += ["| CNN | Result |", "|---|---|",
                  f"| Known photos without rejection | accuracy {known['withoutRejection']['accuracy']:.3f}, macro F1 {known['withoutRejection']['macroF1']:.3f} |",
                  f"| Known photos accepted | {known['withRejection']['accepted']['count']} of {known['withRejection']['accepted']['of']} |",
                  f"| Unknown scenes accepted | {unknown['count']} of {unknown['of']} |",
                  f"| Median time per photo | {known['latencyPerImage']['p50_us']} us |"]
        lines += [f"| Baseline {name}, macro F1 | {entry['macroF1']:.3f} |"
                  for name, entry in report["image"]["baselinesWithoutRejection"].items()] + [""]
    lines += [f"{name}: {entry['recommendation']} ({entry['criterion']}: {'met' if entry['criterionMet'] else 'not met'})"
              for name, entry in report["decisions"].items()]
    lines += [f"{name}: {report[name]}" for name in ("matching", "image") if isinstance(report[name], str)]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        report = summarise(gate.load(gate.PROTOCOL))
    except ValueError as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(table(report))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
