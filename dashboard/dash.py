#!/usr/bin/env python3
"""TrashCan AI dashboard (decision D12). Standard library only.

Collects CPU, memory, GPU, fan, power and model data every 2 s, keeps 24 hours
of history (one point every 10 s, saved to disk), and serves:

  /              web page
  /api/now       current values (JSON)
  /api/history   ?minutes=60  history (JSON, at most ~720 points)
  /api/requests  ?days=7&model=X  stored requests (JSON, numbers only, newest first)
  /api/summary   ?days=7      per model: requests, tokens, median speed, energy
  /api/bench     saved benchmark results (Phase 12.2), read from
                 /srv/trashcan-bench/benchmarks.jsonl (copied there by scripts/bench_record.py)

Finished requests are stored for 90 days in SQLite (storage.py, Phase 12.1),
with the energy each one used (from the 2 s power samples).

Runs unprivileged. Root-only values (SMC power, RAPL, GPU busy %) come from
/run/trashcan/sensors.json, written by sensord.py.

Never asks llama-server about a model that is not already loaded: asking
/metrics?model=X can make the router load X.

/slots also returns the current prompt text (llama.cpp has no option to leave
it out). The dashboard reads only the counters from it and never stores or
forwards the text.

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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import storage  # noqa: E402
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SAMPLE_S = 2
HISTORY_EVERY_S = 10
HISTORY_KEEP_S = 24 * 3600
SENSORS_JSON = os.environ.get("SENSORS_JSON", "/run/trashcan/sensors.json")
STATE_DIR = os.environ.get("STATE_DIRECTORY", "/var/lib/trashcan-dash")
API_KEY_FILE = os.environ.get("API_KEY_FILE", "/etc/trashcan/api-keys")
LLAMA = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080")
MODELS_INI = os.environ.get("MODELS_INI", "/etc/trashcan/models.ini")
BENCH_JSONL = os.environ.get("BENCH_JSONL", "/srv/trashcan-bench/benchmarks.jsonl")
REQUEST_LOG_KEEP = 20
POWER_KEEP_S = 3 * 3600     # 2 s power samples kept in memory for energy per request
STALE_S = {"sensors": 10, "request_log": 90, "model_server": 10}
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


def read_presets(path=MODELS_INI):
    """models.ini -> {tier: {key: value}} with [*] defaults applied."""
    secs, cur = {}, None
    for line in (read(path, "") or "").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = secs.setdefault(line[1:-1], {})
        elif cur is not None and "=" in line:
            k, v = line.split("=", 1)
            cur[k.strip()] = v.strip()
    base = secs.pop("*", {})
    return {t: {**base, **kv} for t, kv in secs.items()}


def label_requests(finished, limits, presets):
    """Exact per-request numbers from the server log (via the sensor helper),
    labelled with how each one ended. limits: (model, task) -> (n_predict, n_ctx, t)."""
    out = []
    for e in finished:
        n_predict, n_ctx, _ = limits.get((e["model"], e.get("task")), (None, None, None))
        if not n_ctx:
            c = (presets.get(e["model"]) or {}).get("ctx-size", "")
            n_ctx = int(c) if c.isdigit() else None
        if n_ctx and e.get("ctx_used", 0) >= n_ctx - 1:
            result = "cut off: context full"
        elif n_predict and n_predict > 0 and e.get("written", 0) >= n_predict:
            result = "cut off: token limit"
        else:
            result = "done"
        out.append(dict(e, ctx_total=n_ctx, result=result))
    return out


def preset_summary(kv):
    """One short line: what matters when reading the numbers."""
    if not kv:
        return None
    parts = []
    ctx = kv.get("ctx-size") or kv.get("c")
    if ctx:
        parts.append(f"ctx {int(ctx) // 1024}k" if ctx.isdigit() else f"ctx {ctx}")
    parts.append(f"{kv.get('split-mode', 'layer')} split")
    if "n-cpu-moe" in kv:
        parts.append("experts in RAM")
    fa = kv.get("flash-attn")
    if fa and fa != "auto":
        parts.append(f"flash attn {fa}")
    if "draft-mtp" in kv.get("spec-type", ""):
        parts.append(f"MTP {kv.get('spec-draft-n-max', '')}".strip())
    parts.append("thinking off" if kv.get("reasoning-budget") == "0" else "thinking on")
    return " · ".join(parts)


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
        self.last = {"gen_tps": None, "prompt_tps": None, "model": None, "ctx_used": None, "ctx_total": None}
        self.log = deque(maxlen=REQUEST_LOG_KEEP)   # finished requests seen by sampling (fallback)
        self.limits = {}          # (model, task) -> (n_predict, n_ctx, time seen), for cut-off labels
        self.seen = None          # last time the model server answered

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
            "n_ctx": slot.get("n_ctx") or 0,
            "n_remain": (nt or {}).get("n_remain"),
            "n_predict": ((slot.get("params") or {}).get("n_predict")),
        }

    @staticmethod
    def end_reason(r):
        """How a request ended: done, or cut off by the token limit or a full context."""
        if not r.get("seen_end"):
            return "done?"          # next request started before we saw this one end
        used = (r.get("prompt_total") or 0) + (r.get("decoded") or 0)
        if r.get("n_ctx") and used >= r["n_ctx"] - 1:
            return "cut off: context full"
        if r.get("n_remain") == 0 and (r.get("n_predict") or 0) > 0:
            return "cut off: token limit"
        return "done"

    def _finish(self, sid, model):
        """Record averages and a log entry for a request that just ended."""
        r = self.req.pop(sid, None)
        if not r:
            return
        gen_tps = prompt_tps = None
        if r.get("gen_t0") and r["t_last"] > r["gen_t0"] and r["decoded"] > 1:
            gen_tps = self.last["gen_tps"] = round((r["decoded"] - r["gen_d0"]) / (r["t_last"] - r["gen_t0"]), 1)
        if r.get("prompt_t1") and r["prompt_t1"] > r["t0"] and r["prompt_done"] > 0:
            prompt_tps = self.last["prompt_tps"] = round(r["prompt_done"] / (r["prompt_t1"] - r["t0"]), 1)
        self.last["model"] = model
        self.last["ctx_used"] = (r.get("prompt_total") or 0) + (r.get("decoded") or 0)
        self.last["ctx_total"] = r.get("n_ctx")
        self.log.append({
            "end": round(time.time()), "model": model,
            "prompt": r.get("prompt_total") or 0, "cached": r.get("prompt_cached") or 0,
            "written": r.get("decoded") or 0, "read_tps": prompt_tps, "write_tps": gen_tps,
            "secs": round((r.get("t_end") or r["t_last"]) - r["t0"]) if r.get("t_last") else None,
            "ctx_used": self.last["ctx_used"], "ctx_total": r.get("n_ctx"),
            "result": self.end_reason(r),
        })

    @staticmethod
    def time_to_limit(r, st, now):
        """Seconds until the token limit or a full context at this request's
        writing speed so far. Only an estimate: the model may stop earlier."""
        out = {"limit_eta_s": None, "limit_kind": None}
        if not st["decoded"] or r.get("gen_t0") is None or now - r["gen_t0"] < 4:
            return out
        tps = (st["decoded"] - r["gen_d0"]) / (now - r["gen_t0"])
        if tps <= 0:
            return out
        left = []
        if st["n_predict"] and st["n_predict"] > 0:
            left.append((max(0, st["n_predict"] - st["decoded"]), "token limit"))
        if st["n_ctx"]:
            left.append((max(0, st["n_ctx"] - (st["prompt_total"] or 0) - st["decoded"]), "context full"))
        if left:
            n, kind = min(left)
            out["limit_eta_s"], out["limit_kind"] = round(n / tps), kind
        return out

    def update(self, model, slots, now):
        """Pure logic, testable without a server. Returns the live fields."""
        out = {"requests": 0, "gen_tps": 0.0, "prompt_tps": 0.0, "phase": "idle",
               "prompt_done": None, "prompt_total": None, "decoded": None, "ctx_used": None, "ctx_total": None,
               "limit_eta_s": None, "limit_kind": None}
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
                    r["n_remain"], r["seen_end"], r["t_end"] = st["n_remain"], True, now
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
            r.update(prompt_total=st["prompt_total"], prompt_cached=st["prompt_cached"],
                     n_ctx=st["n_ctx"], n_remain=st["n_remain"], n_predict=st["n_predict"])
            self.limits[(model, st["task"])] = (st["n_predict"], st["n_ctx"], now)
            out["ctx_total"] = st["n_ctx"] or None
            out["ctx_used"] = (st["prompt_total"] or 0) + st["decoded"]
            out["phase"] = "writing" if st["decoded"] > 0 else "reading prompt"
            # Cached prompt tokens are never re-read, so count them as done.
            done = min(st["prompt_total"], st["prompt_done"] + st["prompt_cached"]) if st["prompt_total"] else st["prompt_done"]
            if st["decoded"] > 0 and st["prompt_total"]:
                done = st["prompt_total"]          # writing has started: reading is complete
            out["prompt_done"], out["prompt_total"], out["decoded"] = done, st["prompt_total"], st["decoded"]
            out["prompt_cached"] = st["prompt_cached"]
            out.update(self.time_to_limit(r, st, now))
        for sid in list(self.req):
            if sid not in cur:
                self._finish(sid, model)
        for k in [k for k, v in self.limits.items() if now - v[2] > 7200]:
            del self.limits[k]
        self.prev = (now, model, cur)
        out["gen_tps"] = round(out["gen_tps"], 1)
        out["prompt_tps"] = round(out["prompt_tps"], 1)
        return out

    def sample(self):
        res = {"reachable": False, "loaded": None, "states": {}, "requests": 0, "phase": "idle",
               "gen_tps": 0.0, "prompt_tps": 0.0, "prompt_done": None, "prompt_total": None, "decoded": None,
               "last_gen_tps": self.last["gen_tps"], "last_prompt_tps": self.last["prompt_tps"],
               "last_model": self.last["model"], "last_ctx_used": self.last["ctx_used"],
               "last_ctx_total": self.last["ctx_total"], "log": list(self.log)}
        try:
            data = json.loads(self._get("/v1/models"))
        except Exception:
            return res
        res["reachable"] = True
        self.seen = time.time()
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
        res["last_ctx_used"], res["last_ctx_total"], res["log"] = self.last["ctx_used"], self.last["ctx_total"], list(self.log)
        return res


class Bench:
    """Saved benchmark results, re-read only when the file changes."""
    def __init__(self, path):
        self.path, self.key, self.rows = path, None, []

    def get(self):
        try:
            st = os.stat(self.path)
        except OSError:
            return {"results": [], "available": False, "path": self.path}
        key = (st.st_mtime, st.st_size)
        if key != self.key:
            rows = []
            with open(self.path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and isinstance(r.get("value"), (int, float)) and r.get("test"):
                        rows.append({k: r.get(k) for k in ("time", "date", "kind", "test", "tier", "value", "unit",
                                                           "settings", "extra", "build", "kernel", "source")})
            self.rows, self.key = rows, key
        return {"results": self.rows, "available": True, "updated": round(st.st_mtime)}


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
            "memory": {"total_gib": 62.8, "used_gib": round(7 + 2 * load, 1), "cached_gib": 54.6,
                       "models_in_ram": {"fast": {"pct": 0, "gib": 2.6}, "code": {"pct": 35, "gib": 5.3}, "code-think": {"pct": 35, "gib": 5.3},
                                         "quality": {"pct": 100, "gib": 20.6}, "quality-next": {"pct": 98, "gib": 33.2}, "embed": {"pct": 100, "gib": 0.1}}},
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
                       "states": {"fast": "unloaded", "code": "unloaded" if load > 0.05 else "loaded", "code-think": "unloaded", "quality": "loaded" if load > 0.05 else "unloaded", "quality-next": "unloaded"},
                       "requests": 1 if gen else 0, "gen_tps": gen, "prompt_tps": 0.0, "phase": "writing" if gen else "idle",
                       "prompt_done": 5360 if gen else None, "prompt_total": 5360 if gen else None, "decoded": int(40 * load) if gen else None,
                       "last_gen_tps": 15.8, "last_prompt_tps": 85.6, "last_model": "quality",
                       "ctx_used": int(5360 + 900 * load) if gen else None, "ctx_total": 16384,
                       "last_ctx_used": 6244, "last_ctx_total": 16384,
                       "limit_eta_s": int(300 * (1 - load)) if gen else None, "limit_kind": "token limit" if gen else None,
                       "preset": "ctx 16k · layer split · experts in RAM · MTP 2 · thinking on",
                       "kv_mib": 223.5, "kv_gpu_mib": 223.5, "kv_cpu_mib": 0.0, "mtp_rate": 0.59,
                       "log": [
                           {"end": int(t) - 900, "model": "quality-next", "prompt": 1452, "cached": 0, "written": 2111, "read_tps": 88, "write_tps": 13.1, "secs": 178, "ctx_used": 3563, "ctx_total": 16384, "result": "done", "wh": 12.9, "avg_w": 261},
                           {"end": int(t) - 600, "model": "quality-next", "prompt": 1521, "cached": 0, "written": 6000, "read_tps": 86, "write_tps": 12.6, "secs": 494, "ctx_used": 7521, "ctx_total": 16384, "result": "cut off: token limit", "wh": 37.1, "avg_w": 270},
                           {"end": int(t) - 120, "model": "quality-next", "prompt": 6244, "cached": 13, "written": 2848, "read_tps": 63, "write_tps": 15.1, "secs": 287, "ctx_used": 9092, "ctx_total": 16384, "result": "done", "wh": None, "avg_w": None}]},
            "services": {s: "active" for s in SYSTEM_SERVICES + list(PORT_CHECKS)},
            "sensors_ok": True, "radeontop": True, "demo": True,
            "freshness": {"sensors": 0.4, "request_log": 12.0, "model_server": 1.1},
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
        self._presets, self._presets_t = {}, 0
        self.hist_file = os.path.join(STATE_DIR, "history.json")
        self.power = deque()      # (unix time, system watts) every 2 s, for energy per request
        self.store = None
        try:
            if not demo:
                os.makedirs(STATE_DIR, exist_ok=True)
            self.store = storage.Store(":memory:" if demo else os.path.join(STATE_DIR, "history.sqlite"))
        except (OSError, Exception) as e:   # the live page must work without the database
            print(f"trashcan-dash: request history disabled: {e}", flush=True)
        self.load_history()

    # history persistence
    def load_history(self):
        if self.demo:
            now = time.time()
            for i in range(int(HISTORY_KEEP_S / HISTORY_EVERY_S), 0, -1):
                self.history.append(self.point(self.demo.now(now - i * HISTORY_EVERY_S)))
            if self.store:
                demo_rows = []
                for d in range(30):
                    for j, (m, w, tps) in enumerate((("quality-next", 1800, 13.0), ("code", 600, 24.0), ("fast", 300, 28.0))):
                        demo_rows.append({"end": now - d * 86400 - j * 600, "model": m, "task": d * 10 + j, "prompt": 1500,
                                          "cached": 0, "written": w + random.randint(-200, 200), "read_tps": 140,
                                          "write_tps": round(tps + random.uniform(-1, 1), 1), "secs": int(w / tps),
                                          "ctx_used": 1500 + w, "ctx_total": 32768, "result": "done",
                                          "wh": round(270 * w / tps / 3600, 2), "avg_w": 270})
                self.store.add(demo_rows)
            return
        try:
            with open(self.hist_file) as f:
                pts = json.load(f)
            cutoff = time.time() - HISTORY_KEEP_S
            self.history.extend(p for p in pts if p.get("t", 0) >= cutoff)
        except (OSError, ValueError):
            pass
        if self.store:
            self.models.log.extend(self.store.recent(REQUEST_LOG_KEEP))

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
        if now - self._presets_t > 60:
            self._presets, self._presets_t = read_presets(), now
        llm = sens.get("llm") or {}
        per_model = llm.get("models") or {}
        cache = llm.get("page_cache") or {}
        loaded = models.get("loaded")
        lm = per_model.get(loaded) or {}
        models["preset"] = preset_summary(self._presets.get(loaded)) if loaded else None
        finished = llm.get("requests") or []
        if finished:
            models["log"] = self.record(label_requests(finished, self.models.limits, self._presets))
            last = models["log"][-1]
            models["last_gen_tps"], models["last_prompt_tps"], models["last_model"] = last["write_tps"], last["read_tps"], last["model"]
            models["last_ctx_used"], models["last_ctx_total"] = last["ctx_used"], last["ctx_total"]
        models["kv_mib"] = lm.get("kv_mib") or None
        models["kv_gpu_mib"] = lm.get("kv_gpu_mib")
        models["kv_cpu_mib"] = lm.get("kv_cpu_mib")
        mtp_on = "draft-mtp" in (self._presets.get(loaded) or {}).get("spec-type", "")
        models["mtp_rate"] = lm.get("mtp_rate") if mtp_on else None
        if not models.get("ctx_total") and loaded:
            ctx = (self._presets.get(loaded) or {}).get("ctx-size")
            models["ctx_total"] = int(ctx) if ctx and ctx.isdigit() else None
        if now - self._svc_t > 10:
            self._svc, self._svc_t = services(), now
        system_w = smc_w.get("system") if fresh else None
        if system_w is not None:
            self.power.append((now, system_w))
        while self.power and self.power[0][0] < now - POWER_KEEP_S:
            self.power.popleft()
        llm_t = llm.get("time")
        freshness = {"sensors": sens.get("age_s"),
                     "request_log": round(now - llm_t, 1) if llm_t else None,
                     "model_server": round(now - self.models.seen, 1) if self.models.seen else None}
        gen = models.get("gen_tps") or 0
        return {
            "time": now,
            "cpu": cpu,
            "memory": dict(memory(), models_in_ram=cache),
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
            "freshness": freshness,
            "demo": False,
        }

    def record(self, rows):
        """Add energy to newly seen requests and store them; return rows for the page.
        A request seen again keeps the energy stored the first time."""
        if not self.store:
            return rows
        samples = list(self.power)
        new = []
        for r in rows:
            if self.store.known(r["model"], r["task"], r["end"]):
                continue
            start = r["end"] - (r.get("secs") or 0)
            r["wh"], r["avg_w"] = storage.energy(samples, start, r["end"]) if r.get("secs") else (None, None)
            new.append(r)
        if new:
            self.store.add(new)
        return self.store.recent(REQUEST_LOG_KEEP)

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
.sub{color:var(--dim);font-size:12px;margin:-2px 0 6px}
table.log{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:13px}
table.log th{color:var(--dim);font-weight:600;text-align:right;padding:4px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
table.log td{text-align:right;padding:4px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
table.log th:nth-child(-n+2),table.log td:nth-child(-n+2),table.log th:last-child,table.log td:last-child{text-align:left}
#btab th,#btab td{text-align:left}#btab td:nth-child(4),#btab td:nth-child(5),#btab th:nth-child(4),#btab th:nth-child(5){text-align:right}
#btab td:nth-child(6),#btab td:nth-child(7){white-space:normal;color:var(--dim);font-size:12px}
select{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:2px 6px;margin:0 8px 0 4px;font:inherit}
.up{color:var(--teal)}.down{color:var(--red)}
.stale{color:var(--amber)}
.cut{color:var(--red)}.maybe{color:var(--amber)}
.hide{display:none}
</style></head><body>
<header><h1>TrashCan <span>AI</span></h1><div id="status">connecting...</div>
<div class="range" style="margin-left:auto">History:<button data-m="60" class="sel">1 h</button><button data-m="360">6 h</button><button data-m="1440">24 h</button></div></header>
<main>
 <div class="card"><h2>Power (SMC estimate)</h2><div class="big" id="sysw">-</div>
  <div class="row"><span>GPUs</span><span id="gpuw">-</span></div>
  <div class="row"><span>CPU package</span><span id="cpuw">-</span></div>
  <div class="row"><span>Memory</span><span id="memw">-</span></div>
  <div class="row"><span>RAPL pkg / DRAM</span><span id="rapl">-</span></div></div>
 <div class="card"><h2>Model</h2><div class="big" id="model">-</div><div class="sub" id="preset"></div>
  <div class="row"><span>Now</span><span id="phase">-</span></div>
  <div class="row"><span>Writing now</span><span id="gen">-</span></div>
  <div class="row"><span>Reading prompt</span><span id="prompt">-</span></div><div class="bar" id="pbar"><i></i></div>
  <div class="row"><span>Context used</span><span id="ctx">-</span></div><div class="bar" id="ctxbar"><i></i></div>
  <div class="row" id="etarow"><span>Time to limit at current speed</span><span id="eta">-</span></div>
  <div class="row" id="mtprow"><span>MTP drafts accepted</span><span id="mtp">-</span></div>
  <div class="row"><span>Last request write / read</span><span id="avg">-</span></div>
  <div class="row"><span>tok/s per W</span><span id="eff">-</span></div>
  <div class="row"><span>Joules per token</span><span id="jpt">-</span></div></div>
 <div class="card"><h2>CPU</h2><div class="big" id="cpu">-</div>
  <div class="row"><span>Package / core</span><span id="cput">-</span></div>
  <div class="row"><span>Clock</span><span id="mhz">-</span></div>
  <div class="cores" id="cores"></div></div>
 <div class="card"><h2>Memory and cooling</h2>
  <div class="row"><span>RAM used</span><span id="mem">-</span></div><div class="bar" id="membar"><i></i></div>
  <div class="row"><span>Cached in RAM (freed when needed)</span><span id="cached">-</span></div>
  <div class="note" style="margin-top:2px">Models held in RAM (a full one switches in seconds):</div><div id="inram"></div>
  <div class="row"><span>Fan / floor / max</span><span id="fan">-</span></div><div class="bar" id="fanbar"><i></i></div></div>
 <div class="card" id="gpucards"><h2>GPUs</h2><div id="gpus"></div></div>
 <div class="card"><h2>Services</h2><div id="svcs"></div><div id="tiers" style="margin-top:8px"></div><div class="note" id="sens"></div><div class="note" id="fresh"></div></div>
 <div class="card wide"><h2>Recent requests</h2><div style="overflow-x:auto"><table class="log"><thead><tr>
  <th>Ended</th><th>Model</th><th>Prompt</th><th>From cache</th><th>Written</th><th>Read tok/s</th><th>Write tok/s</th><th>Time</th><th>Context used</th><th>Energy</th><th>Result</th></tr></thead>
  <tbody id="log"><tr><td colspan="11" class="off">No requests yet.</td></tr></tbody></table></div>
  <div class="note">Energy: whole machine during the request (SMC estimate); "-" when power samples are missing.</div></div>
 <div class="card wide"><h2>Last 7 days by model</h2><div style="overflow-x:auto"><table class="log"><thead><tr>
  <th>Model</th><th>Requests</th><th>Tokens written</th><th>Median write tok/s</th><th>Energy</th><th>Wh per 1k tokens</th><th>Cut off</th></tr></thead>
  <tbody id="sum"><tr><td colspan="7" class="off">-</td></tr></tbody></table></div><div class="note" id="sumnote"></div></div>
 <div class="card wide"><h2>Benchmark comparison</h2>
  <div class="sub">Test <select id="btest"></select> Model <select id="btier"></select> <span id="bnote"></span></div>
  <div style="overflow-x:auto"><table class="log" id="btab"><thead><tr>
  <th>Base</th><th>Date</th><th>Model</th><th>Result</th><th>Speed vs base</th><th>Changed from base</th><th>Notes</th></tr></thead>
  <tbody id="bench"><tr><td colspan="7" class="off">No saved results yet.</td></tr></tbody></table></div>
  <div class="note">Pick a row as the base. Speed vs base: for tok/s this row divided by the base; for seconds the base time divided by this time. "1.67x · 40% less time" are the same change. Amber notes say what differs besides settings (build, kernel, prompt or input length, meeting, prompt cache); a ratio across those is not a fair test. Failed or cut-off runs get no ratio.</div></div>
 <div class="card wide"><div class="charts">
  <div class="chart"><h3>Power, W <em style="color:var(--teal)">system</em><em style="color:var(--amber)">GPUs</em><em style="color:var(--blue)">CPU</em></h3><svg id="c_power"></svg></div>
  <div class="chart"><h3>Temperature, C <em style="color:var(--amber)">CPU package</em><em style="color:var(--red)">hottest GPU</em><em style="color:var(--teal)">fan, RPM (right axis)</em></h3><svg id="c_temp"></svg></div>
  <div class="chart"><h3>Writing speed, tok/s <em style="color:var(--teal)">generation</em></h3><svg id="c_tps"></svg></div>
  <div class="chart"><h3>Load, % <em style="color:var(--blue)">CPU</em><em style="color:var(--amber)">GPU</em></h3><svg id="c_load"></svg></div>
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
 $("preset").textContent=m.preset||"";
 const cu=m.ctx_used??m.last_ctx_used,ct=m.ctx_total??m.last_ctx_total;
 $("ctx").textContent=ct?`${cu??0} / ${ct} tokens (${Math.round(100*(cu||0)/ct)}%)`+(m.ctx_used==null&&cu?" last request":""):"-";
 bar($("ctxbar"),ct?100*(cu||0)/ct:0,80,95);
 const eta=m.limit_eta_s;$("etarow").className="row"+(eta==null?" hide":"");
 $("eta").textContent=eta==null?"-":(eta>=60?Math.floor(eta/60)+" min "+String(eta%60).padStart(2,"0")+" s":eta+" s")+" ("+m.limit_kind+")";
 $("mtprow").className="row"+(m.mtp_rate==null?" hide":"");$("mtp").textContent=m.mtp_rate==null?"-":f(100*m.mtp_rate,0,"%");
 $("avg").textContent=f(m.last_gen_tps,1)+" / "+f(m.last_prompt_tps,0)+" tok/s";
 $("eff").textContent=f(s.efficiency?.tok_per_s_per_w,3);$("jpt").textContent=f(s.efficiency?.joules_per_token,1," J");
 $("cpu").innerHTML=f(c.total,0)+'<span class="unit">%</span>';
 $("cput").textContent=f(c.package_c,0," C")+" / "+f(c.hottest_core_c,0," C");$("mhz").textContent=f(c.mhz,0," MHz");
 $("cores").innerHTML=(c.cores||[]).map(v=>`<i title="${v}%"><b style="height:${v}%"></b></i>`).join("");
 $("mem").textContent=f(mem.used_gib,1)+" / "+f(mem.total_gib,0)+" GiB";bar($("membar"),100*mem.used_gib/mem.total_gib,80,92);
 $("cached").textContent=f(mem.cached_gib,1," GiB");
 const ir=mem.models_in_ram||{};$("inram").innerHTML=Object.keys(ir).length?Object.entries(ir).map(([k,v])=>`<span class="pill ${v.pct>=90?"on":v.pct>=10?"load":"off"}" title="${v.gib} GiB of files">${k} ${v.pct}%</span>`).join(""):'<span class="off">n/a (needs fincore)</span>';
 const lg=(m.log||[]).slice().reverse();
 $("log").innerHTML=lg.length?lg.map(x=>{const cls=x.result.startsWith("cut")?"cut":x.result==="done?"?"maybe":"";const cp=x.ctx_total?Math.round(100*x.ctx_used/x.ctx_total)+"%":"-";
  return `<tr><td>${new Date(x.end*1000).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})}</td><td>${x.model}</td><td>${x.prompt}</td><td>${x.cached||0}</td><td>${x.written}</td><td title="${x.prompt-(x.cached||0)} tokens read">${(x.prompt-(x.cached||0))<100?"-":f(x.read_tps,0)}</td><td>${f(x.write_tps,1)}</td><td>${x.secs==null?"-":x.secs+" s"}</td><td>${cp}</td><td>${x.wh==null?"-":f(x.wh,1," Wh")}</td><td class="${cls}">${x.result}</td></tr>`}).join(""):'<tr><td colspan="11" class="off">No requests yet.</td></tr>';
 $("fan").textContent=f(fn.rpm,0)+" / "+f(fn.floor_rpm,0)+" / "+f(fn.max_rpm,0)+" RPM";bar($("fanbar"),100*fn.rpm/(fn.max_rpm||1900),75,95);
 $("gpus").innerHTML=(s.gpus||[]).map((g,i)=>`<div class="row"><span>GPU ${i}${g.display?" (monitor)":""}</span><span>${f(g.temp_c,0," C")}</span></div>
   <div class="row"><span>VRAM</span><span>${g.vram_used_mib} / ${g.vram_total_mib} MiB</span></div>
   <div class="bar${g.vram_used_mib/g.vram_total_mib>.9?" hot":""}"><i style="width:${100*g.vram_used_mib/g.vram_total_mib}%"></i></div>
   <div class="row"><span>Busy / clock</span><span>${g.busy_pct==null?"n/a":f(g.busy_pct,0,"%")} / ${f(g.sclk_mhz,0," MHz")}</span></div>`).join('<div style="height:6px"></div>');
 $("svcs").innerHTML=Object.entries(s.services||{}).map(([k,v])=>pill(k,v)).join("");
 $("tiers").innerHTML=Object.entries(m.states||{}).map(([k,v])=>pill(k,v)).join("");
 const fr=s.freshness||{},lim={sensors:10,request_log:90,model_server:10},nm={sensors:"sensors",request_log:"request log",model_server:"model server"};
 $("fresh").innerHTML="Data age: "+Object.keys(nm).map(k=>{const a=fr[k];return a==null?`${nm[k]} n/a`:`<span class="${a>lim[k]?"stale":""}">${nm[k]} ${a<60?Math.round(a)+" s":Math.round(a/60)+" min"}</span>`}).join(" · ");
 $("sens").textContent=s.sensors_ok?(s.radeontop?"":"GPU busy % needs radeontop."):"Sensor helper data missing or stale: check trashcan-sensord.";
}
function chart(svg,pts,series,ymax,rmax){
 const W=svg.clientWidth||600,H=150,pad=28,rp=rmax?38:6,n=pts.length;svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
 if(n<2){svg.innerHTML=`<text x="${W/2}" y="${H/2}" fill="#8d99a8" text-anchor="middle">collecting history...</text>`;return}
 let max=ymax||0;if(!ymax){for(const s of series)if(!s.right)for(const p of pts){const v=s.get(p);if(v!=null&&v>max)max=v}max=Math.ceil((max*1.1||1)/10)*10}
 const t0=pts[0].t,t1=pts[n-1].t,x=t=>pad+(W-pad-rp)*(t-t0)/Math.max(1,t1-t0),y=v=>H-18-(H-26)*v/max,yr=v=>H-18-(H-26)*v/rmax;
 let g="";for(let i=0;i<=4;i++){const v=max*i/4,yy=y(v);g+=`<line x1="${pad}" x2="${W-rp}" y1="${yy}" y2="${yy}" stroke="#232c38"/><text x="${pad-4}" y="${yy+4}" fill="#8d99a8" font-size="10" text-anchor="end">${Math.round(v)}</text>`;
  if(rmax)g+=`<text x="${W-rp+4}" y="${yy+4}" fill="#3ad1b8" font-size="10">${Math.round(rmax*i/4)}</text>`}
 const lab=t=>new Date(t*1000).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"});
 g+=`<text x="${pad}" y="${H-3}" fill="#8d99a8" font-size="10">${lab(t0)}</text><text x="${W-rp}" y="${H-3}" fill="#8d99a8" font-size="10" text-anchor="end">${lab(t1)}</text>`;
 for(const s of series){const yy=s.right?yr:y;let d="",pen=false;for(const p of pts){const v=s.get(p);if(v==null){pen=false;continue}d+=(pen?"L":"M")+x(p.t).toFixed(1)+" "+yy(v).toFixed(1);pen=true}
  g+=`<path d="${d}" fill="none" stroke="${s.color}" stroke-width="1.6" stroke-linejoin="round"/>`}
 svg.innerHTML=g}
async function summary(){
 try{const r=await fetch("api/summary?days=7");if(!r.ok){$("sumnote").textContent="Request history not available.";return}
  const d=await r.json();
  $("sum").innerHTML=d.models.length?d.models.map(x=>`<tr><td>${x.model}</td><td>${x.requests}</td><td>${x.written}</td><td>${f(x.median_write_tps,1)}</td><td>${f(x.wh,0," Wh")}</td><td>${f(x.wh_per_1k,2)}</td><td>${x.cut_off}</td></tr>`).join(""):'<tr><td colspan="7" class="off">No requests in the last 7 days.</td></tr>';
  $("sumnote").textContent=`Stored: ${d.stored} requests`+(d.since?` since ${new Date(d.since*1000).toLocaleDateString()}`:"")+", kept 90 days. Energy totals count only requests with power samples.";
 }catch(e){}}
let B=[],base=null;
async function bench(){
 try{const d=await (await fetch("api/bench")).json();B=d.results||[];
  if(!d.available){$("bnote").textContent="No results file yet: see docs/08-operations.md 8.8";return}
  const cnt={};B.forEach(r=>cnt[r.test]=(cnt[r.test]||0)+1);const tests=Object.keys(cnt).sort((a,b)=>cnt[b]-cnt[a]);
  const cur=$("btest").value;$("btest").innerHTML=tests.map(t=>`<option>${t}</option>`).join("");if(tests.includes(cur))$("btest").value=cur;else if(B.length)$("btest").value=B.reduce((x,y)=>y.time>=x.time?y:x).test;
  tiers();benchTable();}catch(e){}}
function tiers(){const t=$("btest").value,cur=$("btier").value;const ts=[...new Set(B.filter(r=>r.test===t).map(r=>r.tier))].sort();
 $("btier").innerHTML='<option value="">all</option>'+ts.map(x=>`<option>${x}</option>`).join("");if(ts.includes(cur))$("btier").value=cur}
function diff(a,b){if(!a||!b||!Object.keys(a).length||!Object.keys(b).length)return"settings not recorded";
 const out=[];for(const k of [...new Set([...Object.keys(a),...Object.keys(b)])].sort())if(a[k]!==b[k])out.push(`${k} ${a[k]??"-"} → ${b[k]??"-"}`);return out.join(", ")||"same settings"}
function notes(r){const e=r.extra||{};if(r.kind==="pipeline")return `${e.verified}/${e.items} items verified, ${e.wrong_speaker} wrong speaker, ${e.tokens_written} tokens written`+(e.extract_secs?`; extract ${e.extract_secs} s, narrative ${e.narrative_secs} s`:"")+(e.input_words?`; ${e.input_words} words, ${e.parts} parts`:"")+(e.group?`; group ${e.group}`:"");
 if(e.drafted)return `MTP ${Math.round(100*e.accepted/e.drafted)}% accepted`;if(e.prompt_tokens)return `${e.prompt_tokens} tokens in ${e.prompt_secs} s`;return ""}
const hasSet=r=>r.settings&&Object.keys(r.settings).length>0;
function failed(r){const e=r.extra||{};if(r.unit!=="s"&&r.unit!=="tok/s")return "no speed ratio for this unit";if(!(r.value>0))return "no value";
 if(r.kind==="pipeline"&&(!e.items||!e.verified))return "no items verified";if(e.truncated)return "cut off";return ""}
function mismatch(b,r){const eb=b.extra||{},er=r.extra||{},w=[];
 const off=(x,y)=>x&&y&&Math.abs(x-y)/Math.max(x,y)>0.1;
 if(b.build&&r.build&&b.build!==r.build)w.push("llama.cpp build");if(b.kernel&&r.kernel&&b.kernel!==r.kernel)w.push("kernel");
 if(off(eb.prompt_tokens,er.prompt_tokens))w.push("prompt length");
 if(eb.input_id&&er.input_id&&eb.input_id!==er.input_id)w.push("different meeting");else if(off(eb.input_words,er.input_words))w.push("input length");
 {const cb=(b.settings||{}).cache_prompt,cr=(r.settings||{}).cache_prompt;if(cb&&cr&&cb!==cr)w.push("prompt cache")}
 if(!hasSet(b)||!hasSet(r))w.push("settings not recorded");return w}
function benchTable(){const t=$("btest").value,tier=$("btier").value;
 const rows=B.map((r,i)=>({...r,i})).filter(r=>r.test===t&&(!tier||r.tier===tier)).sort((a,b)=>b.time-a.time||b.i-a.i);
 if(!rows.length){$("bench").innerHTML='<tr><td colspan="7" class="off">No results for this test.</td></tr>';return}
 // Default base: the oldest usable row of the newest model that has its settings recorded.
 // Rows imported from benchmarks.md have none, so for them you pick the base yourself.
 let b=rows.find(r=>r.i===base);
 if(!b){b=rows.filter(r=>r.tier===rows[0].tier&&hasSet(r)&&!failed(r)).pop();base=b?b.i:null}
 $("bnote").textContent=b?"":"Pick a base row: these results have no recorded settings.";
 $("bench").innerHTML=rows.map(r=>{const isb=b&&r.i===b.i,radio=`<input type="radio" name="base" ${isb?"checked":""} onclick="base=${r.i};benchTable()">`;
  const date=`${r.date}${r.source&&r.source.startsWith("imported")?' <span class="off" title="imported from benchmarks.md">md</span>':""}`;
  let speed="",cls="",chg="";
  if(isb)speed="base";else if(!b)speed="";else{const bad=failed(r)||failed(b);
   if(bad)speed=`<span class="off" title="${bad}">-</span>`;else{
    const sp=r.unit==="s"?b.value/r.value:r.value/b.value,less=Math.round(100*(1-1/sp));
    cls=sp>1.02?"up":sp<0.98?"down":"";
    speed=`${sp.toFixed(2)}x · ${less>=0?less+"% less time":(-less)+"% more time"}${r.unit==="s"?` (${Math.round(r.value-b.value)>0?"+":""}${Math.round(r.value-b.value)} s)`:""}`}
   const w=mismatch(b,r);chg=(w.length?`<span class="stale">differs: ${w.join(", ")}</span>${hasSet(b)&&hasSet(r)?"; ":""}`:"")+(hasSet(b)&&hasSet(r)?diff(b.settings,r.settings):"")}
  if(failed(r))chg=`<span class="stale">${failed(r)}</span>`+(chg?"; "+chg:"");
  return `<tr><td>${radio}</td><td>${date}</td><td>${r.tier}</td><td>${r.value} ${r.unit}</td><td class="${cls}">${speed}</td><td>${chg}</td><td>${notes(r)}</td></tr>`}).join("")}
$("btest").onchange=()=>{base=null;tiers();benchTable()};$("btier").onchange=()=>{base=null;benchTable()};
async function hist(){
 try{const pts=await (await fetch("api/history?minutes="+minutes)).json();
  chart($("c_power"),pts,[{get:p=>p.sys_w,color:"#3ad1b8"},{get:p=>p.gpu_w,color:"#f2a541"},{get:p=>p.cpu_w,color:"#6aa8ff"}]);
  chart($("c_temp"),pts,[{get:p=>p.cpu_c,color:"#f2a541"},{get:p=>p.gpu_c,color:"#ff6b6b"},{get:p=>p.fan,color:"#3ad1b8",right:true}],100,2000);
  chart($("c_tps"),pts,[{get:p=>p.gen_tps,color:"#3ad1b8"}]);
  chart($("c_load"),pts,[{get:p=>p.cpu_pct,color:"#6aa8ff"},{get:p=>p.gpu_pct,color:"#f2a541"}],100);
 }catch(e){}}
document.querySelectorAll(".range button").forEach(b=>b.onclick=()=>{document.querySelectorAll(".range button").forEach(x=>x.classList.remove("sel"));b.classList.add("sel");minutes=+b.dataset.m;hist()});
tick();hist();summary();bench();setInterval(tick,2000);setInterval(hist,15000);setInterval(summary,60000);setInterval(bench,60000);window.onresize=hist;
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
            if path == "/api/bench":
                return self.send(200, json.dumps(col.bench.get()), "application/json")
            if path in ("/api/requests", "/api/summary"):
                q = dict(kv.partition("=")[::2] for kv in query.split("&") if kv)
                days = max(1, min(storage.KEEP_DAYS, int(q["days"]))) if q.get("days", "").isdigit() else 7
                if not col.store:
                    return self.send(503, json.dumps({"error": "request history not available"}), "application/json")
                if path == "/api/summary":
                    return self.send(200, json.dumps(col.store.summary(days)), "application/json")
                model = q.get("model") if (q.get("model") or "").replace("-", "").isalnum() else None
                return self.send(200, json.dumps(col.store.query(days, model)), "application/json")
            return self.send(404, "not found", "text/plain")
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8090")))
    ap.add_argument("--bind", default=os.environ.get("BIND", "0.0.0.0"))
    ap.add_argument("--demo", action="store_true", help="serve synthetic data (for testing)")
    args = ap.parse_args()

    col = Collector(demo=args.demo)
    demo_bench = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "benchmarks.jsonl")
    col.bench = Bench(demo_bench if args.demo and "BENCH_JSONL" not in os.environ else BENCH_JSONL)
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
