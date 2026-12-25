# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["pillow>=11,<13"]
# ///
"""Prepare and freeze the unknown-image (OOD) set for the final CNN test (EVAL-002).

Photos stay outside Git. Instructions for the people taking them: docs/evaluation/images/OOD_COLLECTION.md.

    uv run --script scripts/ood_data.py prepare --raw C:/Platera-review/ood-raw --out C:/Platera-review/ood-v1
    uv run --script scripts/ood_data.py freeze  --set C:/Platera-review/ood-v1 --out docs/evaluation/images/ood-v1.json

`prepare` turns and shrinks each photo and saves a copy without location or camera data. `freeze` checks the set and
writes its hashes. Neither opens a model.

Photos the team did not take need `freeze --sources SOURCES.csv`, with the columns scene, source_page, author, licence and
licence_url. The output then holds each licence and the checksum of that file, but no links or authors: they would let the
model developer open the photos before scoring. Publish the CSV after scoring. Without it the set is recorded as team photos.
"""
import argparse
import csv
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_data as idata  # noqa: E402

CATEGORIES = ("other-produce", "prepared-food", "packaged-food", "mixed-ingredients",
              "kitchen-objects", "other-objects", "empty-surfaces", "unusable-photos")
SCENES_PER_CATEGORY = 25
PHOTOS_PER_SCENE = 2
LONGEST_SIDE = 1600


def render(value):
    return json.dumps(value, indent=1, ensure_ascii=False) + "\n"


def prepare(raw, out):
    """raw/<collector code>/<category>/<scene>/<photo>. Returns (membership, errors); leaves nothing behind on an error."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        folder = Path(temporary) / "set"
        (folder / "images").mkdir(parents=True)
        rows, errors, seen = [], [], {}
        for path in sorted(item for item in raw.rglob("*") if item.is_file()):
            name = path.relative_to(raw).as_posix()
            parts = name.split("/")
            if len(parts) != 4 or parts[1] not in CATEGORIES:
                errors.append(f"{name}: expected <collector>/<category>/<scene>/<photo>; categories: {', '.join(CATEGORIES)}")
                continue
            image = clean_copy(path)
            if image is None:
                errors.append(f"{name}: not a JPEG or PNG photo. On an iPhone choose Settings, Camera, Formats, Most Compatible")
                continue
            pixels = hashlib.sha256(image.tobytes()).hexdigest()
            if pixels in seen:
                errors.append(f"{name}: the same photo as {seen[pixels]}")
                continue
            seen[pixels] = name
            saved = folder / "images" / "new.jpg"
            image.save(saved, "JPEG", quality=92)
            sha256 = idata.file_sha256(saved)
            saved.replace(folder / "images" / f"{sha256}.jpg")
            rows.append({"category": parts[1], "scene": "/".join(parts[:3]), "sha256": sha256, "file": f"images/{sha256}.jpg"})
        if errors or not rows:
            return [], errors or ["No photos found"]
        rows.sort(key=lambda row: row["sha256"])
        (folder / "membership.json").write_text(render(rows), encoding="utf-8", newline="\n")
        folder.rename(out)
    return rows, []


def clean_copy(path):
    """Upright, bounded pixels only: no location, camera or profile data. None if the file is not a supported photo."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        with Image.open(path) as original:
            if original.format not in ("JPEG", "MPO", "PNG"):
                return None
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (UnidentifiedImageError, OSError):
        return None
    image.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    return Image.frombytes("RGB", image.size, image.tobytes())


def check(folder, rows):
    """Return (errors, warnings)."""
    errors, warnings, scenes = [], [], {}
    for row in rows:
        path = (folder / row["file"]).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file() or idata.file_sha256(path) != row["sha256"]:
            errors.append(f"{row['file']}: missing or changed")
        if row["category"] not in CATEGORIES or row["scene"].split("/")[1] != row["category"]:
            errors.append(f"{row['file']}: wrong category")
        scenes.setdefault(row["scene"], []).append(row)
    if len({row["sha256"] for row in rows}) != len(rows):
        errors.append("Duplicate photos")
    counts = Counter(name.split("/")[1] for name in scenes)
    errors += [f"{name}: {counts[name]} scenes, {SCENES_PER_CATEGORY} needed"
               for name in CATEGORIES if counts[name] < SCENES_PER_CATEGORY]
    errors += [f"{name}: {len(members)} photos, at most {PHOTOS_PER_SCENE} per scene"
               for name, members in scenes.items() if len(members) > PHOTOS_PER_SCENE]
    if not errors:
        hashes = [(row, idata.dhash(folder / row["file"])) for row in rows]
        for index, (first, one) in enumerate(hashes):
            for second, two in hashes[index + 1:]:
                if first["scene"] != second["scene"] and idata.hamming(one, two) <= idata.NEAR_DUPLICATE_BITS:
                    warnings.append(f"{first['scene']} and {second['scene']} look alike; check they are different scenes")
    return errors, warnings


def read_sources(path, rows):
    """Return ({scene: licence}, errors). Every scene needs exactly one complete row."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        listed = list(csv.DictReader(file))
    fields = ("source_page", "author", "licence", "licence_url")
    scenes, names = {row["scene"] for row in rows}, Counter(row.get("scene") for row in listed)
    errors = [f"{name}: {names[name]} rows in {path.name}, 1 needed" for name in sorted(scenes) if names[name] != 1]
    errors += [f"{name}: in {path.name} but not in the set" for name in names if name not in scenes]
    errors += [f"{row.get('scene')}: no {field}" for row in listed for field in fields
               if not (row.get(field) or "").strip() and not (field == "licence_url" and row.get("licence") == "Public domain")]
    return {row.get("scene"): (row.get("licence") or "").strip() for row in listed}, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("prepare")
    first.add_argument("--raw", type=Path, required=True)
    second = commands.add_parser("freeze")
    second.add_argument("--set", type=Path, required=True)
    second.add_argument("--sources", type=Path, help="CSV with the origin of each scene, for photos the team did not take")
    for command in (first, second):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.exists():
        parser.error(f"{args.out} already exists; choose a new name")
    if args.command == "prepare":
        rows, errors = prepare(args.raw, args.out)
        warnings = []
    else:
        rows = json.loads((args.set / "membership.json").read_text(encoding="utf-8"))
        errors, warnings = check(args.set, rows)
        origin = {"licence": "team-original"}
        if args.sources:
            licences, problems = read_sources(args.sources, rows)
            errors += problems
            rows = [row | {"licence": licences.get(row["scene"])} for row in rows]
            origin = {"licence": "third-party, recorded per photo", "sourcesSha256": idata.file_sha256(args.sources)}
        if not errors:
            args.out.write_text(render({
                "status": "FROZEN_NOT_SCORED", **origin, "images": len(rows),
                "scenes": len({row["scene"] for row in rows}), "lookAlikeWarnings": len(warnings), "members": rows,
            }), encoding="utf-8", newline="\n")
    scenes = Counter(scene.split("/")[1] for scene in {row["scene"] for row in rows})
    print(f"{len(rows)} photos; scenes per category: {dict(sorted(scenes.items()))}")
    for warning in warnings:
        print(f"WARNING {warning}")
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
