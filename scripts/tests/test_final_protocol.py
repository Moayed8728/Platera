"""The final tests stay closed until every condition is met. All data, models and signatures here are simulated."""
import copy
import hashlib
import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import final_test_gate as gate  # noqa: E402

COMMITTED = gate.load(gate.PROTOCOL)


def sign(protocol, study):
    signed = protocol["signatures"][study]
    for role in ("evaluationOwner", "projectLead"):
        signed[role].update(acceptedOn="2027-01-08", acceptedSha256=gate.digest(protocol, study), record="SIMULATED")
    signed.update(runAuthorizedOn="2027-01-08", runAuthorizationRecord="SIMULATED")
    for text in signed.get("personalConfirmations", {}):
        signed["personalConfirmations"][text] = "SIMULATED"
    return protocol


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8", newline="\n")
    return gate.sha(path)


def test_the_committed_matching_test_is_closed():
    assert any("authorised" in problem for problem in gate.matching_conditions(COMMITTED))


def test_the_committed_image_approvals_cover_the_current_rules():
    assert gate.people_conditions(COMMITTED, "image") == []
    assert all(COMMITTED["signatures"]["image"]["personalConfirmations"].values())


def test_the_protocol_names_the_scoring_code_in_this_checkout():
    """If this fails, the scoring code changed: put the new hash in the protocol. Earlier acceptances then no longer count."""
    for study in ("matching", "image"):
        assert COMMITTED[study]["scorerSha256"] and gate.scorer_conditions(COMMITTED[study]) == []


@pytest.fixture()
def matching(tmp_path):
    protocol = copy.deepcopy(COMMITTED)
    splits = {name: name * 3 for name in ("train", "validation", "test")}
    write(tmp_path / "data/dataset.json", {"status": "HUMAN_REVIEWED_PENDING_PROTOCOL_FREEZE"})
    write(tmp_path / "data/review.json", {})
    write(tmp_path / "data/splits.json", {"splits": {name: {"sha256": value} for name, value in splits.items()}})
    report = write(tmp_path / "neural/report.json", {"splitSha256": splits, "testScored": False})
    manifest = write(tmp_path / "neural/manifest.json", {"reportSha256": report})
    protocol["matching"].update(datasetDirectory="data", splitSha256=splits, neuralDirectory="neural",
                                neuralManifestSha256=manifest, resultFile="data/final.json")
    return sign(protocol, "matching"), tmp_path


def test_matching_opens_once_and_any_change_closes_it(matching):
    protocol, root = matching
    assert gate.matching_conditions(protocol, root) == []

    changed = copy.deepcopy(protocol)
    changed["matching"]["primaryMetric"] = "a metric chosen later"
    assert sum("different version" in problem for problem in gate.matching_conditions(changed, root)) == 2

    write(root / "data/dataset.json", {"status": "DRAFT_PENDING_HUMAN_REVIEW"})
    assert "the dataset is missing here or is not a human-reviewed release" in gate.matching_conditions(protocol, root)
    write(root / "data/dataset.json", {"status": "HUMAN_REVIEWED_PENDING_PROTOCOL_FREEZE"})
    write(root / "data/final.json", {})
    assert gate.matching_conditions(protocol, root) == ["the test was already scored once"]


def test_a_changed_scorer_closes_the_gate_even_when_it_is_signed_again(matching):
    protocol, root = matching
    protocol["matching"]["scorerSha256"] = {"scripts/matching_baselines.py": "0" * 64, "scripts/missing.py": "0" * 64}
    problems = gate.matching_conditions(sign(protocol, "matching"), root)
    assert len(problems) == 2 and all("differs from the scoring code" in problem for problem in problems)


def test_matching_refuses_models_trained_on_other_splits(matching):
    protocol, root = matching
    report = write(root / "neural/report.json", {"splitSha256": {"train": "old"}, "testScored": False})
    protocol["matching"]["neuralManifestSha256"] = write(root / "neural/manifest.json", {"reportSha256": report})
    assert any("not trained on the frozen splits" in problem
               for problem in gate.matching_conditions(sign(protocol, "matching"), root))


# ---------------------------------------------------------------- unknown images and the image scorer

def photo(path, colour, seed, **options):
    image_module = pytest.importorskip("PIL.Image")
    rng = random.Random(seed)
    grid = image_module.new("RGB", (8, 8))
    for x in range(8):
        for y in range(8):
            grid.putpixel((x, y), tuple(int(value * rng.uniform(0.4, 1)) for value in colour))
    path.parent.mkdir(parents=True, exist_ok=True)
    grid.resize((96, 64), image_module.Resampling.NEAREST).save(path, **options)


@pytest.fixture()
def unknown_set(tmp_path, monkeypatch):
    pytest.importorskip("PIL.Image")
    import ood_data
    monkeypatch.setattr(ood_data, "SCENES_PER_CATEGORY", 2)
    exif = __import__("PIL.Image", fromlist=["Image"]).Exif()
    exif[0x0110] = "Private Phone"
    exif[0x0112] = 6  # stored sideways
    raw = tmp_path / "raw"
    for number, category in enumerate(ood_data.CATEGORIES):
        for scene in range(2):
            photo(raw / "c1" / category / f"{scene:02d}" / "a.jpg", (200, 60, 40), number * 10 + scene, exif=exif)
    return ood_data, raw, tmp_path


def test_unknown_photos_are_cleaned_checked_and_frozen(unknown_set):
    from PIL import Image
    ood, raw, root = unknown_set
    assert ood.main(["prepare", "--raw", str(raw), "--out", str(root / "ood")]) == 0
    rows = json.loads((root / "ood/membership.json").read_text(encoding="utf-8"))
    with Image.open(root / "ood" / rows[0]["file"]) as image:
        assert image.size == (64, 96) and not image.getexif()
    assert b"Private Phone" not in (root / "ood" / rows[0]["file"]).read_bytes()
    assert ood.main(["freeze", "--set", str(root / "ood"), "--out", str(root / "ood.json")]) == 0
    assert gate.load(root / "ood.json")["scenes"] == 16

    (root / "ood" / rows[0]["file"]).write_bytes(b"changed")
    assert ood.main(["freeze", "--set", str(root / "ood"), "--out", str(root / "second.json")]) == 1
    assert not (root / "second.json").exists()


def test_photos_from_the_web_are_frozen_with_their_licence_but_no_links(unknown_set, capsys):
    ood, raw, root = unknown_set
    ood.main(["prepare", "--raw", str(raw), "--out", str(root / "ood")])
    scenes = sorted({row["scene"] for row in gate.load(root / "ood/membership.json")})
    header, sources = "scene,source_page,author,licence,licence_url\n", root / "SOURCES.csv"
    lines = [f"{name},https://example.org/{number},Someone,CC0,https://example.org/cc0\n" for number, name in enumerate(scenes)]

    def freeze(name, text):
        sources.write_text(header + text, encoding="utf-8")
        return ood.main(["freeze", "--set", str(root / "ood"), "--sources", str(sources), "--out", str(root / name)])

    assert freeze("bad.json", "".join(lines[2:]) + f"{scenes[1]},https://example.org/1,,CC0,x\nweb/none/01,a,b,CC0,d\n") == 1
    printed = capsys.readouterr().err
    assert f"{scenes[0]}: 0 rows" in printed and f"{scenes[1]}: no author" in printed and "not in the set" in printed
    assert not (root / "bad.json").exists()
    assert freeze("web.json", "".join(lines)) == 0
    frozen = gate.load(root / "web.json")
    assert frozen["licence"].startswith("third-party") and {row["licence"] for row in frozen["members"]} == {"CC0"}
    assert frozen["sourcesSha256"] == gate.sha(sources)
    assert "example.org" not in (root / "web.json").read_text(encoding="utf-8")


def test_unusable_unknown_photo_folders_are_refused(unknown_set, capsys):
    ood, raw, root = unknown_set
    (raw / "c1/other-produce/00/b.heic").write_bytes(b"not supported")
    photo(raw / "c1/onions/00/a.jpg", (1, 2, 3), 1)
    (raw / "c1/other-objects/01/copy.jpg").write_bytes((raw / "c1/other-objects/00/a.jpg").read_bytes())
    assert ood.main(["prepare", "--raw", str(raw), "--out", str(root / "ood")]) == 1
    printed = capsys.readouterr().err
    assert "Most Compatible" in printed and "expected <collector>" in printed and "the same photo as" in printed
    assert not (root / "ood").exists() and [item.name for item in root.iterdir()] == ["raw"]


def test_image_scorer_counts_rejection_by_scene_and_needs_an_open_gate(unknown_set):
    pytest.importorskip("sklearn")
    import cnn_final_evaluation as final
    ood, raw, root = unknown_set
    photo(raw / "c1/empty-surfaces/00/b.jpg", (30, 200, 60), 99)
    ood.main(["prepare", "--raw", str(raw), "--out", str(root / "ood")])
    ood.main(["freeze", "--set", str(root / "ood"), "--out", str(root / "ood.json")])
    members = gate.load(root / "ood.json")["members"]

    classes, membership = ["carrot", "potato"], {}
    for split, count in (("train", 6), ("validation", 4), ("test", 4)):
        membership[split] = []
        for index in range(count):
            label = classes[index % 2]
            path = root / "known" / "new.jpg"
            photo(path, (230, 120, 20) if label == "carrot" else (150, 130, 90), f"{split}{index}")
            digest = gate.sha(path)
            path.replace(path.with_name(f"{digest}.jpg"))
            membership[split].append({"sha256": digest, "label": label})
    write(root / "split/memberships.json", membership)
    protocol = copy.deepcopy(COMMITTED)
    protocol["image"].update(
        modelDirectory="model", manifestFile="manifest.json", manifestSha256=write(root / "model/manifest.json", {}), oodManifest="ood.json",
        oodManifestSha256=gate.sha(root / "ood.json"), resultFile="final.json", baselineAlphas=[1.0, 0.01],
        knownSplitSha256={split: hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
                          for split, rows in membership.items()})

    answers = {row["sha256"]: row["label"] for row in membership["test"]}
    refused = membership["test"][0]["sha256"]
    fooled = {row["sha256"] for row in members if row["scene"] == "c1/empty-surfaces/00"}

    def loader(directory, study):
        def argmax(payload):
            return answers.get(hashlib.sha256(payload).hexdigest(), "potato")

        def predict(payload):
            digest = hashlib.sha256(payload).hexdigest()
            return argmax(payload) if digest in fooled or digest in answers and digest != refused else None
        return type("Model", (), {"classes": classes, "version": "simulated", "threshold": 0.9})(), predict, argmax

    arguments = (root / "split", root / "known", root / "ood", root, loader)
    with pytest.raises(ValueError, match="closed"):
        final.evaluate(protocol, *arguments)
    report = final.evaluate(sign(protocol, "image"), *arguments)
    assert report["knownTest"]["withoutRejection"]["accuracy"] == 1
    assert report["knownTest"]["withRejection"]["accepted"]["count"] == 3
    assert report["knownTest"]["withRejection"]["acceptedPerClass"]["carrot"]["count"] == 1
    assert report["unknown"]["photosAccepted"] == 2 and report["unknown"]["acceptedAs"] == {"potato": 2}
    assert (report["unknown"]["scenesAccepted"]["count"], report["unknown"]["scenesAccepted"]["of"]) == (1, 16)
    assert set(report["baselinesWithoutRejection"]) == {"majority", "colour_histogram", "gradient_histogram"}

    checked = final.check_inputs(protocol, *arguments[:4])
    assert checked["unknown"] == {"photos": 17, "scenes": 16, "hashesMatch": True, "refusedByTheModel": {}}
    assert checked["known"]["test"]["photos"] == 4 and set(checked["unknownPhotosThatLookLikeAKnownOne"]) == set(membership)
    assert set(final.check_inputs(protocol, None, None, root / "ood", root)) == {"unknown"}

    membership["test"][0]["label"] = "potato"
    write(root / "split/memberships.json", membership)
    with pytest.raises(ValueError, match="approved membership"):
        final.evaluate(protocol, *arguments)


def test_rehearsal_of_the_complete_image_run_on_generated_photos(tmp_path, monkeypatch, capsys):
    """The real command and the real candidate. Only the photos are invented, so the numbers mean nothing."""
    pytest.importorskip("torch")
    pytest.importorskip("sklearn")
    import cnn_final_evaluation as final
    membership = {}
    for split, count in (("train", 4), ("validation", 2), ("test", 2)):
        membership[split] = []
        for index in range(count):
            path = tmp_path / "known/new.jpg"
            photo(path, ((230, 120, 20), (150, 130, 90))[index % 2], f"{split}{index}")
            digest = gate.sha(path)
            path.replace(path.with_name(f"{digest}.jpg"))
            membership[split].append({"sha256": digest, "label": ("carrot", "potato")[index % 2]})
    write(tmp_path / "split/memberships.json", membership)
    photo(tmp_path / "ood/one.jpg", (20, 90, 200), "unknown")
    members = [{"category": "other-objects", "scene": "s1", "file": "one.jpg", "sha256": gate.sha(tmp_path / "ood/one.jpg")}]
    write(tmp_path / "ood.json", {"members": members})
    protocol = copy.deepcopy(COMMITTED)
    protocol["image"].update(oodManifest=str(tmp_path / "ood.json"), resultFile=str(tmp_path / "new/result.json"),
                             baselineAlphas=[1.0], knownSplitSha256={split: hashlib.sha256(json.dumps(
                                 rows, sort_keys=True).encode()).hexdigest() for split, rows in membership.items()})
    arguments = ["--known-manifest", str(tmp_path / "split"), "--known-images", str(tmp_path / "known"), "--ood", str(tmp_path / "ood")]
    load = gate.load
    monkeypatch.setattr(gate, "load", lambda path: protocol if path == gate.PROTOCOL else load(path))
    assert final.main(arguments) == 1 and "closed" in capsys.readouterr().err
    assert not (tmp_path / "new/result.json").exists()
    monkeypatch.setattr(gate, "image_conditions", lambda *_: [])
    assert final.main(arguments) == 0
    report = load(tmp_path / "new/result.json")
    assert report["modelVersion"] == "cog-006-ood-gate-v3" and report["knownTest"]["withRejection"]["accepted"]["of"] == 2
    assert report["unknown"]["scenesAccepted"]["of"] == 1 and report["knownTest"]["unreadable"] == 0
    with pytest.raises(FileExistsError):
        final.main(arguments)


def test_a_photo_the_model_cannot_read_is_counted_and_not_fatal(tmp_path):
    pytest.importorskip("PIL.Image")
    import cnn_final_evaluation as final

    def predict(payload):
        if payload == b"broken":
            raise ValueError("Invalid image content")
        return "carrot"
    assert final.answers(predict, [b"good", b"broken"]) == (["carrot", final.UNKNOWN], 1)
    photo(tmp_path / "good.jpg", (200, 60, 40), 1)
    photo(tmp_path / "other.bmp", (200, 60, 40), 1)
    (tmp_path / "broken.jpg").write_bytes(b"broken")
    assert final.input_problems(sorted(tmp_path.iterdir())) == {"unreadable": 1, "not JPEG or PNG": 1}


def test_probe_images_are_repeatable_and_unfamiliar_kinds_stay_separate():
    pytest.importorskip("torch")
    import numpy as np
    import cnn_rejection_probe as probe

    assert not set(probe.UNFAMILIAR) & set(probe.KINDS)
    for make in (probe.KINDS | probe.UNFAMILIAR).values():
        first, again, other = (make(np.random.default_rng(seed)) for seed in (1, 1, 2))
        assert first.size == (128, 128) and first.mode == "RGB"
        assert first.tobytes() == again.tobytes() != other.tobytes()
