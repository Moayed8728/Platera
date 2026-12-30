"""Inventory only garlic and ginger test images for the external vision review."""

import argparse
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from multiclass_corpus import EXTENSIONS, checked_path, hash_bytes, hash_file, write_json


GARLIC_PREFIX = ("images.cv_wxqtljuxg2l8zqh2ptgkvv", "data", "test", "garlic")
MAX_IMAGE = 40_000_000


def extract_test(archive_path, target, package, ingredient, source):
    prefix = (package, "data", "test", ingredient)
    rows, names = [], set()
    with ZipFile(archive_path) as archive:
        meta = json.loads(archive.read(f"{package}/meta.json"))
        target.mkdir(exist_ok=False)
        for member in sorted(archive.infolist(), key=lambda item: item.filename):
            parts = PurePosixPath(member.filename).parts
            if member.is_dir() or parts[:4] != prefix:
                continue
            if (len(parts) != 5 or parts[-1] in {".", ".."} or ":" in parts[-1] or "\\" in parts[-1]
                    or Path(parts[-1]).suffix.casefold() not in EXTENSIONS or parts[-1].casefold() in names
                    or not 0 < member.file_size <= MAX_IMAGE or member.external_attr >> 28 == 0xA):
                raise ValueError("Unsafe or unexpected test member")
            names.add(parts[-1].casefold())
            content = archive.read(member)
            path = target / parts[-1]
            path.write_bytes(content)
            rows.append({"source": source, "file": str(path.resolve()), "rawLabel": ingredient,
                         "publisherName": member.filename, "sha256": hash_bytes(content)})
    if meta["labels"] != [ingredient] or not rows or meta["split"]["test"] != len(rows):
        raise ValueError("Test membership differs from the archive metadata")
    return {"rows": rows, "archiveSha256": hash_file(archive_path), "publisher": "images.cv", "publisherMeta": meta}


def acquire_garlic(args):
    result = extract_test(args.archive, args.out / "d-garlic-test", GARLIC_PREFIX[0], "garlic", "D")
    if len(result["rows"]) != 143:
        raise ValueError("The supplied garlic ZIP does not match its expected test inventory")
    write_json(args.out / "d-inventory.json", result)
    print("D: 143 original garlic test members only", flush=True)


def acquire_ginger_zip(args):
    with ZipFile(args.archive) as archive:
        packages = {parts[0] for name in archive.namelist()
                    if len(parts := PurePosixPath(name).parts) == 2 and parts[1] == "meta.json"
                    and parts[0].startswith("images.cv_")}
    if len(packages) != 1:
        raise ValueError("Expected one official Images.cv package")
    result = extract_test(args.archive, args.out / "e-ginger-test", packages.pop(), "ginger", "E")
    write_json(args.out / "e-inventory.json", result)
    print(f"E: {len(result['rows'])} original ginger test members only", flush=True)


def inventory_ginger(root, provenance, archive_digest=None):
    root = root.resolve(strict=True)
    test = root / "data" / "test"
    folder = checked_path(test / "ginger", root)
    if {p.name for p in test.iterdir() if p.is_dir()} != {"ginger"}:
        raise ValueError("The Images.cv test split must contain only the requested ginger class")
    meta = json.loads((root / "meta.json").read_bytes())
    rows = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.casefold() in EXTENSIONS:
            path = checked_path(path, root)
            if not 0 < path.stat().st_size <= MAX_IMAGE:
                raise ValueError("Unexpected ginger test file size")
            rows.append({"source": "E", "file": str(path), "rawLabel": "ginger",
                         "publisherName": path.relative_to(root).as_posix(), "sha256": hash_file(path)})
    if not rows or meta["labels"] != ["ginger"] or meta["split"]["test"] != len(rows):
        raise ValueError("Ginger test files differ from the dataset metadata")
    return {"rows": rows, "publisher": "images.cv", "publisherMeta": meta, "publisherCard": provenance,
            "archiveSha256": archive_digest}


def download_ginger(args):
    import imagescv

    # The SDK delivers all splits into a private folder. Only the test split is
    # inventoried here. No augmentation is requested.
    info = imagescv.info("ginger")
    dataset = imagescv.load("ginger", augmentations=None, augmentation_percent=0, download_path=str(args.out))
    result = inventory_ginger(Path(dataset.package), info)
    write_json(args.out / "e-inventory.json", result)
    print(f"E: {len(result['rows'])} Images.cv ginger test members", flush=True)


def use_ginger(args):
    result = inventory_ginger(args.extracted, {"status": "Supplied Images.cv download; independent source review required"})
    write_json(args.out / "e-inventory.json", result)
    print(f"E: {len(result['rows'])} supplied ginger test images", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    garlic = commands.add_parser("garlic-zip")
    garlic.add_argument("--archive", type=Path, required=True)
    garlic.set_defaults(function=acquire_garlic)
    ginger = commands.add_parser("ginger-imagescv")
    ginger.set_defaults(function=download_ginger)
    ginger_zip = commands.add_parser("ginger-zip")
    ginger_zip.add_argument("--archive", type=Path, required=True)
    ginger_zip.set_defaults(function=acquire_ginger_zip)
    supplied = commands.add_parser("ginger-existing")
    supplied.add_argument("--extracted", type=Path, required=True)
    supplied.set_defaults(function=use_ginger)
    for command in (garlic, ginger, ginger_zip, supplied):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    inventory = args.out / ("d-inventory.json" if args.command == "garlic-zip" else "e-inventory.json")
    if inventory.exists():
        parser.error("Use a new directory to preserve the prior coverage inventory")
    args.function(args)


if __name__ == "__main__":
    main()
