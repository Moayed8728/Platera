"""Phase 6 answers with less manual work (amendment 1 of docs/evaluation/phase6/LABEL-AMENDMENT.md).

    python scripts/phase6_checks.py page  <matching|vision> --data <private folder> --person <name> --out <new>.html [--after first.json] [--lookup]
    python scripts/phase6_checks.py merge <matching|vision> --data <private folder> --first A.json --second B.json --out <new folder> [--lookup]

The first person checks every case that needs a person. The second person gets their page `--after` that: every case where
the first person and the source differ or the source is not a person, a fixed random fifth of the rest, and nothing that
shows which is which. Neither may develop a model or use AI. `merge` counts votes, applies the quality limits that were
fixed in advance, and prints counts only. `--lookup` follows amendment 2: a person may look a food up without AI, and "I don't
know" is no vote. Everything stays in a private folder outside Git.
"""
import argparse
import html
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase6_labels as blind  # noqa: E402
from phase6_evaluation import UNKNOWN, Refused, digest, load, read_cases, render, write_new  # noqa: E402

SAMPLE = 5                  # the second person repeats one of five
CONTROL = 10                # one hidden control photo after every ten
WANTED = {"known": 66, "other": 55}   # stop a group of photos when this many are usable; 60 and 50 are needed
LIMIT = {"matching": 0.10, "vision": 0.05}  # most that may differ in the random fifth
CONTROLS_MISSED = 0.05
STATEMENT = {"judgedMyself": "I judged every photo myself, by what I see. No AI and no other person chose for me.",
             "doNotDevelopModels": "I do not develop the models that will be tested."}
DONT_KNOW = "DON'T KNOW"
LOOKED_UP = ("lookedUpAsAllowed", "I looked foods up only in dictionaries, recipes, shops or pictures. No AI answer or summary, no translation app, "
             "no online encyclopedia or food database.")


def order(rows, salt):
    return sorted(rows, key=lambda row: digest([salt, row["id"]]))


def picked(row, salt):
    return int(digest([salt, row["id"]])[:8], 16) % SAMPLE == 0


# ---------------------------------------------------------------- names

def names_to_check(rows, vocabulary):
    """Names that need a person, plus the originals of machine-made variants. A frozen ingredient name needs nobody."""
    known = {name.casefold() for name in vocabulary.values()}
    people = [row for row in rows if row["origin"] != "MACHINE_MADE"]
    texts = {row["text"].casefold() for row in people}
    for row in rows:
        base = row.get("base")
        if row["origin"] == "MACHINE_MADE":
            if not base:
                raise Refused(f"{row['id']}: a machine-made name without its original")
            if base.casefold() not in known | texts:
                texts.add(base.casefold())
                people.append({"id": f"B-{row['id']}", "text": base, "label": row["label"], "origin": "PUBLIC_DATABASE"})
    return people


def second_names(people, first):
    return [row for row in people if row["origin"] == "WRITTEN_BY_ASSISTANT" or first[row["id"]] != row["label"] or picked(row, "names")]


def merge_names(rows, vocabulary, first, second):
    people = names_to_check(rows, vocabulary)
    needed = {row["id"] for row in second_names(people, first)}
    if set(first) != {row["id"] for row in people} or set(second) != needed:
        raise Refused("An answer file does not cover exactly its names")
    final, left_out, repeated, differ = {}, [], 0, 0
    for row in people:
        key, votes = row["id"], [first[row["id"]]] if first[row["id"]] != DONT_KNOW else []
        if row["origin"] != "WRITTEN_BY_ASSISTANT":  # an assistant's proposal is not a vote
            votes.append(row["label"])
        if key in needed:
            votes += [second[key]] if second[key] != DONT_KNOW else []
            if row["origin"] != "WRITTEN_BY_ASSISTANT" and first[key] == row["label"]:
                repeated, differ = repeated + 1, differ + (second[key] != first[key])
        answer, count = Counter(votes).most_common(1)[0] if votes else (None, 0)
        if count >= 2:
            final[key] = answer
        else:
            left_out.append(key)
    by_text = {row["text"].casefold(): final.get(row["id"], "LEFT OUT") for row in people}
    by_text.update({name.casefold(): key for key, name in vocabulary.items()})
    result = []
    for row in rows:
        answer = by_text[row["base"].casefold()] if row["origin"] == "MACHINE_MADE" else final.get(row["id"], "LEFT OUT")
        if answer != "LEFT OUT":
            result.append({**row, "label": answer})
    return result, {"checkedByFirst": len(first), "checkedBySecond": len(second), "answersFromOriginalName": sum(r["origin"] == "MACHINE_MADE" for r in result),
                    "notKnown": [sum(value == DONT_KNOW for value in answers.values()) for answers in (first, second)],
                    "noMajority": len(left_out), "leftOut": len(rows) - len(result), "repeated": repeated, "repeatedDifferent": differ,
                    "changedFromSource": sum(a["label"] != b["label"] for a in rows for b in result if a["id"] == b["id"])}


# ---------------------------------------------------------------- photos

def photo_groups(rows, second=None):
    """Groups in a fixed random order with hidden controls. For the second person: a random fifth of what the first accepted."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["label"] if row["label"] != UNKNOWN else row["category"]].append(row)
    result = []
    for name in sorted(groups):
        known = groups[name][0]["label"] != UNKNOWN
        own = order(groups[name], "photos")
        if second is not None:
            own = [row for row in own if row["id"] in second and picked(row, "photos")]
            if not own:
                continue
        others = order([row for row in rows if (row["label"] == UNKNOWN) == known], "control " + name)
        shown = []
        for index, row in enumerate(own):
            shown.append(row)
            if index % CONTROL == CONTROL // 2:
                shown.append(others[index // CONTROL])
        result.append({"name": name, "known": known, "items": shown, "wanted": WANTED["known" if known else "other"] if second is None else None})
    return result


def sheet_of(rows, person, second=None):
    groups = [{"ask": group["name"] if group["known"] else None, "wanted": group["wanted"],
               "items": [{"id": row["id"], "file": row["file"]} for row in group["items"]]} for group in photo_groups(rows, second)]
    return {"study": "vision", "person": person, "groups": groups}


PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Photo check</title>
<style>*{box-sizing:border-box}body{font:16px/1.5 system-ui;max-width:1100px;margin:0 auto;padding:16px;color:#1b1f1c;background:#f6faf5}h1{font-size:1.4rem;margin:0}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px;margin:14px 0}#grid button{padding:0;border:5px solid transparent;border-radius:10px;background:#dfe6df;cursor:pointer;height:200px;overflow:hidden}
#grid img{width:100%;height:100%;object-fit:contain;display:block}#grid button.on{border-color:#216346;background:#bfe3cc}:focus-visible{outline:3px solid #b36b00;outline-offset:2px}
.row{display:flex;gap:8px;margin:12px 0}.row button{font:inherit;min-height:44px;padding:8px 16px;border-radius:8px;border:1px solid #87958a;background:#fff;cursor:pointer}.row .main{background:#216346;color:#fff}
label{display:block;margin-top:10px}input[type=text]{font:inherit;width:100%;min-height:44px;padding:8px}progress{width:100%;accent-color:#216346}</style></head><body>
<h1 id="ask" aria-live="polite"></h1><p id="help"></p><progress id="bar"></progress><div id="count" role="status"></div><div id="grid"></div>
<div class="row"><button id="back">Back</button><button id="next" class="main">Next</button></div>
<div id="end" hidden><h1>All photos are done</h1><p>Tick only what is true. If something is not, leave it open and explain it below.</p>__CHECKS__
<label>Date you finished <input id="date" type="text" placeholder="2027-01-10"></label><label>Anything we should know <input id="remark" type="text"></label>
<div class="row"><button class="main" id="save">Download my answers</button></div><div id="msg" role="status"></div></div>
<script>const sheet=__SHEET__,key='platera-photos-'+sheet.person+'-'+sheet.sheetSha256,G=sheet.groups,N=12,$=id=>document.getElementById(id);
let s={g:0,p:0,on:{}};try{s=JSON.parse(localStorage.getItem(key))||s}catch(e){}
const on=(g,id)=>!!s.on[g+':'+id];
function upto(g){const x=G[g];if(!x.wanted)return x.items.length;let n=0;for(let i=0;i<x.items.length;i++){n+=on(g,x.items[i].id)===!!x.ask;if((i+1)%N===0&&n>=x.wanted)return i+1}return x.items.length}
function draw(){try{localStorage.setItem(key,JSON.stringify(s))}catch(e){$('msg').textContent='This browser does not save. Finish in one go.'}
const end=s.g>=G.length;$('end').hidden=!end;$('grid').hidden=$('next').hidden=end;$('bar').max=G.length;$('bar').value=s.g;if(end){$('ask').textContent='';$('help').textContent='';$('count').textContent='';$('grid').replaceChildren();return}
const x=G[s.g],from=s.p*N;$('ask').textContent=x.ask?'Click every photo that shows '+(x.ask==='brinjal'?'brinjal (eggplant, terung)':x.ask):'Click every photo of raw brinjal, carrot, garlic, ginger, potato or tomato';
$('help').textContent=x.ask?'It must be raw, clear to see and the main thing. Peeled or cut is fine. Leave out plants, flowers, dishes, drawings, packets and anything you are not sure about.':'Click only when one of these six is raw and a main thing in the photo, alone or among other food. Do not click when it is small, cooked or in the background. Most photos show none: then just press Next.';
$('count').textContent='Part '+(s.g+1)+' of '+G.length+', page '+(s.p+1);
$('grid').replaceChildren(...x.items.slice(from,from+N).map((m,i)=>{const b=document.createElement('button'),p=document.createElement('img');p.src=m.file;p.alt='Photo '+(i+1);b.append(p);const set=()=>{b.className=on(s.g,m.id)?'on':'';b.setAttribute('aria-pressed',on(s.g,m.id))};b.onclick=()=>{const k=s.g+':'+m.id;if(s.on[k])delete s.on[k];else s.on[k]=1;set();try{localStorage.setItem(key,JSON.stringify(s))}catch(e){}};set();return b}));scrollTo(0,0)}
$('next').onclick=()=>{if((s.p+1)*N>=upto(s.g)){s.g++;s.p=0}else s.p++;draw()};
$('back').onclick=()=>{if(s.p>0)s.p--;else if(s.g>0){s.g--;s.p=Math.ceil(upto(s.g)/N)-1}draw()};
$('save').onclick=()=>{const st={date:$('date').value.trim(),remark:$('remark').value.trim()};document.querySelectorAll('[data-s]').forEach(c=>st[c.dataset.s]=c.checked);
const seen=G.map((x,g)=>x.items.slice(0,upto(g)).map(m=>m.id)),clicks=[];G.forEach((x,g)=>seen[g].forEach(id=>{if(on(g,id))clicks.push([g,id])}));
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({study:'vision',person:sheet.person,sheetSha256:sheet.sheetSha256,statement:st,seen,clicks},null,1)],{type:'application/json'}));a.download='photos-'+sheet.person+'.json';a.click();$('msg').textContent=st.date?'Complete. Send the file only to Omar Elnamla.':'Please add the date and download again.'};draw();</script></body></html>
"""


def photo_page(rows, person, second=None):
    return page_of(sheet_of(rows, person, second))


def copy_photos(data, out, rows):
    (out / "images").mkdir()
    for row in rows:
        shutil.copy2(data / row["file"], out / row["file"])


def page_of(sheet):
    sheet["sheetSha256"] = digest(sheet["groups"])
    checks = "".join(f'<label><input type="checkbox" data-s="{key}"> {html.escape(line)}</label>' for key, line in STATEMENT.items())
    return PAGE.replace("__CHECKS__", checks).replace("__SHEET__", json.dumps(sheet, ensure_ascii=False).replace("<", "\\u003c"))


def read_photos(path, rows, second=None):
    found = load(path)
    if found.get("study") != "vision" or found.get("sheetSha256") != digest(sheet_of(rows, "", second)["groups"]):
        raise Refused(f"{path.name}: made for other photos")
    require_statement(path, found, STATEMENT)
    return found


def by_group(found, rows, second=None):
    """Photo id -> usable for the photos this person saw, the controls and the missed controls. A photo can be in two groups."""
    groups = photo_groups(rows, second)
    label = {row["id"]: row for row in rows}
    usable, controls, missed, confirmed = {}, 0, 0, set()
    clicks = {(g, key) for g, key in found["clicks"]}
    if len(found["seen"]) != len(groups):
        raise Refused("A group of photos is missing")
    for g, (group, ids) in enumerate(zip(groups, found["seen"])):
        everything = [row["id"] for row in group["items"]]
        good = sum(((g, key) in clicks) == group["known"] for key in ids)
        if ids != everything[:len(ids)] or (len(ids) < len(everything) and (group["wanted"] is None or good < group["wanted"])):
            raise Refused(f"Part {g + 1} is not finished or was shown in another order")
        for key in ids:
            if (label[key]["label"] != UNKNOWN) == group["known"]:
                usable[key] = ((g, key) in clicks) == group["known"]
                if group["known"] and usable[key]:
                    confirmed.add(key)
    for g, (group, ids) in enumerate(zip(groups, found["seen"])):
        for key in ids:
            other = label[key]["label"] != UNKNOWN
            if other != group["known"] and (group["known"] or key in confirmed or second is not None and key in second):
                controls += 1
                missed += ((g, key) in clicks) == group["known"]
    return usable, controls, missed


def merge_photos(rows, first, second):
    one, controls, missed = by_group(first, rows)
    kept = {key for key, value in one.items() if value}
    two, more, lost = by_group(second, rows, kept)
    differ = {key for key, value in two.items() if not value}
    result = [row for row in rows if row["id"] in kept - differ]
    return result, {"shownToFirst": len(one), "usable": len(kept), "repeated": len(two), "repeatedDifferent": len(differ),
                    "controls": [controls, more], "controlsMissed": [missed, lost]}


# ---------------------------------------------------------------- commands

def require_statement(path, found, wanted):
    statement = found.get("statement") or {}
    missing = [key for key in wanted if statement.get(key) is not True] + ([] if statement.get("date") else ["date"])
    if missing:
        raise Refused(f"{path.name}: the statement lacks {', '.join(missing)}")


def names_page(people, person, lookup):
    """The blind page. With look-up it gets an "I don't know" button, one more statement and its own saved progress."""
    text = blind.page("matching", people, person)
    if not lookup:
        return text
    changes = {
        "Work alone and without AI.": "Work alone and without AI. If you do not know a food, look it up in a dictionary, a recipe, a shop or pictures. "
                                      "Do not use AI answers or summaries, translation apps, online encyclopedias or food databases. Never guess.",
        "key='platera-phase6-'": "DK=" + json.dumps(DONT_KNOW) + ",key='platera-phase6-lookup-'",
        '<button id="none">': '<button id="dk">I looked, but I still don\'t know</button><button id="none">',
        "$('ask').className=L==='?'?": "const k=s.notes[M[i].id]===DK;$('dk').className=k?'on':'';$('ask').className=L==='?'&&!k?",
        "function choose(v){": "function choose(v,dk){const n=M[i].id;if(dk)s.notes[n]=DK;else if(s.notes[n]===DK)delete s.notes[n];",
        "$('ask').onclick=": "$('dk').onclick=()=>choose('?',true);$('ask').onclick=",
        "<label>Date you finished": f'<label><input type="checkbox" data-s="{LOOKED_UP[0]}"> {html.escape(LOOKED_UP[1])}</label><label>Date you finished'}
    for old, new in changes.items():
        if text.count(old) != 1:
            raise Refused(f"The blind page has changed near {old}")
        text = text.replace(old, new)
    return text


def read_names(path, people, lookup=False):
    found = blind.read_labels(path, "matching", people)
    if not lookup:
        return found["labels"]
    require_statement(path, found, (LOOKED_UP[0],))
    return {key: DONT_KNOW if value == blind.ASK and found["notes"].get(key) == DONT_KNOW else value for key, value in found["labels"].items()}


def quality(study, record):
    problems = []
    if record["repeated"] and record["repeatedDifferent"] / record["repeated"] > LIMIT[study]:
        problems.append(f"{record['repeatedDifferent']} of {record['repeated']} repeated cases differ: the second person must check every case")
    for person, (count, missed) in enumerate(zip(record.get("controls", ()), record.get("controlsMissed", ())), 1):
        if count and missed / count > CONTROLS_MISSED:
            problems.append(f"person {person} missed {missed} of {count} control photos: that page must be done again by someone else")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("page", "merge"):
        command = commands.add_parser(name)
        command.add_argument("study", choices=("matching", "vision"))
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
        command.add_argument("--lookup", action="store_true", help="amendment 2; only after both owners accepted it")
        if name == "page":
            command.add_argument("--person", required=True)
            command.add_argument("--after", type=Path)
        else:
            command.add_argument("--first", type=Path, required=True)
            command.add_argument("--second", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        rows, vocabulary = read_cases(args.data, args.study), blind.possible_answers("matching")
        names = args.study == "matching"
        people = names_to_check(rows, vocabulary) if names else None
        earlier = args.after if args.command == "page" else args.first
        first = None if earlier is None else read_names(earlier, people, args.lookup) if names else read_photos(earlier, rows)
        if args.command == "page":
            if names:
                shown = people if first is None else second_names(people, first)
                text = names_page(shown, args.person, args.lookup)
                print(f"{len(shown)} names for {args.person}")
            else:
                kept = None if first is None else {key for key, value in by_group(first, rows)[0].items() if value}
                text = photo_page(rows, args.person, kept)
                print(f"at most {sum(len(group['items']) for group in photo_groups(rows, kept))} photos for {args.person}")
            write_new(args.out, text)
            return 0
        if load(args.first)["person"].strip().casefold() == load(args.second)["person"].strip().casefold():
            raise Refused("Two different people are needed")
        if names:
            final, record = merge_names(rows, vocabulary, first, read_names(args.second, second_names(people, first), args.lookup))
        else:
            kept = {key for key, value in by_group(first, rows)[0].items() if value}
            final, record = merge_photos(rows, first, read_photos(args.second, rows, kept))
        problems = quality(args.study, record)
        record = {"amendment": "docs/evaluation/phase6/LABEL-AMENDMENT.md", "lookup": args.lookup, "people": [load(path)["person"] for path in (args.first, args.second)],
                  "statements": [load(path)["statement"] for path in (args.first, args.second)], **record, "cases": len(final), "problems": problems}
        args.out.mkdir(parents=True)
        write_new(args.out / "record.json", record)
        print(render({key: value for key, value in record.items() if key != "statements"}), end="")
        if problems:
            return 1
        write_new(args.out / "cases.json", final)
        if not names:
            copy_photos(args.data, args.out, final)
        return 0
    except (Refused, FileExistsError, FileNotFoundError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
