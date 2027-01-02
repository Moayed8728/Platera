"""Score the checked-in Phase 6 development controls and exposed regressions only."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
from time import perf_counter_ns
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.snapshot import Ingredient
from app.understanding import _understand_english
from app.understanding_v5 import understand_request as v5
from app.understanding_v6 import understand_request as v6
from app.understanding_v7 import understand_request as v7
from app.understanding_v7_2 import understand_request as v7_2
from app.understanding_v8 import VERSION, understand_request as v8
from phase6_evaluation import fields_equal, harmonic, latency, paired, rate, ratio, score_nlp
from phase6_requests import FIELDS as PROTOCOL_FIELDS, cases as pattern_cases

SOURCE = ROOT / "docs/evaluation/phase6"
FIXTURE = SOURCE / "nlp-v8-development.psv"
CONFIRMATION = SOURCE / "nlp-v8-confirmation.psv"
FINAL = SOURCE / "nlp-v8-final-controls.psv"
CORPORA = {"development": FIXTURE, "confirmation": CONFIRMATION, "final": FINAL}
PATTERNS = SOURCE / "request-patterns-development.json"
READINESS = SOURCE / "readiness-request-cases.json"
FIELDS = (*PROTOCOL_FIELDS, "meal_types", "pantry", "allergy_statement")
METHODS = {"Phase 5": _understand_english, "V5": v5, "V6": v6, "V7 dev1": v7,
           "V7 dev2": v7_2, "V8 final1": v8}
V8 = "V8 final1"
SAFETY = ("allergies", "dietary_requirements", "excluded_ingredients", "required_ingredients", "allergy_statement")
EMPTY = (None, [], "", "UNPROVIDED")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def title_key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def development_rows(path=FIXTURE):
    with path.open(encoding="utf-8", newline="") as file:
        items = list(csv.DictReader(file, delimiter="|"))
    rows = [{key: item[key] for key in ("id", "text", "language", "category", "clarification")} | {"expected": {
        "outcome": item["outcome"], "fields": json.loads(item["required fields"]), "mustAsk": item["outcome"] != "PARSED",
    }} for item in items]
    for row in rows:
        if (set(row["expected"]["fields"]) - set(FIELDS) or row["language"] not in {"en", "ms", "mixed"}
                or row["expected"]["outcome"] not in {"PARSED", "NEEDS_CLARIFICATION", "INVALID_INPUT"}):
            raise ValueError("Invalid development annotation")
    if len({row["id"] for row in rows}) != len(rows) or len({title_key(row["text"]) for row in rows}) != len(rows):
        raise ValueError("Duplicate development case")
    return rows


def pick_fields(found, keys):
    return {key: val for key, val in found.model_dump(include=set(keys)).items() if val not in EMPTY}


def same_field(field, first, second):
    if field == "pantry" and isinstance(first, list) and isinstance(second, list):
        # Missing quantities and explicit null quantities express the same unresolved fact.
        def normalize(items):
            return sorted((item["ingredient"], item.get("quantity") or "", item.get("unit") or "") for item in items)
        return normalize(first) == normalize(second)
    return fields_equal(first, second)


def classify(field, expected, actual):
    if field in expected and field in actual:
        return "hit" if same_field(field, expected[field], actual[field]) else "wrong"
    if field in expected:
        return "missed"
    if field in actual:
        return "invented"
    return "absent"


def summarize_fields(counts):
    precision = ratio(counts["hit"], counts["hit"] + counts["invented"] + counts["wrong"])
    recall = ratio(counts["hit"], counts["hit"] + counts["missed"] + counts["wrong"])
    return {"precision": precision, "recall": recall, "f1": harmonic(precision, recall),
            "accuracy": ratio(counts["hit"] + counts["absent"], counts.total()),
            **{key: counts[key] for key in ("hit", "absent", "wrong", "missed", "invented")}}


def run(rows, foods, method, fields):
    method("RM30 for two", foods)
    outcomes = {}
    for row in rows:
        start = perf_counter_ns()
        found = method(row["text"], foods)
        elapsed = (perf_counter_ns() - start) / 1_000_000
        evidence = found.evidence + found.unresolved_mentions
        outcomes[row["id"]] = {"ms": elapsed, "answer": {"outcome": found.outcome, "fields": pick_fields(found, fields)},
                               "asked": {item.field for item in found.clarifications},
                               "invalid_spans": sum(not 0 <= item.start < item.end <= len(row["text"]) for item in evidence),
                               "unresolved_text_mismatches": sum(row["text"][item.start:item.end] != item.value
                                                                   for item in found.unresolved_mentions)}
    return outcomes


def metrics(rows, predictions):
    by_field, language = defaultdict(Counter), defaultdict(Counter)
    correct, counter = {}, Counter()
    deltas = []
    for row in rows:
        gold = row["expected"]
        prediction = predictions[row["id"]]
        answer = prediction["answer"]
        states = {field: classify(field, gold["fields"], answer["fields"]) for field in FIELDS}
        for field, state in states.items():
            by_field[field][state] += 1
        lang = language[row["language"]]
        lang.update(states.values())
        complete = answer["outcome"] == gold["outcome"] and set(states.values()) <= {"hit", "absent"}
        correct[row["id"]] = complete
        lang.update({"requests": 1, "complete": int(complete)})
        if not complete:
            deltas.append({"id": row["id"], "expectedOutcome": gold["outcome"], "outcome": answer["outcome"],
                           "fieldErrors": {key: state for key, state in states.items() if state not in {"hit", "absent"}}})
        parsed = answer["outcome"] == "PARSED"
        asks = answer["outcome"] == "NEEDS_CLARIFICATION"
        needs_ask = gold["outcome"] == "NEEDS_CLARIFICATION"
        off_domain = gold["outcome"] == "INVALID_INPUT"
        unsafe = parsed and (not gold["outcome"] == "PARSED" or any(
            states[field] in {"wrong", "missed", "invented"} for field in SAFETY))
        counter.update({
            "needs_ask": int(needs_ask), "asks": int(asks), "right_ask": int(asks and needs_ask),
            "right_target": int(asks and needs_ask and row["clarification"] in prediction["asked"]),
            "off_domain": int(off_domain), "invalid_off_domain": int(off_domain and answer["outcome"] == "INVALID_INPUT"),
            "accepted_off_domain": int(off_domain and parsed), "false_domain_rejection": int(not off_domain and answer["outcome"] == "INVALID_INPUT"),
            "clear": int(gold["outcome"] == "PARSED"), "unneeded_ask": int(asks and gold["outcome"] == "PARSED"),
            "unsafe": int(unsafe), "invalid_spans": prediction["invalid_spans"],
            "unresolved_text_mismatches": prediction["unresolved_text_mismatches"],
        })
    total = sum(by_field.values(), Counter())
    return {"fieldMetrics": summarize_fields(total), "perField": {key: summarize_fields(value) for key, value in by_field.items()},
            "completeRequest": rate(sum(correct.values()), len(rows)), "byLanguage": {key: {
                "completeRequest": rate(lang["complete"], lang["requests"]),
                "fields": summarize_fields(Counter({k: lang[k] for k in ("hit", "absent", "wrong", "missed", "invented")}))}
                for key, lang in language.items()},
            "clarification": {"precision": ratio(counter["right_ask"], counter["asks"]),
                "recall": rate(counter["right_ask"], counter["needs_ask"]),
                "targeted": rate(counter["right_target"], counter["needs_ask"]),
                "unneeded": rate(counter["unneeded_ask"], counter["clear"])},
            "offDomain": {"invalid": rate(counter["invalid_off_domain"], counter["off_domain"]),
                "accepted": counter["accepted_off_domain"], "falseDomainRejection": counter["false_domain_rejection"]},
            "unsafe": rate(counter["unsafe"], len(rows)), "evidence": {"invalidSpans": counter["invalid_spans"],
                                                                    "unresolvedTextMismatches": counter["unresolved_text_mismatches"]},
            "latency": latency(predictions), "developmentErrors": deltas}, correct


def graphs(output, summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
    palette = ["#98AAB5", "#53768A", "#738A84", "#B68663", "#9A80A3", "#156B62"]
    names = list(summary)
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.4), layout="constrained")
    for ax, title, data in (
        (axes[0], "Complete requests", [summary[k]["completeRequest"]["rate"] for k in names]),
        (axes[1], "Field extraction F1", [summary[k]["fieldMetrics"]["f1"] for k in names]),
    ):
        bars = ax.barh(names[::-1], [100 * v for v in data[::-1]], color=palette[::-1])
        ax.bar_label(bars, fmt="%.1f%%", padding=3)
        ax.set(xlim=(0, 112), title=title)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.grid(axis="x", alpha=.2)
        ax.set_axisbelow(True)
    fig.suptitle("PLATERA request understanding · authored development controls", fontweight="bold")
    fig.savefig(output / "nlp-v8-overview.png", dpi=260)
    plt.close(fig)
    fields = list(FIELDS)
    fig, ax = plt.subplots(figsize=(9.8, 6.5), layout="constrained")
    for index, (label, color) in enumerate((("Phase 5", palette[0]), ("V5", palette[1]), (V8, palette[-1]))):
        ax.barh([value + (index - 1) * .24 for value in range(len(fields))],
                [100 * summary[label]["perField"][field]["f1"] for field in fields], .22, label=label, color=color)
    ax.set_yticks(range(len(fields)), [field.replace("_", " ") for field in fields])
    ax.invert_yaxis()
    ax.set(xlim=(0, 100), xlabel="Exact field F1 (%)", title="Field performance by request attribute")
    ax.grid(axis="x", alpha=.2)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right")
    fig.savefig(output / "nlp-v8-fields.png", dpi=260)
    plt.close(fig)


def evaluate(output, draw=False, corpus="final"):
    output.mkdir()
    fixture = CORPORA[corpus]
    rows = development_rows(fixture)
    patterns = json.loads(PATTERNS.read_bytes())
    public = pattern_cases(patterns, seed=6, each=2)
    old = json.loads(READINESS.read_bytes())
    older_titles = {title_key(row["text"]) for row in public} | {title_key(item[2]) for item in old["cases"]}
    if corpus in {"confirmation", "final"}:
        older_titles.update(title_key(row["text"]) for row in development_rows())
    if corpus == "final":
        older_titles.update(title_key(row["text"]) for row in development_rows(CONFIRMATION))
    if older_titles & {title_key(row["text"]) for row in rows}:
        raise ValueError("A fresh control overlaps exposed development text")
    # Catalogue aliases are fixed by the earlier development fixture, never by evaluation requests.
    known = {name: ([words["ms"]] if words["ms"] != name else []) for name, words in patterns["foods"].items()}
    known |= {name: sorted(set(known.get(name, ())) | set(aliases)) for name, aliases in old["foods"].items()}
    foods = [Ingredient(id=UUID(int=i), name=name, aliases=aliases) for i, (name, aliases) in enumerate(sorted(known.items()), 1)]
    old_foods = [Ingredient(id=UUID(int=i), name=name, aliases=[])
                 for i, name in enumerate(sorted(patterns["foods"]), 1)]
    scores, correctness, protocol, official_correct, regression = {}, {}, {}, {}, {}
    official = [row | {"expected": row["expected"] | {"fields": {
        k: v for k, v in row["expected"]["fields"].items() if k in PROTOCOL_FIELDS}}} for row in rows]
    for name, method in METHODS.items():
        predictions = run(rows, foods, method, FIELDS)
        scores[name], correctness[name] = metrics(rows, predictions)
        narrowed = {key: value | {"answer": value["answer"] | {"fields": {
            k: v for k, v in value["answer"]["fields"].items() if k in PROTOCOL_FIELDS}}} for key, value in predictions.items()}
        protocol[name], official_correct[name] = score_nlp(official, narrowed)
        regression[name], _ = score_nlp(public, run(public, old_foods, method, PROTOCOL_FIELDS))
    result = {"scope": "same-author development controls with exposed public regression reported separately",
              "candidate": VERSION, "corpus": corpus, "python": platform.python_version(),
              "inputs": {file.name: sha(file) for file in (fixture, PATTERNS, READINESS, Path(__file__))},
              "sourceSha256": {file.name: sha(file) for file in sorted((ROOT / "ai-service/app").glob("understanding*.py"))},
              "counts": {"fresh": len(rows), "publicRegression": len(public), "exposedTitleOverlap": 0,
                         "languages": dict(Counter(row["language"] for row in rows)),
                         "outcomes": dict(Counter(row["expected"]["outcome"] for row in rows))},
              "development": scores, "protocolStyleDevelopment": protocol, "exposedPublicRegression": regression,
              "pairedStrict": {key: paired(correctness[V8], values) for key, values in correctness.items() if key != V8},
              "pairedProtocolStyle": {key: paired(official_correct[V8], values)
                                      for key, values in official_correct.items() if key != V8}}
    (output / "nlp-v8-results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    with (output / "nlp-v8-field-metrics.csv").open("w", encoding="utf-8", newline="") as file:
        fields = list(next(iter(scores.values()))["fieldMetrics"])
        writer = csv.DictWriter(file, fieldnames=["method", "field", *fields])
        writer.writeheader()
        for name, score in scores.items():
            for field, values in {"micro": score["fieldMetrics"], **score["perField"]}.items():
                writer.writerow({"method": name, "field": field, **values})
    if draw:
        graphs(output, scores)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--graphs", action="store_true")
    cli.add_argument("--corpus", choices=CORPORA, default="final")
    options = cli.parse_args()
    evaluate(options.out, options.graphs, options.corpus)
