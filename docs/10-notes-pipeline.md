# Phase 10: Notes pipeline with attribution check

**Goal:** make summaries and PMO notes from transcripts and email threads say correctly **who** said or committed to what, and catch any line where they don't.
**Done by:** you, on the Mac Pro, with the scripts below. No system changes.
**Time:** setup 5 minutes; each run takes as long as the model needs (minutes for email, up to about 15 minutes for a 30-minute meeting).

## Why

In the Phase 9 tests, both `quality` and `quality-next` put correct words in the wrong speaker's mouth (meeting notes test, `docs/benchmarks.md`). The cause is the input layout: a Teams transcript names the speaker once, followed by many short broken lines, and in long input the model loses track. Email threads have the same problem with quoted replies.

## How it works

```
transcript or thread (in private/)
   |  A. scripts/notes/clean_input.py: one line per turn, "[12:13] Role: words"
   v
cleaned.txt ----> model, with prompts/<mode>-evidence.txt
   |                 every decision, action and risk ends with
   |                 [Evidence: Role @ 12:13 "exact words"]
   v                 |
   C. scripts/notes/check_attribution.py  <---+
   v
check report: OK | WRONG SPEAKER (shows who really said it) | NOT FOUND | TOO SHORT
```

- **A (clean)** puts the speaker next to every sentence and sorts email oldest first.
- **B (evidence)** makes the model look up the line instead of recalling it, and makes every claim checkable.
- **C (check)** is plain text matching, not AI, so it gives the same answer for any model. Quotes shorter than 4 words cannot prove anything and are marked TOO SHORT.

## Rules for inputs

- Inputs go in `~/trashcan-ai/private/`, which git ignores. The scripts refuse inputs anywhere else.
- Sanitize work material before it reaches this machine (roles instead of names; no contacts, agency, vendor or system names). This is a personal project; processing real work data here is a separate governance decision.
- Only counts go to `docs/benchmarks.md`. Notes and check reports stay in `private/<input>-<date>/`.

## 10.1 Run

```bash
cd ~/trashcan-ai && git pull
./scripts/notes-pipeline.sh meeting private/<transcript>.txt                 # quality and quality-next
./scripts/notes-pipeline.sh email   private/<thread>.txt quality-next        # any tiers you name
```

Supported inputs: Teams transcripts converted to text (`Name 12:13` lines), WEBVTT files, and plain-text email threads with `From:` and `Date:` or `Sent:` headers.

**Verify:** each tier prints its time and a result table. The run ends with `Private results: private/<input>-<date>/`.

## 10.2 Read the result

Open `private/<input>-<date>/<tier>-check.md`. Problems are listed first:

| Result | What to do |
|---|---|
| WRONG SPEAKER | Fix the owner or speaker in the notes; the "Found" column shows who really said it |
| NOT FOUND | The quote is not in the input: the claim may be made up. Check it or delete it |
| TOO SHORT | Quote too short to prove ("Yes."). Check by hand if it matters |
| OK | Quote and speaker match the input |

Claims without an evidence tag are not checked. If a notes file has few tags compared to its action items, the model ignored the rule; rerun or check those items by hand.

## 10.3 Commit the counts

```bash
git add docs/benchmarks.md && git commit -m "Notes pipeline: counts (inputs private)" && git pull && git push
git status --short     # must show nothing from private/
```

## Done when

- [ ] Before and after comparison on the two sanitized test inputs recorded in `docs/benchmarks.md`
