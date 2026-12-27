"""Finish and score the judgments that only people can make (EVAL-001, protocol EVAL-1-human).

    uv --directory ai-service run --locked python ../scripts/human_judgments.py gate
    ... decide <packet folder> --out <decisions file>.json
    ... freeze <packet folder> --decisions <decisions file>.json --out <frozen file>.json
    ... score packet --frozen <frozen file>.json

The packet folder is the one that Moayed's scripts/phase5_review_packets.py fills: qaid/ and garrah/, each with
inputs.json and labels.json. That tool checks and compares the two sheets. This one collects a third person's decision
where they differ, freezes the answers and scores them once.

The `meals` commands (prepare, status, compare, freeze-meals, score meals) belong to a second set with a real choice of
meals. It is only a proposal: nobody starts it before Moayed approves it. See docs/evaluation/HUMAN_JUDGMENTS.md.

No command fills in a judgment, and none can prove that a person made it. Finished files stay outside Git.
"""
import argparse
import csv
import functools
import hashlib
import json
import random
import sys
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
EXPOSED = EVALUATION / "requests" / "v0.1" / "requests.json"
SCENARIOS = EVALUATION / "scenarios.json"
SHEET = "sheet.csv"
YES_NO = ("yes", "no")

# ---------------------------------------------------------------- Moayed's packet: 40 requests and 38 legacy cases

REVIEWERS = ("qaid", "garrah")
LEAD = "Moayed Mohamed"  # built the parser and the ranking, so may not decide a label
VOCABULARY = [Ingredient(id=rai.uid(3, n), **item) for n, item in enumerate(gate.load(EXPOSED)["vocabulary"], 1)]
CODES = {name.lower(): item.name for item in VOCABULARY for name in (item.name, *item.aliases)}
DIETS = ("halal", "vegan", "vegetarian", "gluten-free", "dairy-free")
LISTS = ("preferred_ingredients", "excluded_ingredients", "allergies", "dietary_requirements")
FIELDS = ("budget", "servings", "preparation_minutes", *LISTS)
FAMILIES = {"nlp": 40, "suitability": 38}
OUTAGE = "E07"  # the packet gives the answer, and the case tests a stopped service, not a choice


def request_answer(row):
    """Outcome and fields in one spelling, so "Peanuts" and "peanut" are not counted as a disagreement."""
    if row["outcome"] not in ("PARSED", "NEEDS_CLARIFICATION", "INVALID_INPUT") or set(row["fields"]) != set(FIELDS):
        raise ValueError("the outcome or the list of fields is not valid")
    fields = {key: value for key, value in row["fields"].items() if value not in (None, [])}
    for key in LISTS:
        names = [str(name).strip().lower() for name in fields.get(key, ())]
        known = {name: name for name in DIETS} if key == "dietary_requirements" else CODES
        if unknown := [name for name in names if name not in known]:
            raise ValueError(f"{key}: '{unknown[0]}' is not in the list")
        if names:
            fields[key] = sorted({known[name] for name in names})
    return {"outcome": row["outcome"], "fields": fields}


def case_answer(row):
    recipes = sorted(set(row["acceptableRecipeIds"]))
    if (row["expectedOutcome"] == "RECOMMENDED") != bool(recipes):
        raise ValueError("a recommendation needs an acceptable recipe, and any other outcome none")
    return {"expectedOutcome": row["expectedOutcome"], "acceptableRecipeIds": recipes}


PACKET_ANSWERS = {"nlp": request_answer, "suitability": case_answer}


def packet(folder):
    """(inputs, input hash, {reviewer: labels}, {(family, id): {reviewer: answer}}) of two finished sheets."""
    sheets, inputs = {}, {}
    for name in REVIEWERS:
        inputs[name], sheets[name] = (gate.load(folder / name / file) for file in ("inputs.json", "labels.json"))
    data = inputs["qaid"]
    # The same fingerprint as phase5_review_packets.py
    found = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if data != inputs["garrah"] or any(sheet["inputSha256"] != found for sheet in sheets.values()):
        raise ValueError("The two reviewers did not work on the same frozen inputs")
    if data["catalog"] != gate.load(SCENARIOS)["catalog"]:
        raise ValueError("The catalog in the packet differs from scenarios.json")
    if len({sheet["reviewer"] for sheet in sheets.values()}) != 2:
        raise ValueError("The two sheets must come from two people")
    answers = {}
    for name, sheet in sheets.items():
        declared = sheet["attestation"]
        if declared["independentlyCompleted"] is not True or declared["predictionsConsulted"] is not False or not all(
                declared[key] for key in ("completedOn", "record", "priorExposure", "aiUse")):
            raise ValueError(f"{name}: the personal declaration is incomplete")
        for family, total in FAMILIES.items():
            rows = {row["id"]: row for row in sheet[family]}
            if len(sheet[family]) != total or rows.keys() != {row["id"] for row in data[family]}:
                raise ValueError(f"{name}: {family} must have the {total} given cases")
            for key, row in rows.items():
                try:
                    if row["reviewed"] is not True:
                        raise ValueError("not reviewed yet")
                    answers.setdefault((family, key), {})[name] = PACKET_ANSWERS[family](row)
                except ValueError as problem:
                    raise ValueError(f"{name}, {key}: {problem}") from None
    return data, found, sheets, answers


def differences(answers):
    return {key: pair for key, pair in answers.items() if pair["qaid"] != pair["garrah"]}


def decision_sheet(folder):
    """Only the cases on which the two people differ. `decision` is qaid, garrah or a complete answer of the same form."""
    data, found, _, answers = packet(folder)
    texts = {(family, row["id"]): row["text"] for family in FAMILIES for row in data[family]}
    return {"inputSha256": found, "decider": {"name": "", "completedOn": "", "record": "", "priorExposure": "", "aiUse": ""},
            "cases": [{"family": family, "id": key, "text": texts[family, key], **pair, "decision": None, "reason": ""}
                      for (family, key), pair in differences(answers).items()]}


def freeze_packet(folder, decisions):
    data, found, sheets, answers = packet(folder)
    decider, open_cases = decisions["decider"], differences(answers)
    if decisions["inputSha256"] != found or [(row["family"], row["id"]) for row in decisions["cases"]] != [*open_cases]:
        raise ValueError("The decisions belong to other sheets; run decide again")
    if not all(value.strip() for value in decider.values()) or not review.is_date(decider["completedOn"]):
        raise ValueError("The decider's declaration is incomplete. The date is YYYY-MM-DD")
    if decider["name"].strip().casefold() in {name.casefold() for name in (LEAD, *(s["reviewer"] for s in sheets.values()))}:
        raise ValueError("The decider may not be one of the two reviewers or the developer of the parser and ranking")
    final = {key: pair["qaid"] for key, pair in answers.items()}
    for row in decisions["cases"]:
        key, choice = (row["family"], row["id"]), row["decision"]
        if not choice or not row["reason"].strip():
            raise ValueError(f"{row['id']}: a decision and a reason are needed")
        if isinstance(choice, str) and choice not in REVIEWERS:
            raise ValueError(f"{row['id']}: the decision is qaid, garrah or a complete answer")
        final[key] = open_cases[key][choice] if isinstance(choice, str) else PACKET_ANSWERS[row["family"]](choice)
    return {"study": "packet", "inputSha256": found, "decider": decider,
            "agreement": {family: harness.share(sum(key[0] == family and key not in open_cases for key in answers), total) for family, total in FAMILIES.items()},
            "declarations": {name: sheet["attestation"] for name, sheet in sheets.items()},
            "note": "People's own statements. The tool cannot verify them.",
            **{family: [{**row, "answer": final[family, row["id"]]} for row in data[family]] for family in FAMILIES}}


# ---------------------------------------------------------------- the proposed set with a choice of meals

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
def meal_cases():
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


def meal_rows():
    return [{"id": f"{case['id']}-{option['option']}", "customer": customer(case), "meal": option["name"],
             "ingredients": ", ".join(option["foods"]), "minutes": str(option["minutes"]),
             "price": ringgit(option["sen"])} for case in meal_cases() for option in case["options"]]


GIVEN = ("id", "customer", "meal", "ingredients", "minutes", "price")
ANSWERS = ("suitable", "unsure", "notes")
DECISION = ("reason", "answerA", "answerB")
DECIDED = ("suitable", "rationale", "adjudicator", "date")


def write_sheet(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, columns, restval="")
        writer.writeheader()
        writer.writerows(rows)


def new_folder(path):
    if path.exists():
        raise ValueError(f"{path} already exists; choose a new name")
    path.mkdir(parents=True)


def prepare(out):
    """A blank folder for one person. Contains no answer, no system output and nobody else's work."""
    new_folder(out)
    write_sheet(out / SHEET, (*GIVEN, *ANSWERS), meal_rows())
    (out / GUIDE.name).write_text(GUIDE.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")


def read(folder):
    """(rows, answers, problems) of one person's folder. Answers are not repeated in the messages."""
    rows = review.read_csv(folder / SHEET, [*GIVEN, *ANSWERS])
    if [{key: row[key] for key in GIVEN} for row in rows] != meal_rows():
        raise ValueError(f"{folder.name}: a given column or row was changed")
    found, problems = {}, []
    for row in rows:
        if row["suitable"].lower() not in YES_NO or row["unsure"].lower() not in YES_NO:
            problems.append(f"{row['id']}: suitable and unsure must be yes or no")
        elif row["unsure"].lower() == "yes" and not row["notes"]:
            problems.append(f"{row['id']}: say in notes why you are unsure")
        else:
            found[row["id"]] = row["suitable"].lower()
    return rows, found, problems


def finished(folder):
    rows, answers, problems = read(folder)
    if problems:
        raise ValueError(f"{folder.name}: {len(problems)} rows are unfinished; run status")
    return rows, answers


def compare(first, second):
    """Agreement before any discussion, and the rows a third person decides."""
    (rows, a), (others, b) = finished(first), finished(second)
    unsure = {row["id"] for sheet in (rows, others) for row in sheet if row["unsure"].lower() == "yes"}
    report = ed.agreement(a, b)
    del report["disagreements"]
    decide = [{**{key: row[key] for key in GIVEN}, "reason": "DISAGREE" if a[row["id"]] != b[row["id"]] else "UNSURE",
               "answerA": a[row["id"]], "answerB": b[row["id"]]}
              for row in rows if a[row["id"]] != b[row["id"]] or row["id"] in unsure]
    return report, decide


def freeze_meals(folder):
    report, expected = compare(folder / "A", folder / "B")
    attestation = gate.load(folder / "attestation.json")
    review.check_attestation(attestation)
    rows = review.read_csv(folder / "decisions.csv", [*GIVEN, *DECISION, *DECIDED])
    if [[row[key] for key in (*GIVEN, *DECISION)] for row in rows] != [
            [row[key] for key in (*GIVEN, *DECISION)] for row in expected]:
        raise ValueError("decisions.csv does not match the two sheets; run compare again in a new folder")
    answers = finished(folder / "A")[1]
    for row in rows:
        if row["suitable"].lower() not in YES_NO or not all(row[key] for key in DECIDED) or not review.is_date(row["date"]):
            raise ValueError(f"decisions.csv, {row['id']}: suitable, rationale, adjudicator and date are needed")
        answers[row["id"]] = row["suitable"].lower()
    return {"study": "meals", "agreement": report, "decided": len(rows),
            "attestation": {key: attestation[key] for key in attestation if key != "instructions"},
            "answers": answers}


# ---------------------------------------------------------------- gate and score

def conditions(study, protocol, frozen=None, root=ROOT, started=False):
    """What still closes the gate. `started`: this run has just created the result file itself."""
    rules = protocol[study]
    problems = [] if rules["frozenSha256"] else ["the people's answers are not frozen yet"]
    if frozen and rules["frozenSha256"] and gate.sha(frozen) != rules["frozenSha256"]:
        problems.append("the frozen file differs from the accepted one")
    if study == "meals" and ed.digest(meal_rows()) != rules["givenSha256"]:
        problems.append("the cases differ from the protocol")
    if not started and (root / rules["resultFile"]).exists():
        problems.append("the set was already scored once")
    return problems + gate.scorer_conditions(rules) + gate.people_conditions(protocol, study)


def parser_fields(result):
    values = {key: value for key, value in result.model_dump(include=set(FIELDS)).items() if value not in (None, [])}
    wanted = {*result.preferred_ingredients, *result.required_ingredients}  # the sheet has one column for both
    return {**{key: sorted(value) if isinstance(value, list) else value for key, value in values.items()},
            **({"preferred_ingredients": sorted(wanted)} if wanted else {})}


def score_requests(items, record):
    """Details read in all requests, apart from the question whether the parser answered or asked."""
    texts = {item["id"]: item["text"] for item in items}
    found = {key: understand_request(text, VOCABULARY) for key, text in texts.items()}
    cases = [{"id": item["id"], "input": item["id"], "expected": item["answer"]["fields"]} for item in items]
    runs = [record("nlp-extraction", "BASELINE", "keyword", "phase5-frozen-v1", cases,
                   lambda key: phase5.keyword(texts[key], VOCABULARY)),
            record("nlp-extraction", "CANDIDATE", "parser", found[items[0]["id"]].parser_version, cases,
                   lambda key: parser_fields(understand_request(texts[key], VOCABULARY)))]
    answered = {key: result.outcome == "PARSED" for key, result in found.items()}
    clear = [item for item in items if item["answer"]["outcome"] == "PARSED"]
    others = [item["id"] for item in items if item["answer"]["outcome"] != "PARSED"]
    limits = {item["id"]: {name for field in ("excluded_ingredients", "allergies")
                           for name in item["answer"]["fields"].get(field, ())} for item in items}
    usable = harness.fields([{"expected": item["answer"]["fields"], "actual": parser_fields(found[item["id"]])
                              if answered[item["id"]] else {}} for item in clear])
    return {"comparison": harness.compare(*runs),
            "outcomeCorrect": harness.share(sum(found[item["id"]].outcome == item["answer"]["outcome"] for item in items), len(items)),
            "clearRequestsAnswered": harness.share(sum(answered[item["id"]] for item in clear), len(clear)),
            "fieldsTheCustomerGetsInClearRequests": usable["fields"],
            "unclearRequestsNotAnswered": harness.share(sum(not answered[key] for key in others), len(others)),
            "answeredWhileIgnoringARestriction": sorted(key for key, names in limits.items() if answered[key] and not names <= {
                *found[key].excluded_ingredients, *found[key].allergies})}


def ask_service(text, variant, catalog):
    """The service's outcome for one legacy sentence and shop. Java removes sold-out and expired offers first."""
    number, offers = {"chicken": 1, "broccoli": 2, "cauliflower": 3}, []
    for key in variant["listingIds"]:
        item = catalog["listings"][key]
        stock = variant.get("stockOverrides", {}).get(key, item["stock"])
        if stock and variant.get("expiresOverrides", {}).get(key, "9999") > catalog["clock"]:
            offers.append(rai.offer(number[key], rai.uid(3, number[key]), variant.get("packageOverridesG", {}).get(key, item["packageG"]),
                                    variant.get("discountOverrides", {}).get(key, item["price"]), stock))
    raw = {**rai.snapshot(offers=offers), "text": text, "contractVersion": 2, "snapshotId": rai.uid(9, 1), "safetyFacts": [],
           "ingredients": [item.model_dump(mode="json") for item in VOCABULARY]}
    return compute_recommendations(RecommendationSnapshot.model_validate(raw)).outcome


def score_legacy(items, record):
    """The 37 public cases that test a choice. There is one recipe, so a recommendation can only be that recipe."""
    items = [item for item in items if item["id"] != OUTAGE]
    catalog = gate.load(SCENARIOS)["catalog"]
    by_id = {item["id"]: item for item in items}
    engine = {row["id"]: row["actual"] for row in rai.benchmark_cases()}
    service = {key: ask_service(item["text"], catalog["variants"][item["fixture"]], catalog) for key, item in by_id.items()}
    suitable = {key: bool(item["answer"]["acceptableRecipeIds"]) for key, item in by_id.items()}
    scenarios = [{"id": key, "input": key, "expected": "SUITABLE", "feasible": suitable[key]} for key in by_id]

    def judged(outcomes):
        return lambda key: "SUITABLE" if (outcomes[key] == "RECOMMENDED") == suitable[key] else "NOT_SUITABLE"

    runs = [record("fuzzy-ranking", "BASELINE", "keyword-recipe-search", "1", scenarios, judged(dict.fromkeys(by_id, "RECOMMENDED"))),
            record("fuzzy-ranking", "CANDIDATE", "sentence-to-recommendation", "english-rules-v2+symbolic-search-mamdani-v2",
                   scenarios, judged(service))]
    exact = lambda outcomes: harness.share(sum(outcomes[key] == by_id[key]["answer"]["expectedOutcome"] for key in by_id), len(by_id))  # noqa: E731
    return {"comparison": harness.compare(*runs), "sameOutcomeAsThePeople": exact(service),
            "withThePublicRequestDetailsInsteadOfTheSentence": {
                "suitable": harness.share(sum(judged(engine)(key) == "SUITABLE" for key in by_id), len(by_id)),
                "sameOutcomeAsThePeople": exact(engine)},
            "notScoredHere": {OUTAGE: "A stopped service, not a choice. See docs/evaluation/customer-journeys/REPORT.md"}}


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


def score_meals(answers, record):
    cases = {case["id"]: case for case in meal_cases()}
    good = {key: {option["meal"] for option in case["options"] if answers[f"{key}-{option['option']}"] == "yes"}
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

    runs = [record("fuzzy-ranking", "BASELINE", "keyword-recipe-search", "1", scenarios, judged(keyword_recipe)),
            record("fuzzy-ranking", "CANDIDATE", "recommendation", "symbolic-search-mamdani-v2", scenarios, judged(recommend))]
    return {"comparison": harness.compare(*runs), "casesWithNoSuitableMeal": sum(not meals for meals in good.values()),
            "mealsPeopleAcceptedAgainstAStatedLimit": sum(breaks_limit(case, option) and option["meal"] in good[key]
                                                          for key, case in cases.items() for option in case["options"])}


SCORED = ("packet", "meals")


def score(study, frozen, evidence="PROTECTED_HELD_OUT"):
    """Score a frozen file. The harness refuses a protected run while the gate is closed."""
    data, sha = gate.load(frozen), gate.sha(frozen)
    if data["study"] != study:
        raise ValueError(f"This file belongs to {data['study']}")
    harness.STUDIES[f"human-{study}"] = lambda _: conditions(study, gate.load(PROTOCOL), frozen, started=True)

    def record(component, role, name, version, cases, answer):
        return harness.run(component, cases, answer, evidence=evidence, study=f"human-{study}",
                           dataset={"id": f"platera-human-{study}", "version": "1", "sha256": sha},
                           candidate={"id": name, "role": role, "modelVersion": version})

    results = {"meals": score_meals(data["answers"], record)} if study == "meals" else {
        "requests": score_requests(data["nlp"], record), "suitability": score_legacy(data["suitability"], record)}
    return {"study": study, "evidence": evidence, "frozenSha256": sha, "agreement": data["agreement"], **results}


# ---------------------------------------------------------------- command line

def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(value)


def run(args):
    if args.command == "gate":
        protocol = gate.load(PROTOCOL)
        for study in SCORED:
            problems = conditions(study, protocol)
            print(f"{study}: {'CLOSED' if problems else 'OPEN, may be scored once'}  "
                  f"(sha256 to accept: {gate.digest(protocol, study)})")
            print("".join(f"  - {problem}\n" for problem in problems), end="")
    elif args.command == "decide":
        sheet = decision_sheet(args.folder)
        write_new(args.out, ed.render(sheet))
        print(f"{len(sheet['cases'])} cases need a decision in {args.out}")
    elif args.command in ("freeze", "freeze-meals"):
        write_new(args.out, ed.render(freeze_packet(args.folder, gate.load(args.decisions)) if args.command == "freeze"
                                      else freeze_meals(args.folder)))
        print(f"frozenSha256 for the protocol: {gate.sha(args.out)}")
    elif args.command == "prepare":
        prepare(args.out)
    elif args.command == "status":
        rows, _, problems = read(args.folder)
        print("\n".join([f"{len(rows) - len(problems)} of {len(rows)} rows finished", *problems[:20]]))
        return bool(problems)
    elif args.command == "compare":
        report, decide = compare(args.first, args.second)
        new_folder(args.out)
        for name, folder in (("A", args.first), ("B", args.second)):
            (args.out / name).mkdir()
            (args.out / name / SHEET).write_bytes((folder / SHEET).read_bytes())
        write_new(args.out / "attestation.json", ed.render(review.blank_attestation()))
        write_sheet(args.out / "decisions.csv", (*GIVEN, *DECISION, *DECIDED), decide)
        print(ed.render(report), end="")
    else:
        protocol = gate.load(PROTOCOL)
        problems = conditions(args.study, protocol, args.frozen)
        if problems:
            raise ValueError("The set may not be scored: " + "; ".join(problems))
        out = ROOT / protocol[args.study]["resultFile"]
        write_new(out, "")  # an interrupted run stays visible and cannot be repeated unnoticed
        out.write_text(ed.render(score(args.study, args.frozen)), encoding="utf-8", newline="\n")
        print(f"Wrote {out}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    add = lambda name, text, *paths: (command := commands.add_parser(name, help=text),  # noqa: E731
                                      [command.add_argument(path, type=Path) for path in paths])[0]
    add("gate", "what is still open, and the checksums to accept")
    decide = add("decide", "the cases on which the two reviewers differ", "folder")
    final = add("freeze", "the final answers, after the decisions", "folder")
    final.add_argument("--decisions", type=Path, required=True)
    blank = add("prepare", "proposed meal set: a blank folder for one person")
    add("status", "proposed meal set: unfinished rows", "folder")
    both = add("compare", "proposed meal set: agreement and the rows a third person decides", "first", "second")
    meals = add("freeze-meals", "proposed meal set: the final answers", "folder")
    for command in (decide, final, blank, both, meals):
        command.add_argument("--out", type=Path, required=True)
    once = commands.add_parser("score", help="score a frozen file once, when its gate is open")
    once.add_argument("study", choices=SCORED)
    once.add_argument("--frozen", type=Path, required=True)
    try:
        return int(run(parser.parse_args(argv)) or 0)
    except (KeyError, OSError, TypeError, ValueError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
