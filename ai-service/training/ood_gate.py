"""Offline development-only gate for the fixed COG-006 checkpoint."""
from dataclasses import dataclass

import numpy as np
import torch

from cnn import Recognition, decode


@dataclass(frozen=True)
class OodGate:
    model: object
    parameters: dict

    def features(self, tensors):
        with torch.inference_mode():
            cnn = self.model.model
            hidden = cnn.classifier[:3](cnn.features(tensors))
            logits = cnn.classifier[-1](hidden)
            top = logits.topk(2, dim=1)
            x = tensors.numpy()
            structure = [x.std(axis=(2, 3))]
            for axis in (2, 3):
                structure.append(np.abs(np.diff(x, axis=axis)).mean(axis=(2, 3)))
                structure.append(np.abs(np.diff(x, n=2, axis=axis)).mean(axis=(1, 2, 3))[:, None])
            features = np.column_stack(
                (hidden.numpy(), top.values[:, 0].numpy(), top.values.diff(dim=1).neg().numpy(), *structure)
            )
            probability = torch.softmax(logits / self.model.temperature, dim=1).max(dim=1).values
        if not np.isfinite(features).all():
            raise ValueError("Nonfinite rejection features")
        return features, top.indices[:, 0].numpy(), probability.numpy()

    def scores(self, features):
        config = self.parameters
        return ((features - config["mean"]) / config["scale"]) @ config["coefficients"] + config["intercept"]

    def predict(self, payload: bytes) -> Recognition:
        features, indices, confidence = self.features(decode(payload).unsqueeze(0))
        accepted = self.scores(features)[0] > self.parameters["threshold"]
        accepted = accepted and confidence[0] >= self.parameters.get("confidenceFloor", 0.0)
        label = self.model.classes[indices[0]] if accepted else None
        outcome = "PREDICTED_REQUIRES_CONFIRMATION" if accepted else "UNKNOWN"
        return Recognition(outcome, label, float(confidence[0]), self.parameters["version"])
