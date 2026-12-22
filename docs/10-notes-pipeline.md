# Phase 10: Notes pipeline with attribution check

**Goal:** make summaries and PMO notes from transcripts and email threads say correctly **who** said or committed to what, and catch any line where they don't.
**Done by:** you, on the Mac Pro, with the scripts below. No system changes.
**Time:** setup 5 minutes; each run takes as long as the model needs (minutes for email, about 10 minutes for a 30-minute meeting on `quality-next`).

## Why

In the Phase 9 tests, both `quality` and `quality-next` put correct words in the wrong speaker's mouth (meeting notes test, `docs/benchmarks.md`). The cause is the input layout: a Teams transcript names the speaker once, followed by many short broken lines, and in long input the model loses track. Email threads have the same problem with quoted replies.

## How it works

**Email threads** (one model call):

```
thread (in private/) -> A. clean_input.py email -> model + prompts/email-summary-evidence.txt
                     -> C. check_attribution.py -> check report
```

**Meetings** (option A, extract then write). A single call did not fit: a 30-minute transcript plus thinking plus tagged notes ran past the token limit (first run, `docs/benchmarks.md`).

```
transcript (in private/)
  -> A. clean_input.py meeting: one line per turn, "[12:13] Role: words"
  -> meeting_steps.py split: parts of about 1,100 words (1 line overlap);
         every line gets an ID: "L012 [12:13] Role: words"
  -> B1. per part, prompts/meeting-extract.txt: table of decisions, actions,
         risks, issues and questions, each with a line ID and a 4 to 8 word
         phrase copied from that line
  -> C1. meeting_steps.py collect: the phrase must be in the cited line (a
         line up to 3 away is accepted and corrected). Exact matches always
         win; a near match counts only when the words appear exactly nowhere.
         Speaker and time come from that line. VERIFIED, NEEDS REVIEW or NO EVIDENCE
  -> B2. prompts/meeting-compose.txt: the model writes only the narrative
         sections (objective, status, discussion, change control, governance,
         portfolio summary) from verified items, citing item IDs like [A3],
         and names duplicate items
  -> meeting_steps.py assemble: the script builds the metadata, decisions,
         actions, risks, open questions and "needs review" tables
  -> C2. check_attribution.py on the final notes
```

For timing tests use `CACHE_PROMPT=0` (every prompt read fresh; otherwise a second run on the same meeting reuses cached prompts and looks faster than a first run) and `RUN_GROUP=<label>` with `python3 -I scripts/bench_record.py stats --group <label>`. Each run is also saved as data in `docs/benchmarks.jsonl`: run ID, an input fingerprint, words, parts, stage seconds, counts and settings, never text or file names.

Since Phase 11.4 (2026-12-20) the model no longer writes the tables or full quotes: run time is set by the number of tokens the model writes, and the tables were written twice. See `docs/11-quality-next-performance-assessment.md`.

- **A (clean)** puts the speaker next to every sentence and sorts email oldest first.
- **B (evidence)** makes the model look up the line instead of recalling it, and makes every claim checkable.
- **C (check)** is plain text matching, not AI, so it gives the same answer for any model. Quotes shorter than 4 words cannot prove anything and are marked TOO SHORT.
- In meeting mode, items that fail the check are not dropped silently: the notes list them in section 11, "Needs review before distribution", with the reason.

## Rules for inputs

- Inputs go in `~/trashcan-ai/private/`, which git ignores. The scripts refuse inputs anywhere else.
- Sanitize work material before it reaches this machine (roles instead of names; no contacts, agency, vendor or system names). This is a personal project; processing real work data here is a separate governance decision.
- Only counts go to `docs/benchmarks.md`. Notes and check reports stay in `private/<input>-<date>/`.

## 10.1 Run

```bash
cd ~/trashcan-ai && git pull
./scripts/notes-pipeline.sh meeting private/<transcript>.txt                 # quality-next (default)
./scripts/notes-pipeline.sh email   private/<thread>.txt quality quality-next   # any tiers you name
```

Thinking is capped per call (800 tokens per meeting part, 1,000 for the narrative sections, since Phase 11.4; change with `THINK_EXTRACT` and `THINK_COMPOSE`). Without the cap, both models spent the whole answer budget thinking and were cut off before writing the item table (first meeting-mode run, `docs/benchmarks.md`).

Supported inputs: Teams transcripts converted to text (`Name 12:13` lines), WEBVTT files, and plain-text email threads with `From:` and `Date:` or `Sent:` headers.

**Verify:** each tier prints its time and a result table. The run ends with `Private results: private/<input>-<date>/`.

## 10.2 Read the result

Email: open `private/<input>-<date>/<tier>-notes.md` and `<tier>-check.md`.
Meeting: open `private/<input>-<date>/<tier>/notes.md` (section 11 lists the items to review) and `<tier>/notes-check.md`. The checked item list is in `<tier>/items.json`, the model's narrative in `<tier>/narrative.md`. Items in the narrative carry IDs ([D1], [A3]) that point to the tables; the notes say if the model cited an ID that does not exist.

Check results, problems first:

| Result | What to do |
|---|---|
| WRONG SPEAKER | Fix the owner or speaker in the notes; the "Found" column shows who really said it |
| NOT FOUND | The quote is not in the input: the claim may be made up. Check it or delete it |
| TOO SHORT | Quote too short to prove ("Yes."). Check by hand if it matters |
| OK | Quote and speaker match the input |

What the check proves, and what it does not:

| Checked | Not checked (read these yourself) |
|---|---|
| The quote is in the input | Whether the sentence that cites it states it correctly (numbers, scope) |
| The cited speaker said it | The owner of an action, when the input does not name one |
| Meetings: each table item's phrase is in its cited line, and speaker and time are taken from that line, so an item cannot carry the wrong speaker | Narrative sentences: they cite item IDs, which point to checked items, but the sentence itself is not checked |
| | Claims without an evidence tag |

Claims without an evidence tag are not checked. If a notes file has few tags compared to its action items, the model ignored the rule; rerun or check those items by hand. `fast` and `code` (thinking off) mostly ignore the rule; use `quality` or `quality-next`.

## 10.3 Commit the counts

```bash
git add docs/benchmarks.md && git commit -m "Notes pipeline: counts (inputs private)" && git pull && git push
git status --short     # must show nothing from private/
```

## Done when

- [x] Before and after comparison on the two sanitized test inputs recorded in `docs/benchmarks.md` (2026-12-20: quality-next 42 of 42 items and 72 of 72 quotes correct)
