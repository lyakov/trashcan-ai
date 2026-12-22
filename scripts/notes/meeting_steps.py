#!/usr/bin/env python3
"""Helper steps for the meeting mode of scripts/notes-pipeline.sh (Phase 11.4).

  split    cleaned.txt DIR [--words N]  -> DIR/part-01.txt ... Every turn gets a
                                           line ID (L001 ...); 1 line overlap.
  facts    cleaned.txt                   -> title, date, length, speakers by turns
  collect  cleaned.txt DIR/part-*-items.md -o items.json
                                        -> one list of items, each checked:
                                           the phrase must be in the cited line.
                                           Prints the counts.
  narrative-input facts.txt items.json -o input.txt
                                        -> facts plus the verified items with IDs,
                                           the input for the narrative call
  assemble facts.txt items.json narrative.md -o notes.md
                                        -> the 10-section notes plus section 11:
                                           tables built here, narrative from the model

Why (docs/11-quality-next-performance-assessment.md, 11.4): run time is set by
tokens written. The model used to write the item tables twice (extract and
notes) with full quotes. Now it writes a line ID and a short phrase, the script
fills in speaker, time and evidence, and builds every table. The model writes
only the narrative sections.

The check: a phrase of 4 or more words must be in the cited line (or close,
similarity 0.85 or more). If it is in a line up to 3 lines away instead, the
line is corrected and noted. The speaker and time always come from the line
that contains the phrase, so an item can never be attributed to the wrong
speaker. What the check cannot prove: that the item sentence says what the
line means, or an owner the transcript never names.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_attribution import best_window, norm, CLOSE, MIN_WORDS  # noqa: E402

TURN = re.compile(r"^\[(?P<t>[^\]|]+?)(?:\s*\|[^\]]*)?\]\s+(?P<who>[^:]+?):\s(?P<text>.*)$")
LID = re.compile(r"\bL0*(\d+)\b", re.IGNORECASE)
NEAR = 3
TYPES = {"decision": "D", "action": "A", "risk": "R", "issue": "R", "question": "Q"}


def read_lines(p):
    return [l.rstrip("\n") for l in open(p, encoding="utf-8", errors="replace")]


def load(cleaned):
    lines = read_lines(cleaned)
    header = [l[2:] for l in lines if l.startswith("# ")]
    turns = []
    for l in lines:
        m = TURN.match(l)
        if m:
            turns.append({"id": len(turns) + 1, "t": m.group("t").strip(), "who": m.group("who").strip(),
                          "text": m.group("text"), "n": norm(m.group("text")), "raw": l})
    return header, turns


def lid(n):
    return f"L{n:03d}"


def split(a):
    header, turns = load(a.cleaned)
    parts, cur, n = [], [], 0
    for t in turns:
        w = len(t["raw"].split())
        if cur and n + w > a.words:
            parts.append(cur)
            cur, n = [cur[-1]], len(cur[-1]["raw"].split())   # 1 line overlap keeps context
        cur.append(t)
        n += w
    if cur:
        parts.append(cur)
    os.makedirs(a.dir, exist_ok=True)
    for i, p in enumerate(parts, 1):
        head = [f"# {h}" for h in header] + [f"# Part {i} of {len(parts)}, {p[0]['t']} to {p[-1]['t']}"]
        body = [f"{lid(t['id'])} {t['raw']}" for t in p]
        with open(os.path.join(a.dir, f"part-{i:02d}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(head + body) + "\n")
    print(len(parts))


def facts(a):
    header, turns = load(a.cleaned)
    count = {}
    for t in turns:
        count[t["who"]] = count.get(t["who"], 0) + 1
    print("Meeting facts (from the transcript, not from a model):")
    for h in header:
        print(f"- {h}")
    print(f"- Transcript lines: {len(turns)}")
    print("- Speakers by number of turns: " + "; ".join(f"{w} ({c})" for w, c in sorted(count.items(), key=lambda x: -x[1])))


def table_rows(path):
    for l in read_lines(path):
        s = l.strip()
        if not s.startswith("|") or re.match(r"^\|\s*[-:| ]+\|?\s*$", s):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not cells or cells[0].lower() in ("type", "#"):
            continue
        yield cells


def check_item(turns, line_cell, phrase):
    """Returns (status, turn or None, detail).

    Order matters (fixed 2026-12-21 after a wrong-speaker case): an exact match
    always wins over a near match. Before, a near match in the cited line was
    accepted even when the exact words were on the line before, said by someone
    else, so the evidence got the wrong speaker (the final check caught it).
      1. exact in the cited line
      2. exact in a line up to 3 away (line corrected)
      3. exact anywhere else: NEEDS REVIEW (wrong line, too far to correct)
      4. near match (similarity 0.85 or more) in the cited line, only when the
         words appear exactly nowhere, so a speech-to-text difference still passes
    """
    m = LID.search(line_cell or "")
    q = norm(phrase.strip('"\u201c\u201d '))
    if not m and not q:
        return "NO EVIDENCE", None, "no line ID or phrase"
    if len(q.split()) < MIN_WORDS:
        return "NEEDS REVIEW", None, "phrase too short to check"
    cited = int(m.group(1)) if m else None
    ok = cited is not None and 1 <= cited <= len(turns)
    if ok and q in turns[cited - 1]["n"]:
        return "VERIFIED", turns[cited - 1], "exact"
    if ok:
        near = [turns[c - 1] for d in range(1, NEAR + 1) for c in (cited - d, cited + d)
                if 1 <= c <= len(turns) and q in turns[c - 1]["n"]]
        if near:
            return "VERIFIED", near[0], f"exact; line corrected from {lid(cited)}"
    hits = [t for t in turns if q in t["n"]]
    if hits:
        where = ", ".join(lid(t["id"]) for t in hits[:3])
        return "NEEDS REVIEW", None, f"phrase is on {where}, not {lid(cited) if cited else 'the cited line'}"
    if ok:
        r = best_window(q, turns[cited - 1]["n"])
        if r >= CLOSE:
            return "VERIFIED", turns[cited - 1], f"close {r:.2f}"
    return "NEEDS REVIEW", None, "phrase not in transcript"


def collect(a):
    _, turns = load(a.cleaned)
    items = []
    for path in sorted(a.files):
        part = re.search(r"part-(\d+)", path)
        for cells in table_rows(path):
            if len(cells) < 8:
                cells += [""] * (8 - len(cells))
            typ, item, owner, due, sev, note, line_cell, phrase = cells[:8]
            key = TYPES.get(typ.lower().strip())
            if not key or not item:
                continue
            status, turn, detail = check_item(turns, line_cell, phrase)
            items.append({
                "part": part.group(1) if part else "?", "type": typ.strip().capitalize(), "key": key,
                "item": item, "owner": owner or "Not specified", "due": due or "none given",
                "severity": sev or "-", "note": note or "-", "line_cited": line_cell, "phrase": phrase.strip('"\u201c\u201d '),
                "status": status, "detail": detail,
                "line": lid(turn["id"]) if turn else "", "who": turn["who"] if turn else "", "at": turn["t"] if turn else "",
            })
    # Exact duplicates (same type and same sentence, often from the 1-line overlap) are dropped here.
    seen, kept, dropped = set(), [], 0
    for it in items:
        k = (it["key"], norm(it["item"]))
        if k in seen and it["status"] == "VERIFIED":
            dropped += 1
            continue
        seen.add(k)
        kept.append(it)
    counter = {}
    for it in kept:
        if it["status"] == "VERIFIED":
            counter[it["key"]] = counter.get(it["key"], 0) + 1
            it["id"] = f"{it['key']}{counter[it['key']]}"
        else:
            it["id"] = ""
    json.dump(kept, open(a.output, "w", encoding="utf-8"), indent=1)
    v = sum(1 for i in kept if i["status"] == "VERIFIED")
    r = sum(1 for i in kept if i["status"] == "NEEDS REVIEW")
    e = sum(1 for i in kept if i["status"] == "NO EVIDENCE")
    corrected = sum(1 for i in kept if "line corrected" in i["detail"])
    print(f"{len(kept) + dropped} {v} {r} {e} {dropped} {corrected}")


def cell(s):
    return str(s).replace("|", "/").replace("\n", " ").strip() or "-"


def narrative_input(a):
    items = [i for i in json.load(open(a.items, encoding="utf-8")) if i["status"] == "VERIFIED"]
    out = [open(a.facts, encoding="utf-8").read().rstrip(), "", "Checked items:", "",
           "| ID | Type | Item | Owner | Due | Severity | Note |", "|---|---|---|---|---|---|---|"]
    for i in items:
        out.append(f"| {i['id']} | {cell(i['type'])} | {cell(i['item'])} | {cell(i['owner'])} | {cell(i['due'])} | {cell(i['severity'])} | {cell(i['note'])} |")
    open(a.output, "w", encoding="utf-8").write("\n".join(out) + "\n")


def parse_narrative(text):
    head = {}
    for k in ("TYPE", "FACILITATOR", "DUPLICATES"):
        m = re.search(rf"^\s*\**{k}\**\s*:\s*(.+)$", text, re.MULTILINE | re.IGNORECASE)
        head[k] = m.group(1).strip() if m else ""
    sections, cur = {}, None
    for l in text.splitlines():
        m = re.match(r"^#{1,3}\s*(\d+)\.\s", l)
        if m:
            cur = int(m.group(1))
            sections[cur] = []
            continue
        if cur is not None:
            sections[cur].append(l)
    return head, {k: "\n".join(v).strip() for k, v in sections.items()}


def parse_duplicates(s, ids):
    drop = {}
    for group in re.split(r"[;\n]", s or ""):
        if "=" not in group:
            continue
        keep, rest = group.split("=", 1)
        keep = keep.strip().upper()
        if keep not in ids:
            continue
        for d in re.findall(r"[DARQ]\d+", rest.upper()):
            if d in ids and d != keep and d[0] == keep[0]:
                drop[d] = keep
    return drop


def evidence(i):
    return f'{i["line"]} [Evidence: {i["who"]} @ {i["at"]} "{i["phrase"]}"]'


def assemble(a):
    items = json.load(open(a.items, encoding="utf-8"))
    facts_lines = [l[2:] for l in read_lines(a.facts) if l.startswith("- ")]
    text = open(a.narrative, encoding="utf-8", errors="replace").read()
    head, sec = parse_narrative(text)
    ids = {i["id"] for i in items if i["id"]}
    drop = parse_duplicates(head["DUPLICATES"], ids)
    ok = [i for i in items if i["status"] == "VERIFIED" and i["id"] not in drop]
    bad = [i for i in items if i["status"] != "VERIFIED"]

    speakers = next((l.split(":", 1)[1].strip() for l in facts_lines if l.startswith("Speakers by number")), "Not specified")
    header = [l for l in facts_lines if not l.startswith(("Speakers by number", "Transcript lines"))]
    nlines = next((l.split(":", 1)[1].strip() for l in facts_lines if l.startswith("Transcript lines")), "?")
    missing = "Not produced by the model (see narrative.md in the run folder)."

    def s(n):
        return sec.get(n) or missing

    out = ["# PMO Meeting Notes", "",
           "Built by scripts/notes-pipeline.sh: tables from script-checked items, narrative by the model. "
           "Item IDs in the narrative point to the tables. Every Evidence tag was checked against the transcript.", "",
           "## 1. Meeting Metadata", "", "| Field | Value |", "|---|---|",
           f"| Meeting Title / Date / Length | {cell('; '.join(header) or 'Not specified in transcript')} |",
           f"| Meeting Type | {cell(head['TYPE'] or 'Not specified')} |",
           f"| Facilitator | {cell(head['FACILITATOR'] or 'Not specified in transcript')} |",
           f"| Attendees (roles, by turns) | {cell(speakers)} |",
           f"| Source | Transcript, {nlines} lines |", "",
           "## 2. Meeting Objective", "", s(2), "",
           "## 3. Executive Status Snapshot", "", s(3), "",
           "## 4. Key Discussion Summary", "", s(4), ""]

    def table(title, cols, rows):
        out.extend([title, ""])
        if not rows:
            out.extend(["None identified.", ""])
            return
        out.append("| " + " | ".join(cols) + " |")
        out.append("|" + "---|" * len(cols))
        out.extend("| " + " | ".join(cell(c) for c in r) + " |" for r in rows)
        out.append("")

    table("## 5. Decisions Log", ["#", "Decision", "Owner", "Rationale", "Evidence"],
          [[i["id"], i["item"], i["owner"], i["note"], evidence(i)] for i in ok if i["key"] == "D"])
    table("## 6. Action Items Register", ["#", "Action", "Owner", "Due Date", "Dependencies", "Evidence"],
          [[i["id"], i["item"], i["owner"], i["due"], i["note"], evidence(i)] for i in ok if i["key"] == "A"])
    out.extend(["## 7. Change Control Impact", "", s(7), ""])
    table("## 8. Risks and Issues Register", ["ID", "Description", "Risk or Issue", "Severity", "Owner", "Next Step", "Evidence"],
          [[i["id"], i["item"], i["type"], i["severity"], i["owner"], i["note"], evidence(i)] for i in ok if i["key"] == "R"])
    table("### Open questions", ["#", "Question", "Owner", "Evidence"],
          [[i["id"], i["item"], i["owner"], evidence(i)] for i in ok if i["key"] == "Q"])
    out.extend(["## 9. Governance and Escalations", "", s(9), "",
                "## 10. Portfolio Summary", "", s(10), ""])
    table("## 11. Needs review before distribution", ["Type", "Item", "Owner", "Cited line", "Phrase", "Check result"],
          [[i["type"], i["item"], i["owner"], i["line_cited"], i["phrase"], f"{i['status']}: {i['detail']}"] for i in bad])
    if drop:
        out.append("Merged as duplicates: " + "; ".join(f"{d} into {k}" for d, k in sorted(drop.items())) + ".")
        out.append("")
    cited = {x for g in re.findall(r"\[([DARQ]\d+(?:\s*,\s*[DARQ]\d+)*)\]", text) for x in re.findall(r"[DARQ]\d+", g)}
    unknown = sorted(cited - ids)
    if unknown:
        out.append("Note: the narrative cites item IDs that do not exist: " + ", ".join(unknown) + ".")
        out.append("")
    open(a.output, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(f"{len(ok)} items in tables, {len(drop)} merged, {len(bad)} to review, "
          f"{len([k for k in (2, 3, 4, 7, 9, 10) if k not in sec])} narrative sections missing, {len(unknown)} unknown IDs cited")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("split"); p.add_argument("cleaned"); p.add_argument("dir"); p.add_argument("--words", type=int, default=1100); p.set_defaults(f=split)
    p = sub.add_parser("facts"); p.add_argument("cleaned"); p.set_defaults(f=facts)
    p = sub.add_parser("collect"); p.add_argument("cleaned"); p.add_argument("files", nargs="+"); p.add_argument("-o", "--output", required=True); p.set_defaults(f=collect)
    p = sub.add_parser("narrative-input"); p.add_argument("facts"); p.add_argument("items"); p.add_argument("-o", "--output", required=True); p.set_defaults(f=narrative_input)
    p = sub.add_parser("assemble"); p.add_argument("facts"); p.add_argument("items"); p.add_argument("narrative"); p.add_argument("-o", "--output", required=True); p.set_defaults(f=assemble)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
