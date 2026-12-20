#!/usr/bin/env python3
"""Check that every evidence quote in a set of notes was said by the cited speaker.

Step C of the attribution pipeline (docs/10-notes-pipeline.md). No AI involved:
plain text matching against the cleaned input from clean_input.py.

The notes must cite evidence in this form (one or more per line):
  [Evidence: Vendor Lead @ 12:13 "exact words from that line"]
  [Evidence: Network Engineer @ MSG 4 "exact words from that message"]

Usage: check_attribution.py <cleaned_input.txt> <notes.md> [-o report.md]
Exit code: 0 if every quote checks out, 1 if any is WRONG SPEAKER or NOT FOUND.
"""
import argparse
import re
import sys
from difflib import SequenceMatcher

LINE = re.compile(r"^\[(?P<loc>[^\]|]+?)(?:\s*\|[^\]]*)?\]\s+(?P<who>[^:]+?):\s(?P<text>.*)$")
# Tolerates the variants models write: "@ [0:08]" and a "]" closed before the quote.
EVID = re.compile(
    r"Evidence:\s*(?P<who>[^@\]\n]+?)\s*@\s*\[?\s*(?P<loc>\d{1,2}:\d{2}(?::\d{2})?|MSG\s*\d+)\s*\]?\s*\]?\s*[,:]?\s*"
    r"[\"\u201c](?P<quote>[^\"\u201d]+)[\"\u201d]",
    re.IGNORECASE,
)
MIN_WORDS = 4          # shorter quotes match too many places to prove anything
CLOSE = 0.85           # similarity for a near-exact quote (small typos, dropped words)


def norm(s):
    return " ".join(re.findall(r"[a-z0-9']+", s.lower()))


def role(s):
    """'Facilitator (Agency Business Lead)' -> 'facilitator'; 'the Vendor Lead' -> 'vendor lead'."""
    s = re.sub(r"\(.*?\)", "", s.lower())
    s = re.sub(r"^(the|an?)\s+", "", s.strip())
    return norm(s)


def same_role(cited, actual):
    c, a = role(cited), role(actual)
    return bool(c) and (c == a or c in a or a in c)


def seconds(loc):
    if loc.upper().startswith("MSG"):
        return None
    p = [int(x) for x in loc.split(":")]
    return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]


def best_window(q, text):
    """Best similarity of quote q against any same-length word window of text."""
    qw, tw = q.split(), text.split()
    n = len(qw)
    if not tw:
        return 0.0
    best = 0.0
    for i in range(max(1, len(tw) - n + 1)):
        r = SequenceMatcher(None, q, " ".join(tw[i:i + n])).ratio()
        if r > best:
            best = r
    return best


def load_turns(path):
    turns = []
    for raw in open(path, encoding="utf-8", errors="replace"):
        m = LINE.match(raw.strip())
        if m:
            turns.append({"loc": m.group("loc").strip(), "who": m.group("who").strip(),
                          "text": m.group("text"), "n": norm(m.group("text"))})
    if not turns:
        sys.exit(f"No cleaned lines in {path}. Run clean_input.py first.")
    return turns


def check(turns, cited_who, cited_loc, quote):
    q = norm(quote)
    if len(q.split()) < MIN_WORDS:
        return "TOO SHORT", "", ""
    hits = [t for t in turns if q in t["n"]]
    how = "exact"
    if not hits:
        scored = sorted(((best_window(q, t["n"]), t) for t in turns), key=lambda x: -x[0])
        if scored and scored[0][0] >= CLOSE:
            top = scored[0][0]
            hits = [t for s, t in scored if s >= top - 0.02]
            how = f"close {top:.2f}"
    if not hits:
        return "NOT FOUND", "", ""
    speakers = sorted({t["who"] for t in hits})
    locs = ", ".join(t["loc"] for t in hits[:3])
    if any(same_role(cited_who, s) for s in speakers):
        note = how
        cs = seconds(cited_loc)
        if cs is not None:
            near = min(abs(cs - (seconds(t["loc"]) or cs)) for t in hits if same_role(cited_who, t["who"]))
            if near > 90:
                note += f"; cited time is {near // 60} min off"
        elif not any(t["loc"].upper().replace(" ", "") == cited_loc.upper().replace(" ", "")
                     for t in hits if same_role(cited_who, t["who"])):
            note += "; message number differs"
        return "OK", f"{' / '.join(speakers)} @ {locs}", note
    return "WRONG SPEAKER", f"{' / '.join(speakers)} @ {locs}", how


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cleaned")
    ap.add_argument("notes")
    ap.add_argument("-o", "--output")
    ap.add_argument("--json", help="also write per-quote results as JSON to this file")
    a = ap.parse_args()
    turns = load_turns(a.cleaned)

    rows, counts = [], {}
    for ln, line in enumerate(open(a.notes, encoding="utf-8", errors="replace"), 1):
        for m in EVID.finditer(line):
            status, actual, note = check(turns, m.group("who"), m.group("loc"), m.group("quote"))
            counts[status] = counts.get(status, 0) + 1
            rows.append((status, ln, m.group("who").strip(), m.group("loc"), m.group("quote").strip(), actual, note))

    if a.json:
        import json
        json.dump([{"status": r[0], "line": r[1], "cited": r[2], "at": r[3], "quote": r[4],
                    "found": r[5], "detail": r[6]} for r in rows], open(a.json, "w", encoding="utf-8"), indent=1)

    order = {"WRONG SPEAKER": 0, "NOT FOUND": 1, "TOO SHORT": 2, "OK": 3}
    rows.sort(key=lambda r: (order[r[0]], r[1]))
    total = len(rows)
    out = [f"# Attribution check: {total} evidence quotes",
           "",
           "| Result | Count |", "|---|---|"]
    for k in ("OK", "WRONG SPEAKER", "NOT FOUND", "TOO SHORT"):
        out.append(f"| {k} | {counts.get(k, 0)} |")
    if total == 0:
        out += ["", "No evidence tags found. The notes did not follow the evidence rule, so nothing could be checked."]
    out += ["", "| Result | Notes line | Cited speaker | Cited at | Quote | Found (speaker @ where) | Detail |",
            "|---|---|---|---|---|---|---|"]
    for s, ln, who, loc, q, actual, note in rows:
        q = (q[:70] + "...") if len(q) > 73 else q
        out.append(f"| {s} | {ln} | {who} | {loc} | {q} | {actual or '-'} | {note or '-'} |")
    text = "\n".join(out) + "\n"
    if a.output:
        open(a.output, "w", encoding="utf-8").write(text)
    sys.stdout.write(text if not a.output else "\n".join(out[:8]) + "\n")
    bad = counts.get("WRONG SPEAKER", 0) + counts.get("NOT FOUND", 0)
    sys.exit(1 if bad or total == 0 else 0)


if __name__ == "__main__":
    main()
