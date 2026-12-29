"""Check public human-authored off-domain utterances from MASSIVE 1.1."""
import argparse
import hashlib
import json
import sys
import tarfile
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import UUID

from splits import hash_file, write_json

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "ai-service"))
from app.snapshot import Ingredient
from app.understanding_v5 import understand_request as v5
from app.understanding_v7_2 import understand_request as v7_2

URL = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"
LOCALES = ("en-US", "ms-MY")
SCENARIOS = ("alarm", "weather", "audio", "news", "transport")


def archive_cases(archive):
    members = {}
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            locale = Path(member.name).stem
            if locale not in LOCALES or not member.name.endswith(".jsonl") or not member.isfile():
                continue
            if member.size > 20_000_000:
                raise ValueError("Unexpected MASSIVE locale file size")
            with source.extractfile(member) as data:
                rows = (json.loads(line) for line in data)
                members[locale] = {str(row["id"]): row for row in rows
                                   if row["scenario"] in SCENARIOS and row["partition"] in {"dev", "test"}}
    common = set.intersection(*(set(members[locale]) for locale in LOCALES))
    groups = []
    for scenario in SCENARIOS:
        pairs = [key for key in common if all(members[locale][key]["scenario"] == scenario for locale in LOCALES)]
        pairs.sort(key=lambda key: hashlib.sha256(f"platera-ood-v1:{key}".encode()).hexdigest())
        groups.extend(pairs[:10])
    return members, groups


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if not args.archive.exists():
        request = Request(URL, headers={"User-Agent": "PLATERA academic development"})
        with urlopen(request, timeout=40) as response:
            raw = response.read(200_000_001)
        if len(raw) > 200_000_000:
            raise ValueError("Archive exceeds the download budget")
        with args.archive.open("xb") as file:
            file.write(raw)
    members, groups = archive_cases(args.archive)
    if len(groups) != 50:
        raise ValueError("Missing public controls")
    fixture = json.loads((ROOT / "docs/evaluation/phase6/readiness-request-cases.json").read_bytes())
    foods = [Ingredient(id=UUID(int=i), name=name, aliases=aliases)
             for i, (name, aliases) in enumerate(fixture["foods"].items(), 1)]
    report = {}
    for name, method in (("v5", v5), ("v7-dev2", v7_2)):
        report[name] = {}
        for locale in LOCALES:
            parsed = [method(members[locale][key]["utt"], foods).outcome for key in groups]
            report[name][locale] = {"cases": len(parsed), "parsedOutOfDomain": parsed.count("PARSED")}
    write_json(args.out, {"scope": "Off-domain rejection only; parallel translations are not independent cases",
               "attribution": "MASSIVE 1.1, Amazon.com, Inc. or its affiliates, CC BY 4.0",
               "source": URL, "archiveSha256": hash_file(args.archive), "scenarioGroups": list(SCENARIOS),
               "utteranceGroupIds": groups, "methods": report})
    print(report, flush=True)


if __name__ == "__main__":
    main()
