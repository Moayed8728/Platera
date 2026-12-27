"""Blind labelling of Phase 6 test names and photos by two people.

    python scripts/phase6_labels.py sheet matching --data <private folder> --person <name> --out <new file>.html
    python scripts/phase6_labels.py merge matching --data <private folder> --first A.json --second B.json [--settled C.json] --out <new folder>

A page shows only the name or photo and the possible answers, never a proposed answer. Each person downloads one file with
the answers and a statement of how they worked. `merge` refuses files without that statement, keeps what both agree on and
lists the rest for a third person. It prints counts, never names. Everything stays in a private folder outside Git.
"""
import argparse
import html
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluation_data import agreement  # noqa: E402
from phase6_evaluation import ASK, PROTOCOL, UNKNOWN, Refused, digest, load, read_cases, render, write_new  # noqa: E402

STATEMENT = {"choseEveryAnswerMyself": "I chose every answer myself. No AI and no other person chose or suggested one.",
             "sawNoAnswers": "I had not seen any proposed or earlier answer for these before I finished.",
             "doNotDevelopModels": "I do not develop the models or the parser that will be tested."}
GUIDE = {"matching": ("Which ingredient is this?", "Choose the one ingredient that a cook could use instead in an ordinary recipe. Looking or sounding similar is not enough.",
                      "None of these", "Too vague, I would have to ask"),
         "vision": ("Which vegetable is on this photo?", "Choose the vegetable if it is clearly there, raw, and the main thing. Choose none if the photo shows something else.",
                    "None of these", "Unclear or several of them: leave this photo out")}

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Blind labels</title>
<style>*{box-sizing:border-box}body{font:16px/1.5 system-ui;max-width:760px;margin:0 auto;padding:16px;color:#1b1f1c;background:#f6faf5}h1{font-size:1.25rem;margin:0}
button,input{font:inherit;min-height:44px;padding:8px 12px;border-radius:8px}button{background:#fff;color:#1b1f1c;border:1px solid #87958a;cursor:pointer}
button.main{background:#216346;color:#fff;border-color:#216346}button.on{border:3px solid #216346;background:#dcebdf}input[type=text]{width:100%;border:1px solid #777}
input[type=checkbox]{min-height:0;width:20px;height:20px}label{display:block;margin-top:10px}:focus-visible{outline:3px solid #b36b00;outline-offset:1px}
#name{font-size:2rem;font-weight:700;margin:12px 0;overflow-wrap:anywhere}#photo{max-width:100%;max-height:55vh;display:block;margin:12px auto}#photo[hidden]{display:none}
#opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;margin:10px 0}.row{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}progress{width:100%;accent-color:#216346}</style></head><body>
<h1>__TITLE__</h1><p>__HELP__ Work alone and without AI. You can stop and carry on later in this browser.</p>
<progress id="bar"></progress><div id="count" role="status"></div><div id="name" aria-live="polite"></div><img id="photo" alt="Photo to label" hidden>
<div class="row"><button id="none">__NONE__</button><button id="ask">__ASK__</button></div>
<label>Find an answer <input id="q" type="text" autocomplete="off"></label><div id="opts"></div>
<label>Note, if unsure <input id="note" type="text" autocomplete="off"></label>
<div class="row"><button id="prev">Previous</button><button id="next">Next</button><button id="gap">Next unanswered</button></div>
<h1>When you are done</h1><p>Tick only what is true. If something is not, leave it open and explain it below.</p>__CHECKS__
<label>Date you finished <input id="date" type="text" placeholder="2027-01-10"></label><label>Anything we should know <input id="remark" type="text"></label>
<div class="row"><button class="main" id="save">Download my answers</button></div><div id="msg" role="status"></div>
<script>const sheet=__SHEET__,key='platera-phase6-'+sheet.study+'-'+sheet.person+'-'+sheet.sheetSha256;
const $=id=>document.getElementById(id),M=sheet.items,V=Object.entries(sheet.answers);let s={labels:{},notes:{}};try{s=JSON.parse(localStorage.getItem(key))||s}catch(e){}
const done=m=>m.id in s.labels,left=()=>M.filter(m=>!done(m)).length;let i=Math.max(0,M.findIndex(m=>!done(m)));
function keep(){try{localStorage.setItem(key,JSON.stringify(s))}catch(e){$('msg').textContent='This browser does not save. Download before you close the page.'}$('bar').max=M.length;$('bar').value=M.length-left();$('count').textContent=(M.length-left())+' of '+M.length+' done, showing '+(i+1)}
function opts(){const t=$('q').value.trim().toLowerCase(),L=s.labels[M[i].id];$('opts').replaceChildren(...V.filter(([,l])=>l.toLowerCase().includes(t)).map(([id,l])=>{const b=document.createElement('button');b.textContent=l;b.className=L===id?'on':'';b.onclick=()=>choose(id);return b}));$('none').className=L===null?'on':'';$('ask').className=L==='?'?'on':''}
function go(n){i=Math.min(M.length-1,Math.max(0,n));const m=M[i];$('name').textContent=m.text||'';$('photo').hidden=!m.file;if(m.file)$('photo').src=m.file;$('note').value=s.notes[m.id]||'';$('q').value='';opts();keep()}
function choose(v){s.labels[M[i].id]=v;if(left())go(i+1<M.length?i+1:M.findIndex(m=>!done(m)));else go(i)}
$('q').oninput=opts;$('q').onkeydown=e=>{if(e.key==='Enter'&&$('q').value.trim()&&$('opts').firstChild)$('opts').firstChild.click()};
$('note').oninput=()=>{const t=$('note').value.trim();if(t)s.notes[M[i].id]=t;else delete s.notes[M[i].id];keep()};
$('none').onclick=()=>choose(null);$('ask').onclick=()=>choose('?');$('prev').onclick=()=>go(i-1);$('next').onclick=()=>go(i+1);$('gap').onclick=()=>{const n=M.findIndex(m=>!done(m));if(n>=0)go(n)};
$('save').onclick=()=>{const st={date:$('date').value.trim(),remark:$('remark').value.trim()};document.querySelectorAll('[data-s]').forEach(c=>st[c.dataset.s]=c.checked);const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({study:sheet.study,person:sheet.person,sheetSha256:sheet.sheetSha256,statement:st,labels:s.labels,notes:s.notes},null,1)],{type:'application/json'}));a.download='labels-'+sheet.study+'-'+sheet.person+'.json';a.click();$('msg').textContent=left()?left()+' still to do.':st.date?'Complete. Send the file only to Omar Elnamla.':'Please add the date and download again.'};go(0>i?0:i);</script></body></html>
"""


def items(study, rows):
    """What both people see, in an order that says nothing about the answers."""
    if study == "vision":
        return [{"id": row["id"], "file": row["file"]} for row in sorted(rows, key=lambda row: row["sha256"])]
    return [{"id": row["id"], "text": row["text"]} for row in sorted(rows, key=lambda row: digest(["blind", row["text"]]))]


def possible_answers(study):
    rules = load(PROTOCOL)["studies"][study]
    return rules["vocabulary"] if study == "matching" else {name: name for name in rules["classes"]}


def page(study, rows, person):
    shown = items(study, rows)
    sheet = {"study": study, "person": person, "sheetSha256": digest(shown), "answers": possible_answers(study), "items": shown}
    title, text, none, ask = GUIDE[study]
    checks = "".join(f'<label><input type="checkbox" data-s="{key}"> {html.escape(line)}</label>' for key, line in STATEMENT.items())
    values = {"__TITLE__": title, "__HELP__": text, "__NONE__": none, "__ASK__": ask, "__CHECKS__": checks}
    result = PAGE
    for key, value in values.items():
        result = result.replace(key, value)
    # "<" is escaped so that no name can end the script.
    return result.replace("__SHEET__", json.dumps(sheet, ensure_ascii=False).replace("<", "\\u003c"))


def read_labels(path, study, rows):
    found = load(path)
    if found.get("study") != study or found.get("sheetSha256") != digest(items(study, rows)):
        raise Refused(f"{path.name}: made for other cases")
    if set(found["labels"]) != {row["id"] for row in rows}:
        raise Refused(f"{path.name}: {len(rows) - len(found['labels'])} cases are not answered")
    if not set(found["labels"].values()) <= {None, ASK, *possible_answers(study)}:
        raise Refused(f"{path.name}: an answer is not on the list")
    statement = found.get("statement") or {}
    missing = [key for key in STATEMENT if statement.get(key) is not True]
    if missing or not statement.get("date"):
        raise Refused(f"{path.name}: the statement is not complete ({', '.join(missing) or 'date'}). Report it; do not fill it in for them")
    return found


def merge(study, rows, first, second, settled=None):
    """Returns (cases with the agreed answers, open cases, record). A proposed answer never decides anything."""
    if first["person"].strip().casefold() == second["person"].strip().casefold():
        raise Refused("Two different people are needed")
    settled = settled or {}
    differ = [row["id"] for row in rows if first["labels"][row["id"]] != second["labels"][row["id"]]]
    still_open = [key for key in differ if key not in settled]
    found = agreement(first["labels"], second["labels"])
    final, dropped, changed = [], 0, 0
    for row in rows:
        if row["id"] in still_open:
            continue
        label = settled[row["id"]] if row["id"] in differ else first["labels"][row["id"]]
        if study == "vision":
            if label == ASK:
                dropped += 1
                continue
            label = UNKNOWN if label is None else label
        changed += label != row["label"]
        final.append({**row, "label": label})
    record = {"people": [first["person"], second["person"]], "statements": [first["statement"], second["statement"]], "cases": len(rows),
              "agreed": found["agreed"], "cohenKappa": found["cohenKappa"], "settledByThirdPerson": len(differ) - len(still_open),
              "stillOpen": len(still_open), "leftOut": dropped, "differentFromTheProposal": changed}
    return final, still_open, record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("sheet", "merge"):
        command = commands.add_parser(name)
        command.add_argument("study", choices=tuple(GUIDE))
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
        if name == "sheet":
            command.add_argument("--person", required=True)
        else:
            command.add_argument("--first", type=Path, required=True)
            command.add_argument("--second", type=Path, required=True)
            command.add_argument("--settled", type=Path, help='JSON {"person": ..., "labels": {id: answer}} from a third person')
    args = parser.parse_args(argv)
    try:
        rows = read_cases(args.data, args.study)
        if args.command == "sheet":
            write_new(args.out, page(args.study, rows, args.person))
            print(f"{len(rows)} cases for {args.person}")
            return 0
        first, second = (read_labels(path, args.study, rows) for path in (args.first, args.second))
        third = load(args.settled) if args.settled else {"person": None, "labels": {}}
        if third["person"] in (first["person"], second["person"]):
            raise Refused("A third person settles the differences")
        final, still_open, record = merge(args.study, rows, first, second, third["labels"])
        args.out.mkdir(parents=True)
        write_new(args.out / "record.json", {**record, "thirdPerson": third["person"]})
        if still_open:
            shown = [item for item in items(args.study, rows) if item["id"] in still_open]
            write_new(args.out / "to-settle.json", {"person": "", "cases": shown, "labels": {}})
        else:
            if args.study == "vision":
                shutil.copytree(args.data / "images", args.out / "images")
            write_new(args.out / "cases.json", final)
        print(render({key: value for key, value in record.items() if key != "statements"}), end="")
        if args.study == "vision":
            print(dict(Counter(row["label"] for row in final)))
        return 0
    except (Refused, FileExistsError, FileNotFoundError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
