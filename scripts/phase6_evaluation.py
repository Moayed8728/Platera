"""Freeze, open and score the Phase 6 model tests (QA-001, #43). Standard library only.

    python scripts/phase6_evaluation.py gate
    python scripts/phase6_evaluation.py freeze matching --data <private folder>
    python scripts/phase6_evaluation.py leaks matching --data <private folder> --development <file or folder> [...]
    python scripts/phase6_evaluation.py open matching --data <private folder> --work <new private folder>
    python scripts/phase6_evaluation.py score matching --data <private folder> --work <that folder> --out <new file>.json

The rules are in docs/evaluation/phase6/PROTOCOL.md and the values in protocol.json. The people who develop a model never
get the private folder: `open` writes inputs without answers, the evaluation owner runs each frozen candidate on them, and
`score` reports counts. A study opens once. The Phase 5 tests keep their own scripts, which this one does not change.
"""
import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from verify_model_evidence import wilson  # noqa: E402

FOLDER = ROOT / "docs" / "evaluation" / "phase6"
PROTOCOL = FOLDER / "protocol.json"
STUDIES = ("matching", "vision", "nlp")
ASK = "?"            # the model asks instead of answering
UNKNOWN = "unknown"  # the image model declines to name a vegetable
MUST_CLARIFY = "NEEDS_CLARIFICATION"
NEAR_DUPLICATE = 0.9
SHA = re.compile(r"[0-9a-f]{64}")
CANDIDATE_FIELDS = ("name", "study", "role", "commit", "artifactSha256", "settings", "trainingData", "pretrained", "device")


class Refused(ValueError):
    """The step would break an evaluation rule."""


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render(value):
    return json.dumps(value, indent=1, ensure_ascii=False) + "\n"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render(value) if not isinstance(value, str) else value)


# ---------------------------------------------------------------- the gate

def study_digest(protocol, study):
    """Everything one study is judged by. Any later change needs new acceptances."""
    return digest({"protocol": protocol["protocol"], study: protocol["studies"][study]})


def conditions(protocol, study, root=ROOT):
    """What still keeps the study closed. Empty means that it may be opened once."""
    rules, signed = protocol["studies"][study], protocol["signatures"][study]
    problems = [f"rule {rule['id']} is a proposal that nobody has decided" for rule in rules["criteria"]
                if rule["status"] not in ("EXISTING", "ACCEPTED")]
    if not SHA.fullmatch(rules["dataSha256"] or ""):
        problems.append("the test data is not frozen")
    if not rules["labelRecord"]:
        problems.append("nobody has confirmed where the answers come from")
    if not any(entry["role"] == "CANDIDATE" for entry in rules["candidates"]):
        problems.append("no frozen model has been submitted")
    for entry in rules["candidates"]:
        problems += [f"candidate {entry.get('name')}: {field} is missing" for field in CANDIDATE_FIELDS if entry.get(field) in (None, "", {})]
        problems += [f"candidate {entry.get('name')}: {name} has no checksum" for name, value in (entry.get("artifactSha256") or {}).items()
                     if not SHA.fullmatch(value or "")]
    for name, value in rules["scorerSha256"].items():
        if not (root / name).is_file() or sha(root / name) != value:
            problems.append(f"{name} differs from the frozen scoring code")
    if not rules["scorerSha256"]:
        problems.append("the scoring code is not frozen")
    current = study_digest(protocol, study)
    for role in ("evaluationOwner", "projectLead"):
        entry = signed[role]
        if not (entry["acceptedOn"] and entry["record"]):
            problems.append(f"{entry['name']} has not accepted the protocol")
        elif entry["acceptedSha256"] != current:
            problems.append(f"{entry['name']} accepted a different version of the protocol")
    if not signed["runAuthorization"]:
        problems.append("the project lead has not authorised the run")
    if (root / rules["receiptFile"]).exists():
        problems.append("the test was already opened once")
    return problems


# ---------------------------------------------------------------- data

def simple(text):
    """Lower case, no accents, single spaces. Used only to compare texts for duplicates."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", plain).split())


def read_cases(folder, study):
    rows = load(Path(folder) / "cases.json")
    needed = {"matching": ("id", "text", "label", "language", "kind", "group", "origin"),
              "vision": ("id", "file", "sha256", "label", "category", "group", "source", "licence"),
              "nlp": ("id", "text", "language", "category", "expected", "origin")}[study]
    for row in rows:
        missing = [field for field in needed if field not in row]
        if missing:
            raise Refused(f"Case {row.get('id')} lacks {', '.join(missing)}")
    if len({row["id"] for row in rows}) != len(rows):
        raise Refused("Case ids repeat")
    return rows


def quota_problems(rows, quotas):
    """quotas: {"total": n, field: {value: minimum}}"""
    problems = [] if len(rows) >= quotas["total"] else [f"{len(rows)} cases, {quotas['total']} needed"]
    for field, minimums in quotas.items():
        if field == "total":
            continue
        counts = Counter(str(row[field]) for row in rows)
        problems += [f"{field} {value}: {counts[value]} cases, {minimum} needed"
                     for value, minimum in minimums.items() if counts[value] < minimum]
    return problems


def data_problems(folder, study, rules):
    rows = read_cases(folder, study)
    problems = quota_problems(rows, rules["quotas"])
    if study == "vision":
        for row in rows:
            path = (Path(folder) / row["file"]).resolve()
            if not path.is_relative_to(Path(folder).resolve()) or not path.is_file() or sha(path) != row["sha256"]:
                problems.append(f"{row['id']}: the photo is missing or changed")
        if len({row["sha256"] for row in rows}) != len(rows):
            problems.append("the same photo appears twice")
        most = rules["maxPerGroup"]
        problems += [f"{count} photos of {label} from one source group, at most {most}"
                     for (label, _), count in Counter((row["label"], row["group"]) for row in rows).items() if count > most]
        problems += [f"{row['id']}: no source or licence" for row in rows if not (row["source"] and row["licence"])]
    else:
        seen = Counter(simple(row["text"]) for row in rows)
        problems += [f"{count} cases have the same text" for count in seen.values() if count > 1]
    if study == "matching":
        allowed = set(rules["vocabulary"]) | {None, ASK}
        problems += [f"{row['id']}: the answer is not in the frozen vocabulary" for row in rows if row["label"] not in allowed]
    return rows, problems


def data_digest(rows):
    return digest(sorted(rows, key=lambda row: row["id"]))


def development_texts(paths):
    """Every text in development files: JSON, JSON lines, CSV or plain lines. Reading too much is the safe mistake."""
    texts = set()

    def walk(value):
        if isinstance(value, str):
            texts.add(simple(value))
        elif isinstance(value, dict):
            for key, item in value.items():
                texts.add(simple(key))
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in paths:
        files = [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.suffix in (".json", ".jsonl", ".csv", ".txt"))
        if not files:
            raise Refused(f"{path}: nothing to compare with")
        for file in files:
            content = file.read_text(encoding="utf-8-sig")
            if file.suffix == ".json":
                walk(json.loads(content))
            elif file.suffix == ".jsonl":
                for line in content.splitlines():
                    walk(json.loads(line) if line.strip() else "")
            else:
                for line in content.splitlines():
                    texts.update(simple(cell) for cell in line.split(","))
    return texts - {""}


def text_leaks(rows, texts):
    """Case ids whose text, or nearly the same text, was available during development."""
    by_length = defaultdict(list)
    for text in texts:
        by_length[len(text)].append(text)
    same, near = [], []
    for row in rows:
        text = simple(row["text"])
        if text in texts:
            same.append(row["id"])
            continue
        spread = int(len(text) * 0.25) + 1
        if any(SequenceMatcher(None, text, other).ratio() >= NEAR_DUPLICATE
               for length in range(len(text) - spread, len(text) + spread + 1) for other in by_length.get(length, ())):
            near.append(row["id"])
    return {"same": same, "near": near}


def photo_leaks(folder, rows, others):
    """Photos that look like one the developers have, or like another case from a different source group."""
    from image_data import NEAR_DUPLICATE_BITS, dhash, hamming
    own = [(row, dhash(Path(folder) / row["file"])) for row in rows]
    seen = [dhash(path) for item in others for path in ([item] if item.is_file() else sorted(item.rglob("*")))
            if path.suffix.lower() in (".jpg", ".jpeg", ".png")]
    development = [row["id"] for row, value in own if any(hamming(value, other) <= NEAR_DUPLICATE_BITS for other in seen)]
    inside = [[first["id"], second["id"]] for index, (first, one) in enumerate(own) for second, two in own[index + 1:]
              if first["group"] != second["group"] and hamming(one, two) <= NEAR_DUPLICATE_BITS]
    return {"comparedWith": len(seen), "development": development, "insideTheSet": inside}


# ---------------------------------------------------------------- scoring

def rate(count, total):
    if not total:
        return {"count": count, "of": 0, "rate": None, "wilson95": None}
    low, high = wilson(count, total)
    return {"count": count, "of": total, "rate": count / total, "wilson95": [max(0.0, low), min(1.0, high)]}


def ratio(top, bottom):
    return top / bottom if bottom else None


def harmonic(precision, recall):
    return 2 * precision * recall / (precision + recall) if precision and recall else 0.0


def latency(predictions):
    times = sorted(row["ms"] for row in predictions.values() if row.get("ms") is not None)
    if not times:
        return None
    return {"cases": len(times), "p50Ms": round(statistics.median(times), 3),
            "p95Ms": round(times[math.ceil(0.95 * len(times)) - 1], 3), "maxMs": round(times[-1], 3)}


def read_predictions(path, rows):
    """One JSON object per line: id, answer and ms, plus forced for images. A missing answer is a failure, not a gap."""
    found = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["id"] in found:
                raise Refused(f"{Path(path).name}: {entry['id']} is answered twice")
            found[entry["id"]] = entry
    if set(found) != {row["id"] for row in rows}:
        raise Refused(f"{Path(path).name}: the answers do not cover exactly the frozen cases")
    return found


def score_matching(rows, predictions):
    """label None means that no ingredient fits; ASK means that a person would have to ask."""
    def outcome(row):
        answer = predictions[row["id"]].get("answer")
        if answer == ASK:
            return "asked"
        if answer is None:
            return "none"
        return "right" if answer == row["label"] else "wrong"

    outcomes = {row["id"]: outcome(row) for row in rows}
    correct = {row["id"]: {None: "none", ASK: "asked"}.get(row["label"], "right") == outcomes[row["id"]] for row in rows}
    matchable = [row for row in rows if row["label"] not in (None, ASK)]
    unmatched = [row for row in rows if row["label"] is None]
    tp = sum(outcomes[row["id"]] == "right" for row in matchable)
    wrong = sum(outcomes[row["id"]] == "wrong" for row in matchable)
    invented = sum(outcomes[row["id"]] == "wrong" for row in unmatched)
    vague = sum(outcomes[row["id"]] == "wrong" for row in rows if row["label"] == ASK)
    proposed = tp + wrong + invented + vague
    precision, recall = ratio(tp, proposed), ratio(tp, len(matchable))

    def by(field):
        groups = defaultdict(list)
        for row in rows:
            groups[row[field]].append(correct[row["id"]])
        return {name: rate(sum(values), len(values)) for name, values in sorted(groups.items())}

    return {"namesCorrect": rate(sum(correct.values()), len(rows)), "precision": precision, "recall": recall,
            "f1": harmonic(precision, recall), "matchesProposed": proposed,
            "confusion": {"rightIngredient": tp, "wrongIngredient": wrong, "matchedWithoutOne": invented, "matchedWhenVague": vague,
                          "missed": len(matchable) - tp - wrong, "correctlyNone": sum(outcomes[row["id"]] == "none" for row in unmatched)},
            "unsupportedAccepted": rate(invented, len(unmatched)),
            "coverage": rate(sum(value != "asked" for value in outcomes.values()), len(rows)),
            "asksWhenVague": rate(sum(outcomes[row["id"]] == "asked" for row in rows if row["label"] == ASK),
                                  sum(row["label"] == ASK for row in rows)),
            "byLanguage": by("language"), "byKind": by("kind"), "byOrigin": by("origin"), "latency": latency(predictions)}, correct


def score_vision(rows, predictions):
    known = [row for row in rows if row["label"] != UNKNOWN]
    others = [row for row in rows if row["label"] == UNKNOWN]
    classes = sorted({row["label"] for row in known})
    forced = {row["id"]: predictions[row["id"]].get("forced") for row in known}
    answers = {row["id"]: predictions[row["id"]].get("answer") or UNKNOWN for row in rows}
    accepted = [row for row in known if answers[row["id"]] != UNKNOWN]
    right = [row for row in accepted if answers[row["id"]] == row["label"]]
    per_class, scores = {}, []
    for name in classes:
        members = [row for row in known if row["label"] == name]
        tp = sum(forced[row["id"]] == name for row in members)
        said = sum(value == name for value in forced.values())
        precision, recall = ratio(tp, said), ratio(tp, len(members))
        scores.append(harmonic(precision, recall))
        per_class[name] = {"precision": precision, "recall": recall, "f1": scores[-1], "photos": len(members),
                           "accepted": rate(sum(row["label"] == name for row in accepted), len(members))}
    correct = {row["id"]: forced[row["id"]] == row["label"] for row in known}
    taken = Counter(answers[row["id"]] for row in others if answers[row["id"]] != UNKNOWN)
    groups = defaultdict(list)
    for row in others:
        groups[row["category"]].append(answers[row["id"]] != UNKNOWN)
    return {"knownAccuracy": rate(sum(correct.values()), len(known)), "macroF1": statistics.fmean(scores), "perClass": per_class,
            "confusion": {name: dict(sorted(Counter(str(forced[row["id"]]) for row in known if row["label"] == name).items())) for name in classes},
            "knownCoverage": rate(len(accepted), len(known)), "acceptedCorrect": rate(len(right), len(accepted)),
            "unknownAccepted": rate(sum(taken.values()), len(others)), "unknownAcceptedAs": dict(taken.most_common()),
            "unknownByCategory": {name: rate(sum(values), len(values)) for name, values in sorted(groups.items())},
            "latency": latency(predictions)}, correct


def fields_equal(first, second):
    if isinstance(first, list) and isinstance(second, list):
        return sorted(map(str, first)) == sorted(map(str, second))
    return first == second


def score_nlp(rows, predictions):
    """expected: outcome, fields, and optionally never: readings that would be unsafe whatever the outcome."""
    counts, unsafe, correct, outcomes = Counter(), [], {}, defaultdict(Counter)
    groups = {"byLanguage": defaultdict(list), "byCategory": defaultdict(list)}
    fields = defaultdict(list)
    for row in rows:
        answer, expected = predictions[row["id"]].get("answer") or {}, row["expected"]
        parsed = answer.get("outcome") == "PARSED"
        found = answer.get("fields") or {}
        hits = [name for name, value in expected["fields"].items() if name in found and fields_equal(found[name], value)]
        for name in expected["fields"]:
            fields[name].append(name in hits)
            counts["missed" if name not in found else "wrong"] += name not in hits
        invented = [name for name in found if name not in expected["fields"] and found[name] not in (None, [], "")]
        counts["invented"] += len(invented)
        outcomes[expected["outcome"]][str(answer.get("outcome"))] += 1
        # A field may be unsafe to act on only when the request was treated as understood.
        bad = parsed and any(name in found and set(map(str, values)) & set(map(str, found[name] if isinstance(found[name], list) else [found[name]]))
                             for name, values in (expected.get("never") or {}).items())
        lost = parsed and any(name in expected["fields"] and name not in hits
                              for name in ("allergies", "excluded_ingredients", "dietary_requirements"))
        if bad or lost or (parsed and expected["outcome"] != "PARSED" and expected.get("mustAsk")):
            unsafe.append(row["id"])
        correct[row["id"]] = answer.get("outcome") == expected["outcome"] and (
            expected["outcome"] != "PARSED" or (len(hits) == len(expected["fields"]) and not invented))
        groups["byLanguage"][row["language"]].append(correct[row["id"]])
        groups["byCategory"][row["category"]].append(correct[row["id"]])
    values = [hit for entry in fields.values() for hit in entry]
    return {"requestsCorrect": rate(sum(correct.values()), len(rows)), "fieldsCorrect": rate(sum(values), len(values)),
            "fieldsMissed": counts["missed"], "fieldsWrong": counts["wrong"], "fieldsInvented": counts["invented"],
            "outcomes": {name: dict(sorted(found.items())) for name, found in sorted(outcomes.items())},
            "askedWhenNeeded": rate(outcomes[MUST_CLARIFY][MUST_CLARIFY], outcomes[MUST_CLARIFY].total()),
            "askedWithoutNeed": rate(outcomes["PARSED"][MUST_CLARIFY], outcomes["PARSED"].total()),
            "unsafeReadings": rate(len(unsafe), len(rows)),
            "byField": {name: rate(sum(entry), len(entry)) for name, entry in sorted(fields.items())},
            **{name: {key: rate(sum(entry), len(entry)) for key, entry in sorted(found.items())} for name, found in groups.items()},
            "latency": latency(predictions)}, correct


SCORERS = {"matching": score_matching, "vision": score_vision, "nlp": score_nlp}


def paired(first, second):
    """Exact McNemar test on the same cases: only cases that one method got right and the other wrong count."""
    only_first = sum(first[key] and not second[key] for key in first)
    only_second = sum(second[key] and not first[key] for key in first)
    total = only_first + only_second
    tail = sum(math.comb(total, k) for k in range(min(only_first, only_second) + 1)) / 2 ** total if total else 1.0
    return {"onlyThis": only_first, "onlyOther": only_second, "pValue": min(1.0, 2 * tail),
            "betterThanOther": only_first > only_second and 2 * tail < 0.05}


def value_at(metrics, path):
    for part in path.split("."):
        metrics = metrics[part]
    return metrics["rate"] if isinstance(metrics, dict) and "rate" in metrics else metrics


def decide(rules, metrics, comparisons):
    """Rule by rule. A model that meets every rule may be considered; only the project lead's written decision enables it."""
    results = []
    for rule in rules:
        if rule["metric"] == "betterThanBestSimpleMethod":
            measured, met = comparisons, bool(comparisons) and all(item["betterThanOther"] for item in comparisons.values())
        else:
            measured = value_at(metrics, rule["metric"])
            met = measured is not None and (measured >= rule["value"] if rule["at"] == "least" else measured <= rule["value"])
        results.append({"rule": rule["id"], "text": rule["text"], "measured": measured, "met": met})
    return {"rules": results, "recommendation": "MAY_BE_CONSIDERED" if results and all(item["met"] for item in results) else "KEEP_OFF"}


def evaluate(rules, study, rows, answers):
    """answers: {candidate name: predictions}. Every method is scored on the same cases."""
    roles = {entry["name"]: entry["role"] for entry in rules["candidates"]}
    if set(answers) != set(roles):
        raise Refused("Answers are needed from exactly the frozen candidates and baselines")
    scored = {name: SCORERS[study](rows, answers[name]) for name in roles}
    simple_methods = [name for name, role in roles.items() if role == "BASELINE"]
    main = {"matching": "namesCorrect", "vision": "knownAccuracy", "nlp": "requestsCorrect"}[study]
    best = max((scored[name][0][main]["rate"] for name in simple_methods), default=None)
    report = {"methods": {name: metrics for name, (metrics, _) in scored.items()}, "decisions": {}}
    for name, role in roles.items():
        if role == "CANDIDATE":
            against = {other: paired(scored[name][1], scored[other][1]) for other in simple_methods if scored[other][0][main]["rate"] == best}
            report["decisions"][name] = {**decide(rules["criteria"], scored[name][0], against), "againstBestSimpleMethod": against}
    return report


# ---------------------------------------------------------------- commands

def blind_inputs(study, rows, folder):
    """Inputs in an order that says nothing about the answers, without label, kind, category or source."""
    ordered = sorted(rows, key=lambda row: digest(["order", row["id"], row.get("text") or row["sha256"]]))
    if study == "vision":
        return [{"id": row["id"], "file": str((Path(folder) / row["file"]).resolve())} for row in ordered]
    return [{"id": row["id"], "text": row["text"]} for row in ordered]


def command_gate(protocol, _args):
    for study in STUDIES:
        problems = conditions(protocol, study)
        print(f"{study}: {'OPEN, may be scored once' if not problems else 'CLOSED'}  (sha256 to accept: {study_digest(protocol, study)})")
        for problem in problems:
            print(f"  - {problem}")
    return 0


def command_freeze(protocol, args):
    rows, problems = data_problems(args.data, args.study, protocol["studies"][args.study])
    for problem in problems:
        print(f"PROBLEM {problem}")
    print(f"{len(rows)} cases; data checksum {data_digest(rows)}")
    return 1 if problems else 0


def command_leaks(protocol, args):
    rows = read_cases(args.data, args.study)
    if args.study == "vision":
        found = photo_leaks(args.data, rows, args.development)
        total = len(found["development"]) + len(found["insideTheSet"])
    else:
        found = text_leaks(rows, development_texts(args.development))
        total = len(found["same"]) + len(found["near"])
    print(render(found), end="")
    return 1 if total else 0


def command_open(protocol, args):
    problems = conditions(protocol, args.study)
    rules = protocol["studies"][args.study]
    if not problems:
        rows, problems = data_problems(args.data, args.study, rules)
        if not problems and data_digest(rows) != rules["dataSha256"]:
            problems = ["the data differs from the frozen checksum"]
    if problems:
        raise Refused(f"The {args.study} test is closed: " + "; ".join(problems))
    args.work.mkdir(parents=True)
    # Written first: from here on the one run counts as used, whatever happens next.
    write_new(ROOT / rules["receiptFile"], {"protocol": protocol["protocol"], "study": args.study, "opened": True,
              "studySha256": study_digest(protocol, args.study), "dataSha256": rules["dataSha256"], "cases": len(rows)})
    write_new(args.work / "inputs.jsonl", "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in blind_inputs(args.study, rows, args.data)))
    print(f"Opened. Run each frozen method on {args.work / 'inputs.jsonl'} and save <name>.jsonl next to it.")
    return 0


def command_score(protocol, args):
    rules = protocol["studies"][args.study]
    receipt = ROOT / rules["receiptFile"]
    if not receipt.is_file() or load(receipt)["studySha256"] != study_digest(protocol, args.study):
        raise Refused("The test was not opened under these exact rules")
    rows = read_cases(args.data, args.study)
    if data_digest(rows) != rules["dataSha256"]:
        raise Refused("The data differs from the frozen checksum")
    files = {entry["name"]: args.work / f"{entry['name']}.jsonl" for entry in rules["candidates"]}
    report = evaluate(rules, args.study, rows, {name: read_predictions(path, rows) for name, path in files.items()})
    write_new(args.out, {"protocol": protocol["protocol"], "study": args.study, "studySha256": study_digest(protocol, args.study),
                         "dataSha256": rules["dataSha256"], "predictionSha256": {name: sha(path) for name, path in files.items()},
                         "activation": "None. Only a separate written decision by the project lead switches a model on.", **report})
    for name, decision in report["decisions"].items():
        print(f"{name}: {decision['recommendation']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate")
    for name in ("freeze", "leaks", "open", "score"):
        command = commands.add_parser(name)
        command.add_argument("study", choices=STUDIES)
        command.add_argument("--data", type=Path, required=True)
        if name == "leaks":
            command.add_argument("--development", type=Path, nargs="+", required=True)
        if name in ("open", "score"):
            command.add_argument("--work", type=Path, required=True)
        if name == "score":
            command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        return {"gate": command_gate, "freeze": command_freeze, "leaks": command_leaks, "open": command_open,
                "score": command_score}[args.command](load(PROTOCOL), args)
    except (Refused, FileExistsError, FileNotFoundError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
