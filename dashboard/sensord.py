#!/usr/bin/env python3
"""TrashCan AI sensor helper (root, no network). Decision D12.

Every INTERVAL seconds, reads the values that only root can read and writes
them to /run/trashcan/sensors.json for the dashboard (which runs unprivileged):

  - Apple SMC power keys (system, CPU, GPUs, memory), via the applesmc
    key_at_index interface
  - Intel RAPL energy counters (CPU package and DRAM watts)
  - GPU busy % from radeontop, if installed (amdgpu's gpu_busy_percent is not
    supported on these GCN 1.0 GPUs)

Standard library only. Installed to /opt/trashcan/sensord.py.
"""
import glob
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import time

INTERVAL = float(os.environ.get("INTERVAL", "2"))
OUT = os.environ.get("OUT", "/run/trashcan/sensors.json")
SMC = os.environ.get("SMC_ROOT", "/sys/devices/platform/applesmc.768")
RAPL = os.environ.get("RAPL_ROOT", "/sys/class/powercap")

# SMC keys, as seen in docs/probe/telemetry-probe-2026-12-19.txt.
SMC_KEYS = {
    "PSTR": "system",        # system total (SMC estimate)
    "PDTR": "dc_in",         # DC-in total
    "PCPT": "cpu_package",
    "PCTR": "cpu_total",
    "PGTR": "gpu_total",
    "PG0R": "gpu0",
    "PG1R": "gpu1",
    "PMTR": "memory",
}


def log(msg):
    print(f"trashcan-sensord: {msg}", flush=True)


# ---------------------------------------------------------------- SMC

def decode_smc(type_str, data):
    """Decode an SMC value. 'spXY' = signed 16-bit big-endian fixed point with
    Y (hex) fraction bits; 'fpXY' = unsigned fixed point; 'flt ' = little-endian
    float32; 'ui8 '/'ui16'/'ui32' = unsigned big-endian ints."""
    t = type_str.strip("\x00 ").lower()
    if t.startswith(("sp", "fp")) and len(t) == 4 and len(data) >= 2:
        frac = int(t[3], 16)
        fmt = ">h" if t.startswith("sp") else ">H"
        return struct.unpack(fmt, data[:2])[0] / (1 << frac)
    if t == "flt" and len(data) >= 4:
        return struct.unpack("<f", data[:4])[0]
    if t == "ui8" and len(data) >= 1:
        return data[0]
    if t == "ui16" and len(data) >= 2:
        return struct.unpack(">H", data[:2])[0]
    if t == "ui32" and len(data) >= 4:
        return struct.unpack(">I", data[:4])[0]
    return None


class Smc:
    def __init__(self, root):
        self.root = root
        self.index = {}   # key name -> (index, type)
        self.ok = os.path.isdir(root)

    def _read(self, name, mode="r"):
        with open(os.path.join(self.root, name), mode) as f:
            return f.read()

    def _select(self, i):
        with open(os.path.join(self.root, "key_at_index"), "w") as f:
            f.write(str(i))

    def scan(self, wanted):
        if not self.ok:
            return
        try:
            n = int(self._read("key_count").strip())
        except (OSError, ValueError) as e:
            log(f"SMC key_count unreadable: {e}")
            self.ok = False
            return
        for i in range(n):
            try:
                self._select(i)
                name = self._read("key_at_index_name").strip("\x00 \n")
                if name in wanted:
                    typ = self._read("key_at_index_type").strip("\x00 \n")
                    self.index[name] = (i, typ)
                    if len(self.index) == len(wanted):
                        break
            except OSError:
                continue
        log(f"SMC: found {len(self.index)} of {len(wanted)} power keys: {sorted(self.index)}")

    def read(self, name):
        i, typ = self.index[name]
        self._select(i)
        data = self._read("key_at_index_data", "rb")
        return decode_smc(typ, data)


# ---------------------------------------------------------------- RAPL

class Rapl:
    def __init__(self, root):
        self.domains = {}   # label -> (path, max_range)
        for d in sorted(glob.glob(os.path.join(root, "intel-rapl:*"))):
            try:
                name = open(os.path.join(d, "name")).read().strip()
                mx = int(open(os.path.join(d, "max_energy_range_uj")).read())
            except (OSError, ValueError):
                continue
            label = {"package-0": "cpu_package", "dram": "dram", "core": "cpu_cores"}.get(name, name)
            self.domains[label] = (os.path.join(d, "energy_uj"), mx)
        self.last = None

    def sample(self):
        now = time.monotonic()
        vals = {}
        for label, (path, _) in self.domains.items():
            try:
                vals[label] = int(open(path).read())
            except (OSError, ValueError):
                pass
        out = {}
        if self.last:
            t0, prev = self.last
            dt = now - t0
            for label, v in vals.items():
                if label in prev and dt > 0:
                    d = v - prev[label]
                    if d < 0:  # counter wrapped
                        d += self.domains[label][1]
                    out[label] = round(d / dt / 1e6, 1)
        self.last = (now, vals)
        return out


# ---------------------------------------------------------------- radeontop

def gpu_buses():
    """Map drm card name -> PCI bus number (hex string) for AMD GPUs."""
    buses = {}
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]")):
        dev = os.path.realpath(os.path.join(card, "device"))
        try:
            vendor = open(os.path.join(dev, "vendor")).read().strip()
        except OSError:
            continue
        if vendor != "0x1002":
            continue
        m = re.match(r"[0-9a-f]{4}:([0-9a-f]{2}):", os.path.basename(dev))
        if m:
            buses[os.path.basename(card)] = m.group(1)
    return buses


def radeontop_busy(bus):
    """One radeontop sample (about 1 s). Returns GPU busy % or None."""
    try:
        p = subprocess.run(["radeontop", "-d", "-", "-l", "1", "-b", bus],
                           capture_output=True, text=True, timeout=8)
        m = re.search(r"\bgpu\s+([0-9.]+)%", p.stdout)
        return float(m.group(1)) if m else None
    except (OSError, subprocess.TimeoutExpired):
        return None


class GpuBusy(threading.Thread):
    """Samples every GPU in parallel in the background."""
    def __init__(self):
        super().__init__(daemon=True)
        self.buses = gpu_buses() if shutil.which("radeontop") else {}
        self.values = {}
        self.lock = threading.Lock()

    def run(self):
        while self.buses:
            results = {}
            threads = []
            for card, bus in self.buses.items():
                def work(c=card, b=bus):
                    results[c] = radeontop_busy(b)
                th = threading.Thread(target=work)
                th.start()
                threads.append(th)
            for th in threads:
                th.join()
            with self.lock:
                self.values = results
            time.sleep(max(0.0, INTERVAL - 1.0))

    def get(self):
        with self.lock:
            return dict(self.values)


# ---------------------------------------------------------------- main

def write_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    smc = Smc(SMC)
    smc.scan(set(SMC_KEYS))
    rapl = Rapl(RAPL)
    log(f"RAPL domains: {sorted(rapl.domains)}")
    busy = GpuBusy()
    log(f"radeontop: {'GPUs ' + str(busy.buses) if busy.buses else 'not installed or no GPUs; GPU busy % unavailable'}")
    busy.start()

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    errors = 0
    while True:
        smc_w = {}
        for key, label in SMC_KEYS.items():
            if key in smc.index:
                try:
                    v = smc.read(key)
                    if v is not None:
                        smc_w[label] = round(v, 1)
                except OSError as e:
                    errors += 1
                    if errors < 5:
                        log(f"SMC read {key} failed: {e}")
        write_atomic(OUT, {
            "time": time.time(),
            "smc_watts": smc_w,
            "rapl_watts": rapl.sample(),
            "gpu_busy": busy.get(),
            "radeontop": bool(busy.buses),
        })
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
