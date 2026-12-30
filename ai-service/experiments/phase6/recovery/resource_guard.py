"""Windows workload guard for the local matching experiments."""

import csv
import ctypes
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import subprocess
import time


GIB = 1024**3


class ResourceStop(RuntimeError):
    pass


@dataclass(frozen=True)
class Sample:
    cpu_c: float | None
    cpu_busy_pct: float
    available_ram: int
    gpu_c: int
    gpu_busy_pct: int
    vram_used_mib: int
    vram_total_mib: int
    other_compute: tuple
    platform_zones: tuple = ()


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                *[(field, ctypes.c_ulonglong) for field in
                  ("total", "available", "total_page", "available_page", "total_virtual",
                   "available_virtual", "extended_virtual")]]


def windows_stats():
    kernel = ctypes.windll.kernel32
    memory = MemoryStatus(ctypes.sizeof(MemoryStatus))
    idle, sys, user = (ctypes.c_ulonglong() for _ in range(3))
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(memory)) or not kernel.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(sys), ctypes.byref(user)):
        raise ResourceStop("Windows RAM or CPU utilization readings are unavailable")
    return memory.available, (idle.value, sys.value + user.value)


def csv_cpu_temperature(path, heading):
    try:
        if time.time() - path.stat().st_mtime > 15:
            raise ResourceStop("CPU temperature log is stale")
        with path.open("rb") as source:
            raw_header = source.readline()
            source.seek(max(len(raw_header), path.stat().st_size - 65536))
            raw_lines = source.read().splitlines()
        def decode(value):
            try:
                return value.decode("utf-8-sig")
            except UnicodeDecodeError:
                return value.decode("cp1252")

        header_text = decode(raw_header)
        dialect = csv.Sniffer().sniff(header_text, delimiters=",;\t")
        header = next(csv.reader([header_text], dialect))
        if header.count(heading) != 1:
            raise ResourceStop("Select one verified CPU package-temperature heading")
        offset = header.index(heading)
        for raw in reversed(raw_lines):
            cells = next(csv.reader([decode(raw)], dialect), [])
            if len(cells) == len(header):
                value = float(cells[offset].replace(",", "."))
                if 0 < value <= 120:
                    return value
                break
    except (OSError, ValueError, csv.Error) as error:
        raise ResourceStop("CPU package telemetry could not be read") from error
    raise ResourceStop("CPU package temperature is unavailable")


def nvidia(query):
    try:
        return subprocess.check_output(["nvidia-smi", query, "--format=csv,noheader,nounits"],
                                       text=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW).splitlines()
    except (OSError, subprocess.SubprocessError) as error:
        raise ResourceStop("NVIDIA telemetry is unavailable") from error


def platform_thermal_zones():
    command = ("Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation "
               "-ErrorAction Stop | Select-Object Name,HighPrecisionTemperature,PercentPassiveLimit,ThrottleReasons "
               "| ConvertTo-Json -Compress")
    try:
        raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                      text=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
        data = json.loads(raw)
        rows = data if isinstance(data, list) else [data]
        zones = tuple({"name": item["Name"], "celsius": round(item["HighPrecisionTemperature"] / 10 - 273.15, 2),
                       "passiveLimit": int(item["PercentPassiveLimit"]), "throttleReasons": int(item["ThrottleReasons"])}
                      for item in rows if 2700 < item["HighPrecisionTemperature"] < 4000)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError) as error:
        raise ResourceStop("Windows platform thermal telemetry is unavailable") from error
    if not zones:
        raise ResourceStop("Windows supplied no valid ACPI thermal zones")
    return zones


def restrict_cpu_affinity():
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    process = kernel.GetCurrentProcess()
    allowed, system = ctypes.c_size_t(), ctypes.c_size_t()
    if not kernel.GetProcessAffinityMask(ctypes.c_void_p(process), ctypes.byref(allowed), ctypes.byref(system)):
        raise ResourceStop("Cannot verify the fallback CPU affinity limit")
    logical = [i for i in range(allowed.value.bit_length()) if allowed.value & (1 << i)]
    mask = sum(1 << i for i in logical[:4])
    if not mask or not kernel.SetProcessAffinityMask(ctypes.c_void_p(process), ctypes.c_size_t(mask)):
        raise ResourceStop("Cannot apply the fallback CPU affinity limit")


def safety(sample, platform_mode, gpu_work, entering):
    competing = gpu_work and (sample.other_compute or (entering and sample.gpu_busy_pct > 25))
    hard = (sample.gpu_c >= (83 if platform_mode else 85) or sample.available_ram < 2 * GIB or competing)
    soft = (sample.gpu_c >= (77 if platform_mode else 80) or sample.available_ram < 4 * GIB
            or (gpu_work and sample.vram_used_mib > .88 * sample.vram_total_mib))
    if platform_mode:
        hard = hard or any(z["celsius"] >= 75 or z["passiveLimit"] < 100 or z["throttleReasons"]
                           for z in sample.platform_zones)
        soft = soft or sample.cpu_busy_pct >= 75 or any(z["celsius"] >= 68 for z in sample.platform_zones)
    else:
        hard = hard or sample.cpu_c >= 95
        soft = soft or sample.cpu_c >= 85
    return bool(hard), bool(soft)


class Guard:
    def __init__(self, log, cpu_csv, column, gpu_work, platform_mode=False):
        self.log, self.cpu_csv, self.column, self.gpu_work = log, cpu_csv, column, gpu_work
        self.platform_mode = platform_mode
        self.last, self.streak, self.previous_cpu = 0., 0, None
        self.lock = None

    def __enter__(self):
        import msvcrt

        directory = Path(os.environ["LOCALAPPDATA"]) / "Platera"
        directory.mkdir(exist_ok=True)
        self.lock = (directory / "phase6-matching-workload.lock").open("a+b")
        try:
            self.lock.seek(0)
            try:
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ResourceStop("Another PLATERA matching workload already holds the local lock") from error
            if self.platform_mode:
                restrict_cpu_affinity()
            self.check(force=True, entering=True)
        except BaseException:
            self.lock.close()
            raise
        return self

    def __exit__(self, *_):
        self.lock.close()

    def check(self, force=False, entering=False):
        now = time.monotonic()
        if not force and now - self.last < 5:
            return
        zones = platform_thermal_zones() if self.platform_mode else ()
        cpu_c = None if self.platform_mode else csv_cpu_temperature(self.cpu_csv, self.column)
        available, clocks = windows_stats()
        cpu = 0.
        if self.previous_cpu:
            delta_idle, delta_total = (a-b for a, b in zip(clocks, self.previous_cpu, strict=True))
            if delta_total:
                cpu = 100 * (1 - delta_idle / delta_total)
        self.previous_cpu = clocks
        rows = nvidia("--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total")
        try:
            if len(rows) != 1:
                raise ValueError("The training host must have one configured NVIDIA GPU")
            gpu_c, gpu_busy, used, total = map(int, rows[0].split(","))
            active = nvidia("--query-compute-apps=pid")
            pids = tuple(int(pid) for pid in active if pid.strip() and int(pid) != os.getpid())
        except ValueError as error:
            raise ResourceStop("Cannot verify NVIDIA workload telemetry") from error
        sample = Sample(cpu_c, cpu, available, gpu_c, gpu_busy, used, total, pids, zones)
        with self.log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(asdict(sample) | {"time": time.time(), "sensorMode":
                          "ACPI_PLATFORM" if self.platform_mode else "CPU_PACKAGE"}) + "\n")
        self.last = now
        hard, sustained = safety(sample, self.platform_mode, self.gpu_work, entering)
        self.streak = self.streak + 1 if sustained else 0
        if hard or (entering and sustained) or self.streak >= 3:
            raise ResourceStop("Thermal, memory or competing GPU workload limit reached; inspect resource.jsonl")
