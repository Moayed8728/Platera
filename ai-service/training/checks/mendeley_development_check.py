import hashlib
import json

import pytest

import mendeley_development as protocol
from calibrate_mendeley_rejection import choose_threshold


def test_approved_memberships_are_verified_without_opening_test_images(tmp_path, monkeypatch):
    images = tmp_path / "images"
    images.mkdir()
    partitions = {}
    pins = {}
    for split in ("train", "validation", "test"):
        partitions[split] = []
        for label in protocol.CLASSES:
            contents = f"synthetic-check-only:{split}:{label}".encode()
            checksum = hashlib.sha256(contents).hexdigest()
            partitions[split].append({"sha256": checksum, "label": label, "provisionalGroup": checksum})
            if split != "test":
                (images / f"{checksum}.jpg").write_bytes(contents)
        pins[split] = len(protocol.CLASSES), hashlib.sha256(json.dumps(partitions[split], sort_keys=True).encode()).hexdigest()
    monkeypatch.setattr(protocol, "APPROVED_SPLITS", pins)
    (tmp_path / "memberships.json").write_text(json.dumps(partitions))
    (tmp_path / "quarantine.json").write_text(json.dumps([{"sha256": f"{index:064x}"} for index in range(245)]))
    grouped, _, _ = protocol.load(tmp_path, images)
    assert not grouped["test"]
    partitions["train"][0]["label"] = "other"
    (tmp_path / "memberships.json").write_text(json.dumps(partitions))
    with pytest.raises(ValueError, match="approved membership"):
        protocol.load(tmp_path, images)


def test_group_threshold_rejects_a_pool_with_saturated_unknown_scores():
    known = [(.99, True), (.90, True), (.81, False)]
    result = choose_threshold(known, {"first": .85, "second": .87}, 0)
    assert result["knownCorrectAccepted"] == 2
    assert result["knownIncorrectAccepted"] == result["unknownGroupsAccepted"] == 0
    assert choose_threshold(known, {"saturated": 1.0}, 0)["outcome"] == "ABSTAIN_ALL"
