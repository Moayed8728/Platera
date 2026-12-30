"""Receipt-verified local encoders for recovery, separate from deployed artifacts."""

import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

from encoder import MODEL, REVISION, WEIGHTS_SHA256


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encoder_spec(directory, receipt=None):
    if receipt is None:
        return {"model": MODEL, "revision": REVISION, "license": "MIT", "dimension": 384,
                "files": {"model.safetensors": WEIGHTS_SHA256}}
    spec = json.loads(receipt.read_bytes())
    supporting = {"config.json", "model.safetensors", "tokenizer.json",
                  "tokenizer_config.json", "special_tokens_map.json", "sentencepiece.bpe.model"}
    files = spec["files"]
    if (spec["model"] != "intfloat/multilingual-e5-base" or spec["dimension"] != 768 or spec["license"] != "MIT"
            or not {"config.json", "model.safetensors", "tokenizer.json"} <= files.keys()
            or not files.keys() <= supporting):
        raise ValueError("Expected a pinned multilingual E5 Base receipt")
    return spec


class LocalEncoder:
    def __init__(self, directory, spec, device, batch_size):
        self.spec, self.device, self.batch_size = spec, device, batch_size
        for member, expected in spec["files"].items():
            if digest(Path(directory) / member) != expected:
                raise ValueError(f"Encoder artifact changed: {member}")
        self.tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=False)
        self.model = AutoModel.from_pretrained(directory, local_files_only=True, trust_remote_code=False,
                                               use_safetensors=True, torch_dtype=(
                                                   torch.float16 if device == "cuda" and spec["dimension"] == 768
                                                   else torch.float32)).to(device).eval()

    def key(self, text):
        if not isinstance(text, str) or not 1 <= len(text) <= 500:
            raise ValueError("A bounded ingredient title is required")
        return hashlib.sha256((self.spec["model"] + self.spec["revision"] + "query: " + text).encode()).hexdigest()

    @torch.inference_mode()
    def encode_transient(self, texts):
        if not 1 <= len(texts) <= self.batch_size:
            raise ValueError("Encoding request exceeds the monitored microbatch")
        tokens = self.tokenizer(["query: " + text for text in texts], padding=True, truncation=True,
                                max_length=96, return_tensors="pt").to(self.device)
        states = self.model(**tokens).last_hidden_state.float()
        mask = tokens["attention_mask"][..., None]
        pooled = (states * mask).sum(1) / mask.sum(1).clamp_min(1)
        return np.asarray(torch.nn.functional.normalize(pooled, p=2, dim=1).cpu())
