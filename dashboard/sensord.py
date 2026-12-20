#!/usr/bin/env python3
"""TrashCan AI sensor helper (root, no network). Decision D12.

Every INTERVAL seconds, reads the values that only root can read and writes
them to /run/trashcan/sensors.json for the dashboard (which runs unprivileged):

  - Apple SMC power keys (system, CPU, GPUs, memory), via the applesmc
    key_at_index interface
  - Intel RAPL energy counters (CPU package and DRAM watts)
  - GPU busy % from radeontop, if installed (amdgpu's gpu_busy_percent is not
    supported on these GCN 1.0 GPUs)
  - every 20 s, from llama-server's log (journal): KV cache size per loaded
    model and the Multi-Token Prediction draft acceptance; only these numbers
    leave the log, never prompt or answer text
  - every 20 s, how much of each model's files is held in the page cache
    (fincore from util-linux), so the dashboard can tell a fast model switch
    from a slow one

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
MODELS_INI = os.environ.get("MODELS_INI", "/etc/trashcan/models.ini")
MODELS_DIR = os.environ.get("MODELS_DIR", "/srv/llm/models")
LLM_INTERVAL = float(os.environ.get("LLM_INTERVAL", "20"))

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

# ---------------------------------------------------------------- llama-server log and model cache

SPAWN = re.compile(r"spawning server instance with name=(\S+) on port (\d+)")
PORT = re.compile(r"^\[(\d+)\]")
# Buffer lines name the device: "Vulkan0 KV buffer size = 96.00 MiB", "CPU RS buffer size = ...".
KV_BUF = re.compile(r"\b(\S+) +(?:KV|RS|K|V) (?:cache )?buffer size *= *([\d.]+) MiB", re.IGNORECASE)
# Summary lines: "llama_kv_cache...: size = 192.00 MiB (16384 cells ..." (used only if no buffer lines)
KV_TOTAL = re.compile(r"(?:kv|memory_recurrent|cache)\S*: +size = +([\d.]+) MiB", re.IGNORECASE)
TASK = re.compile(r"task +(\d+) \|")
PROMPT_EVAL = re.compile(r"prompt eval time = +([\d.]+) ms / +(\d+) tokens")
GEN_EVAL = re.compile(r"(?<!prompt )eval time = +([\d.]+) ms / +(\d+) tokens")
STOP = re.compile(r"stop processing: n_tokens = +(\d+)")
DRAFT = re.compile(r"draft acceptance = ([\d.]+) \( *(\d+) accepted / *(\d+) generated\)")


def parse_llama_log(lines):
    """From llama-server's journal (lines as "<unix time> <message>"):
    per model, KV cache MiB from its latest load and the latest MTP acceptance;
    and the last finished requests with their exact final counts.
    Only numbers are kept; no prompt or answer text is ever in these lines."""
    port_model, info, tasks, spawn_no = {}, {}, {}, {}
    for raw in lines:
        ts, _, line = raw.partition(" ")
        try:
            ts = float(ts)
        except ValueError:
            ts, line = None, raw
        m = SPAWN.search(line)
        if m:
            name, port = m.group(1), m.group(2)
            port_model[port] = name
            spawn_no[port] = spawn_no.get(port, 0) + 1
            old = info.get(name, {})
            info[name] = {"kv_mib": 0.0, "kv_gpu_mib": 0.0, "kv_cpu_mib": 0.0, "_kv_total": 0.0,
                          "mtp_rate": old.get("mtp_rate"), "mtp_accepted": old.get("mtp_accepted"),
                          "mtp_drafted": old.get("mtp_drafted"), "loaded_at": ts}
            continue
        p = PORT.match(line)
        if not p or p.group(1) not in port_model:
            continue
        port = p.group(1)
        model = port_model[port]
        d = info[model]
        m = KV_BUF.search(line)
        if m and ("kv" in line.lower() or "memory_recurrent" in line.lower()):
            dev = m.group(1)
            key = "kv_cpu_mib" if dev.upper().startswith("CPU") else "kv_gpu_mib"
            d[key] += float(m.group(2))
            continue
        m = KV_TOTAL.search(line)
        if m:
            d["_kv_total"] += float(m.group(1))
            continue
        m = DRAFT.search(line)
        if m:
            d["mtp_rate"], d["mtp_accepted"], d["mtp_drafted"] = float(m.group(1)), int(m.group(2)), int(m.group(3))
        t = TASK.search(line)
        if not t:
            continue
        key = (port, spawn_no.get(port, 0), int(t.group(1)))
        rec = tasks.setdefault(key, {"model": model, "task": int(t.group(1))})
        m = PROMPT_EVAL.search(line)
        if m:
            rec["prompt_ms"], rec["prompt_n"] = float(m.group(1)), int(m.group(2))
            continue
        m = GEN_EVAL.search(line)
        if m:
            rec["gen_ms"], rec["gen_n"] = float(m.group(1)), int(m.group(2))
            continue
        m = STOP.search(line)
        if m:
            rec["n_tokens"], rec["end"] = int(m.group(1)), ts
    for d in info.values():
        d["kv_mib"] = d["kv_gpu_mib"] + d["kv_cpu_mib"] or d["_kv_total"]
        for k in ("kv_mib", "kv_gpu_mib", "kv_cpu_mib"):
            d[k] = round(d[k], 1)
        del d["_kv_total"]
    done = []
    for rec in tasks.values():
        if "end" not in rec or "gen_n" not in rec:
            continue
        pn, gn = rec.get("prompt_n", 0), rec["gen_n"]
        prompt_total = max(pn, rec["n_tokens"] - gn)
        done.append({
            "end": rec["end"], "model": rec["model"], "task": rec["task"],
            "prompt": prompt_total, "cached": max(0, prompt_total - pn), "written": gn,
            "read_tps": round(pn / rec["prompt_ms"] * 1000, 1) if rec.get("prompt_ms") else None,
            "write_tps": round(gn / rec["gen_ms"] * 1000, 1) if rec.get("gen_ms") else None,
            "secs": round((rec.get("prompt_ms", 0) + rec.get("gen_ms", 0)) / 1000),
            "ctx_used": rec["n_tokens"],
        })
    done.sort(key=lambda x: x["end"] or 0)
    return info, done[-20:]


def journal_lines(text):
    """journalctl -o json lines -> "<unix seconds> <message>"."""
    out = []
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        msg = e.get("MESSAGE")
        if isinstance(msg, list):            # non-UTF-8 messages come as byte lists
            msg = bytes(msg).decode("utf-8", "replace")
        if not isinstance(msg, str):
            continue
        ts = int(e.get("__REALTIME_TIMESTAMP", 0)) / 1e6
        out.append(f"{ts:.3f} {msg}")
    return out


def model_files():
    """tier -> list of real model files, from models.ini plus embed.gguf."""
    tiers, cur = {}, None
    try:
        for line in open(MODELS_INI):
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                cur = line[1:-1]
            elif cur and cur != "*" and line.split("=")[0].strip() == "model":
                tiers[cur] = line.split("=", 1)[1].strip()
    except OSError:
        pass
    embed = os.path.join(MODELS_DIR, "embed.gguf")
    if os.path.exists(embed):
        tiers["embed"] = embed
    out = {}
    for tier, path in tiers.items():
        m = re.search(r"-00001-of-(\d{5})\.gguf$", path)
        paths = sorted(glob.glob(path[:m.start()] + f"-*-of-{m.group(1)}.gguf")) if m else [path]
        files = sorted({os.path.realpath(x) for x in paths if os.path.exists(x)})
        if files:
            out[tier] = files
    return out


def page_cache(tier_files):
    """tier -> {pct, gib}: share of the model's files held in RAM."""
    files = sorted({f for fs in tier_files.values() for f in fs})
    if not files or not shutil.which("fincore"):
        return {}
    try:
        p = subprocess.run(["fincore", "--json", "--bytes", "--output", "RES,SIZE,FILE", *files],
                           capture_output=True, text=True, timeout=30)
        rows = json.loads(p.stdout).get("fincore", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    by_file = {r["file"]: (int(r["res"]), int(r["size"])) for r in rows}
    out = {}
    for tier, fs in tier_files.items():
        res = sum(by_file.get(f, (0, 0))[0] for f in fs)
        size = sum(by_file.get(f, (0, 0))[1] for f in fs)
        if size:
            out[tier] = {"pct": round(100.0 * res / size), "gib": round(size / 2**30, 1)}
    return out


class LlmInfo(threading.Thread):
    """Slow readings (every LLM_INTERVAL s) so the 2 s power loop never waits."""
    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.data = {"models": {}, "page_cache": {}}

    def run(self):
        while True:
            models, finished = {}, []
            try:
                p = subprocess.run(["journalctl", "-u", "llama-server", "--since", "-24h", "-o", "json",
                                    "--output-fields=MESSAGE", "--no-pager", "-q"], capture_output=True, text=True, timeout=30)
                models, finished = parse_llama_log(journal_lines(p.stdout))
            except (OSError, subprocess.TimeoutExpired) as e:
                log(f"journal read failed: {e}")
            cache = page_cache(model_files())
            with self.lock:
                self.data = {"models": models, "requests": finished, "page_cache": cache, "time": time.time()}
            time.sleep(LLM_INTERVAL)

    def get(self):
        with self.lock:
            return dict(self.data)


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
    llm = LlmInfo()
    llm.start()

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
            "llm": llm.get(),
        })
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
