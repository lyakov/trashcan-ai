#!/usr/bin/env python3
"""TrashCan AI dashboard (decision D12). Standard library only.

Collects CPU, memory, GPU, fan, power and model data every 2 s, keeps 24 hours
of history (one point every 10 s, saved to disk), and serves:

  /              web page
  /api/now       current values (JSON)
  /api/history   ?minutes=60  history (JSON, at most ~720 points)

Runs unprivileged. Root-only values (SMC power, RAPL, GPU busy %) come from
/run/trashcan/sensors.json, written by sensord.py.

Never asks llama-server about a model that is not already loaded: asking
/metrics?model=X can make the router load X.

Usage: dash.py [--port 8090] [--demo]
"""
import argparse
import glob
import json
import math
import os
import random
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SAMPLE_S = 2
HISTORY_EVERY_S = 10
HISTORY_KEEP_S = 24 * 3600
SENSORS_JSON = os.environ.get("SENSORS_JSON", "/run/trashcan/sensors.json")
STATE_DIR = os.environ.get("STATE_DIRECTORY", "/var/lib/trashcan-dash")
API_KEY_FILE = os.environ.get("API_KEY_FILE", "/etc/trashcan/api-keys")
LLAMA = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080")
SMC = "/sys/devices/platform/applesmc.768"
SYSTEM_SERVICES = ["trashcan-tune", "trashcan-fan", "trashcan-sensord", "llama-server", "llama-embed"]
PORT_CHECKS = {"open-webui": 3000}


def read(path, default=None):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def read_int(path, default=None):
    v = read(path)
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------ collectors

class CpuStat:
    def __init__(self):
        self.prev = None

    @staticmethod
    def parse(text):
        out = {}
        for line in text.splitlines():
            if not line.startswith("cpu"):
                continue
            parts = line.split()
            vals = list(map(int, parts[1:]))
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            out[parts[0]] = (sum(vals), idle)
        return out

    def sample(self):
        cur = self.parse(read("/proc/stat", ""))
        res = {"total": None, "cores": []}
        if self.prev:
            def util(k):
                t0, i0 = self.prev[k]
                t1, i1 = cur[k]
                dt = t1 - t0
                return round(100.0 * (1 - (i1 - i0) / dt), 1) if dt > 0 else 0.0
            res["total"] = util("cpu")
            cores = sorted((k for k in cur if k != "cpu"), key=lambda k: int(k[3:]))
            res["cores"] = [util(k) for k in cores if k in self.prev]
        self.prev = cur
        return res


def hwmon_by_name(name):
    out = []
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if read(os.path.join(d, "name")) == name:
            out.append(d)
    return out


def cpu_temps():
    pkg, cores = None, []
    for d in hwmon_by_name("coretemp"):
        for f in glob.glob(os.path.join(d, "temp*_input")):
            label = read(f.replace("_input", "_label"), "")
            v = read_int(f)
            if v is None:
                continue
            if label.startswith("Package"):
                pkg = v / 1000
            elif label.startswith("Core"):
                cores.append(v / 1000)
    return pkg, (max(cores) if cores else None)


def cpu_mhz():
    vals = [read_int(f) for f in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")]
    vals = [v for v in vals if v]
    return round(sum(vals) / len(vals) / 1000) if vals else None


def memory():
    info = {}
    for line in read("/proc/meminfo", "").splitlines():
        k, _, rest = line.partition(":")
        info[k] = int(rest.split()[0]) if rest.split() else 0
    gib = 1024 * 1024
    total = info.get("MemTotal", 0)
    avail = info.get("MemAvailable", 0)
    return {
        "total_gib": round(total / gib, 1),
        "used_gib": round((total - avail) / gib, 1),
        "cached_gib": round(info.get("Cached", 0) / gib, 1),
    }


def gpus(busy):
    out = []
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]")):
        dev = os.path.join(card, "device")
        if read(os.path.join(dev, "vendor")) != "0x1002" or not os.path.exists(os.path.join(dev, "mem_info_vram_total")):
            continue
        name = os.path.basename(card)
        hw = glob.glob(os.path.join(dev, "hwmon", "hwmon*"))
        temp = sclk = mclk = None
        if hw:
            t = read_int(os.path.join(hw[0], "temp1_input"))
            temp = t / 1000 if t is not None else None
            s = read_int(os.path.join(hw[0], "freq1_input"))
            m = read_int(os.path.join(hw[0], "freq2_input"))
            sclk = round(s / 1e6) if s else None
            mclk = round(m / 1e6) if m else None
        mib = 1024 * 1024
        out.append({
            "card": name,
            "temp_c": temp,
            "vram_used_mib": (read_int(os.path.join(dev, "mem_info_vram_used"), 0)) // mib,
            "vram_total_mib": (read_int(os.path.join(dev, "mem_info_vram_total"), 0)) // mib,
            "sclk_mhz": sclk,
            "mclk_mhz": mclk,
            "power_level": read(os.path.join(dev, "power_dpm_force_performance_level")),
            "busy_pct": busy.get(name),
            "display": any(read(c) == "connected" for c in glob.glob(f"/sys/class/drm/{name}-*/status")),
        })
    return out


def fan():
    for d in glob.glob(os.path.join(SMC, "hwmon", "hwmon*")) + [SMC]:
        rpm = read_int(os.path.join(d, "fan1_input"))
        if rpm is not None:
            return {"rpm": rpm, "floor_rpm": read_int(os.path.join(d, "fan1_min")),
                    "max_rpm": read_int(os.path.join(d, "fan1_max"))}
    return {"rpm": None, "floor_rpm": None, "max_rpm": None}


def sensors_json():
    try:
        with open(SENSORS_JSON) as f:
            d = json.load(f)
        d["age_s"] = round(time.time() - d.get("time", 0), 1)
        return d
    except (OSError, ValueError):
        return {"age_s": None, "smc_watts": {}, "rapl_watts": {}, "gpu_busy": {}}


def parse_metrics(text):
    """Prometheus text -> {name: value} for llamacpp:* lines."""
    out = {}
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("llamacpp:"):
            try:
                out[parts[0][9:]] = float(parts[1])
            except ValueError:
                pass
    return out


class Models:
    """Model status from /v1/models, live progress from /slots?model=<loaded>.

    llama-server's /metrics token counters only move when a request finishes,
    and its averages reset on every read, so live speed comes from /slots:
    next_token[0].n_decoded (tokens written so far) and
    n_prompt_tokens_processed (prompt tokens read so far), per request (id_task).
    """
    def __init__(self):
        self.key = read(API_KEY_FILE, "") or ""
        self.prev = None          # (time, model, {slot_id: (id_task, decoded, prompt_done)})
        self.req = {}             # slot_id -> per-request timing for averages
        self.last = {"gen_tps": None, "prompt_tps": None, "model": None}

    def _get(self, path):
        req = urllib.request.Request(LLAMA + path, headers={"Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.read().decode()

    @staticmethod
    def slot_state(slot):
        nt = slot.get("next_token")
        if isinstance(nt, list):
            nt = nt[0] if nt else {}
        decoded = (nt or {}).get("n_decoded") or 0
        return {
            "task": slot.get("id_task"),
            "busy": bool(slot.get("is_processing")),
            "decoded": decoded,
            "prompt_done": slot.get("n_prompt_tokens_processed") or 0,
            "prompt_total": slot.get("n_prompt_tokens") or 0,
            "prompt_cached": slot.get("n_prompt_tokens_cache") or 0,
        }

    def _finish(self, sid, model):
        """Record averages for a request that just ended."""
        r = self.req.pop(sid, None)
        if not r:
            return
        if r.get("gen_t0") and r["t_last"] > r["gen_t0"] and r["decoded"] > 1:
            self.last["gen_tps"] = round((r["decoded"] - r["gen_d0"]) / (r["t_last"] - r["gen_t0"]), 1)
        if r.get("prompt_t1") and r["prompt_t1"] > r["t0"] and r["prompt_done"] > 0:
            self.last["prompt_tps"] = round(r["prompt_done"] / (r["prompt_t1"] - r["t0"]), 1)
        self.last["model"] = model

    def update(self, model, slots, now):
        """Pure logic, testable without a server. Returns the live fields."""
        out = {"requests": 0, "gen_tps": 0.0, "prompt_tps": 0.0, "phase": "idle",
               "prompt_done": None, "prompt_total": None, "decoded": None}
        cur = {}
        prev = self.prev[2] if self.prev and self.prev[1] == model else {}
        dt = now - self.prev[0] if self.prev else 0
        for sl in slots:
            sid = sl.get("id", 0)
            st = self.slot_state(sl)
            cur[sid] = (st["task"], st["decoded"], st["prompt_done"])
            r = self.req.get(sid)
            if r and (not st["busy"] or r["task"] != st["task"]):
                if not st["busy"] and r["task"] == st["task"]:
                    r["decoded"] = max(r["decoded"], st["decoded"])
                self._finish(sid, model)
                r = None
            if not st["busy"]:
                continue
            if r is None:
                r = self.req[sid] = {"task": st["task"], "t0": now, "decoded": 0, "prompt_done": 0}
            out["requests"] += 1
            if sid in prev and prev[sid][0] == st["task"] and dt > 0:
                out["gen_tps"] += max(0, st["decoded"] - prev[sid][1]) / dt
                out["prompt_tps"] += max(0, st["prompt_done"] - prev[sid][2]) / dt
            if st["decoded"] > 0 and not r.get("gen_t0"):
                r["gen_t0"], r["gen_d0"] = now, st["decoded"]
                r["prompt_t1"] = now
            r["t_last"], r["decoded"], r["prompt_done"] = now, st["decoded"], st["prompt_done"]
            out["phase"] = "writing" if st["decoded"] > 0 else "reading prompt"
            # Cached prompt tokens are never re-read, so count them as done.
            done = min(st["prompt_total"], st["prompt_done"] + st["prompt_cached"]) if st["prompt_total"] else st["prompt_done"]
            if st["decoded"] > 0 and st["prompt_total"]:
                done = st["prompt_total"]          # writing has started: reading is complete
            out["prompt_done"], out["prompt_total"], out["decoded"] = done, st["prompt_total"], st["decoded"]
            out["prompt_cached"] = st["prompt_cached"]
        for sid in list(self.req):
            if sid not in cur:
                self._finish(sid, model)
        self.prev = (now, model, cur)
        out["gen_tps"] = round(out["gen_tps"], 1)
        out["prompt_tps"] = round(out["prompt_tps"], 1)
        return out

    def sample(self):
        res = {"reachable": False, "loaded": None, "states": {}, "requests": 0, "phase": "idle",
               "gen_tps": 0.0, "prompt_tps": 0.0, "prompt_done": None, "prompt_total": None, "decoded": None,
               "last_gen_tps": self.last["gen_tps"], "last_prompt_tps": self.last["prompt_tps"],
               "last_model": self.last["model"]}
        try:
            data = json.loads(self._get("/v1/models"))
        except Exception:
            return res
        res["reachable"] = True
        for m in data.get("data", []):
            state = (m.get("status") or {}).get("value", "unknown")
            res["states"][m["id"]] = state
            if state == "loaded":
                res["loaded"] = m["id"]
        if not res["loaded"]:
            self.prev, self.req = None, {}
            return res
        try:   # only the model that is already loaded
            slots = json.loads(self._get(f"/slots?model={res['loaded']}"))
            if not isinstance(slots, list):
                slots = []
        except Exception:
            return res
        res.update(self.update(res["loaded"], slots, time.monotonic()))
        res["last_gen_tps"], res["last_prompt_tps"], res["last_model"] = self.last["gen_tps"], self.last["prompt_tps"], self.last["model"]
        return res


def services():
    out = {}
    for s in SYSTEM_SERVICES:
        try:
            p = subprocess.run(["systemctl", "is-active", s], capture_output=True, text=True, timeout=3)
            out[s] = p.stdout.strip() or "unknown"
        except (OSError, subprocess.TimeoutExpired):
            out[s] = "unknown"
    for name, port in PORT_CHECKS.items():
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                out[name] = "active"
        except OSError:
            out[name] = "down"
    return out


# ------------------------------------------------------------ demo data

class Demo:
    """Synthetic values for testing the page without the Mac Pro."""
    def __init__(self):
        self.t0 = time.time()

    def now(self, t=None):
        t = t or time.time()
        phase = (t - self.t0) / 60.0
        load = max(0.0, math.sin(phase)) ** 2
        gen = round(16 * load + random.uniform(-0.4, 0.4), 1) if load > 0.05 else 0.0
        sys_w = 168 + 120 * load + random.uniform(-3, 3)
        return {
            "time": t,
            "cpu": {"total": round(5 + 80 * load, 1), "cores": [round(min(100, 5 + 90 * load + random.uniform(-8, 8)), 0) for _ in range(24)],
                    "package_c": round(50 + 22 * load, 1), "hottest_core_c": round(47 + 25 * load, 1), "mhz": 2700 + int(800 * load)},
            "memory": {"total_gib": 62.8, "used_gib": round(14 + 22 * load, 1), "cached_gib": 33.5},
            "gpus": [
                {"card": "card1", "temp_c": round(54 + 10 * load, 1), "vram_used_mib": int(8 + 1430 * load), "vram_total_mib": 6144,
                 "sclk_mhz": 850, "mclk_mhz": 1370, "power_level": "high", "busy_pct": round(60 * load, 1), "display": False},
                {"card": "card2", "temp_c": round(58 + 9 * load, 1), "vram_used_mib": int(456 + 1350 * load), "vram_total_mib": 6144,
                 "sclk_mhz": 850, "mclk_mhz": 1370, "power_level": "high", "busy_pct": round(55 * load, 1), "display": True},
            ],
            "fan": {"rpm": int(1300 + 400 * load), "floor_rpm": int(1300 + 400 * load), "max_rpm": 1900},
            "power": {"system_w": round(sys_w, 1), "gpu_w": round(107 + 40 * load, 1), "cpu_w": round(35 + 60 * load, 1),
                      "memory_w": round(9 + 5 * load, 1), "rapl_package_w": round(21 + 55 * load, 1), "rapl_dram_w": 14.0,
                      "source": "smc", "age_s": 0.4},
            "efficiency": {"tok_per_s_per_w": round(gen / sys_w, 3) if gen else None, "joules_per_token": round(sys_w / gen, 1) if gen else None},
            "models": {"reachable": True, "loaded": "quality" if load > 0.05 else "code",
                       "states": {"fast": "unloaded", "code": "unloaded" if load > 0.05 else "loaded", "code-think": "unloaded", "quality": "loaded" if load > 0.05 else "unloaded"},
                       "requests": 1 if gen else 0, "gen_tps": gen, "prompt_tps": 0.0, "phase": "writing" if gen else "idle",
                       "prompt_done": 5360 if gen else None, "prompt_total": 5360 if gen else None, "decoded": int(40 * load) if gen else None,
                       "last_gen_tps": 15.8, "last_prompt_tps": 85.6, "last_model": "quality"},
            "services": {s: "active" for s in SYSTEM_SERVICES + list(PORT_CHECKS)},
            "sensors_ok": True, "radeontop": True, "demo": True,
        }


# ------------------------------------------------------------ collector

class Collector(threading.Thread):
    def __init__(self, demo=False):
        super().__init__(daemon=True)
        self.demo = Demo() if demo else None
        self.cpu = CpuStat()
        self.models = Models()
        self.current = {}
        self.history = deque()
        self.lock = threading.Lock()
        self._svc = {}
        self._svc_t = 0
        self._hist_t = 0
        self._hist_acc = []
        self.hist_file = os.path.join(STATE_DIR, "history.json")
        self.load_history()

    # history persistence
    def load_history(self):
        if self.demo:
            now = time.time()
            for i in range(int(HISTORY_KEEP_S / HISTORY_EVERY_S), 0, -1):
                self.history.append(self.point(self.demo.now(now - i * HISTORY_EVERY_S)))
            return
        try:
            with open(self.hist_file) as f:
                pts = json.load(f)
            cutoff = time.time() - HISTORY_KEEP_S
            self.history.extend(p for p in pts if p.get("t", 0) >= cutoff)
        except (OSError, ValueError):
            pass

    def save_history(self):
        if self.demo:
            return
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            tmp = self.hist_file + ".tmp"
            with self.lock:
                pts = list(self.history)
            with open(tmp, "w") as f:
                json.dump(pts, f, separators=(",", ":"))
            os.replace(tmp, self.hist_file)
        except OSError as e:
            print(f"trashcan-dash: could not save history: {e}", flush=True)

    @staticmethod
    def point(s):
        p, m, c, g = s.get("power", {}), s.get("models", {}), s.get("cpu", {}), s.get("gpus", [])
        temps = [x["temp_c"] for x in g if x.get("temp_c") is not None]
        busy = [x["busy_pct"] for x in g if x.get("busy_pct") is not None]
        return {
            "t": round(s["time"]),
            "sys_w": p.get("system_w"), "gpu_w": p.get("gpu_w"), "cpu_w": p.get("cpu_w"),
            "cpu_c": c.get("package_c"), "gpu_c": max(temps) if temps else None,
            "fan": s.get("fan", {}).get("rpm"), "cpu_pct": c.get("total"),
            "gpu_pct": round(sum(busy) / len(busy), 1) if busy else None,
            "gen_tps": m.get("gen_tps"), "model": m.get("loaded"),
        }

    def collect(self):
        if self.demo:
            return self.demo.now()
        now = time.time()
        sens = sensors_json()
        smc_w, rapl_w = sens.get("smc_watts", {}), sens.get("rapl_watts", {})
        fresh = sens.get("age_s") is not None and sens["age_s"] < 10
        pkg, hottest = cpu_temps()
        cpu = self.cpu.sample()
        cpu.update({"package_c": pkg, "hottest_core_c": hottest, "mhz": cpu_mhz()})
        models = self.models.sample()
        if now - self._svc_t > 10:
            self._svc, self._svc_t = services(), now
        system_w = smc_w.get("system") if fresh else None
        gen = models.get("gen_tps") or 0
        return {
            "time": now,
            "cpu": cpu,
            "memory": memory(),
            "gpus": gpus(sens.get("gpu_busy", {}) if fresh else {}),
            "fan": fan(),
            "power": {
                "system_w": system_w,
                "gpu_w": smc_w.get("gpu_total") if fresh else None,
                "cpu_w": smc_w.get("cpu_package") if fresh else None,
                "memory_w": smc_w.get("memory") if fresh else None,
                "rapl_package_w": rapl_w.get("cpu_package") if fresh else None,
                "rapl_dram_w": rapl_w.get("dram") if fresh else None,
                "source": "smc", "age_s": sens.get("age_s"),
            },
            "efficiency": {
                "tok_per_s_per_w": round(gen / system_w, 3) if gen and system_w else None,
                "joules_per_token": round(system_w / gen, 1) if gen and system_w else None,
            },
            "models": models,
            "services": self._svc,
            "sensors_ok": fresh,
            "radeontop": bool(sens.get("radeontop")),
            "demo": False,
        }

    def run(self):
        last_save = time.time()
        while True:
            try:
                snap = self.collect()
            except Exception as e:  # keep the dashboard alive on any sensor error
                print(f"trashcan-dash: collect error: {e}", flush=True)
                time.sleep(SAMPLE_S)
                continue
            with self.lock:
                self.current = snap
            self._hist_acc.append(self.point(snap))
            if snap["time"] - self._hist_t >= HISTORY_EVERY_S:
                pt = self.average(self._hist_acc)
                self._hist_acc = []
                self._hist_t = snap["time"]
                with self.lock:
                    self.history.append(pt)
                    cutoff = time.time() - HISTORY_KEEP_S
                    while self.history and self.history[0]["t"] < cutoff:
                        self.history.popleft()
            if time.time() - last_save > 300:
                self.save_history()
                last_save = time.time()
            time.sleep(SAMPLE_S)

    @staticmethod
    def average(points):
        out = dict(points[-1])
        for k in ("sys_w", "gpu_w", "cpu_w", "cpu_c", "gpu_c", "fan", "cpu_pct", "gpu_pct", "gen_tps"):
            vals = [p[k] for p in points if p.get(k) is not None]
            out[k] = round(max(vals), 1) if k in ("cpu_c", "gpu_c") and vals else (round(sum(vals) / len(vals), 1) if vals else None)
        return out

    def history_since(self, minutes, max_points=720):
        cutoff = time.time() - minutes * 60
        with self.lock:
            pts = [p for p in self.history if p["t"] >= cutoff]
        if len(pts) <= max_points:
            return pts
        step = len(pts) / max_points
        return [self.average(pts[int(i * step):int((i + 1) * step)] or [pts[int(i * step)]]) for i in range(max_points)]


# ------------------------------------------------------------ web

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrashCan AI</title>
<style>
:root{--bg:#0e1116;--panel:#151b24;--line:#232c38;--text:#e8edf2;--dim:#8d99a8;--teal:#3ad1b8;--amber:#f2a541;--red:#ff6b6b;--blue:#6aa8ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:14px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{display:flex;align-items:baseline;gap:16px;padding:18px 24px 6px}
h1{margin:0;font-size:22px;font-weight:700}h1 span{color:var(--teal)}
#status{color:var(--dim);font-size:13px}
main{padding:10px 24px 28px;display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:1000px){main{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:650px){main{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.card h2{margin:0 0 8px;font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--dim)}
.big{font-size:30px;font-weight:700;font-variant-numeric:tabular-nums}
.unit{font-size:14px;color:var(--dim);font-weight:500;margin-left:3px}
.row{display:flex;justify-content:space-between;gap:10px;font-variant-numeric:tabular-nums;padding:2px 0}
.row span:first-child{color:var(--dim)}.row span:last-child{white-space:nowrap}
.bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin:4px 0 8px}
.bar i{display:block;height:100%;background:var(--teal)}
.warm i{background:var(--amber)}.hot i{background:var(--red)}
.cores{display:grid;grid-template-columns:repeat(12,1fr);gap:3px;margin-top:8px}
.cores i{height:22px;border-radius:2px;background:var(--line);position:relative;overflow:hidden}
.cores i b{position:absolute;bottom:0;left:0;right:0;background:var(--teal)}
.pill{display:inline-block;padding:2px 9px;border-radius:10px;font-size:12px;margin:2px 4px 2px 0;border:1px solid var(--line)}
.on{color:var(--teal);border-color:#2b5d55}.off{color:var(--dim)}.bad{color:var(--red);border-color:#6b2c2c}.load{color:var(--amber);border-color:#6b5226}
.wide{grid-column:1/-1}
.charts{display:grid;gap:18px;grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:1000px){.charts{grid-template-columns:1fr}}
.chart h3{margin:0 0 6px;font-size:13px;font-weight:600;color:var(--dim);display:flex;gap:12px}
.chart h3 em{font-style:normal;font-weight:500}
svg{width:100%;height:150px;display:block}
.range button{background:var(--panel);color:var(--dim);border:1px solid var(--line);border-radius:8px;padding:4px 10px;margin-left:4px;cursor:pointer;font:inherit}
.range button.sel{color:var(--text);border-color:var(--teal)}
.note{color:var(--dim);font-size:12px;margin-top:6px}
</style></head><body>
<header><h1>TrashCan <span>AI</span></h1><div id="status">connecting...</div>
<div class="range" style="margin-left:auto">History:<button data-m="60" class="sel">1 h</button><button data-m="360">6 h</button><button data-m="1440">24 h</button></div></header>
<main>
 <div class="card"><h2>Power (SMC estimate)</h2><div class="big" id="sysw">-</div>
  <div class="row"><span>GPUs</span><span id="gpuw">-</span></div>
  <div class="row"><span>CPU package</span><span id="cpuw">-</span></div>
  <div class="row"><span>Memory</span><span id="memw">-</span></div>
  <div class="row"><span>RAPL pkg / DRAM</span><span id="rapl">-</span></div></div>
 <div class="card"><h2>Model</h2><div class="big" id="model">-</div>
  <div class="row"><span>Now</span><span id="phase">-</span></div>
  <div class="row"><span>Writing now</span><span id="gen">-</span></div>
  <div class="row"><span>Reading prompt</span><span id="prompt">-</span></div><div class="bar" id="pbar"><i></i></div>
  <div class="row"><span>Last request write / read</span><span id="avg">-</span></div>
  <div class="row"><span>tok/s per W</span><span id="eff">-</span></div>
  <div class="row"><span>Joules per token</span><span id="jpt">-</span></div></div>
 <div class="card"><h2>CPU</h2><div class="big" id="cpu">-</div>
  <div class="row"><span>Package / core</span><span id="cput">-</span></div>
  <div class="row"><span>Clock</span><span id="mhz">-</span></div>
  <div class="cores" id="cores"></div></div>
 <div class="card"><h2>Memory and cooling</h2>
  <div class="row"><span>RAM used</span><span id="mem">-</span></div><div class="bar" id="membar"><i></i></div>
  <div class="row"><span>Cached in RAM</span><span id="cached">-</span></div>
  <div class="row"><span>Fan / floor / max</span><span id="fan">-</span></div><div class="bar" id="fanbar"><i></i></div></div>
 <div class="card" id="gpucards"><h2>GPUs</h2><div id="gpus"></div></div>
 <div class="card"><h2>Services</h2><div id="svcs"></div><div id="tiers" style="margin-top:8px"></div><div class="note" id="sens"></div></div>
 <div class="card wide"><div class="charts">
  <div class="chart"><h3>Power, W <em style="color:var(--teal)">system</em><em style="color:var(--amber)">GPUs</em><em style="color:var(--blue)">CPU</em></h3><svg id="c_power"></svg></div>
  <div class="chart"><h3>Temperature, C <em style="color:var(--amber)">CPU package</em><em style="color:var(--red)">hottest GPU</em></h3><svg id="c_temp"></svg></div>
  <div class="chart"><h3>Writing speed, tok/s <em style="color:var(--teal)">generation</em></h3><svg id="c_tps"></svg></div>
  <div class="chart"><h3>Load <em style="color:var(--blue)">CPU %</em><em style="color:var(--amber)">GPU %</em><em style="color:var(--teal)">fan RPM / 19</em></h3><svg id="c_load"></svg></div>
 </div></div>
</main>
<script>
const $=id=>document.getElementById(id);
const f=(v,d=0,u="")=>v==null?"-":Number(v).toFixed(d)+u;
let minutes=60;
function bar(el,pct,warm=70,hot=85){el.className="bar"+(pct>=hot?" hot":pct>=warm?" warm":"");el.firstChild.style.width=Math.max(0,Math.min(100,pct))+"%"}
function pill(name,state){const c=state==="active"||state==="loaded"?"on":state==="loading"?"load":state==="unloaded"?"off":"bad";return `<span class="pill ${c}">${name}: ${state}</span>`}
async function tick(){
 try{const s=await (await fetch("api/now")).json();render(s);
  $("status").textContent=(s.demo?"DEMO DATA, ":"")+"updated "+new Date(s.time*1000).toLocaleTimeString();}
 catch(e){$("status").textContent="dashboard not reachable"}}
function render(s){
 const p=s.power||{},m=s.models||{},c=s.cpu||{},mem=s.memory||{},fn=s.fan||{};
 $("sysw").innerHTML=p.system_w==null?"n/a":f(p.system_w,0)+'<span class="unit">W</span>';
 $("gpuw").textContent=f(p.gpu_w,0," W");$("cpuw").textContent=f(p.cpu_w,0," W");$("memw").textContent=f(p.memory_w,0," W");
 $("rapl").textContent=f(p.rapl_package_w,0)+" / "+f(p.rapl_dram_w,0)+" W";
 $("model").textContent=m.reachable?(m.loaded||"none loaded"):"server down";
 $("phase").textContent=m.phase||"-";
 $("gen").textContent=f(m.gen_tps,1," tok/s")+(m.decoded?` (${m.decoded} written)`:"");
 const pt=m.prompt_total||0,pd=m.prompt_done||0;
 $("prompt").textContent=!pt?"-":(m.phase==="writing"?`done, ${pt} tokens`+(m.prompt_cached?` (${m.prompt_cached} from cache)`:""):`${pd} / ${pt} (${Math.round(100*pd/pt)}%), ${f(m.prompt_tps,0)} tok/s`);bar($("pbar"),pt?100*pd/pt:0,101,101);
 $("avg").textContent=f(m.last_gen_tps,1)+" / "+f(m.last_prompt_tps,0)+" tok/s";
 $("eff").textContent=f(s.efficiency?.tok_per_s_per_w,3);$("jpt").textContent=f(s.efficiency?.joules_per_token,1," J");
 $("cpu").innerHTML=f(c.total,0)+'<span class="unit">%</span>';
 $("cput").textContent=f(c.package_c,0," C")+" / "+f(c.hottest_core_c,0," C");$("mhz").textContent=f(c.mhz,0," MHz");
 $("cores").innerHTML=(c.cores||[]).map(v=>`<i title="${v}%"><b style="height:${v}%"></b></i>`).join("");
 $("mem").textContent=f(mem.used_gib,1)+" / "+f(mem.total_gib,0)+" GiB";bar($("membar"),100*mem.used_gib/mem.total_gib,80,92);
 $("cached").textContent=f(mem.cached_gib,1," GiB");
 $("fan").textContent=f(fn.rpm,0)+" / "+f(fn.floor_rpm,0)+" / "+f(fn.max_rpm,0)+" RPM";bar($("fanbar"),100*fn.rpm/(fn.max_rpm||1900),75,95);
 $("gpus").innerHTML=(s.gpus||[]).map((g,i)=>`<div class="row"><span>GPU ${i}${g.display?" (monitor)":""}</span><span>${f(g.temp_c,0," C")}</span></div>
   <div class="row"><span>VRAM</span><span>${g.vram_used_mib} / ${g.vram_total_mib} MiB</span></div>
   <div class="bar${g.vram_used_mib/g.vram_total_mib>.9?" hot":""}"><i style="width:${100*g.vram_used_mib/g.vram_total_mib}%"></i></div>
   <div class="row"><span>Busy / clock</span><span>${g.busy_pct==null?"n/a":f(g.busy_pct,0,"%")} / ${f(g.sclk_mhz,0," MHz")}</span></div>`).join('<div style="height:6px"></div>');
 $("svcs").innerHTML=Object.entries(s.services||{}).map(([k,v])=>pill(k,v)).join("");
 $("tiers").innerHTML=Object.entries(m.states||{}).map(([k,v])=>pill(k,v)).join("");
 $("sens").textContent=s.sensors_ok?(s.radeontop?"":"GPU busy % needs radeontop."):"Sensor helper data missing or stale: check trashcan-sensord.";
}
function chart(svg,pts,series,ymax){
 const W=svg.clientWidth||600,H=150,pad=28,n=pts.length;svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
 if(n<2){svg.innerHTML=`<text x="${W/2}" y="${H/2}" fill="#8d99a8" text-anchor="middle">collecting history...</text>`;return}
 let max=ymax||0;if(!ymax){for(const s of series)for(const p of pts){const v=s.get(p);if(v!=null&&v>max)max=v}max=Math.ceil((max*1.1||1)/10)*10}
 const t0=pts[0].t,t1=pts[n-1].t,x=t=>pad+(W-pad-6)*(t-t0)/Math.max(1,t1-t0),y=v=>H-18-(H-26)*v/max;
 let g="";for(let i=0;i<=4;i++){const v=max*i/4,yy=y(v);g+=`<line x1="${pad}" x2="${W-6}" y1="${yy}" y2="${yy}" stroke="#232c38"/><text x="${pad-4}" y="${yy+4}" fill="#8d99a8" font-size="10" text-anchor="end">${Math.round(v)}</text>`}
 const lab=t=>new Date(t*1000).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"});
 g+=`<text x="${pad}" y="${H-3}" fill="#8d99a8" font-size="10">${lab(t0)}</text><text x="${W-6}" y="${H-3}" fill="#8d99a8" font-size="10" text-anchor="end">${lab(t1)}</text>`;
 for(const s of series){let d="",pen=false;for(const p of pts){const v=s.get(p);if(v==null){pen=false;continue}d+=(pen?"L":"M")+x(p.t).toFixed(1)+" "+y(v).toFixed(1);pen=true}
  g+=`<path d="${d}" fill="none" stroke="${s.color}" stroke-width="1.6" stroke-linejoin="round"/>`}
 svg.innerHTML=g}
async function hist(){
 try{const pts=await (await fetch("api/history?minutes="+minutes)).json();
  chart($("c_power"),pts,[{get:p=>p.sys_w,color:"#3ad1b8"},{get:p=>p.gpu_w,color:"#f2a541"},{get:p=>p.cpu_w,color:"#6aa8ff"}]);
  chart($("c_temp"),pts,[{get:p=>p.cpu_c,color:"#f2a541"},{get:p=>p.gpu_c,color:"#ff6b6b"}],100);
  chart($("c_tps"),pts,[{get:p=>p.gen_tps,color:"#3ad1b8"}]);
  chart($("c_load"),pts,[{get:p=>p.cpu_pct,color:"#6aa8ff"},{get:p=>p.gpu_pct,color:"#f2a541"},{get:p=>p.fan==null?null:p.fan/19,color:"#3ad1b8"}],100);
 }catch(e){}}
document.querySelectorAll(".range button").forEach(b=>b.onclick=()=>{document.querySelectorAll(".range button").forEach(x=>x.classList.remove("sel"));b.classList.add("sel");minutes=+b.dataset.m;hist()});
tick();hist();setInterval(tick,2000);setInterval(hist,15000);window.onresize=hist;
</script></body></html>"""


def make_handler(col):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path in ("/", "/index.html"):
                return self.send(200, PAGE, "text/html; charset=utf-8")
            if path == "/api/now":
                with col.lock:
                    return self.send(200, json.dumps(col.current), "application/json")
            if path == "/api/history":
                minutes = 60
                for kv in query.split("&"):
                    k, _, v = kv.partition("=")
                    if k == "minutes" and v.isdigit():
                        minutes = max(1, min(1440, int(v)))
                return self.send(200, json.dumps(col.history_since(minutes)), "application/json")
            return self.send(404, "not found", "text/plain")
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8090")))
    ap.add_argument("--bind", default=os.environ.get("BIND", "0.0.0.0"))
    ap.add_argument("--demo", action="store_true", help="serve synthetic data (for testing)")
    args = ap.parse_args()

    col = Collector(demo=args.demo)
    col.start()

    def stop(*_):
        col.save_history()
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    srv = ThreadingHTTPServer((args.bind, args.port), make_handler(col))
    print(f"trashcan-dash: serving on http://{args.bind}:{args.port}/{' (demo data)' if args.demo else ''}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
