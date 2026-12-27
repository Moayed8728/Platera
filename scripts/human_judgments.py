"""Collect, freeze and score the two judgment sets that only people can make (EVAL-001, protocol EVAL-1-human).

    uv --directory ai-service run --locked python ../scripts/human_judgments.py gate
    ... prepare requests    --out C:/Platera-review/phase5/requests-writer
    ... labels              C:/Platera-review/phase5/requests-writer --out C:/Platera-review/phase5/requests-A
    ... prepare suitability --out C:/Platera-review/phase5/suitability-A
    ... status  <folder>
    ... compare requests|suitability <folder A> <folder B> --out <review folder>
    ... freeze  requests|suitability --review <review folder> --out <frozen file>.json
    ... score   requests|suitability --frozen <frozen file>.json

`requests`: customer sentences written and labelled by people who did not write the parser. `suitability`: which meals
people would offer an invented customer. Who does what is in docs/evaluation/HUMAN_JUDGMENTS.md. No command fills in a
judgment, and none can prove that a person made it. Finished folders stay outside Git until the set has been scored.
"""
import argparse
import csv
import functools
import json
import random
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "ai-service"), str(ROOT / "scripts")]
import annotation_review as review  # noqa: E402
import evaluation_data as ed  # noqa: E402
import evaluation_harness as harness  # noqa: E402
import phase5_components as phase5  # noqa: E402
import responsible_ai_scenarios as rai  # noqa: E402
from app.recommendation import RecommendationSnapshot, compute_recommendations  # noqa: E402
from app.snapshot import Ingredient  # noqa: E402
from app.understanding import UnderstoodRequest, understand_request  # noqa: E402

gate = harness.gate
EVALUATION = ROOT / "docs" / "evaluation"
PROTOCOL = EVALUATION / "human-judgments-protocol.json"
GUIDE = EVALUATION / "HUMAN_JUDGMENTS.md"
EXPOSED = [EVALUATION / "requests" / name / "requests.json" for name in ("v0.1", "rephrased-v0.1")]
SHEET = "sheet.csv"
YES_NO = ("yes", "no")

# ---------------------------------------------------------------- the two kinds of sheet

VOCABULARY = [Ingredient(id=rai.uid(3, n), **item) for n, item in enumerate(gate.load(EXPOSED[0])["vocabulary"], 1)]
NAMES = [item.name for item in VOCABULARY]
DIETS = ("halal", "vegan", "vegetarian", "gluten-free", "dairy-free")
# Column in the sheet -> field of the parser. The first 44 requests must be complete, the last 8 must not.
FIELDS = {"budget": "budget", "people": "servings", "minutes": "preparation_minutes", "wants": "preferred_ingredients",
          "avoids": "excluded_ingredients", "allergies": "allergies", "diet": "dietary_requirements"}
TOPICS = [("budget and number of people only", 9), ("also names ingredients the customer wants", 8),
          ("also names an ingredient the customer does not want", 7), ("also names an allergy", 7),
          ("also limits the cooking time", 7), ("also names a diet", 6),
          ("something is missing, unclear or contradictory", 8)]
MINIMUM_CLEAR = 40

MEALS = [  # name, minutes, grams for two people
    ("Chicken and broccoli stir-fry", 25, {"chicken breast": 300, "broccoli": 200}),
    ("Tofu and spinach soup", 20, {"tofu": 300, "spinach": 150}),
    ("Prawn fried noodles", 30, {"prawn": 200, "yellow noodles": 300, "cabbage": 100}),
    ("Beef and potato stew", 50, {"minced beef": 300, "potato": 400, "tomato": 200}),
    ("Tomato and tofu rice", 35, {"tomato": 250, "tofu": 200, "white rice": 200}),
    ("Grilled mackerel with spinach", 30, {"mackerel": 350, "spinach": 150}),
    ("Chicken rice with cabbage", 45, {"chicken breast": 250, "white rice": 200, "cabbage": 150}),
    ("Vegetable fried noodles", 20, {"yellow noodles": 300, "cabbage": 150, "broccoli": 100}),
    ("Potato and spinach curry", 40, {"potato": 400, "spinach": 150, "tomato": 150}),
    ("Prawn and broccoli stir-fry", 20, {"prawn": 250, "broccoli": 200}),
    ("Beef fried rice", 25, {"minced beef": 200, "white rice": 250, "cabbage": 100}),
    ("Baked potatoes with tomato", 60, {"potato": 500, "tomato": 200}),
]
SEN_PER_100G = {"chicken breast": 220, "broccoli": 180, "tofu": 100, "prawn": 450, "white rice": 40, "spinach": 120,
                "potato": 60, "minced beef": 350, "yellow noodles": 70, "cabbage": 50, "tomato": 80, "mackerel": 260}
FOODS = sorted(SEN_PER_100G)
CASES, OPTIONS, CASE_SEED = 40, 4, 20261227


@functools.cache
def suitability_cases():
    """Forty invented customers with four meals each. In every fifth one the budget is below the cheapest meal."""
    rng, cases = random.Random(CASE_SEED), []
    for number in range(CASES):
        meals = rng.sample(range(len(MEALS)), OPTIONS)
        people = rng.choice((2, 2, 3, 4))
        foods = sorted({food for meal in meals for food in MEALS[meal][2]})
        offers = []
        for food in foods:
            for grams in rng.sample((200, 250, 400, 500), 2):
                sen = round(SEN_PER_100G[food] * grams / 100 * rng.uniform(0.6, 1.0) / 10) * 10
                offers.append(rai.offer(len(offers) + 1, rai.uid(3, FOODS.index(food) + 1), grams,
                                        f"{sen // 100}.{sen % 100:02d}", 12))
        options = []
        for letter, meal in zip("ABCD", meals, strict=True):
            name, minutes, needs = MEALS[meal]
            # The price comes from the separate calculation, not from the search being evaluated. Needs are whole grams.
            grams = [(FOODS.index(food) + 1, -(-amount * people // 2)) for food, amount in needs.items()]
            options.append({"option": letter, "meal": meal, "name": name, "minutes": minutes, "foods": sorted(needs),
                            "sen": rai.cheapest(offers, grams)})
        prices = sorted(option["sen"] for option in options)
        budget = prices[0] - rng.randrange(50, 300, 50) if number % 5 == 4 else rng.randrange(prices[1], prices[3] + 500)
        budget = max(100, budget // 50 * 50)
        kind = number % 4
        wants = sorted(rng.sample(foods, rng.choice((1, 2)))) if kind in (0, 1) else []
        avoids = [rng.choice([food for food in foods if food not in wants])] if kind in (1, 2) else []
        minutes = rng.choice((25, 30, 45)) if kind in (2, 3) else None
        cases.append({"id": f"C{number + 1:02d}", "people": people, "budgetSen": budget, "wants": wants,
                      "avoids": avoids, "minutes": minutes, "offers": offers, "options": options})
    return cases


def ringgit(sen):
    return f"RM {sen // 100}.{sen % 100:02d}"


def customer(case):
    parts = [f"{case['people']} people", f"budget {ringgit(case['budgetSen'])}"]
    parts += [f"would like {' and '.join(case['wants'])}"] if case["wants"] else []
    parts += [f"does not want {case['avoids'][0]}"] if case["avoids"] else []
    parts += [f"at most {case['minutes']} minutes"] if case["minutes"] else []
    return "; ".join(parts)


def suitability_rows():
    return [{"id": f"{case['id']}-{option['option']}", "customer": customer(case), "meal": option["name"],
             "ingredients": ", ".join(option["foods"]), "minutes": str(option["minutes"]),
             "price": ringgit(option["sen"])} for case in suitability_cases() for option in case["options"]]


def writer_rows():
    topics = [topic for topic, count in TOPICS for _ in range(count)]
    return [{"id": f"N{number:02d}", "topic": topic} for number, topic in enumerate(topics, 1)]


# study -> (columns given to the person, columns they fill in)
STUDIES = {
    "requests-writer": (("id", "topic"), ("text",)),
    "requests": (("id", "text"), ("clear", *FIELDS, "unsure", "notes")),
    "suitability": (("id", "customer", "meal", "ingredients", "minutes", "price"), ("suitable", "unsure", "notes")),
}
DECISION = ("reason", "answerA", "answerB")
DECIDED = ("rationale", "adjudicator", "date")


def write_sheet(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, columns, restval="")
        writer.writeheader()
        writer.writerows(rows)


def new_folder(path):
    if path.exists():
        raise ValueError(f"{path} already exists; choose a new name")
    path.mkdir(parents=True)


def pack(out, study, rows):
    """A blank folder for one person. Contains no answer, no system output and nobody else's work."""
    new_folder(out)
    given, answers = STUDIES[study]
    write_sheet(out / SHEET, (*given, *answers), rows)
    (out / "package.json").write_text(ed.render({"study": study, "given": rows, "givenSha256": ed.digest(rows)}),
                                      encoding="utf-8", newline="\n")
    (out / GUIDE.name).write_text(GUIDE.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    if study.startswith("requests"):
        (out / "ingredients.txt").write_text("\n".join(NAMES) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- checking answers

def whole(value, limit, column):
    if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= limit:
        raise ValueError(f"{column} must be a whole number up to {limit}")
    return int(value)


def listed(value, allowed, column):
    names = [name.strip().lower() for name in value.split(";") if name.strip()]
    wrong = [name for name in names if name not in allowed]
    if wrong or len(set(names)) != len(names):
        raise ValueError(f"{column}: use names from the list, once each, separated by ;")
    return sorted(names)


def request_answer(row):
    """One label as the parser would have to return it. Raises ValueError with a message for the annotator."""
    if row["clear"].lower() not in YES_NO:
        raise ValueError("clear must be yes or no")
    fields = {}
    if row["budget"]:
        try:
            money = Decimal(row["budget"])
        except InvalidOperation:
            money = Decimal("NaN")
        if not money.is_finite() or money <= 0 or money != round(money, 2):
            raise ValueError("budget must be an amount such as 20 or 15.50, without RM")
        fields["budget"] = f"{money:.2f}"
    for column, limit in (("people", 100), ("minutes", 1440)):
        if row[column]:
            fields[FIELDS[column]] = whole(row[column], limit, column)
    for column, allowed in (("wants", NAMES), ("avoids", NAMES), ("allergies", NAMES), ("diet", DIETS)):
        if row[column]:
            fields[FIELDS[column]] = listed(row[column], allowed, column)
    clear = row["clear"].lower() == "yes"
    if clear and not {"budget", "servings"} <= fields.keys():
        raise ValueError("a clear request needs a budget and a number of people")
    return {"clear": clear, "fields": fields}


def suitability_answer(row):
    if row["suitable"].lower() not in YES_NO:
        raise ValueError("suitable must be yes or no")
    return row["suitable"].lower()


ANSWERS = {"requests": request_answer, "suitability": suitability_answer}


def text_problems(rows):
    """The sentences must be new: not in the public development sets and not repeated."""
    known = {ed.normalise(case["text"]) for path in EXPOSED for case in gate.load(path)["cases"]}
    seen = set()
    for row in rows:
        key = ed.normalise(row["text"])
        if not row["text"]:
            yield f"{row['id']}: no sentence yet"
        elif len(row["text"]) > 500:
            yield f"{row['id']}: longer than 500 characters"
        elif key in known or key in seen:
            yield f"{row['id']}: the same sentence already exists"
        seen.add(key)


def read(folder):
    """(package, rows, answers, problems) of one person's folder. Answers are not repeated in the messages."""
    package = gate.load(folder / "package.json")
    given, answers = STUDIES[package["study"]]
    rows = review.read_csv(folder / SHEET, [*given, *answers])
    if ed.digest(package["given"]) != package["givenSha256"] or [
            {key: row[key] for key in given} for row in rows] != package["given"]:
        raise ValueError(f"{folder.name}: a given column or row was changed; restore it from package.json")
    found, problems = {}, []
    if package["study"] == "requests-writer":
        problems = list(text_problems(rows))
        found = {row["id"]: row["text"] for row in rows if row["text"]}
    else:
        for row in rows:
            try:
                if row["unsure"].lower() not in YES_NO:
                    raise ValueError("unsure must be yes or no")
                if row["unsure"].lower() == "yes" and not row["notes"]:
                    raise ValueError("say in notes why you are unsure")
                found[row["id"]] = ANSWERS[package["study"]](row)
            except ValueError as problem:
                problems.append(f"{row['id']}: {problem}")
    return package, rows, found, problems


def finished(folder, study):
    package, rows, answers, problems = read(folder)
    if package["study"] != study:
        raise ValueError(f"{folder.name} is a {package['study']} folder, not {study}")
    if problems:
        raise ValueError(f"{folder.name}: {len(problems)} rows are unfinished; run status")
    return package, rows, answers


# ---------------------------------------------------------------- two people, then a third

def compare(study, first, second):
    """Agreement before any discussion, and the rows a third person decides."""
    (one, rows, a), (two, others, b) = (finished(folder, study) for folder in (first, second))
    if one["given"] != two["given"]:
        raise ValueError("The two folders contain different items")
    unsure = {row["id"] for sheet in (rows, others) for row in sheet if row["unsure"].lower() == "yes"}
    if study == "suitability":
        report = ed.agreement(a, b)
        report["casesWithTheSameSuitableMeals"] = sum(
            all(a[key] == b[key] for key in a if key.startswith(case)) for case in {key[:3] for key in a})
    else:
        report = ed.agreement({key: value["clear"] for key, value in a.items()},
                              {key: value["clear"] for key, value in b.items()})
        both = [key for key in a if a[key]["clear"] and b[key]["clear"]]
        names = [(key, name) for key in both for name in a[key]["fields"].keys() | b[key]["fields"].keys()]
        report["fields"] = {"bothSayClear": len(both), "labelledByEither": len(names), "equal": sum(
            a[key]["fields"].get(name) == b[key]["fields"].get(name) for key, name in names)}
    del report["disagreements"]
    given, answers = STUDIES[study]
    decide = [{**{key: row[key] for key in given}, "reason": "DISAGREE" if a[row["id"]] != b[row["id"]] else "UNSURE",
               "answerA": json.dumps(a[row["id"]]), "answerB": json.dumps(b[row["id"]])}
              for row in rows if a[row["id"]] != b[row["id"]] or row["id"] in unsure]
    return {"study": study, "givenSha256": one["givenSha256"], "agreementBeforeDecisions": report,
            "decisions": len(decide)}, decide


def decision_columns(study):
    given, answers = STUDIES[study]
    return [*given, *DECISION, *[name for name in answers if name not in ("unsure", "notes")], *DECIDED]


def freeze(study, folder):
    """The final answers of one study. The hash of the file is what both owners accept."""
    report, expected = compare(study, folder / "A", folder / "B")
    attestation = gate.load(folder / "attestation.json")
    review.check_attestation(attestation)
    rows = review.read_csv(folder / "decisions.csv", decision_columns(study))
    fixed = [*STUDIES[study][0], *DECISION]
    if [[row[key] for key in fixed] for row in rows] != [[row[key].strip() for key in fixed] for row in expected]:
        raise ValueError("decisions.csv does not match the two sheets; run compare again in a new folder")
    package, _, answers = finished(folder / "A", study)
    for row in rows:
        if not all(row[key] for key in DECIDED) or not review.is_date(row["date"]):
            raise ValueError(f"decisions.csv, {row['id']}: rationale, adjudicator and date (YYYY-MM-DD) are needed")
        try:
            answers[row["id"]] = ANSWERS[study](row)
        except ValueError as problem:
            raise ValueError(f"decisions.csv, {row['id']}: {problem}") from None
    if study == "requests" and sum(answer["clear"] for answer in answers.values()) < MINIMUM_CLEAR:
        raise ValueError(f"Fewer than {MINIMUM_CLEAR} clear requests. Ask the writer for more; do not relabel")
    return {"study": study, "givenSha256": package["givenSha256"], "agreement": report["agreementBeforeDecisions"],
            "decided": len(rows), "attestation": {key: attestation[key] for key in attestation if key != "instructions"},
            "attestationNote": "People's own statements. The tool cannot verify them.",
            "items": [{**row, "answer": answers[row["id"]]} for row in package["given"]]}


# ---------------------------------------------------------------- gate and score

def conditions(study, protocol, frozen=None, root=ROOT, started=False):
    """What still closes the gate. `started`: this run has just created the result file itself."""
    rules = protocol[study]
    problems = [] if rules["frozenSha256"] else ["the people's answers are not frozen yet"]
    if frozen and rules["frozenSha256"] and gate.sha(frozen) != rules["frozenSha256"]:
        problems.append("the frozen file differs from the accepted one")
    if study == "suitability" and ed.digest(suitability_rows()) != rules["givenSha256"]:
        problems.append("the cases differ from the protocol")
    if not started and (root / rules["resultFile"]).exists():
        problems.append("the set was already scored once")
    return problems + gate.scorer_conditions(rules) + gate.people_conditions(protocol, study)


def score_requests(items, record):
    """`record(role, name, version, cases, function)` stores one harness run."""
    clear = [item for item in items if item["answer"]["clear"]]
    texts = {item["id"]: item["text"] for item in items}
    found = {key: understand_request(text, VOCABULARY) for key, text in texts.items()}

    def fields(result):
        values = {key: value for key, value in result.model_dump(include=set(FIELDS.values())).items()
                  if value not in (None, [])}
        wanted = sorted({*result.preferred_ingredients, *result.required_ingredients})
        values = {**values, **({"preferred_ingredients": wanted} if wanted else {})}
        return {key: sorted(value) if isinstance(value, list) else value for key, value in values.items()}

    cases = [{"id": item["id"], "input": item["id"], "expected": item["answer"]["fields"]} for item in clear]
    runs = [record("BASELINE", "keyword", "phase5-frozen-v1", cases, lambda key: phase5.keyword(texts[key], VOCABULARY)),
            record("CANDIDATE", "parser", found[items[0]["id"]].parser_version, cases, lambda key: fields(
                understand_request(texts[key], VOCABULARY)) if found[key].outcome == "PARSED" else {})]
    read_anyway = harness.fields([{"expected": case["expected"], "actual": fields(found[case["id"]])} for case in cases])
    limits = {item["id"]: {name for field in ("excluded_ingredients", "allergies")
                           for name in item["answer"]["fields"].get(field, ())} for item in items}
    ignored = sorted(key for key, names in limits.items() if found[key].outcome == "PARSED" and not names <= {
        *found[key].excluded_ingredients, *found[key].allergies})
    unclear = [item["id"] for item in items if not item["answer"]["clear"]]
    return runs, {
        "clearRequestsAnswered": harness.share(sum(found[item["id"]].outcome == "PARSED" for item in clear), len(clear)),
        "fieldsReadEvenWhenItAsked": read_anyway["fields"],
        "unclearRequestsQuestioned": harness.share(sum(found[key].outcome != "PARSED" for key in unclear), len(unclear)),
        "answeredWhileIgnoringARestriction": ignored}


def recommend(case):
    """The meal number the service puts first, or None. The sentence parser is skipped, so this tests the choice only."""
    raw = {"referenceTime": "2027-01-10T00:00:00Z", "text": "Suitability case", "contractVersion": 2,
           "snapshotId": rai.uid(9, 1), "safetyFacts": [], "substitutions": [], "listings": case["offers"],
           "ingredients": [{"id": rai.uid(3, n), "name": name, "aliases": []} for n, name in enumerate(FOODS, 1)],
           "recipes": [{"id": rai.uid(6, meal + 1), "name": MEALS[meal][0], "baseServings": 2,
                        "preparationMinutes": MEALS[meal][1], "provenance": "Synthetic evaluation meal",
                        "ingredients": [{"ingredientId": rai.uid(3, FOODS.index(food) + 1), "quantity": f"{grams}.000",
                                         "unit": "G"} for food, grams in MEALS[meal][2].items()]}
                       for meal in sorted(option["meal"] for option in case["options"])]}
    request = UnderstoodRequest(outcome="PARSED", budget=f"{case['budgetSen'] // 100}.{case['budgetSen'] % 100:02d}",
                                servings=case["people"], preferred_ingredients=case["wants"],
                                excluded_ingredients=case["avoids"], preparation_minutes=case["minutes"])
    result = compute_recommendations(RecommendationSnapshot.model_validate(raw), request)
    if result.outcome not in ("RECOMMENDED", "NO_FEASIBLE_RECIPE"):
        raise harness.IntegrationFailure(result.outcome)
    return int(str(result.results[0].recipeId)[-12:]) - 1 if result.results else None


def keyword_recipe(case):
    """The proposal's baseline: the meal that contains most of the wanted words. It knows no price, time or limit."""
    return max(sorted(case["options"], key=lambda option: option["name"]),
               key=lambda option: len(set(option["foods"]) & set(case["wants"])))["meal"]


def breaks_limit(case, option):
    return bool(option["sen"] > case["budgetSen"] or set(option["foods"]) & set(case["avoids"])
                or (case["minutes"] and option["minutes"] > case["minutes"]))


def score_suitability(items, record):
    answers = {item["id"]: item["answer"] == "yes" for item in items}
    cases = {case["id"]: case for case in suitability_cases()}
    good = {key: {option["meal"] for option in case["options"] if answers[f"{key}-{option['option']}"]}
            for key, case in cases.items()}
    scenarios = [{"id": key, "input": key, "expected": "SUITABLE", "feasible": bool(good[key])} for key in cases]

    def judged(choose):
        def answer(key):
            meal = choose(cases[key])
            chosen = [option for option in cases[key]["options"] if option["meal"] == meal]
            right = meal in good[key] if meal is not None else not good[key]
            return "SUITABLE" if right else "NOT_SUITABLE", {"hardViolations": sum(
                breaks_limit(cases[key], option) for option in chosen)}
        return answer

    runs = [record("BASELINE", "keyword-recipe-search", "1", scenarios, judged(keyword_recipe)),
            record("CANDIDATE", "recommendation", "symbolic-search-mamdani-v2", scenarios, judged(recommend))]
    options = [(case, option) for case in cases.values() for option in case["options"]]
    return runs, {"casesWithNoSuitableMeal": sum(not meals for meals in good.values()),
                  "mealsPeopleAcceptedAgainstAStatedLimit": sum(
                      breaks_limit(case, option) and option["meal"] in good[case["id"]] for case, option in options)}


SCORERS = {"requests": ("nlp-extraction", score_requests), "suitability": ("fuzzy-ranking", score_suitability)}


def score(study, frozen, evidence="PROTECTED_HELD_OUT"):
    """Score a frozen file. The harness refuses a protected run while the gate is closed."""
    component, function = SCORERS[study]
    data = gate.load(frozen)
    dataset = {"id": f"platera-human-{study}", "version": "1", "sha256": gate.sha(frozen)}
    harness.STUDIES[f"human-{study}"] = lambda _: conditions(study, gate.load(PROTOCOL), frozen, started=True)

    def record(role, name, version, cases, answer):
        return harness.run(component, cases, answer, evidence=evidence, study=f"human-{study}", dataset=dataset,
                           candidate={"id": name, "role": role, "modelVersion": version})

    runs, extra = function(data["items"], record)
    return {"study": study, "evidence": evidence, "frozenSha256": dataset["sha256"], "agreement": data["agreement"],
            "decided": data["decided"], "comparison": harness.compare(*runs), "more": extra}


# ---------------------------------------------------------------- command line

def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(value)


def run(args):
    if args.command == "gate":
        protocol = gate.load(PROTOCOL)
        for study in SCORERS:
            problems = conditions(study, protocol)
            print(f"{study}: {'CLOSED' if problems else 'OPEN, may be scored once'}  "
                  f"(sha256 to accept: {gate.digest(protocol, study)})")
            print("".join(f"  - {problem}\n" for problem in problems), end="")
    elif args.command == "prepare":
        writer = args.study == "requests"
        pack(args.out, "requests-writer" if writer else args.study, writer_rows() if writer else suitability_rows())
    elif args.command == "labels":
        _, _, texts = finished(args.folder, "requests-writer")
        pack(args.out, "requests", [{"id": key, "text": text} for key, text in texts.items()])
    elif args.command == "status":
        package, rows, _, problems = read(args.folder)
        print("\n".join([f"{package['study']}: {len(rows) - len(problems)} of {len(rows)} rows finished", *problems[:20]]))
        return bool(problems)
    elif args.command == "compare":
        report, decide = compare(args.study, args.first, args.second)
        new_folder(args.out)
        for name, folder in (("A", args.first), ("B", args.second)):
            (args.out / name).mkdir()
            for file in (SHEET, "package.json"):
                (args.out / name / file).write_bytes((folder / file).read_bytes())
        write_new(args.out / "agreement.json", ed.render(report))
        write_new(args.out / "attestation.json", ed.render(review.blank_attestation()))
        write_sheet(args.out / "decisions.csv", decision_columns(args.study), decide)
        print(ed.render(report), end="")
    elif args.command == "freeze":
        write_new(args.out, ed.render(freeze(args.study, args.review)))
        print(f"frozenSha256 for the protocol: {gate.sha(args.out)}")
    else:
        protocol = gate.load(PROTOCOL)
        problems = conditions(args.study, protocol, args.frozen)
        if problems:
            raise ValueError("The set may not be scored: " + "; ".join(problems))
        out = ROOT / protocol[args.study]["resultFile"]
        write_new(out, "")  # an interrupted run stays visible and cannot be repeated unnoticed
        result = score(args.study, args.frozen)
        out.write_text(ed.render(result), encoding="utf-8", newline="\n")
        print(ed.render(result["comparison"]["candidate"]["cases"]), end="")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("gate", help="what is still open, and the checksums to accept")
    blank = commands.add_parser("prepare", help="a blank folder for the writer or for a meal rater")
    blank.add_argument("study", choices=SCORERS)
    sheet = commands.add_parser("labels", help="a blank label folder from the writer's finished sentences")
    sheet.add_argument("folder", type=Path)
    commands.add_parser("status", help="unfinished rows of one folder").add_argument("folder", type=Path)
    both = commands.add_parser("compare", help="agreement figures and the rows a third person decides")
    both.add_argument("study", choices=SCORERS)
    both.add_argument("first", type=Path)
    both.add_argument("second", type=Path)
    final = commands.add_parser("freeze", help="the final answers, after the decisions and declarations")
    final.add_argument("study", choices=SCORERS)
    final.add_argument("--review", type=Path, required=True)
    for command in (blank, sheet, both, final):
        command.add_argument("--out", type=Path, required=True)
    once = commands.add_parser("score", help="score a frozen set once, when its gate is open")
    once.add_argument("study", choices=SCORERS)
    once.add_argument("--frozen", type=Path, required=True)
    try:
        return int(run(parser.parse_args(argv)) or 0)
    except (KeyError, OSError, ValueError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
