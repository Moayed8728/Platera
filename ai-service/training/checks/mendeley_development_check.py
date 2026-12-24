import hashlib
import json

import pytest

import mendeley_development as protocol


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
