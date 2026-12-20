#!/usr/bin/env python3
"""Helper steps for the meeting mode of scripts/notes-pipeline.sh (option A).

  split    cleaned.txt DIR [--words N]     -> DIR/part-01.txt ... (header lines repeated, 1 line overlap)
  collect  DIR/part-*-items.md -o items.md -> one table of extracted items, with part numbers
  annotate items.md check.json -o checked.md
                                          -> same table plus a Check column:
                                             VERIFIED, NEEDS REVIEW (reason) or NO EVIDENCE
  facts    cleaned.txt                     -> title, date, length and speaker roles with turn counts

Why parts: a 30-minute transcript plus thinking plus tagged notes did not fit one
model call (docs/10-notes-pipeline.md). Each part is small enough that the model
can tag every item, and the final notes are written only from checked items.
"""
import argparse
import glob
import json
import os
import re
import sys

TURN = re.compile(r"^\[(?P<t>[^\]]+)\]\s+(?P<who>[^:]+?):\s")


def read_lines(p):
    return [l.rstrip("\n") for l in open(p, encoding="utf-8", errors="replace")]


def split(a):
    lines = read_lines(a.cleaned)
    header = [l for l in lines if l.startswith("# ")]
    turns = [l for l in lines if TURN.match(l)]
    parts, cur, n = [], [], 0
    for l in turns:
        w = len(l.split())
        if cur and n + w > a.words:
            parts.append(cur)
            cur, n = [cur[-1]], len(cur[-1].split())   # 1 line overlap keeps context
        cur.append(l)
        n += w
    if cur:
        parts.append(cur)
    os.makedirs(a.dir, exist_ok=True)
    for i, p in enumerate(parts, 1):
        first, last = TURN.match(p[0]).group("t"), TURN.match(p[-1]).group("t")
        with open(os.path.join(a.dir, f"part-{i:02d}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(header + [f"# Part {i} of {len(parts)}, {first} to {last}"] + p) + "\n")
    print(len(parts))


def collect(a):
    rows = []
    for path in sorted(a.files):
        part = re.search(r"part-(\d+)", path)
        for l in read_lines(path):
            s = l.strip()
            if not s.startswith("|") or re.match(r"^\|\s*[-:| ]+\|?\s*$", s):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells and cells[0].lower() in ("type", "#"):
                continue
            if len(cells) < 5:
                continue
            rows.append([part.group(1) if part else "?"] + cells[:5])
    with open(a.output, "w", encoding="utf-8") as f:
        f.write("| Part | Type | Item | Owner | Due | Evidence |\n|---|---|---|---|---|---|\n")
        for r in rows:
            f.write("| " + " | ".join(r) + " |\n")
    print(len(rows))


def annotate(a):
    results = json.load(open(a.check, encoding="utf-8"))
    by_line = {}
    for r in results:
        by_line.setdefault(r["line"], []).append(r)
    out, counts = [], {}
    for n, l in enumerate(read_lines(a.items), 1):
        if n == 1:
            out.append(l.rstrip() + " Check |")
            continue
        if n == 2:
            out.append(l.rstrip() + "---|")
            continue
        rs = by_line.get(n, [])
        bad = [r for r in rs if r["status"] in ("WRONG SPEAKER", "NOT FOUND")]
        if not rs:
            status = "NO EVIDENCE"
        elif bad:
            why = "; ".join(
                f"quote by {r['found'].split(' @ ')[0]}, not {r['cited']}" if r["status"] == "WRONG SPEAKER"
                else f"quote not in transcript ({r['quote'][:40]})" for r in bad)
            status = f"NEEDS REVIEW: {why}"
        elif all(r["status"] == "TOO SHORT" for r in rs):
            status = "NEEDS REVIEW: quote too short to check"
        else:
            status = "VERIFIED"
        key = status.split(":")[0]
        counts[key] = counts.get(key, 0) + 1
        out.append(l.rstrip() + f" {status} |")
    open(a.output, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(" ".join(f"{k}={v}" for k, v in sorted(counts.items())))


def facts(a):
    lines = read_lines(a.cleaned)
    header = [l[2:] for l in lines if l.startswith("# ")]
    count = {}
    for l in lines:
        m = TURN.match(l)
        if m:
            count[m.group("who")] = count.get(m.group("who"), 0) + 1
    print("Meeting facts (from the transcript, not from a model):")
    for h in header:
        print(f"- {h}")
    print("- Speakers by number of turns: " + "; ".join(f"{w} ({c})" for w, c in sorted(count.items(), key=lambda x: -x[1])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("split"); p.add_argument("cleaned"); p.add_argument("dir"); p.add_argument("--words", type=int, default=1100); p.set_defaults(f=split)
    p = sub.add_parser("collect"); p.add_argument("files", nargs="+"); p.add_argument("-o", "--output", required=True); p.set_defaults(f=collect)
    p = sub.add_parser("annotate"); p.add_argument("items"); p.add_argument("check"); p.add_argument("-o", "--output", required=True); p.set_defaults(f=annotate)
    p = sub.add_parser("facts"); p.add_argument("cleaned"); p.set_defaults(f=facts)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
