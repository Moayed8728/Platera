"""Reproducible local CPU/CUDA tensor and small-training preflight; no data I/O."""

import ctypes
import json
import platform
import statistics
import time

import torch


def peak_ram_bytes():
    if platform.system() == "Windows":
        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        counter = Counters()
        counter.cb = ctypes.sizeof(counter)
        process = ctypes.windll.kernel32.GetCurrentProcess
        process.restype = ctypes.c_void_p
        getter = ctypes.windll.psapi.GetProcessMemoryInfo
        getter.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        if not getter(process(), ctypes.byref(counter), counter.cb):
            raise OSError("Unable to measure peak working set")
        return counter.PeakWorkingSetSize
    import resource
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if platform.system() == "Darwin" else value * 1024)


def preflight():
    torch.set_num_threads(2)
    result = {"python": platform.python_version(), "platform": platform.platform(),
              "torch": torch.__version__, "cudaRuntime": torch.version.cuda,
              "cudaAvailable": torch.cuda.is_available(), "devices": {}}
    devices = ["cpu", "cuda"] if result["cudaAvailable"] else ["cpu"]
    for device in devices:
        torch.manual_seed(20261225)
        if device == "cuda":
            result["gpu"] = torch.cuda.get_device_name(0)
            result["gpuBytes"] = torch.cuda.get_device_properties(0).total_memory
            torch.cuda.reset_peak_memory_stats()
        x = torch.randn(32, 523, device=device)
        target = torch.randint(0, 2, (32, 1), device=device).float()
        assert torch.isfinite(x @ x.T).all().item()
        model = torch.nn.Sequential(torch.nn.Linear(523, 64), torch.nn.ReLU(), torch.nn.Linear(64, 1)).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        times = []
        for _ in range(30):
            if device == "cuda":
                torch.cuda.synchronize()
            start = time.perf_counter()
            optimizer.zero_grad()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(model(x), target)
            loss.backward()
            optimizer.step()
            if device == "cuda":
                torch.cuda.synchronize()
            times.append((time.perf_counter() - start) * 1000)
        result["devices"][device] = {"tensorOperationPassed": True, "trainingSteps": 30,
            "medianWarmStepMs": statistics.median(times[5:]), "finalLoss": loss.item(),
            "peakGpuAllocatedBytes": torch.cuda.max_memory_allocated() if device == "cuda" else 0}
        del optimizer, model, x, target, loss
        if device == "cuda":
            torch.cuda.empty_cache()
    result["peakProcessRamBytes"] = peak_ram_bytes()
    result["tabularTrainingDevice"] = min(result["devices"], key=lambda key: result["devices"][key]["medianWarmStepMs"])
    return result


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = preflight()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
