"""Image manifest, session split, leakage and baseline checks on generated synthetic images.

The images are random coloured noise made at test time. They exercise the tooling
only and are not a dataset; no result from them is evidence about real ingredients.
"""
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
PIL = pytest.importorskip("PIL.Image")
import image_data as idata  # noqa: E402

COLOURS = {name: ((index * 37) % 256, (index * 91) % 256, (index * 53 + 40) % 256)
           for index, name in enumerate(idata.CLASSES)}


def make_image(path, colour, seed):
    """An 8x8 grid of random brightness blocks in the class colour: coarse structure, like a photo,
    so a perceptual hash survives resizing, while different seeds give unrelated hashes."""
    rng = random.Random(seed)
    grid = PIL.new("RGB", (8, 8))
    for x in range(8):
        for y in range(8):
            scale = rng.uniform(0.3, 1.0)
            grid.putpixel((x, y), tuple(int(c * scale) for c in colour))
    grid.resize((48, 48), PIL.Resampling.NEAREST).save(path)


@pytest.fixture()
def dataset(tmp_path):
    images, manifest = tmp_path / "images", tmp_path / "manifest"
    images.mkdir()
    manifest.mkdir()
    rows = []
    groups = [(label, COLOURS[label]) for label in idata.CLASSES] + [(idata.UNKNOWN, None)]
    for label, colour in groups:
        for session in range(5 if label != idata.UNKNOWN else 4):
            for shot in range(3):
                name = f"{label}-s{session}-{shot}.png"
                seed = f"{label}:{session}:{shot}"
                make_image(images / name, colour or (200, 200, 200), seed)
                rows.append({"imageId": name[:-4], "file": name, "sha256": idata.file_sha256(images / name),
                             "label": label, "captureSession": f"{label}-s{session}", "source": "generated test fixture",
                             "licence": "team-original", "author": "test"})
    (manifest / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return manifest, images, rows


def test_build_keeps_sessions_together_and_reserves_unknowns(dataset):
    manifest, images, rows = dataset
    assert idata.main(["--manifest", str(manifest), "--images", str(images), "build"]) == 0
    assert idata.main(["--manifest", str(manifest), "--images", str(images), "check"]) == 0
    splits = json.loads((manifest / "splits.json").read_text(encoding="utf-8"))["splits"]
    assert idata.leakage(rows, {"splits": splits}, images) == []
    assert set(splits["ood"]["classCounts"]) == {idata.UNKNOWN}
    assert idata.UNKNOWN not in splits["train"]["classCounts"] and idata.UNKNOWN not in splits["test"]["classCounts"]
    for label in idata.CLASSES:
        assert all(splits[name]["classCounts"].get(label) for name in idata.SPLITS), label


def test_near_duplicate_in_another_session_is_reported(dataset):
    manifest, images, rows = dataset
    splits = idata.build(rows, "platera-eval-002-images")
    split_of = {iid: name for name, info in splits["splits"].items() for iid in info["imageIds"]}
    source = next(r for r in rows if split_of[r["imageId"]] == "train")
    target = next(r for r in rows if split_of[r["imageId"]] == "test")
    with PIL.open(images / source["file"]) as image:
        image.resize((47, 47)).save(images / "copy.png")
    copy = dict(target, imageId="copy", file="copy.png", sha256=idata.file_sha256(images / "copy.png"))
    errors = idata.leakage(rows + [copy], {"splits": {**splits["splits"], "test": {
        **splits["splits"]["test"], "imageIds": splits["splits"]["test"]["imageIds"] + ["copy"]}}}, images)
    assert any("Near-duplicate across splits" in error and "copy" in error for error in errors)


def test_manifest_rejects_augmented_rows_bad_licences_and_changed_bytes(dataset):
    manifest, images, rows = dataset
    bad = [dict(rows[0], augmented=True), dict(rows[1], imageId="x1", licence="scraped"),
           dict(rows[2], imageId="x2", sha256="0" * 64), dict(rows[3], imageId="x3", label="durian")]
    errors = idata.validate(bad, images)
    assert any("augmented" in e for e in errors) and any("licence" in e for e in errors)
    assert any("do not match sha256" in e for e in errors) and any("not an agreed class" in e for e in errors)


def test_baselines_hold_out_test_and_ood_until_final(dataset, tmp_path):
    pytest.importorskip("sklearn")
    import image_baselines as ib
    manifest, images, _ = dataset
    assert idata.main(["--manifest", str(manifest), "--images", str(images), "build"]) == 0
    validation_only = ib.run(manifest, images)
    assert validation_only["testScored"] is False
    assert all("test" not in entry and "ood" not in entry for entry in validation_only["methods"].values())
    final = ib.run(manifest, images, final=True)
    colour = final["methods"]["colour_histogram"]
    assert {"validation", "test", "ood"} <= set(colour)
    assert colour["test"]["macroF1"] is not None and colour["ood"]["rejection"]["unknownImages"] > 0
    assert set(final["methods"]) == {"majority", "colour_histogram", "gradient_histogram"}
