"""Development-only verified candidates, ready for the independent evaluator's adapter.

No import or constructor is added to the live API. Default loading refuses before
touching weights; fresh independent acceptance and academic review remain external.
"""
import hashlib
import json
import math
from pathlib import Path

from head import VerifiedHead


def checked_json(path, expected_sha256, maximum=8_000_000):
    raw = Path(path).read_bytes()
    if len(raw) > maximum or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Artifact checksum or size rejected")
    return json.loads(raw)


def head_scores(data, features):
    import numpy as np
    values = (features - np.asarray(data["mean"], dtype=np.float32)) / np.asarray(data["scale"], dtype=np.float32)
    for index, layer in enumerate(data["layers"]):
        values = values @ np.asarray(layer["weight"], dtype=np.float32).T + np.asarray(layer["bias"], dtype=np.float32)
        if index < len(data["layers"]) - 1:
            values = np.maximum(values, 0)
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite inference output")
    z = values.ravel().astype(np.float64)
    return np.exp(-np.logaddexp(0, -z))


class SemanticCandidate:
    def __init__(self, artifact, expected_sha256, encoder, *, development=False):
        if development is not True:
            raise ValueError("WITHHELD: fresh independent and academic acceptance required")
        self.head = VerifiedHead(Path(artifact), expected_sha256).data
        if self.head["encoderRevision"] != encoder.provenance()["revision"]:
            raise ValueError("Encoder/head version mismatch")
        self.encoder = encoder

    def propose(self, text, catalog):
        if not isinstance(text, str) or not 1 <= len(text) <= 160 or not 1 <= len(catalog) <= 100:
            raise ValueError("Bounded mention and catalog required")
        ids = [x["id"] for x in catalog]
        if len(set(ids)) != len(ids) or any(not isinstance(i, str) or not 1 <= len(i) <= 100 for i in ids):
            raise ValueError("Invalid canonical references")
        from cache_embeddings import description
        from train_matching import feature_matrix
        import numpy as np
        # Only public catalog embeddings may be cached. Request embeddings stay transient.
        q = self.encoder.encode_transient([text])
        c = self.encoder.encode([description(x) for x in catalog])
        features, _, _ = feature_matrix([{"text": text}], catalog, q, c)
        scores = head_scores(self.head, features[0])
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], ids[i]))
        first = order[0]
        second = scores[order[1]] if len(order) > 1 else 0
        accepted = scores[first] >= self.head["threshold"] and scores[first] - second >= self.head["minimumMargin"]
        return {"outcome": "CANDIDATE_REQUIRES_VALIDATION" if accepted else "UNCERTAIN",
                "candidateId": ids[first] if accepted else None, "score": float(scores[first]),
                "modelVersion": self.head["modelVersion"], "requiresSymbolicValidation": True,
                "productionActivation": "WITHHELD"}


class VisionCandidate:
    def __init__(self, architecture, pretrained_path, pretrained_sha256, head_path, head_sha256,
                 temperature, threshold, *, development=False, device="cpu"):
        if development is not True:
            raise ValueError("WITHHELD: fresh independent and academic acceptance required")
        if architecture not in ("mobilenetv3_small_100", "efficientnet_b0") or not .25 <= temperature <= 4 or not 0 < threshold <= 1:
            raise ValueError("Invalid frozen vision configuration")
        if hashlib.sha256(Path(pretrained_path).read_bytes()).hexdigest() != pretrained_sha256:
            raise ValueError("Untrusted pretrained weights")
        self.head = checked_json(head_path, head_sha256)
        import timm
        import torch
        from safetensors.torch import load_file
        self.model = timm.create_model(architecture, pretrained=False, num_classes=1000)
        self.model.load_state_dict(load_file(str(pretrained_path)))
        self.model.reset_classifier(0)
        self.model.to(device).eval()
        self.device, self.temperature, self.threshold, self.version = device, temperature, threshold, architecture
        for key in ("mean", "scale", "weight", "bias"):
            if key not in self.head:
                raise ValueError("Incomplete head metadata")
        width = len(self.head["mean"])
        if not 1 <= width <= 2048 or len(self.head["scale"]) != width or len(self.head["weight"]) != 6 or len(self.head["bias"]) != 6:
            raise ValueError("Invalid vision head dimensions")
        if any(len(row) != width for row in self.head["weight"]) or any(x <= 0 for x in self.head["scale"]):
            raise ValueError("Invalid vision normalization")
        values = [*self.head["mean"], *self.head["scale"], *self.head["bias"], *(v for row in self.head["weight"] for v in row)]
        if any(type(x) not in (float, int) or not math.isfinite(x) for x in values):
            raise ValueError("Nonfinite vision artifact")

    def predict(self, payload):
        import io
        import numpy as np
        import torch
        from PIL import Image, ImageOps
        from train_vision import image_batch
        from vision_data import CLASSES
        if not isinstance(payload, bytes) or not 1 <= len(payload) <= 5 * 1024 * 1024:
            raise ValueError("Bounded image bytes required")
        with Image.open(io.BytesIO(payload)) as original:
            if original.format not in ("PNG", "JPEG") or original.width * original.height > 16_000_000:
                raise ValueError("Unsupported image content")
            image = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"), (224, 224), method=Image.Resampling.BILINEAR)
            array = np.asarray(image).transpose(2, 0, 1)[None, ...].copy()
        with torch.inference_mode():
            features = torch.nn.functional.adaptive_avg_pool2d(self.model.forward_features(
                image_batch(array, np.asarray([0]), self.device, 224)), 1).flatten(1).cpu().numpy()
        x = (features - np.asarray(self.head["mean"], dtype=np.float32)) / np.asarray(self.head["scale"], dtype=np.float32)
        logits = x @ np.asarray(self.head["weight"], dtype=np.float32).T + np.asarray(self.head["bias"], dtype=np.float32)
        probabilities = torch.softmax(torch.tensor(logits / self.temperature), 1).numpy()[0]
        if not np.isfinite(probabilities).all():
            raise ValueError("Nonfinite image inference")
        best = int(probabilities.argmax())
        confidence = float(probabilities[best])
        return {"outcome": "PREDICTED_REQUIRES_CONFIRMATION" if confidence >= self.threshold else "UNKNOWN",
                "label": CLASSES[best] if confidence >= self.threshold else None,
                "forcedLabel": CLASSES[best],
                "confidence": confidence, "modelVersion": self.version, "requiresConfirmation": True,
                "productionActivation": "WITHHELD"}
