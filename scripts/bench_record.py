#!/usr/bin/env python3
"""Save benchmark results as data: one JSON line per result in docs/benchmarks.jsonl.

Phase 12.2. docs/benchmarks.md stays the readable record; this file is what the
dashboard compares. Numbers and settings only, no prompts or answers.

  bench_record.py llama-bench --settings "ngl 99, split layer, ..." < llama-bench markdown table
  bench_record.py server --kind ttft|write --tier T [--context short|long] < server JSON response
  bench_record.py pipeline --mode meeting --tier T --secs N --tokens N --items N --verified N
                           --review N --quotes N --ok N --wrong N --notfound N --settings "k=v ..."
  bench_record.py import-md docs/benchmarks.md     (one-time import of older results)
  bench_record.py sync                             (copy the file for the dashboard)
  bench_record.py stats --group NAME               (median and range of a labelled set of runs)

The dashboard cannot read home folders (ProtectHome), so after every save the
file is also copied to /srv/trashcan-bench/benchmarks.jsonl, a folder owned by
the user that runs the benchmarks (created once, see docs/08-operations.md 8.8).
Run "sync" after a git pull that brought new results.

Each line: time, kind, test, tier, value, unit (tok/s, higher is better; s, lower
is better), settings (what was set for that run), build, kernel, source.
For server tests the settings are the preset as installed in /etc/trashcan/models.ini
at the time of the run, so a later preset change does not rewrite history.
"""
import argparse
import json
import os
import platform
import re
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "docs", "benchmarks.jsonl")
MODELS_INI = os.environ.get("MODELS_INI", "/etc/trashcan/models.ini")
SHARE = os.environ.get("BENCH_SHARE", "/srv/trashcan-bench")


def pinned():
    try:
        return open(os.path.join(REPO, "config", "llama", "PINNED")).readline().strip() or "unknown"
    except OSError:
        return "unknown"


def preset(tier):
    secs, cur = {}, None
    try:
        lines = open(MODELS_INI).read().splitlines()
    except OSError:
        return {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = secs.setdefault(line[1:-1], {})
        elif cur is not None and "=" in line:
            k, v = line.split("=", 1)
            cur[k.strip()] = v.strip()
    kv = {**secs.get("*", {}), **secs.get(tier, {})}
    if "model" in kv:
        kv["model"] = os.path.basename(kv["model"])
    return kv


def write(rows):
    with open(OUT, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    print(f"   saved {len(rows)} result(s) to docs/benchmarks.jsonl")
    sync()


def sync(quiet=True):
    """Copy the results file where the dashboard can read it."""
    if not os.path.isdir(SHARE) or not os.access(SHARE, os.W_OK):
        if not quiet:
            print(f"{SHARE} is missing or not writable; see docs/08-operations.md 8.8", file=sys.stderr)
        return False
    tmp = os.path.join(SHARE, ".benchmarks.jsonl.tmp")
    with open(OUT, "rb") as src, open(tmp, "wb") as dst:
        dst.write(src.read())
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(SHARE, "benchmarks.jsonl"))
    if not quiet:
        print(f"copied docs/benchmarks.jsonl to {SHARE}/")
    return True


UNKNOWN = object()


def base(kind, tier, t=None, build=UNKNOWN, kernel=UNKNOWN, source="bench.sh"):
    """A new result. Live runs record this machine's build and kernel; imported
    results pass what their heading says, and None when it says nothing, so an
    unknown value is never filled in from the computer doing the import."""
    t = t or time.time()
    return {"time": round(t), "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(t)), "kind": kind, "tier": tier,
            "build": pinned() if build is UNKNOWN else build,
            "kernel": platform.release() if kernel is UNKNOWN else kernel, "source": source}


def parse_settings(text):
    """'ngl 99, split layer, threads 12, fa 0, p 512, n 128 -ncmoe 99 -ub 512' -> dict."""
    out = {}
    for k, v in re.findall(r"-?\b(ngl|split|threads|fa|p|n|ncmoe|b|ub)\s+([\w.,]+)", text or ""):
        out[{"split": "split-mode", "b": "batch", "ub": "ubatch", "p": "prompt", "n": "gen"}.get(k, k)] = v.strip(",")
    return out


def md_rows(lines):
    """Markdown table lines -> list of {header: cell}."""
    head, rows = None, []
    for l in lines:
        s = l.strip()
        if not s.startswith("|"):
            if head and rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if re.match(r"^[-: |]+$", s):
            continue
        if head is None:
            head = [c.lower() for c in cells]
        else:
            rows.append(dict(zip(head, cells)))
    return rows


COLS = {"threads": "threads", "n_ubatch": "ubatch", "n_batch": "batch", "fa": "fa", "ngl": "ngl", "n_cpu_moe": "ncmoe", "sm": "split-mode"}


def bench_rows(rows, settings_text, tier, **kw):
    out = []
    for r in rows:
        tps = re.match(r"([\d.]+)", r.get("t/s", ""))
        test = r.get("test", "")
        if not tps or not test:
            continue
        st = parse_settings(settings_text)
        for c, k in COLS.items():
            if c in r:
                st[k] = r[c]
        st.pop("prompt", None) if test.startswith("tg") else st.pop("gen", None)
        rec = base("llama-bench", tier, **kw)
        rec.update(test=f"llama-bench {test}", value=float(tps.group(1)), unit="tok/s", settings=st)
        out.append(rec)
    return out


def cmd_llama_bench(a):
    write(bench_rows(md_rows(sys.stdin.read().splitlines()), a.settings, a.tier))


def cmd_server(a):
    try:
        t = json.load(sys.stdin).get("timings") or {}
    except ValueError:
        return
    if not t:
        return
    rec = base("server", a.tier)
    rec["settings"] = preset(a.tier)
    if a.kind == "ttft":
        rec.update(test="read 4k prompt", value=round(t.get("prompt_per_second", 0), 1), unit="tok/s",
                   extra={"prompt_tokens": t.get("prompt_n"), "prompt_secs": round(t.get("prompt_ms", 0) / 1000, 1)})
    else:
        dn, da = t.get("draft_n") or 0, t.get("draft_n_accepted") or 0
        rec.update(test=f"write, {a.context} prompt", value=round(t.get("predicted_per_second", 0), 1), unit="tok/s",
                   extra={"written": t.get("predicted_n"), "drafted": dn, "accepted": da,
                          "acceptance": round(100 * da / dn) if dn else None})
    write([rec])


def cmd_pipeline(a):
    rec = base("pipeline", a.tier)
    rec.update(test=f"notes pipeline, {a.mode}", value=a.secs, unit="s",
               settings=dict(kv.split("=", 1) for kv in a.settings.split() if "=" in kv),
               extra={"tokens_written": a.tokens, "items": a.items, "verified": a.verified, "review": a.review,
                      "quotes": a.quotes, "ok": a.ok, "wrong_speaker": a.wrong, "not_found": a.notfound,
                      "run_id": a.run_id or None, "group": a.group or None, "input_id": a.input_id or None,
                      "input_words": a.words or None, "parts": a.parts or None, "extract_secs": a.extract_secs,
                      "narrative_secs": a.narrative_secs, "truncated": a.truncated})
    write([rec])


def cmd_import_md(a):
    lines = open(a.file, encoding="utf-8").read().splitlines()
    out = []
    for i, l in enumerate(lines):
        m = re.match(r"^### (llama-bench (\S+)|Time to first token|Writing speed): (\d{4}-\d\d-\d\d \d\d:\d\d), llama\.cpp (\S+), kernel (\S+)", l)
        n = re.match(r"^### Notes pipeline with attribution check \((\d{4}-\d\d-\d\d \d\d:\d\d)\)", l)
        if not m and not n:
            continue
        stamp = (m.group(3) if m else n.group(1))
        t = time.mktime(time.strptime(stamp, "%Y-%m-%d %H:%M"))
        kw = {"t": t, "build": m.group(4) if m else None, "kernel": m.group(5) if m else None, "source": "imported from benchmarks.md"}
        settings = next((x[len("Settings: "):] for x in lines[i + 1:i + 4] if x.startswith("Settings: ")), "")
        rows = md_rows(lines[i + 1:i + 60])
        if m and m.group(2):
            out += bench_rows(rows, settings, m.group(2), **kw)
        elif m and m.group(1) == "Time to first token":
            for r in rows:
                try:
                    rec = base("server", r["tier"], **kw)
                    rec.update(test="read 4k prompt", value=float(r["prompt tok/s"]), unit="tok/s", settings={},
                               extra={"prompt_tokens": int(r["prompt tokens"]), "prompt_secs": float(r["prompt time (s)"])})
                    out.append(rec)
                except (KeyError, ValueError):
                    pass
        elif m:
            for r in rows:
                try:
                    rec = base("server", r["tier"], **kw)
                    rec.update(test=f"write, {r['context']} prompt", value=float(r["writing tok/s"]), unit="tok/s", settings={},
                               extra={"written": int(r["tokens written"]), "drafted": int(r.get("drafted") or 0),
                                      "accepted": int(r.get("accepted") or 0)})
                    out.append(rec)
                except (KeyError, ValueError):
                    pass
        else:
            for r in rows:
                if r.get("mode") != "meeting" or "items verified" not in r:
                    continue
                try:
                    rec = base("pipeline", r["tier"], **kw)
                    rec.update(test="notes pipeline, meeting", value=float(r["seconds"]), unit="s", settings={},
                               extra={"tokens_written": int(r["tokens written"]), "items": int(r["items extracted"]),
                                      "verified": int(r["items verified"]), "quotes": int(r["quotes in final text"]),
                                      "ok": int(r["ok"]), "wrong_speaker": int(r["wrong speaker"]), "not_found": int(r["not found"])})
                    out.append(rec)
                except (KeyError, ValueError):
                    pass
    if os.path.exists(OUT) and not a.force:
        sys.exit("docs/benchmarks.jsonl exists; use --force to append the import anyway")
    write(out)


def cmd_overhead(a):
    out = []
    for name, v in (("read", a.read), ("write", a.write)):
        rec = base("overhead", a.tier)
        rec.update(test=f"monitoring overhead, {name}", value=round(v, 2), unit="% slower", settings={},
                   extra={"pairs": a.pairs})
        out.append(rec)
    write(out)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2) if n else None


def cmd_stats(a):
    rows = []
    for line in open(OUT, encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if (r.get("extra") or {}).get("group") == a.group:
            rows.append(r)
    if not rows:
        sys.exit(f"No results with group {a.group!r} in docs/benchmarks.jsonl")
    for test in sorted({r["test"] for r in rows}):
        rs = [r for r in rows if r["test"] == test]
        vals = [r["value"] for r in rs]
        ex = [r.get("extra") or {} for r in rs]
        print(f"{test}, group {a.group}: {len(rs)} runs, inputs {sorted({e.get('input_id') for e in ex if e.get('input_id')})}")
        print(f"  {rs[0]['unit']}: median {median(vals)}, range {min(vals)} to {max(vals)}  ({', '.join(str(v) for v in vals)})")
        for k in ("extract_secs", "narrative_secs", "tokens_written"):
            v = [e[k] for e in ex if isinstance(e.get(k), (int, float))]
            if v:
                print(f"  {k}: median {median(v)}, range {min(v)} to {max(v)}")
        if rs[0]["kind"] == "pipeline":
            print(f"  items verified {sum(e.get('verified', 0) for e in ex)} of {sum(e.get('items', 0) for e in ex)}, "
                  f"wrong speaker {sum(e.get('wrong_speaker', 0) for e in ex)}, not found {sum(e.get('not_found', 0) for e in ex)}, "
                  f"cut off {sum(e.get('truncated', 0) or 0 for e in ex)}")
            if a.target:
                m = median(vals)
                print(f"  target {a.target:g} s: {'met' if m <= a.target else 'not met'} (median {m:g} s, {m - a.target:+g} s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("llama-bench"); p.add_argument("--tier", required=True); p.add_argument("--settings", default=""); p.set_defaults(f=cmd_llama_bench)
    p = sub.add_parser("server"); p.add_argument("--kind", choices=["ttft", "write"], required=True); p.add_argument("--tier", required=True)
    p.add_argument("--context", default="short"); p.set_defaults(f=cmd_server)
    p = sub.add_parser("pipeline"); p.add_argument("--mode", required=True); p.add_argument("--tier", required=True)
    for k in ("secs", "tokens", "items", "verified", "review", "quotes", "ok", "wrong", "notfound"):
        p.add_argument(f"--{k}", type=int, default=0)
    for k in ("run-id", "group", "input-id"):
        p.add_argument(f"--{k}", default="")
    for k in ("words", "parts", "extract-secs", "narrative-secs", "truncated"):
        p.add_argument(f"--{k}", type=int, default=0)
    p.add_argument("--settings", default=""); p.set_defaults(f=cmd_pipeline)
    p = sub.add_parser("overhead"); p.add_argument("--tier", required=True); p.add_argument("--read", type=float, required=True)
    p.add_argument("--write", type=float, required=True); p.add_argument("--pairs", type=int, default=0); p.set_defaults(f=cmd_overhead)
    p = sub.add_parser("stats"); p.add_argument("--group", required=True); p.add_argument("--target", type=float, default=0)
    p.set_defaults(f=cmd_stats)
    p = sub.add_parser("sync"); p.set_defaults(f=lambda a: sys.exit(0 if sync(quiet=False) else 1))
    p = sub.add_parser("import-md"); p.add_argument("file"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_import_md)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
