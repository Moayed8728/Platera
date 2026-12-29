"""Phase 6 test answers that Claude checks blind and people check in part (docs/evaluation/phase6/AI-LABEL-AMENDMENT.md).

    python scripts/phase6_ai_labels.py ask   <matching|vision|malay> --data <private folder> --claude <claude.exe> --out <private folder>
    python scripts/phase6_ai_labels.py page  <matching|vision> --data <private folder> --ai <answers.json> --person <name> --out <new>.html [--first A.json] [--earlier E.json]
    python scripts/phase6_ai_labels.py merge <matching|vision> --data <private folder> --ai <answers.json> --first A.json [--second B.json] [--earlier E.json] --out <new folder>
    python scripts/phase6_ai_labels.py malay --data <private folder> --ai <answers.json>
    python scripts/phase6_ai_labels.py merge-ai <matching|vision> --data <private folder> --ai <answers.json> --second-ai <answers.json> [--earlier E.json] --out <new folder>

`merge-ai` and `ask --second` belong to amendment 3 (AI-ONLY-AMENDMENT.md), which works without people and applies only after
its approvals. There, too, an AI answer never changes a source answer: a case keeps it or is left out.

`ask` starts sessions without tools, project files or memory. They see neutral numbers with names, photos or sentences and
never a source answer. A batch that has an answer is never asked again. Claude's answer never outvotes a person: it lets a
source answer stand or sends the case to people. Everything stays in a private folder outside Git; only counts are printed.
"""
import argparse
import base64
import io
import json
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_checks as checks  # noqa: E402
import phase6_labels as blind  # noqa: E402
from evaluation_data import agreement  # noqa: E402
from phase6_evaluation import ASK, UNKNOWN, Refused, digest, load, rate, read_cases, render, sha, write_new  # noqa: E402

MODEL, EFFORT, SESSIONS = "claude-opus-5-6", "high", 4
SECOND_MODEL = "claude-sonnet-5-6"  # amendment 3: another model of the same maker
LEAST_KNOWN = 60
UNSURE, SEVERAL = "UNSURE", "SEVERAL"
NAMES_SAMPLE = 30           # with an ingredient, and again 30 without
CONTROLS = 40
BATCH = {"matching": 40, "vision": 10, "malay": 40}
SYSTEM = "You label data carefully and on your own. Use only what you see and know. Answer only with one JSON object, without other text."
QUESTION = {
    "matching": "Below are numbered names, as customers or shops write them, in English, Malay or a mix. For each name: which one of these ingredients could a cook use "
                "instead in an ordinary recipe? Looking or sounding similar is not enough. A dish, or a different product made from an ingredient, is not that ingredient. "
                "Answer with one ingredient id from the list, NONE if none of them fits, VAGUE if the name is so general that you would have to ask the customer, "
                "or UNSURE if you do not know.\n\nIngredients (id: name):\n{answers}\n\nNames:\n{items}\n\nAnswer as {{\"1\": \"...\", \"2\": \"...\"}} with every number.",
    "vision": "Above are {count} numbered photos. For each photo: is raw brinjal, carrot, garlic, ginger, potato or tomato clearly visible as a main thing? "
              "Peeled or cut is fine. Something small, cooked or in the background does not count, and neither do plants, flowers, dishes, drawings or packets. "
              "Answer with brinjal, carrot, garlic, ginger, potato or tomato, SEVERAL if more than one of the six is a main thing, NONE, or UNSURE."
              "\n\nAnswer as {{\"1\": \"...\", \"2\": \"...\"}} with every number.",
    "malay": "A customer in Malaysia writes to an app that plans a meal. Below are numbered messages in Malay or mixed Malay and English, and then single food words. "
             "Read each message and write down only what it really says:\n"
             "budget (number in RM), servings (people), meal_count, preparation_minutes, planning_days, allergies (foods), dietary_requirements (such as halal or vegetarian), "
             "excluded_ingredients (foods the customer does not want or cannot eat, without naming an allergy), required_ingredients (only foods that the "
             "message says must be used, with words such as must, mesti or wajib), preferred_ingredients (every other food the customer asks for). Leave out what is not said. Write foods in English.\n"
             "Also give: \"ask\": true if a careful app has to ask back before it can search safely, because the number of people, the budget or a restriction is missing, "
             "unclear or contradictory; \"natural\": yes, no or unsure, whether a customer in Malaysia could write it like this; \"comment\": what is wrong or unclear, or empty.\n"
             "For a food word give only its English meaning.\n\nMessages:\n{items}\n\nFood words:\n{words}\n\n"
             "Answer as {{\"messages\": {{\"1\": {{\"facts\": {{...}}, \"ask\": false, \"natural\": \"yes\", \"comment\": \"\"}}}}, \"words\": {{\"word\": \"meaning\"}}}} with every number and word."}


# ---------------------------------------------------------------- the blind sessions

def mixed(rows, study):
    """The order in which Claude sees the cases. It says nothing about the source."""
    return sorted(rows, key=lambda row: digest(["ai order", study, row["id"]]))


def picture(path):
    from PIL import Image  # only here: the tests need no image library
    image = Image.open(path).convert("RGB")
    image.thumbnail((800, 800))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)  # a new file, without the old file's descriptions
    return base64.b64encode(out.getvalue()).decode()


def content(study, batch, data):
    """What one session gets: numbers with names or photos, and the fixed question."""
    if study == "vision":
        parts = []
        for number, row in enumerate(batch, 1):
            parts += [{"type": "text", "text": f"Photo {number}:"},
                      {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": picture(data / row["file"])}}]
        return [*parts, {"type": "text", "text": QUESTION[study].format(count=len(batch))}]
    items = "\n".join(f"{number}. {row['text']}" for number, row in enumerate(batch, 1))
    if study == "malay":
        return [{"type": "text", "text": QUESTION[study].format(items=items, words="\n".join(food_words(data)))}]
    answers = "\n".join(f"{key}: {name}" for key, name in blind.possible_answers("matching").items())
    return [{"type": "text", "text": QUESTION[study].format(items=items, answers=answers)}]


def session(claude, parts, model=MODEL):
    """One new Claude session in an empty folder, without tools, settings, memory or saved history."""
    with tempfile.TemporaryDirectory(prefix="blind-") as folder:
        done = subprocess.run([str(claude), "-p", "--model", model, "--effort", EFFORT, "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config",
                               "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
                               "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
                              input=json.dumps({"type": "user", "message": {"role": "user", "content": parts}}) + "\n",
                              capture_output=True, text=True, encoding="utf-8", cwd=folder, timeout=580)
    last = {}
    for line in done.stdout.splitlines():
        try:
            found = json.loads(line)
        except ValueError:
            continue
        if isinstance(found, dict) and found.get("type") == "result":
            last = found
    if last.get("is_error") or not last.get("result"):
        raise ConnectionError(f"no answer: {str(last.get('result') or done.stderr)[:200]}")
    return {"text": last["result"], "models": sorted(last.get("modelUsage", {}))}


def json_in(text):
    try:
        found = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def read_answer(study, value):
    """Anything that is not a clear answer counts as UNSURE."""
    text = value.strip() if isinstance(value, str) else ""
    if study == "matching":
        allowed = {**{key: key for key in blind.possible_answers("matching")}, "NONE": None, "VAGUE": ASK}
    else:
        allowed = {**{key: key for key in blind.possible_answers("vision")}, "NONE": UNKNOWN, SEVERAL: SEVERAL}
    return allowed.get(text, UNSURE)


def ask(study, data, out, run, model=MODEL):
    """Asks every batch once and saves each reply at once, so that an interrupted run goes on without repeating a batch."""
    rows = cases_of(study, data)
    size = BATCH[study]
    batches = [rows[start:start + size] for start in range(0, len(rows), size)]
    (out / "replies").mkdir(parents=True, exist_ok=True)
    settings = {"model": model, "effort": EFFORT, "system": SYSTEM, "question": QUESTION[study], "batch": size,
                "cases": digest([row["id"] for row in rows]), "tool": sha(Path(__file__))}
    if (out / "settings.json").exists():
        if load(out / "settings.json") != settings:
            raise Refused("These answers were started with other settings")
    else:
        write_new(out / "settings.json", settings)

    def one(number):
        target = out / "replies" / f"{number:03d}.json"
        if not target.exists():
            write_new(target, run(content(study, batches[number], data)))

    problems = []
    with ThreadPoolExecutor(SESSIONS) as pool:
        for number, task in [(number, pool.submit(one, number)) for number in range(len(batches))]:
            try:
                task.result()
            except (ConnectionError, subprocess.SubprocessError, OSError) as problem:
                problems.append(f"batch {number}: {type(problem).__name__} {str(problem)[:160]}")
    if problems:
        raise Refused(f"{len(problems)} of {len(batches)} batches have no answer yet; run the same command again. {problems[0]}")
    replies = [load(out / "replies" / f"{number:03d}.json") for number in range(len(batches))]
    if study == "malay":
        found = json_in(replies[0]["text"])
        answers = {"messages": {row["id"]: (found.get("messages") or {}).get(str(number)) for number, row in enumerate(rows, 1)}, "words": found.get("words") or {}}
    else:
        answers = {row["id"]: read_answer(study, json_in(reply["text"]).get(str(number)))
                   for batch, reply in zip(batches, replies) for number, row in enumerate(batch, 1)}
    record = {"study": study, "answeredBy": "AI", **settings, "models": sorted({name for reply in replies for name in reply["models"]}), "answers": answers}
    write_new(out / "answers.json", record)
    return record


# ---------------------------------------------------------------- shared

def cases_of(study, data):
    if study == "malay":
        return [{"id": row["id"], "text": row["text"]} for row in mixed(malay_rows(data), study)]
    rows = read_cases(data, study)
    if study == "matching":
        rows = checks.names_to_check(rows, blind.possible_answers("matching"))
    return mixed(rows, study)


def read_ai(path, study, data):
    found = load(path)
    ids = [row["id"] for row in cases_of(study, data)]
    if found.get("study") != study or found.get("answeredBy") != "AI" or found.get("cases") != digest(ids):
        raise Refused(f"{path.name}: made for other cases")
    return found["answers"]


def compared(first, second):
    """Agreement of two sets of answers on the cases that both have."""
    both = sorted(first.keys() & second.keys())
    if not both:
        return {"cases": 0}
    found = agreement({key: first[key] for key in both}, {key: second[key] for key in both})
    return {**rate(found["agreed"], found["items"]), "cohenKappa": found["cohenKappa"]}


# ---------------------------------------------------------------- names

def name_parts(people, ai):
    """(names from the database, the fixed sample of the agreed ones, names where Claude and the database differ, vague names)"""
    vague = [row for row in people if row["origin"] == "WRITTEN_BY_ASSISTANT"]
    source = [row for row in people if row["origin"] != "WRITTEN_BY_ASSISTANT"]
    agreed = checks.order([row for row in source if ai[row["id"]] == row["label"]], "ai sample")
    sample = [row for some in (True, False) for row in [r for r in agreed if (r["label"] is not None) == some][:NAMES_SAMPLE]]
    return source, sample, [row for row in source if ai[row["id"]] != row["label"]], vague


def names_for(people, ai, first=None):
    source, sample, differ, vague = name_parts(people, ai)
    if first is None:
        return sample + differ + vague
    return [row for row in sample + differ if first[row["id"]] != row["label"]] + vague


def spread(rows, people, vocabulary, final):
    """The answers of the checked names, also for their machine-made variants. Names without an answer are left out."""
    by_text = {row["text"].casefold(): final.get(row["id"], "LEFT OUT") for row in people}
    by_text.update({name.casefold(): key for key, name in vocabulary.items()})
    result = []
    for row in rows:
        answer = by_text[row["base"].casefold()] if row["origin"] == "MACHINE_MADE" else final.get(row["id"], "LEFT OUT")
        if answer != "LEFT OUT":
            result.append({**row, "label": answer})
    return result


def names_by_ai(rows, vocabulary, one, two):
    """Amendment 3. The database answer stays if at least one of two blind sessions agrees; a vague name needs both."""
    people, final, agree = checks.names_to_check(rows, vocabulary), {}, Counter()
    for row in people:
        same = (one[row["id"]] == row["label"]) + (two[row["id"]] == row["label"])
        written = row["origin"] == "WRITTEN_BY_ASSISTANT"
        agree[("vague" if written else "database") + f"NamesWith{same}Agreeing"] += 1
        if same >= (2 if written else 1):
            final[row["id"]] = row["label"]
    result = spread(rows, people, vocabulary, final)
    source = {row["id"]: row["label"] for row in people if row["origin"] != "WRITTEN_BY_ASSISTANT"}
    return result, {**agree, "firstWithDatabase": compared({key: one[key] for key in source}, source),
                    "secondWithDatabase": compared({key: two[key] for key in source}, source),
                    "firstWithSecond": compared({key: one[key] for key in source}, {key: two[key] for key in source}),
                    "leftOut": len(rows) - len(result), "answersChanged": 0, "checkedByPeople": 0}


def merge_names(rows, vocabulary, ai, first, second):
    people = checks.names_to_check(rows, vocabulary)
    source, sample, differ, vague = name_parts(people, ai)
    if set(first) != {row["id"] for row in names_for(people, ai)} or set(second) != {row["id"] for row in names_for(people, ai, first)}:
        raise Refused("An answer file does not cover exactly its names")
    final, out = {row["id"]: row["label"] for row in source}, set()
    for row in sample + differ + vague:
        key = row["id"]
        votes = [row["label"]] if row["origin"] != "WRITTEN_BY_ASSISTANT" else []
        votes += [answers[key] for answers in (first, second) if key in answers and answers[key] != checks.DONT_KNOW]
        answer, count = Counter(votes).most_common(1)[0] if votes else (None, 0)
        if count >= 2:
            final[key] = answer
        else:
            final.pop(key, None)
            out.add(key)
    result = spread(rows, people, vocabulary, final)
    database, wrong = {row["id"]: row["label"] for row in source}, sum(first[row["id"]] != row["label"] for row in sample)
    seen = {key: value for key, value in first.items() if value != checks.DONT_KNOW}
    record = {"databaseNames": len(source), "claudeWithDatabase": compared({key: ai[key] for key in database}, database),
              "claudeWithFirstPerson": compared({key: ai[key] for key in database}, seen), "databaseWithFirstPerson": compared(database, seen),
              "sample": len(sample), "sampleDifferent": wrong, "claudeQuestioned": len(differ), "vague": len(vague),
              "checkedByFirst": len(first), "checkedBySecond": len(second), "notKnown": [sum(v == checks.DONT_KNOW for v in a.values()) for a in (first, second)],
              "noPersonOfTheTeam": len(source) - len(sample) - len(differ), "noMajority": len(out), "leftOut": len(rows) - len(result),
              "answersFromOriginalName": sum(row["origin"] == "MACHINE_MADE" for row in result),
              "changedFromDatabase": sum(key in final and final[key] != value for key, value in database.items())}
    limit = checks.LIMIT["matching"]
    problems = [f"{wrong} of {len(sample)} sample names differ: people must check all names"] if sample and wrong / len(sample) > limit else []
    return result, record, problems


# ---------------------------------------------------------------- photos

def photo_parts(rows, ai, earlier=None):
    """Per group in the fixed order: usable photos up to the number that is wanted, and the ones a person has to decide."""
    earlier, result = earlier or {}, []
    for group in plain_groups(rows):
        usable, decide = [], []
        for row in group["items"]:
            if len(usable) >= group["wanted"]:
                break
            if ai[row["id"]] == row["label"]:
                usable.append(row)
            elif not group["known"]:
                decide.append(row)
        doubted = [row for row in usable if earlier.get(row["id"]) is False]
        sample = [row for row in usable if checks.picked(row, "ai photos")]
        result.append({**group, "usable": usable, "decide": decide, "doubted": doubted, "sample": sample,
                       "dropped": sum(ai[row["id"]] != row["label"] for row in group["items"]) if group["known"] else 0})
    return result


def plain_groups(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["label"] if row["label"] != UNKNOWN else row["category"], []).append(row)
    return [{"name": name, "known": items[0]["label"] != UNKNOWN, "wanted": checks.WANTED["known" if items[0]["label"] != UNKNOWN else "other"],
             "items": checks.order(items, "photos")} for name, items in sorted(groups.items())]


def photo_sheet(rows, ai, earlier=None):
    """(page groups, control photo ids). Controls are clear cases of the opposite kind, spread over the parts."""
    parts = photo_parts(rows, ai, earlier)
    clear = {known: checks.order([row for part in parts if part["known"] == known for row in part["usable"] if earlier is None or earlier.get(row["id"]) is not False],
                                 "ai controls") for known in (True, False)}
    groups, controls = [], []
    for number, part in enumerate(parts):
        own = {row["id"]: row for row in part["sample"] + part["doubted"] + part["decide"]}
        extra = [clear[not part["known"]].pop() for _ in range(CONTROLS // len(parts) + (number < CONTROLS % len(parts))) if clear[not part["known"]]]
        controls += [(number, row["id"]) for row in extra]
        shown = checks.order([*own.values(), *extra], f"ai page {number}")
        groups.append({"ask": part["name"] if part["known"] else None, "wanted": None, "items": [{"id": row["id"], "file": row["file"]} for row in shown]})
    return groups, controls


def photo_page(rows, ai, person, earlier=None):
    groups, _ = photo_sheet(rows, ai, earlier)
    return checks.page_of({"study": "vision", "person": person, "groups": groups})


def photos_by_ai(rows, one, two, earlier=None):
    """Amendment 3. A photo that a person doubted never counts. A vegetable needs both blind sessions; if that gives too few,
    photos with one of them fill up to the minimum. A photo of something else stays if at least one session sees nothing."""
    earlier, final, groups = earlier or {}, [], {}
    for group in plain_groups(rows):
        same = {row["id"]: (one[row["id"]] == row["label"]) + (two[row["id"]] == row["label"]) for row in group["items"]}
        fit = [row for row in group["items"] if earlier.get(row["id"]) is not False]
        chosen = [row for row in fit if same[row["id"]] >= (2 if group["known"] else 1)][:group["wanted"]]
        weaker = [row for row in fit if same[row["id"]] == 1][:max(0, LEAST_KNOWN - len(chosen))] if group["known"] else []
        final += chosen + weaker
        groups[group["name"]] = {"photos": len(group["items"]), "used": len(chosen) + len(weaker),
                                 "usedWithOneSession": sum(same[row["id"]] == 1 for row in chosen + weaker), "doubtedByPerson": len(group["items"]) - len(fit)}
    source = {row["id"]: row["label"] for row in rows}
    kinds = {name: {key: value for key, value in source.items() if (value != UNKNOWN) == known} for name, known in (("Vegetables", True), ("Other", False))}
    return final, {"perGroup": groups, "answersChanged": 0, "usedAndSeenByAPersonWhoseControlsFailed": sum(row["id"] in earlier for row in final),
                   **{f"{who}WithSource{name}": compared({key: answers[key] for key in part}, part) for who, answers in (("first", one), ("second", two)) for name, part in kinds.items()},
                   "firstWithSecond": compared(one, two)}


def merge_photos(rows, ai, found, earlier=None):
    groups, controls = photo_sheet(rows, ai, earlier)
    if found.get("study") != "vision" or found.get("sheetSha256") != digest(groups) or found["seen"] != [[item["id"] for item in group["items"]] for group in groups]:
        raise Refused("The photo answers are not finished or were made for other photos")
    clicks, parts = {(g, key) for g, key in found["clicks"]}, photo_parts(rows, ai, earlier)
    fits = {(g, item["id"]): ((g, item["id"]) in clicks) == bool(group["ask"]) for g, group in enumerate(groups) for item in group["items"]}
    missed = sum(fits[key] for key in controls)
    final, repeated, differ, counts = [], 0, 0, Counter()
    person, claude = {}, {}
    for g, part in enumerate(parts):
        sample = {row["id"] for row in part["sample"]}
        for row in part["usable"] + part["decide"]:
            seen = (g, row["id"]) in fits
            good = fits.get((g, row["id"]), True)
            if row["id"] in sample:
                repeated, differ = repeated + 1, differ + (not good)
                person[row["id"]], claude[row["id"]] = good, True
            counts["seenByPerson"] += seen
            counts["leftOutByPerson"] += not good
            final += [row] if good else []
        counts["questionedByClaude"] += len(part["decide"])
        counts["questionedByEarlierAnswers"] += len(part["doubted"])
        counts["vegetablePhotosDroppedByClaude"] += part["dropped"]
    asked = {row["id"]: row["label"] for row in rows}
    record = {**counts, "photos": len(rows), "usableBeforePeople": sum(len(part["usable"]) for part in parts),
              "claudeWithSourceVegetables": compared({k: ai[k] for k, v in asked.items() if v != UNKNOWN}, {k: v for k, v in asked.items() if v != UNKNOWN}),
              "claudeWithSourceOther": compared({k: ai[k] for k, v in asked.items() if v == UNKNOWN}, {k: v for k, v in asked.items() if v == UNKNOWN}),
              "sample": repeated, "sampleDifferent": differ, "personConfirmsSample": rate(repeated - differ, repeated), "controls": len(controls), "controlsMissed": missed,
              "claudeWithEarlierPerson": compared({key: ai[key] == asked[key] for key in earlier or {}}, earlier or {}),
              "perGroup": dict(Counter(row["label"] if row["label"] != UNKNOWN else row["category"] for row in final))}
    problems = []
    if repeated and differ / repeated > checks.LIMIT["vision"]:
        problems.append(f"{differ} of {repeated} sample photos differ: a person must check all usable photos")
    if controls and missed / len(controls) > checks.CONTROLS_MISSED:
        problems.append(f"{missed} of {len(controls)} control photos missed: another person must do the page again")
    return final, record, problems


# ---------------------------------------------------------------- Malay sentences

def malay_rows(data):
    first = {}
    for row in read_cases(data, "nlp"):
        if row["language"] != "en":
            first.setdefault(row["id"].split("-")[0], row)
    return list(first.values())


def food_words(data):
    return sorted({food["ms"] for food in load(data / "foods.json").values()})


def malay_report(data, answers):
    """Compares Claude's blind reading with the intended meaning. Returns what needs a reference, private."""
    foods, open_cases = load(data / "foods.json"), {}

    def plain(key, value):
        if key in ("allergies", "dietary_requirements", "excluded_ingredients", "required_ingredients", "preferred_ingredients"):
            return sorted(str(item).strip().casefold() for item in (value if isinstance(value, list) else [value]))
        return round(float(value), 2) if isinstance(value, (int, float)) or str(value).replace(".", "", 1).isdigit() else str(value)
    for row in malay_rows(data):
        said = answers["messages"].get(row["id"]) or {}
        wanted = {key: plain(key, [foods[item]["en"] if item in foods else item for item in value] if isinstance(value, list) else value)
                  for key, value in row["expected"]["fields"].items() if value not in (None, [], "")}
        read = {key: plain(key, value) for key, value in (said.get("facts") or {}).items() if value not in (None, [], "")}
        why = [f"{key}: meant {wanted.get(key)}, read {read.get(key)}" for key in sorted(wanted.keys() | read.keys()) if wanted.get(key) != read.get(key)]
        if (row["expected"]["outcome"] == "NEEDS_CLARIFICATION") != bool(said.get("ask")):
            why.append(f"ask back: meant {row['expected']['outcome'] == 'NEEDS_CLARIFICATION'}, read {said.get('ask')}")
        if said.get("natural") != "yes":
            why.append(f"natural: {said.get('natural')} {said.get('comment') or ''}")
        if why:
            open_cases[row["id"]] = {"text": row["text"], "why": why, "comment": said.get("comment")}
    words = {food["ms"]: {"meant": food["en"], "read": answers["words"].get(food["ms"])} for food in foods.values()
             if str(answers["words"].get(food["ms"])).strip().casefold() != food["en"].casefold()}
    return open_cases, words


# ---------------------------------------------------------------- commands

def main(argv=None, run=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("ask", "page", "merge", "malay", "merge-ai"):
        command = commands.add_parser(name)
        if name != "malay":
            command.add_argument("study", choices=("matching", "vision", "malay") if name == "ask" else ("matching", "vision"))
            command.add_argument("--out", type=Path, required=True)
        command.add_argument("--data", type=Path, required=True)
        if name == "ask":
            command.add_argument("--claude", type=Path)
            command.add_argument("--second", action="store_true", help="the second blind session of amendment 3; only after its approvals")
        else:
            command.add_argument("--ai", type=Path, required=True)
        if name in ("page", "merge"):
            command.add_argument("--first", type=Path, required=name == "merge")
        if name == "merge-ai":
            command.add_argument("--second-ai", type=Path, required=True)
        if name in ("page", "merge", "merge-ai"):
            command.add_argument("--earlier", type=Path, help="earlier photo answers of a person whose page did not pass the control photos")
        if name == "page":
            command.add_argument("--person", required=True)
        if name == "merge":
            command.add_argument("--second", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "ask":
            model = SECOND_MODEL if args.second else MODEL
            record = ask(args.study, args.data, args.out, run or (lambda parts: session(args.claude, parts, model)), model)
            shown = Counter("a class" if value not in (None, ASK, UNSURE, UNKNOWN, SEVERAL) else str(value) for value in record["answers"].values()) if args.study != "malay" else {}
            print(render({"answers": len(record["answers"]["messages"]) if args.study == "malay" else len(record["answers"]), "kinds": dict(shown),
                          "models": record["models"], "sha256": sha(args.out / "answers.json")}), end="")
            return 0
        if args.command == "malay":
            differ, words = malay_report(args.data, read_ai(args.ai, "malay", args.data))
            write_new(args.ai.with_name("differences.json"), {"messages": differ, "words": words})
            print(f"{len(malay_rows(args.data))} sentences, {len(differ)} need a reference; {len(food_words(args.data))} food words, {len(words)} need one")
            return 0
        rows, ai = read_cases(args.data, args.study), read_ai(args.ai, args.study, args.data)
        if args.command == "merge-ai":
            two = read_ai(args.second_ai, args.study, args.data)
            if load(args.ai)["model"] != MODEL or load(args.second_ai)["model"] != SECOND_MODEL:
                raise Refused("Two sessions with the two agreed models are needed")
            earlier = checks.by_group(checks.read_photos(args.earlier, rows), rows)[0] if args.earlier else None
            final, record = names_by_ai(rows, blind.possible_answers("matching"), ai, two) if args.study == "matching" else photos_by_ai(rows, ai, two, earlier)
            args.out.mkdir(parents=True)
            write_new(args.out / "record.json", {"amendment": "docs/evaluation/phase6/AI-ONLY-AMENDMENT.md", "aiAnswersSha256": [sha(args.ai), sha(args.second_ai)], **record, "cases": len(final)})
            write_new(args.out / "cases.json", final)
            if args.study == "vision":
                checks.copy_photos(args.data, args.out, final)
            print(render({**record, "cases": len(final)}), end="")
            return 0
        if args.study == "matching":
            vocabulary = blind.possible_answers("matching")
            people = checks.names_to_check(rows, vocabulary)
            first = checks.read_names(args.first, names_for(people, ai), True) if args.first else None
            if args.command == "page":
                shown = names_for(people, ai, first)
                write_new(args.out, checks.names_page(shown, args.person, True))
                print(f"{len(shown)} names for {args.person}")
                return 0
            if not args.second or load(args.first)["person"].strip().casefold() == load(args.second)["person"].strip().casefold():
                raise Refused("Two different people are needed")
            final, record, problems = merge_names(rows, vocabulary, ai, first, checks.read_names(args.second, names_for(people, ai, first), True))
        else:
            earlier = checks.by_group(checks.read_photos(args.earlier, rows), rows)[0] if args.earlier else None
            if args.command == "page":
                write_new(args.out, photo_page(rows, ai, args.person, earlier))
                print(f"{sum(len(group['items']) for group in photo_sheet(rows, ai, earlier)[0])} photos for {args.person}")
                return 0
            if args.earlier and load(args.first)["person"].strip().casefold() == load(args.earlier)["person"].strip().casefold():
                raise Refused("The person whose page did not pass cannot do this check")
            found = load(args.first)
            checks.require_statement(args.first, found, checks.STATEMENT)
            final, record, problems = merge_photos(rows, ai, found, earlier)
        files = [path for path in (args.first, args.second, args.earlier) if path]
        record = {"amendment": "docs/evaluation/phase6/AI-LABEL-AMENDMENT.md", "aiAnswersSha256": sha(args.ai), "people": [load(path)["person"] for path in files],
                  "statements": [load(path)["statement"] for path in files], **record, "cases": len(final), "problems": problems}
        args.out.mkdir(parents=True)
        write_new(args.out / "record.json", record)
        print(render({key: value for key, value in record.items() if key != "statements"}), end="")
        if problems:
            return 1
        write_new(args.out / "cases.json", final)
        if args.study == "vision":
            checks.copy_photos(args.data, args.out, final)
        return 0
    except (Refused, FileExistsError, FileNotFoundError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
