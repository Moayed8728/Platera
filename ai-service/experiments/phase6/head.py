"""Bounded numeric-only neural head; loading is not production activation."""
import hashlib
import json
import math
from pathlib import Path


class VerifiedHead:
    def __init__(self, path: Path, sha256: str):
        raw = path.read_bytes()
        if len(raw) > 8_000_000 or hashlib.sha256(raw).hexdigest() != sha256:
            raise ValueError("Untrusted/oversized head artifact")
        data = json.loads(raw)
        if data.get("featureVersion") != "phase6-e5-lexical-v1" or data.get("productionActivation") != "WITHHELD":
            raise ValueError("Unsupported development head")
        for key in ("threshold", "minimumMargin"):
            if key in data and (type(data[key]) not in (int, float) or not math.isfinite(data[key]) or not 0 <= data[key] <= 1):
                raise ValueError("Invalid decision calibration")
        width = len(data["mean"])
        if not 1 <= width <= 2048 or len(data["scale"]) != width:
            raise ValueError("Invalid normalization")
        numbers = [*data["mean"], *data["scale"]]
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in numbers) or any(x <= 0 for x in data["scale"]):
            raise ValueError("Nonfinite/invalid normalization")
        if not 2 <= len(data["layers"]) <= 4:
            raise ValueError("Invalid architecture")
        for layer in data["layers"]:
            if not 1 <= len(layer["bias"]) <= 256 or len(layer["weight"]) != len(layer["bias"]):
                raise ValueError("Invalid layer size")
            if any(len(row) != width for row in layer["weight"]):
                raise ValueError("Invalid weight shape")
            if any(type(x) not in (int, float) or not math.isfinite(x) for row in layer["weight"] for x in row):
                raise ValueError("Nonfinite weights")
            if any(type(x) not in (int, float) or not math.isfinite(x) for x in layer["bias"]):
                raise ValueError("Nonfinite bias")
            width = len(layer["bias"])
        if width != 1:
            raise ValueError("Binary head required")
        self.data = data

    def score(self, features):
        if len(features) != len(self.data["mean"]) or any(not math.isfinite(x) for x in features):
            raise ValueError("Invalid feature vector")
        x = [(a - b) / c for a, b, c in zip(features, self.data["mean"], self.data["scale"], strict=True)]
        for index, layer in enumerate(self.data["layers"]):
            x = [sum(w * v for w, v in zip(row, x, strict=True)) + bias for row, bias in zip(layer["weight"], layer["bias"], strict=True)]
            if index < len(self.data["layers"]) - 1:
                x = [max(v, 0) for v in x]
        z = x[0]
        if not math.isfinite(z):
            raise ValueError("Nonfinite head result")
        return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))
