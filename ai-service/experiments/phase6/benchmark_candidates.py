"""New deployment-adapter smoke/latency checks using DEVELOPMENT inputs only.

Not an accuracy experiment, independent evaluation or activation decision.
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
from data import write
from candidates import SemanticCandidate, VisionCandidate
from encoder import Encoder


def measure(fn, device, count=20):
    import torch
    for _ in range(3):
        fn()
    samples = []
    for _ in range(count):
        if device == "cuda":
            torch.cuda.synchronize()
        started = time.perf_counter()
        result = fn()
        if device == "cuda":
            torch.cuda.synchronize()
        samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    return {"warmup": 3, "samples": count, "medianMs": statistics.median(samples),
            "p95Ms": samples[min(count - 1, int(.95 * count))], "result": result,
            "rawMilliseconds": samples}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite benchmark evidence")
    root = Path(__file__).resolve().parents[3]
    import torch
    from huggingface_hub import hf_hub_download
    from train_vision import PRETRAINED
    torch.set_num_threads(4)
    dataset = json.loads((root / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_text())
    mr = root / "artifacts/phase6/matching-run-v1"
    vr = root / "artifacts/phase6/vision-run-v1"
    mm, vm = [json.loads((d / "manifest.json").read_text()) for d in (mr, vr)]
    vision = json.loads((vr / "report.json").read_text())["methods"]
    # Select one declared original TRAIN image, never a test/unknown photo.
    memberships = json.loads(Path("C:/Platera-review/mendeley-v1-split-proposal/memberships.json").read_text())
    row = memberships["train"][0]
    payload = (Path("C:/Platera-review/mendeley-v1") / (row["sha256"] + ".jpg")).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == row["sha256"]
    results = {"scope": "Deployment adapter/latency only; public synthetic text and one approved TRAIN image, no protected scoring",
               "productionActivation": "WITHHELD", "academicApproval": "UNCONFIRMED",
               "environment": {"python": platform.python_version(), "torch": torch.__version__,
                               "gpu": torch.cuda.get_device_name(), "cpuThreads": 4},
               "defaultLoadingRefusals": 0, "devices": {}}
    for cls in (SemanticCandidate, VisionCandidate):
        try:
            if cls is SemanticCandidate:
                cls("absent", "absent", None)
            else:
                cls("invalid", "absent", "absent", "absent", "absent", 1, .99)
        except ValueError as error:
            assert "WITHHELD" in str(error)
            results["defaultLoadingRefusals"] += 1
        else:
            raise AssertionError("Default activation must refuse")
    for device in ("cuda", "cpu"):
        encoder = Encoder(root / "artifacts/phase6/e5-cache", device=device, batch_size=8)
        candidate = SemanticCandidate(mr / "dnn-20261228.json", mm["files"]["dnn-20261228.json"], encoder, development=True)
        # Preload only PUBLIC catalog descriptions, then verify no request cache writes.
        from cache_embeddings import description
        encoder.encode([description(x) for x in dataset["catalog"]])
        before = {x.name for x in encoder.cache.iterdir()}
        semantic = measure(lambda: candidate.propose("brokoli segar 250g", dataset["catalog"]), device)
        assert before == {x.name for x in encoder.cache.iterdir()}, "Request-derived cache writes"
        semantic["requestCacheWrites"] = 0
        results["devices"][device] = {"e5-dnn-full-48-catalog": semantic}
        del candidate, encoder
        torch.cuda.empty_cache()
        for name, (arch, repo, revision) in PRETRAINED.items():
            weights = hf_hub_download(repo, "model.safetensors", revision=revision, token=False, local_files_only=True)
            config = next(r for r in vision[name]["rejectionComparisons"] if r["method"] == "max-softmax" and r["cap"] == .02)
            model = VisionCandidate(arch, weights, vision[name]["pretrainedWeightsSha256"], vr / (name + "-head.json"),
                                    vm["files"][name + "-head.json"], vision[name]["temperature"], config["threshold"],
                                    development=True, device=device)
            result = measure(lambda: model.predict(payload), device)
            for invalid in (b"not-an-image", b""):
                try:
                    model.predict(invalid)
                except (ValueError, OSError):
                    pass
                else:
                    raise AssertionError("Invalid content must refuse")
            result["invalidImageRefusals"] = 2
            results["devices"][device][name] = result
            del model
            torch.cuda.empty_cache()
        print(device, {k: round(v["medianMs"], 2) for k, v in results["devices"][device].items()}, flush=True)
    write(args.out, results)


if __name__ == "__main__":
    main()
