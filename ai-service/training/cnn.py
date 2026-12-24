"""Custom CNN architecture, on-demand preprocessing and transient inference.

Offline optional training environment only; no endpoint, image retention or safety claims.
"""

import hashlib
import io
import json
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageEnhance, ImageOps


IMAGE_SIZE = 128
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000


class IngredientCNN(torch.nn.Module):
    def __init__(self, classes=8):
        super().__init__()
        if type(classes) is not int or not 6 <= classes <= 10:
            raise ValueError("CNN scope requires 6 to 10 classes")
        self.features = torch.nn.Sequential(
            torch.nn.Conv2d(3,16,3,padding=1),torch.nn.ReLU(),torch.nn.MaxPool2d(2),
            torch.nn.Conv2d(16,32,3,padding=1),torch.nn.ReLU(),torch.nn.MaxPool2d(2),
            torch.nn.Conv2d(32,64,3,padding=1),torch.nn.ReLU(),torch.nn.MaxPool2d(2),
            torch.nn.AvgPool2d(8))
        self.classifier = torch.nn.Sequential(torch.nn.Flatten(),torch.nn.Linear(256,64),torch.nn.ReLU(),
                                              torch.nn.Dropout(0.2),torch.nn.Linear(64,classes))

    def forward(self, images):
        return self.classifier(self.features(images))


def decode(payload: bytes, augment=False):
    if not isinstance(payload,bytes) or not 1 <= len(payload) <= MAX_BYTES:
        raise ValueError("Image bytes must be present and bounded")
    try:
        with Image.open(io.BytesIO(payload)) as original:
            if original.format not in {"JPEG","PNG"} or original.width * original.height > MAX_PIXELS:
                raise ValueError("Unsupported image format or dimensions")
            image=ImageOps.exif_transpose(original).convert("RGB").resize((IMAGE_SIZE,IMAGE_SIZE),Image.Resampling.BILINEAR)
        if augment:
            if random.random() < 0.5:
                image=ImageOps.mirror(image)
            image=ImageEnhance.Brightness(image).enhance(random.uniform(0.8,1.2))
        array=np.array(image,dtype=np.float32).transpose(2,0,1).copy()
        return torch.from_numpy(array/127.5-1)
    except (OSError,Image.DecompressionBombError) as error:
        raise ValueError("Invalid image content") from error


class ImageRows(torch.utils.data.Dataset):
    def __init__(self,rows,root:Path,classes,training=False):
        self.rows,self.root,self.classes,self.training=rows,root,tuple(classes),training

    def __len__(self):
        return len(self.rows)

    def __getitem__(self,index):
        row=self.rows[index]
        path=(self.root/row["file"]).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError("Image path escapes approved image root")
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("Training image exceeds bound")
        image=decode(path.read_bytes(),self.training)
        label=self.classes.index(row["label"]) if row["label"] in self.classes else -1
        return image,label


@dataclass(frozen=True)
class Recognition:
    outcome:str
    label:str|None
    confidence:float
    model_version:str
    requires_confirmation:bool=True


class CameraClassifier:
    def __init__(self,model,classes,threshold,version,device="cpu",temperature=1.0,*,rejection_pending=False):
        if len(classes)!=len(set(classes)) or not 6<=len(classes)<=10 or not 0<=threshold<=1 or not 0.25<=temperature<=4:
            raise ValueError("Invalid camera model metadata")
        self.model=model.to(device).eval()
        self.classes,self.threshold,self.version,self.device=tuple(classes),threshold,version,device
        self.temperature=temperature
        self.rejection_pending = rejection_pending

    @classmethod
    def load(cls,directory:Path,device="cpu",*,validation_candidate=False):
        if validation_candidate and device != "cpu":
            raise ValueError("Validation candidate was verified for CPU inference only")
        name = "validation-manifest.json" if validation_candidate else "manifest.json"
        metadata=json.loads((directory/name).read_text(encoding="utf-8"))
        if validation_candidate:
            if metadata.get("rejectionCalibration") != "VALIDATION_CANDIDATE":
                raise ValueError("Manifest does not identify a validation candidate")
            for filename, key in (("rejection-validation.json", "calibrationEvidenceSha256"),
                                  ("rejection-cpu-replay.json", "cpuReplayEvidenceSha256")):
                if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != metadata[key]:
                    raise ValueError("Validation candidate evidence checksum mismatch")
        if metadata["architecture"]!="platera-custom-cnn-v1" or metadata["imageSize"]!=IMAGE_SIZE:
            raise ValueError("Unsupported CNN architecture/preprocessing")
        path=directory/"cnn.pt"
        if path.stat().st_size>10_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=metadata["checkpointSha256"]:
            raise ValueError("CNN checkpoint missing or checksum mismatch")
        model=IngredientCNN(len(metadata["classes"]))
        model.load_state_dict(torch.load(path,map_location="cpu",weights_only=True))
        return cls(model,metadata["classes"],metadata["threshold"],metadata["modelVersion"],device,
                   metadata["temperature"],rejection_pending=metadata.get("rejectionCalibration") == "PENDING")

    def predict(self,payload:bytes)->Recognition:
        # Bytes live only in the caller/local tensor; no files or logs are written.
        with torch.inference_mode():
            probability=torch.softmax(self.model(decode(payload).unsqueeze(0).to(self.device))/self.temperature,dim=1)[0]
        if not torch.isfinite(probability).all().item():
            raise ValueError("Nonfinite camera model output")
        confidence,index=probability.max(0)
        value=confidence.item()
        label=self.classes[index.item()] if not self.rejection_pending and value>=self.threshold else None
        return Recognition("PREDICTED_REQUIRES_CONFIRMATION" if label else "UNKNOWN",label,value,self.version)
