#!/usr/bin/env python3
"""Clean a meeting transcript or an email thread so every line names its speaker.

Why: in Teams transcripts the speaker's name appears once, followed by many short
broken lines. Twenty lines later a model has lost track of who is talking. After
cleaning, every turn is one line that starts with the time and the speaker, so
the speaker sits right next to every sentence. This is step A of the attribution
pipeline (docs/10-notes-pipeline.md).

Usage:
  clean_input.py meeting <transcript.txt|.vtt> [-o out.txt]
  clean_input.py email   <thread.txt>          [-o out.txt]

Meeting output:  [12:13] Release Engineer: Yeah, we can test it.
Email output:    [MSG 3 | Wednesday, June 24, 2026 12:50 PM] Project Manager: Anything on ...
"""
import argparse
import re
import sys
from datetime import datetime

# Words that carry no content on their own. A turn made only of these (and at
# most 3 words) is dropped, unless it answers a question, because "Yes." after
# "Is it Tuesday?" matters.
FILLER = {
    "ok", "okay", "yeah", "yes", "yep", "mm-hmm", "mm", "hmm", "um", "umm", "uh",
    "right", "great", "oh", "noted", "so", "and", "but", "the", "sure", "good",
}

# Teams .docx/.txt export: a line with the speaker name and the time, e.g.
# "Vendor Lead 0:08" or "Vendor Lead 1:02:13".
TEAMS_HEADER = re.compile(r"^(?P<who>\S.*?)\s+(?P<t>\d{1,2}:\d{2}(?::\d{2})?)\s*$")
VTT_TIME = re.compile(r"^(?P<t>\d{2}:\d{2}:\d{2})\.\d{3}\s+-->")
VTT_VOICE = re.compile(r"<v\s+(?P<who>[^>]+)>(?P<text>.*?)(?:</v>|$)")


def words(s):
    return re.findall(r"[a-z0-9'-]+", s.lower())


def is_filler(text):
    w = words(text)
    return len(w) <= 3 and all(x in FILLER for x in w)


def short_time(t):
    """01:02:13 -> 1:02:13, 00:12:13 -> 12:13 (matches Teams style)."""
    parts = [int(p) for p in t.split(":")]
    if len(parts) == 3 and parts[0] == 0:
        parts = parts[1:]
    if len(parts) == 2:
        return f"{parts[0]}:{parts[1]:02d}"
    return f"{parts[0]}:{parts[1]:02d}:{parts[2]:02d}"


HEADER_LINES = []   # title, date and length lines before the first speaker


def parse_teams(lines):
    turns, who, t, buf = [], None, None, []
    for raw in lines:
        line = raw.strip()
        if not line or line == "[]":
            continue
        m = TEAMS_HEADER.match(line)
        if who is None and not (m and not re.search(r"[.?!,;]$", m.group("who"))):
            HEADER_LINES.append(line)
            continue
        # A header line is short and has no sentence punctuation before the time.
        if m and len(m.group("who")) <= 60 and not re.search(r"[.?!,;]$", m.group("who")):
            if who is not None:
                turns.append((t, who, " ".join(buf)))
            who, t, buf = m.group("who").strip(), m.group("t"), []
        elif who is not None:
            buf.append(line)
    if who is not None:
        turns.append((t, who, " ".join(buf)))
    return turns


def parse_vtt(lines):
    turns, t = [], None
    for raw in lines:
        line = raw.strip()
        m = VTT_TIME.match(line)
        if m:
            t = short_time(m.group("t"))
            continue
        v = VTT_VOICE.search(line)
        if v and t:
            who, text = v.group("who").strip(), v.group("text").strip()
            if turns and turns[-1][1] == who:      # same speaker continues
                turns[-1] = (turns[-1][0], who, turns[-1][2] + " " + text)
            else:
                turns.append((t, who, text))
    return turns


def clean_meeting(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    turns = parse_vtt(lines) if any(VTT_TIME.match(l.strip()) for l in lines[:50]) else parse_teams(lines)
    if not turns:
        sys.exit("No speaker turns found. Expected Teams lines like 'Name 12:13' or a WEBVTT file.")
    out = [f"# {h}" for h in HEADER_LINES[:5]]
    prev_text = ""
    for t, who, text in turns:
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if is_filler(text) and not prev_text.rstrip().endswith("?"):
            continue
        out.append(f"[{t}] {who}: {text}")
        prev_text = text
    return out


HDR = re.compile(r"^(From|Sent|Date|To|Cc|CC|Subject)\s*:\s*(.*)$")
DATE_FORMATS = [
    "%A, %B %d, %Y %I:%M %p", "%A, %B %d, %Y at %I:%M %p", "%A, %B %d, %Y",
    "%B %d, %Y %I:%M %p", "%m/%d/%Y %I:%M %p",
]


def parse_date(s):
    s = re.sub(r"\s+", " ", s.replace("\u202f", " ")).strip()
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    return None


def clean_email(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    msgs, cur, in_hdr = [], None, False
    for raw in lines:
        line = raw.rstrip()
        s = line.strip()
        m = HDR.match(s)
        if m and m.group(1) == "From":
            cur = {"from": m.group(2).strip(), "date": "", "body": []}
            msgs.append(cur)
            in_hdr = True
            continue
        if cur is None:
            continue
        if in_hdr:
            if m:
                if m.group(1) in ("Date", "Sent"):
                    cur["date"] = m.group(2).strip()
                continue
            if not s:
                in_hdr = False
            continue
        if s.startswith(">") or re.fullmatch(r"-{3,}|_{5,}", s):
            continue
        if s:
            cur["body"].append(s)
    if not msgs:
        sys.exit("No messages found. Expected 'From:' header lines.")
    # Oldest first, so the model reads the thread in the order things happened.
    dates = [parse_date(m["date"]) for m in msgs]
    if all(dates) and dates[0] > dates[-1]:
        msgs.reverse()
    elif not all(dates) and "newest message first" in open(path, encoding="utf-8", errors="replace").read(400):
        msgs.reverse()
    out = []
    for i, m in enumerate(msgs, 1):
        body = re.sub(r"\s+", " ", " ".join(m["body"])).strip()
        sender = re.sub(r"\s*<[^>]*>", "", m["from"]).strip()
        out.append(f"[MSG {i} | {m['date'] or 'date not given'}] {sender}: {body}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["meeting", "email"])
    ap.add_argument("input")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    out = clean_meeting(a.input) if a.mode == "meeting" else clean_email(a.input)
    text = "\n".join(out) + "\n"
    if a.output:
        open(a.output, "w", encoding="utf-8").write(text)
        print(f"{len(out)} lines -> {a.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
