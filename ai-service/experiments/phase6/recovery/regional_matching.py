"""Build a new regional-title holdout without reopening prior pilot groups."""
import argparse
import json
import sys
from pathlib import Path

from matching_data import load_rows
from splits import counts, hash_file, validate, write_json

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from data import normalize

# Fresh, explicitly authored linguistic controls, distinct from commercial titles.
CONTROLS = [
    ("en", "bean curd block", "tofu"), ("en", "hard tofu for stir-frying", "tofu"),
    ("en", "sticky grain rice", "glutinous-rice"), ("en", "unsweetened coconut milk", "coconut-milk"),
    ("en", "condensed milk flavoured biscuits", None), ("en", "vegetable mock beef brisket", None),
    ("en", "garlic butter spread", None), ("en", "rice", "?"),
    ("ms", "tauhu keras", "tofu"), ("ms", "beras pulut susu", "glutinous-rice"),
    ("ms", "santan kelapa asli", "coconut-milk"), ("ms", "ikan bilis untuk sambal", "anchovies"),
    ("ms", "kerepek rasa daging", None), ("ms", "jem ubi keledek", None),
    ("ms", "ayam", "?"), ("ms", "telur", "?"),
    ("mixed", "fresh tauhu keras", "tofu"), ("mixed", "santan coconut milk kotak", "coconut-milk"),
    ("mixed", "beras perang wholegrain", "brown-rice"), ("mixed", "dried bihun beras", "rice-vermicelli"),
    ("mixed", "ayam-flavoured instant soup", None), ("mixed", "biskut coconut milk flavour", None),
    ("mixed", "susu atau santan", "?"), ("mixed", "ayam breast atau thigh", "?"),
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous", type=Path, required=True, nargs=2)
    p.add_argument("--regional", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    v1, v2 = (json.loads(path.read_bytes()) for path in args.previous)
    retired = [row for data in (v1, v2) for row in data["rows"] if row["split"] == "benchmark"]
    retired_groups = {row["group"] for row in retired}
    identities = {row["identity"] for row in retired}
    rows = []
    for row in v2["rows"]:
        if row["group"] not in retired_groups and row["identity"] not in identities:
            rows.append(row)
            identities.add(row["identity"])
    fitted_groups = {row["group"] for row in rows}
    for row in load_rows(args.regional, normalize):
        if row["group"] in retired_groups | fitted_groups or row["identity"] in identities:
            continue
        identities.add(row["identity"])
        rows.append(row | {"split": "benchmark", "origin": "OPEN_FOOD_FACTS_MALAYSIA"})
    for language, text, label in CONTROLS:
        identity = normalize(text)
        if identity not in identities:
            identities.add(identity)
            rows.append({"text": text, "label": label, "identity": identity,
                         "group": "authored-language-controls", "split": "benchmark",
                         "language": language, "kind": "authored-control", "origin": "AUTHORED_CONTROL"})
    sizes = validate(rows)
    print(sizes, counts(rows, "origin"), flush=True)
    write_json(args.out, {"scope": "Unseen regional brands and authored controls; weak commercial labels",
                           "previousSha256": [hash_file(path) for path in args.previous],
                           "regionalIndexSha256": hash_file(args.regional / "source-index.json"),
                           "sizes": sizes, "languagesBySplit": counts(rows, "language"), "labelsBySplit": counts(rows, "label"),
                           "originBySplit": counts(rows, "origin"), "catalog": v2["catalog"], "rows": rows})


if __name__ == "__main__":
    main()
