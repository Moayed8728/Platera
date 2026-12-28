"""Pinned, local-only E5 encoding with content-addressed caches and no remote code."""
import hashlib
import json
import os
import time
from pathlib import Path

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
LICENSE = "MIT"
WEIGHTS_SHA256 = "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477"


class Encoder:
    def __init__(self, cache: Path, device="cuda", batch_size=16, model_directory=None):
        if batch_size < 1 or batch_size > 32:
            raise ValueError("Bounded batch size required")
        os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
        import torch
        from transformers import AutoModel, AutoTokenizer
        from huggingface_hub import hf_hub_download
        self.torch, self.cache, self.device, self.batch_size = torch, cache, device, batch_size
        cache.mkdir(parents=True, exist_ok=True)
        source = str(model_directory) if model_directory is not None else MODEL
        weights = Path(model_directory) / "model.safetensors" if model_directory is not None else hf_hub_download(MODEL, "model.safetensors", revision=REVISION, token=False)
        if hashlib.sha256(Path(weights).read_bytes()).hexdigest() != WEIGHTS_SHA256:
            raise ValueError("Pinned public encoder weights failed verification")
        self.tokenizer = AutoTokenizer.from_pretrained(source, revision=REVISION, trust_remote_code=False, token=False, local_files_only=model_directory is not None)
        self.model = AutoModel.from_pretrained(source, revision=REVISION, trust_remote_code=False, token=False, local_files_only=model_directory is not None,
                                              use_safetensors=True).to(device).eval()
        self.timings = []

    def key(self, text):
        if not isinstance(text, str) or not 1 <= len(text) <= 500:
            raise ValueError("Bounded text required; no URLs/files are accepted")
        return hashlib.sha256((MODEL + REVISION + "query: " + text).encode()).hexdigest()

    def encode(self, texts):
        import numpy as np
        torch = self.torch
        missing = list(dict.fromkeys(text for text in texts if not (self.cache / (self.key(text) + ".npy")).exists()))
        for offset in range(0, len(missing), self.batch_size):
            batch = missing[offset:offset + self.batch_size]
            tokenized = self.tokenizer(["query: " + text for text in batch], padding=True, truncation=True,
                                      max_length=96, return_tensors="pt").to(self.device)
            if self.device == "cuda":
                torch.cuda.synchronize()
            started = time.perf_counter()
            with torch.inference_mode():
                states = self.model(**tokenized).last_hidden_state.float()
                mask = tokenized["attention_mask"][..., None]
                pooled = (states * mask).sum(1) / mask.sum(1).clamp_min(1)
                vectors = torch.nn.functional.normalize(pooled, p=2, dim=1).cpu().numpy()
            if self.device == "cuda":
                torch.cuda.synchronize()
            self.timings.append({"batch": len(batch), "milliseconds": (time.perf_counter() - started) * 1000})
            for text, vector in zip(batch, vectors, strict=True):
                np.save(self.cache / (self.key(text) + ".npy"), vector, allow_pickle=False)
        result = np.stack([np.load(self.cache / (self.key(text) + ".npy"), allow_pickle=False) for text in texts])
        if result.shape != (len(texts), 384) or not np.isfinite(result).all() or not np.allclose(np.linalg.norm(result, axis=1), 1, atol=1e-4):
            raise ValueError("Invalid cached embedding shape/value/normalization")
        return result.astype(np.float32)

    def encode_transient(self, texts):
        """No disk/cache writes for request-derived text; public catalog caching is separate."""
        import numpy as np
        if not 1 <= len(texts) <= 100:
            raise ValueError("Bounded encoding batch required")
        for text in texts:
            self.key(text)
        values = []
        torch = self.torch
        for offset in range(0, len(texts), self.batch_size):
            tokens = self.tokenizer(["query: " + x for x in texts[offset:offset + self.batch_size]],
                                    max_length=96, truncation=True, padding=True, return_tensors="pt").to(self.device)
            with torch.inference_mode():
                states = self.model(**tokens).last_hidden_state.float()
                mask = tokens["attention_mask"][..., None]
                pooled = (states * mask).sum(1) / mask.sum(1).clamp_min(1)
                values.append(torch.nn.functional.normalize(pooled, p=2, dim=1).cpu().numpy())
        result = np.concatenate(values).astype(np.float32)
        if result.shape != (len(texts), 384) or not np.isfinite(result).all():
            raise ValueError("Invalid transient encoder output")
        return result

    def provenance(self):
        return {"model": MODEL, "revision": REVISION, "license": LICENSE, "dimension": 384,
                "weightsSha256": WEIGHTS_SHA256,
                "prefix": "query: for both sides, symmetric similarity", "pooling": "attention-mask mean; L2 normalization",
                "maxTokens": 96, "device": self.device, "batchSize": self.batch_size,
                "localInference": True, "remoteCodeAllowed": False, "timings": self.timings,
                "source": "https://huggingface.co/intfloat/multilingual-e5-small"}
