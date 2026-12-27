"""Show that the protected evaluation data is intact and scored only as authorised, and that image recognition is still switched off.

    uv run --no-project --python 3.12 python scripts/protected_data_check.py [--out <new file>.json]

Reads only what is in Git, and prints no label or photo name. The held-out photos, their source list and the reviewed
v0.3 labels are kept outside Git by their custodians, so their content is not checked here.
"""
import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402
import final_test_gate as gate  # noqa: E402
import verify_model_evidence as evidence  # noqa: E402

ROOT = gate.ROOT
EVALUATION = ROOT / "docs" / "evaluation"
ACCEPTANCE = ROOT / "docs" / "handovers" / "PHASE3-FINAL-PHOTO-ACCEPTANCE.json"
PHOTOS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".heic")
# The v0.2 test was scored once for the four conventional methods on 24 December 2026; the protocol discloses it.
DISCLOSED = {"docs/evaluation/matching/v0.2/results/baselines-2026-12-24.json"}


def tracked(root=ROOT):
    listing = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode()
    return [name for name in listing.split("\0") if name and (root / name).is_file()]


def values(node, key):
    """Every value stored under `key`, at any depth."""
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key:
                yield value
            yield from values(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from values(value, key)


def matching_checks():
    for version in ("v0.1", "v0.2"):
        folder = ed.MATCHING_DIR / version
        dataset, manifest, pairs, files = ed.outputs(folder)
        yield f"matching {version}: committed files equal a fresh build", all(
            (folder / name).read_text(encoding="utf-8") == content for name, content in files.items())
        yield f"matching {version}: no leakage between splits", not ed.audit(dataset, manifest, pairs)[0]
    sheets = [path.read_text(encoding="utf-8") for path in sorted(
        (ROOT / "ai-service/review/annotation-B").glob("batch-*.csv"))]
    yield "matching: committed annotation sheets are blank", bool(sheets) and all(
        line.endswith(",,,") for sheet in sheets for line in sheet.splitlines()[1:])
    yield "matching: reviewed labels are not in Git", not any(
        path.name not in ("v0.1", "v0.2") for path in ed.MATCHING_DIR.iterdir() if path.is_dir())


def photo_checks(files, root=ROOT):
    accepted, frozen = gate.load(ACCEPTANCE), gate.load(EVALUATION / "images" / "ood-v3.json")
    members = {row["sha256"] for row in frozen["members"]}
    yield "photos: frozen set equals the accepted one", gate.sha(
        EVALUATION / "images" / "ood-v3.json") == accepted["manifestSha256"]
    yield "photos: 200 different photos and scenes", len(members) == frozen["images"] == 200 == len(
        {row["scene"] for row in frozen["members"]})
    yield "photos: every photo records a licence", all(row["licence"] for row in frozen["members"])
    pictures = [name for name in files if name.lower().endswith(PHOTOS)]
    yield "photos: no evaluation photo is committed or used as an app picture", not members & {
        gate.sha(root / name) for name in pictures}
    yield "photos: no picture in the evaluation or model folders", not any(
        name.startswith(("docs/evaluation/", "ai-service/")) for name in pictures)


def approved_results(protocol, root=ROOT):
    """Declared final results of studies whose current rules both people accepted and the lead authorised."""
    return {protocol[study]["resultFile"] for study in ("matching", "image")
            if (root / protocol[study]["resultFile"]).is_file() and not gate.people_conditions(protocol, study)
            and gate.load(root / protocol[study]["resultFile"]).get("protocolSha256") == gate.digest(protocol, study)}


def gate_checks(files):
    protocol = gate.load(gate.PROTOCOL)
    disclosed = DISCLOSED | approved_results(protocol)
    yield "gate: matching test closed", bool(gate.matching_conditions(protocol))
    yield "gate: image test closed", bool(gate.image_conditions(protocol))
    reports = {name: gate.load(ROOT / name) for name in files if name.endswith(".json") and name.startswith(
        ("docs/evaluation/", "ai-service/models/", "ai-service/review/", "docs/handovers/"))}
    yield "gate: no protected result is recorded without approval", not any(
        value is not False for name, report in reports.items() if name not in disclosed
        for key in ("testScored", "oodScored", "protectedTestScored") for value in values(report, key))
    activation = [value for report in reports.values() for value in values(report, "productionActivation")]
    yield "recognition: every model record is withheld", bool(activation) and all(
        value.startswith("WITHHELD") for value in activation)


def photo_routes(source):
    """Functions registered on a path that contains `ingredient-recognitions`."""
    return [node for node in ast.walk(ast.parse(source)) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any("ingredient-recognitions" in ast.unparse(decorator) for decorator in node.decorator_list)]


def takes_input(route):
    """True unless every parameter is a dependency, such as the service token. FastAPI reads the body for any other."""
    given = route.args
    parameters = [*given.posonlyargs, *given.args, *given.kwonlyargs]
    return bool(given.vararg or given.kwarg) or any(
        parameter.annotation is None or "Depends(" not in ast.unparse(parameter.annotation) for parameter in parameters)


def runtime_checks(root=ROOT):
    sources = [path.read_text(encoding="utf-8") for path in sorted((root / "ai-service/app").rglob("*.py"))]
    image = (root / "ai-service/Dockerfile").read_text(encoding="utf-8")
    yield "recognition: the running service has no image model or decoder", not any(re.search(
        r"\b(torch|torchvision|PIL|cv2|onnxruntime|tensorflow)\b|cnn\.pt|UploadFile", source) for source in sources)
    yield "recognition: the photo route cannot receive a photo", not any(
        takes_input(route) for source in sources for route in photo_routes(source))
    yield "recognition: the service image contains no model files", not re.search(r"COPY.*models|torch", image)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out and args.out.exists():
        parser.error("Refusing to overwrite evidence")
    files = tracked()
    groups = (matching_checks(), photo_checks(files), gate_checks(files), runtime_checks(),
              evidence.matching_checks(), evidence.cnn_checks())
    checks = {name: bool(passed) for group in groups for name, passed in group}
    report = {"passed": sum(checks.values()), "total": len(checks), "checks": checks,
              "notVerified": "Held-out photo files, near-duplicate photos, unrecorded capture sessions and the reviewed "
                             "v0.3 labels: all outside Git."}
    text = json.dumps(report, indent=1) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
