"""Development-only image preparation; the previous known TEST/OOD photos are never opened."""
import hashlib
import json
import random
from pathlib import Path

from data import SEED

CLASSES = ("brinjal", "carrot", "garlic", "ginger", "potato", "tomato")
HASHES = {"train": "4aa0d0b080018df04c239a3e502168e1a277ac8d7ce9332883f56631113e054a",
          "validation": "9a29b03ae1c29a173099185d10b1cce2a898baeddcffb8497bf07997c83cd404"}


def development_rows(known_manifest, unknown_manifest):
    known = json.loads(known_manifest.read_text(encoding="utf-8"))
    unknown = json.loads(unknown_manifest.read_text(encoding="utf-8"))
    groups, seen, result = {}, set(), {}
    # Deliberately do not iterate the test partition or request a path to the protected 200 images.
    for split in ("train", "validation"):
        rows = known[split]
        if hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() != HASHES[split]:
            raise ValueError("Known development membership changed")
        result[split] = []
        for row in rows:
            if row["label"] not in CLASSES or row["sha256"] in seen:
                raise ValueError("Duplicate or unsupported development label")
            if groups.setdefault(row["provisionalGroup"], split) != split:
                raise ValueError("Known group leakage")
            seen.add(row["sha256"])
            result[split].append({"sha256": row["sha256"], "file": row["sha256"] + ".jpg", "label": row["label"]})
    unknown_groups = {}
    for row in unknown:
        if row["sourceClass"] not in ("Onion", "Chilli") or row["label"] != "unknown" or row["sha256"] in seen:
            raise ValueError("Only the disclosed existing DEVELOPMENT unknown pool is permitted")
        seen.add(row["sha256"])
        unknown_groups.setdefault(row["provisionalGroup"], []).append(row)
    for split in ("train", "validation"):
        result["unknown-" + split] = []
    for group, rows in sorted(unknown_groups.items()):
        split = "train" if int(hashlib.sha256(f"{SEED}:{group}".encode()).hexdigest()[:8], 16) % 10 < 7 else "validation"
        result["unknown-" + split].extend({"sha256": row["sha256"], "file": row["file"], "label": "unknown"} for row in rows)
    return result


def image_array(root, row, size=224):
    import numpy as np
    from PIL import Image, ImageOps
    root = root.resolve()
    path = (root / row["file"]).resolve()
    if not path.is_relative_to(root) or path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("Image path/size violates development bounds")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Development image checksum mismatch")
    import io
    with Image.open(io.BytesIO(raw)) as image:
        if image.width * image.height > 16_000_000:
            raise ValueError("Oversized decoded image")
        image = ImageOps.exif_transpose(image).convert("RGB")
        image = ImageOps.fit(image, (size, size), method=Image.Resampling.BILINEAR)
        return np.asarray(image).transpose(2, 0, 1).copy()


def procedural_unknowns(split, count=96, size=224):
    """Procedural backgrounds/household-style objects/packaging, NOT photographic evidence."""
    import numpy as np
    from PIL import Image, ImageDraw
    rng = random.Random(SEED + (100 if split == "train" else 200))
    arrays = []
    for index in range(count):
        image = Image.new("RGB", (size, size), tuple(rng.randrange(256) for _ in range(3)))
        draw = ImageDraw.Draw(image)
        if index % 3 == 0:
            draw.rectangle((35, 30, 170, 200), fill=(30, 70, 170), outline="white", width=5)
            draw.text((50, 95), "SOAP" if index % 2 else "FLAVOUR", fill="white")
        elif index % 3 == 1:
            draw.ellipse((35, 50, 190, 165), outline=(180, 180, 190), width=16)
            draw.line((0, 210, 224, 10), fill="white", width=8)
        else:
            for _ in range(30):
                x, y = rng.randrange(size), rng.randrange(size)
                draw.rectangle((x, y, min(size, x + 25), min(size, y + 25)), fill=tuple(rng.randrange(256) for _ in range(3)))
        arrays.append(np.asarray(image).transpose(2, 0, 1).copy())
    return arrays


def prepare_arrays(rows, known_root, unknown_root):
    import numpy as np
    result = {}
    for split, entries in rows.items():
        root = unknown_root if split.startswith("unknown") else known_root
        values = [image_array(root, row) for row in entries]
        if split.startswith("unknown"):
            values.extend(procedural_unknowns(split.split("-", 1)[1]))
        result[split] = np.stack(values)
    return result
