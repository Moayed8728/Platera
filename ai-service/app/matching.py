"""Bounded CPU inference for offline-trained ingredient compatibility proposals.

The JSON export contains numbers only; loading never unpickles Python objects.
Scores propose candidates, never authorize allergy/diet safety or purchases.
"""

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz


FEATURE_VERSION = "relational-11-extra-hash512-v1"
FEATURE_COUNT = 523
MAX_CANDIDATES = 100


def normalise(text: str) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        raise ValueError("Matching text must contain 1 to 500 characters")
    return " ".join(re.sub(r"[^0-9a-z]+", " ", text.lower()).split())


def pair_features(mention: str, candidate: str) -> list[float]:
    """Same fixed features as the EVAL-002 logistic baseline; no IDs/labels."""
    m, c = normalise(mention), normalise(candidate)
    mt, ct = set(m.split()), set(c.split())
    shared = mt & ct
    features = [
        float(m == c), len(shared) / len(ct) if ct else 0.0,
        len(shared) / len(mt | ct) if mt | ct else 0.0,
        fuzz.ratio(m, c) / 100, fuzz.partial_ratio(m, c) / 100,
        fuzz.token_sort_ratio(m, c) / 100, fuzz.token_set_ratio(m, c) / 100,
        len(mt - ct) / max(len(mt), 1), len(ct - mt) / max(len(ct), 1),
        abs(len(m) - len(c)) / max(len(m), len(c), 1),
        float(any(ch.isdigit() for ch in mention)),
    ]
    extra = [0.0] * 512
    for token in mt - ct:
        extra[int(hashlib.sha256(token.encode()).hexdigest(), 16) % 512] = 1.0
    return features + extra


class ModelUnavailable(ValueError):
    """Missing, incompatible or invalid configured model; no silent fallback."""


@dataclass(frozen=True)
class MatchProposal:
    outcome: str
    candidate_id: str | None
    score: float | None
    model_version: str
    requires_symbolic_validation: bool = True


@dataclass(frozen=True)
class DenseLayer:
    weight: tuple[tuple[float, ...], ...]
    bias: tuple[float, ...]


@dataclass(frozen=True)
class NeuralMatcher:
    model_version: str
    threshold: float
    minimum_margin: float
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    layers: tuple[DenseLayer, ...]

    @classmethod
    def load(cls, path: Path, expected_sha256: str) -> "NeuralMatcher":
        """Caller supplies checksum from its configured, trusted version manifest."""
        try:
            if path.stat().st_size > 5_000_000:
                raise ValueError("Oversized export")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected_sha256:
                raise ValueError("Checksum mismatch")
            data = json.loads(raw)
            if data["featureVersion"] != FEATURE_VERSION or data["formatVersion"] != 1:
                raise ValueError("Unsupported model version")

            def vector(items, length):
                if not isinstance(items, list) or len(items) != length:
                    raise ValueError("Invalid tensor dimensions")
                if any(type(v) not in (float, int) or not math.isfinite(v) for v in items):
                    raise ValueError("Invalid tensor value")
                return tuple(float(v) for v in items)

            mean = vector(data["mean"], FEATURE_COUNT)
            scale = vector(data["scale"], FEATURE_COUNT)
            if any(v <= 0 for v in scale):
                raise ValueError("Invalid preprocessing scale")
            if not isinstance(data["layers"], list) or not 2 <= len(data["layers"]) <= 4:
                raise ValueError("Invalid architecture")
            layers = []
            size = FEATURE_COUNT
            for item in data["layers"]:
                rows = item["weight"]
                if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
                    raise ValueError("Invalid hidden dimension")
                layer = DenseLayer(tuple(vector(row, size) for row in rows), vector(item["bias"], len(rows)))
                size = len(rows)
                layers.append(layer)
            if size != 1:
                raise ValueError("Expected binary output")
            threshold, margin = data["threshold"], data["minimumMargin"]
            if type(threshold) not in (float, int) or not 0 < threshold <= 1:
                raise ValueError("Invalid threshold")
            if type(margin) not in (float, int) or not 0 <= margin <= 1:
                raise ValueError("Invalid margin")
            version = data["modelVersion"]
            if not isinstance(version, str) or not 1 <= len(version) <= 100:
                raise ValueError("Invalid model identifier")
            return cls(version, float(threshold), float(margin), mean, scale, tuple(layers))
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
            raise ModelUnavailable("Configured compatibility model is unavailable or invalid") from error

    def score(self, mention: str, candidate: str) -> float:
        values = [(value - mean) / scale for value, mean, scale in zip(
            pair_features(mention, candidate), self.mean, self.scale, strict=True)]
        for index, layer in enumerate(self.layers):
            values = [sum(w * x for w, x in zip(row, values, strict=True)) + bias
                      for row, bias in zip(layer.weight, layer.bias, strict=True)]
            if index < len(self.layers) - 1:
                values = [max(0.0, value) for value in values]
        logit = values[0]
        if not math.isfinite(logit):
            raise ModelUnavailable("Nonfinite compatibility output")
        # Stable sigmoid on either side of zero, including extreme finite logits.
        return 1 / (1 + math.exp(-logit)) if logit >= 0 else math.exp(logit) / (1 + math.exp(logit))

    def propose(self, mention: str, candidates: list[tuple[str, str]]) -> MatchProposal:
        normalise(mention)
        if len(candidates) > MAX_CANDIDATES or len({item[0] for item in candidates}) != len(candidates):
            raise ValueError("Candidate count/identifiers invalid")
        if any(not isinstance(key, str) or not key or len(key) > 100 for key, _ in candidates):
            raise ValueError("Invalid candidate identifier")
        ranked = sorted(((self.score(mention, name), key) for key, name in candidates), key=lambda row: (-row[0], row[1]))
        if not ranked:
            return MatchProposal("NO_CANDIDATES", None, None, self.model_version)
        score, key = ranked[0]
        second = ranked[1][0] if len(ranked) > 1 else 0.0
        if score < self.threshold or score - second < self.minimum_margin:
            return MatchProposal("UNCERTAIN", None, score, self.model_version)
        return MatchProposal("CANDIDATE_REQUIRES_VALIDATION", key, score, self.model_version)
