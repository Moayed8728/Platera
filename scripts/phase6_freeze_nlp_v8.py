"""Build a deterministic V8 source bundle without development or protected examples."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    "ai-service/app/__init__.py", "ai-service/app/request_language.py", "ai-service/app/snapshot.py",
    "ai-service/app/understanding.py", "ai-service/app/understanding_v3.py", "ai-service/app/understanding_v6.py",
    "ai-service/app/understanding_v7.py", "ai-service/app/understanding_v7_2.py", "ai-service/app/understanding_v8.py",
    "ai-service/pyproject.toml", "ai-service/uv.lock", "scripts/phase6_request_run_v6.py", "scripts/phase6_request_run_v8.py",
    "docs/evaluation/phase6/request-patterns-development.json",
)
VOCABULARY = SOURCE[-1]
NOTE = """# PLATERA Phase 6 NLP reviewer package

This bundle contains deterministic source, locked dependencies and the unchanged baseline vocabulary.
It contains no request patterns, reference answers or private records. The live V5 release is separate.

Verify the published ZIP checksum before extracting. With Python 3.12 and uv, use:

    uv --directory ai-service run --locked python ../scripts/phase6_request_run_v8.py --verify

Elnamla owns the new independent test, source declaration, private freeze and authorization under the
agreed Phase 6 protocol. Link both approvals of the new protocol and data receipts before opening.
After the permitted fresh blind `open`, run once in the resulting private work directory:

    uv --directory ai-service run --locked python ../scripts/phase6_request_run_v8.py --work <private-blind-workspace>

The runner writes the Phase 5 baseline and V8 predictions for the same blind cases. Use the approved
scorer with the fresh protocol and preserve its existing rules. Share aggregate receipts only.
The historical Phase 6 V6 test and its frozen protocol are preserved.
"""


def freeze(output):
    members = {name: (ROOT / name).read_bytes() for name in SOURCE}
    old = json.loads(members[VOCABULARY])
    members[VOCABULARY] = (json.dumps({"foods": old["foods"]}, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    version = re.search(rb'^VERSION = "([^"]+)"', members["ai-service/app/understanding_v8.py"], re.M)[1].decode()
    members["README.md"] = NOTE.encode()
    manifest = {"candidate": version, "status": "OFFLINE_EXPERIMENTAL", "baseline": "phase5-english-parser",
                "gate": "fresh independent Phase 6 NLP protocol with existing thresholds",
                "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(members.items())}}
    receipt = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    members["candidate-manifest.json"] = receipt
    output.mkdir()
    archive = output / f"PLATERA-{version}-reviewer.zip"
    with ZipFile(archive, "x") as package:
        for name, data in sorted(members.items()):
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o644 << 16
            package.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    (output / "candidate-manifest.json").write_bytes(receipt)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / "SHA256SUMS").write_bytes(f"{checksum}  {archive.name}\n".encode())
    print(f"{checksum}  {archive}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    freeze(parser.parse_args().out)
