# TrashCan AI | User manual

**Version 1.1 · December 21, 2026**  
For people using the 2013 Mac Pro from Windows or its Linux desktop. This guide assumes the administrator has installed TrashCan AI and set up your access.

[Start here](#1-start-here) · [Choose a model](#2-choose-a-model) · [Documents](#3-ask-questions-about-a-document) · [Command line](#4-use-the-command-line) · [Meeting and email notes](#5-create-checked-notes) · [Dashboard](#7-read-the-dashboard) · [Help](#8-resolve-common-problems) · [tmux reference](#appendix-a-tmux-command-reference-for-omarchy-linux)

## 1. Start here

**For a first conversation, open [Open WebUI](http://trashcan:3000), choose `code` and send the test below.** No terminal or API key is needed for browser chat once your account is configured.

1. Connect to the trusted home network. If the Mac Pro is off, have the operator turn it on and enter the disk passphrase at its keyboard. SSH and the web services start after unlock. A desktop login normally is unnecessary.
2. On Windows, open [http://trashcan:3000](http://trashcan:3000). At the Mac Pro use [http://localhost:3000](http://localhost:3000). Sign in with your Open WebUI account. If you unexpectedly see first-time administrator registration, stop and contact the operator.
3. Start a new chat. Select `code` from the model selector. Enter this fictional request.

> Rewrite this in one sentence for a project sponsor. Testing finished Monday. Two defects remain. The release date is still undecided.

4. Expect a sentence that retains all three facts. If it invents a release date, ask it to remove that date. A successful response confirms chat works. It does not test document retrieval.
5. For monitoring, open [the dashboard](http://trashcan:8090) in a second tab. Watch the model load, read the prompt and write the response.

**Privacy boundary.** This is a personal project. Use synthetic examples or material approved for this environment. Remove names, contacts, organization and vendor identifiers, credentials and sensitive details before transfer. Never paste API keys into chat. The example LAN addresses use ordinary HTTP. Keep them on the trusted network. Browser history, uploaded documents and chats can remain on the server after you close a tab. External coding assistants have separate data handling.

## 2. Choose a model

| Select | Best first use | Context capacity | Recorded read / write, tokens per second |
|---|---|---:|---:|
| `fast` | Titles, short rewrites and rough summaries | 16,384 | 450 / 28.1 |
| `code` | Everyday chat, code and short technical questions | 32,768 | 253 / 24.2 |
| `code-think` | Debugging or a multi-step coding problem | 32,768 | Same model as code, extra reasoning can add time |
| `quality` | Established choice for factual questions and document review | 16,384 | 153 / 14.8 |
| `quality-next` | Trial Qwen4 model for checked notes and longer documents | 32,768 | 141 / 13.0 |

Source: [project benchmarks](https://github.com/lyakov/trashcan-ai/blob/main/docs/benchmarks.md) and [model presets](https://github.com/lyakov/trashcan-ai/blob/main/config/llama/models.ini). These are reference speeds. Current load, prompt length, reasoning and cached text affect individual requests.

The router holds one chat model at a time. Switching models can unload the current one. Keep related questions on the same model. The first large model request after startup can take a minute or more to load. Once loaded, `quality-next` took about 38 seconds to read a 5,360-token test prompt, before generating the answer.

**Context** is the space for instructions, previous messages, retrieved passages, the new question and the answer. A token is a fragment of text. A 32K window does not mean 32,768 words. If an answer stops early, save the useful portion and see section 8.

## 3. Ask questions about a document

Open WebUI can search an uploaded document and supply selected passages to the model. This is called retrieval-augmented generation, or RAG. The project settings retrieve four passages by default, so a single answer may miss relevant text elsewhere.

### First document test

1. Create a plain-text file called `training.txt` with the following two lines.

```text
The pilot covers eight locations. Two locations need replacement sensors.
The next readiness review is January 14. The launch date has not been set.
```

2. Start a new chat with `quality` or `quality-next`. Use the attachment control to add the file. Wait for processing to finish and confirm the filename appears in the chat.
3. Ask the following question.

> Use only the attached document. How many locations need replacement sensors? Give the exact supporting sentence. What is the launch date? If a date is missing, say so.

4. A correct result identifies **two** locations and says the launch date is unset. January 14 is the review date. Check the quote against the file even when a citation is shown.
5. Repeat with your approved text or text-searchable PDF. If the PDF contains scanned images and the answer misses obvious content, try a verified text export. Confirm the correct document is attached before resubmitting.

### Reusable prompts

**Executive brief**

> Give me the decision needed, the evidence, the consequence of delay and the next action. Separate confirmed facts from proposals. Use no more than 150 words. Cite the supporting section for each number.

**Compare revisions**

> Use the two named attachments. Make a table of old wording, new wording and practical effect. Quote both versions. Mark missing evidence as unresolved.

**Technical investigation**

> Explain the failure using the attached sanitized log. Separate observed errors from possible causes. Suggest read-only checks first and say what result would disprove each cause.

For exhaustive work, ask separately about each section and reconcile the answers. For speaker attribution or formal minutes, use section 5. Browser chat does not automatically run the project's evidence checker.

## 4. Use the command line

All examples identify the computer on which to type. Use only the access method configured for you.

### Windows PowerShell

The optional Windows helper requires the SSH alias `trashcan`, a provisioned `TRASHCAN_API_KEY` and a reviewed copy of `ask.ps1`. If these are missing, use browser chat or contact the administrator.

```powershell
Test-NetConnection trashcan -Port 3000
Test-NetConnection trashcan -Port 8080
Test-Path Env:TRASHCAN_API_KEY
```

Look for `TcpTestSucceeded : True` and a final `True`. The last command checks presence without printing the key. A successful port test alone does not confirm authentication.

```powershell
& "$env:USERPROFILE\bin\ask.ps1" -m quality "Explain document retrieval in three sentences."
Get-Content -Raw .\training.txt | & "$env:USERPROFILE\bin\ask.ps1" -m fast "Summarize this in two bullets."
```

The [Windows helper](https://github.com/lyakov/trashcan-ai/blob/main/clients/windows/ask.ps1) accepts `fast`, `code`, `code-think` and `quality`. Its model list excludes `quality-next`. Use the browser or the SSH method below for that preset. The default is `code`. Each invocation starts an independent request.

### Windows to Mac Pro over SSH

```powershell
ssh trashcan
```

At the Linux shell prompt, run these commands. The Linux helper gets its connection settings from `~/.config/trashcan/env`.

```bash
cd ~/trashcan-ai
./scripts/ask -m quality-next "Explain the difference between a risk and an issue."
./scripts/ask -m code-think "Suggest tests for a date field that accepts leap days."
```

Type `exit` to return to Windows when your work finishes. For long jobs, use the persistent session in section 5.

## 5. Create checked notes

Use the [notes pipeline](https://github.com/lyakov/trashcan-ai/blob/main/scripts/notes-pipeline.sh) for meeting minutes and email summaries. It keeps the source and output in the repository's ignored `private/` directory. The script also appends aggregate benchmark records to tracked files. Git ignore rules do not encrypt files or remove backups.

### Prepare a meeting

Use Teams transcript text with a speaker and timestamp on one line, followed by the words spoken. A WebVTT file with speaker labels also works. Convert Word documents to plain text before running the pipeline. Save this fictional example as UTF-8 text named `meeting-demo.txt`.

```text
Project Lead 00:05
We agreed to test the pilot at eight locations.
Test Lead 00:22
I will submit the test report by Friday.
Project Lead 00:40
The launch date is still undecided.
```

For email, save a plain-text thread as `email-demo.txt`. Retain separate From and Sent or Date headers for each message. Do not send an Outlook MSG or raw MIME attachment directly to the cleaner.

```text
From: Test Lead
Sent: Monday, December 21, 2026 09:00
Subject: Pilot review

I will deliver the revised test plan on Thursday.

From: Project Lead
Sent: Monday, December 21, 2026 08:30
Subject: Pilot review

Please confirm when the revised test plan will be ready.
```

### Transfer and run

1. In Windows PowerShell, change to the directory containing your example files. Create the destination and copy only the files you prepared. Use a unique filename for real work to avoid overwriting a previous input.

```powershell
ssh trashcan 'mkdir -p ~/trashcan-ai/private && chmod 700 ~/trashcan-ai/private'
scp .\meeting-demo.txt trashcan:trashcan-ai/private/
scp .\email-demo.txt trashcan:trashcan-ai/private/
ssh -t trashcan "tmux new-session -A -s notes"
```

2. In the remote Linux session, run the appropriate command. The first command processes the meeting. The second separately processes email. You may omit the final tier to use `quality-next`.

```bash
cd ~/trashcan-ai
./scripts/notes-pipeline.sh meeting private/meeting-demo.txt quality-next
./scripts/notes-pipeline.sh email private/email-demo.txt quality-next
```

3. Monitor the stages. A 30-minute test meeting took 590 and 612 seconds in the two latest recorded runs. Longer material can take considerably more time. To leave the job running, press Ctrl+Space, release, then press lowercase d. If necessary use Ctrl+B followed by lowercase d. Reconnect with the same `ssh -t` command.
4. Find `Private results` in the terminal output. Record the exact directory shown for each run. Use `ls -lt private/` if you lost the path. In the following table, `RUN` means that printed directory and `TIER` means the model name.

| Output | Purpose |
|---|---|
| `RUN/cleaned.txt` | Confirm speaker turns, timestamps and message boundaries |
| `RUN/TIER/notes.md` | Meeting report, including items needing review |
| `RUN/TIER/notes-check.md` | Final quote and speaker checks |
| `RUN/TIER/items.json` | Extracted meeting items and evidence |
| `RUN/TIER/narrative.md` | Narrative before assembly |
| `RUN/TIER-notes.md` and `RUN/TIER-check.md` | Email summary and its check report |

5. Open the report and its check file together. In Linux, use `less` followed by the actual path and press Q to exit. To copy just the reviewed meeting report to Windows, use the following from a separate PowerShell window. Replace the sample folder value with the actual folder name under `private/`.

```powershell
$run = 'REPLACE_WITH_MEETING_RUN_FOLDER'
scp "trashcan:trashcan-ai/private/$run/quality-next/notes.md" ".\$run-notes.md"
scp "trashcan:trashcan-ai/private/$run/quality-next/notes-check.md" ".\$run-check.md"
```

Keep copies in approved local storage. Review the retention policy for each copy, including browser uploads. The pipeline does not automatically delete previous runs.

## 6. Decide whether notes are ready to share

The meeting process splits the transcript into overlapping parts, checks short phrases against numbered source lines, and builds tables from the checked items. The model writes narrative sections. References such as `[A3]` connect the narrative to table entries. Email uses one model pass and a separate attribution check.

| Result | What to do |
|---|---|
| OK or VERIFIED | Confirm the interpretation, scope and ownership manually. |
| WRONG SPEAKER | Find the actual speaker. Correct the attribution and separately verify who owns the action. |
| NOT FOUND or NO EVIDENCE | Find explicit source support or remove the unsupported claim. |
| TOO SHORT | Locate a longer passage. Fewer than four words is insufficient for this checker. |
| NEEDS REVIEW or missing item ID | Trace the report back to the source. Resolve the exception before distribution. |
| Cut off or missing check report | Treat the output as incomplete. Preserve it and rerun with smaller input or ask the administrator for help. |

For the demonstration, confirm that the Test Lead owns the report and that no launch date was assigned. Review section 11 of the meeting report. Compare every decision, owner, deadline and figure against the original. Look for omitted topics and duplicates where parts overlap. A perfect quote score cannot detect missing decisions or a summary that confuses eight total sites with two affected sites.

## 7. Read the dashboard

Open [http://trashcan:8090](http://trashcan:8090). Monitoring should not load an idle model. The display can lag the running job.

| Display | Practical meaning |
|---|---|
| Model and phase | Loading, reading and writing are separate stages. Check for progress before retrying. |
| Read / write speed | Input and output tokens per second. A dash may indicate fewer than 100 fresh input tokens in recent requests. |
| From cache | Previously processed prompt text reused. Compare fresh and cached requests separately. |
| Context used | Amber at 80%, red at 95%. Start a shorter conversation before the next large request. |
| MTP acceptance | Share of proposed draft tokens retained. Judge speed by actual completion time. |
| Models held in RAM | Cached model files can make switching faster. This does not mean several models are actively serving. |
| Power and energy | System power is an estimate. Request energy includes prompt processing. A blank is not zero. |
| Recent requests | Check the result column for token or context limits. Completed records may take 20 seconds to appear. |
| Benchmark comparison | If installed, compare the same model, workload and prompt length. Imported entries may lack settings. |

## 8. Resolve common problems

| Symptom | First action |
|---|---|
| Browser cannot find trashcan | Confirm the network, physical disk unlock and hostname. Try the administrator-provided LAN address. |
| WebUI opens but has no models | Ask the operator to check the chat service and saved connection. Do not paste a key into chat. |
| Chat works but documents fail | Repeat the small text test. Report whether the attachment finished processing. |
| First answer is slow | Check model loading and prompt progress. Avoid repeated submissions and model switches. |
| Token limit reached | Ask for a shorter section. For formal notes rerun the affected step through the operator. |
| Context full | Start a new chat with fewer passages. Include only the background needed for that question. |
| No speaker turns found | Inspect the timestamp format and text encoding. Check that the file contains actual text. |
| Pipeline rejects a path | Place the sanitized source directly inside the project's private directory. |
| SSH timed out | Confirm the Mac Pro is unlocked. Reattach to the notes session before starting another run. |

When reporting an issue, include local time, model, client, approximate input length, failing step and the exact sanitized error. Omit transcripts, API keys, private paths and screenshots containing sensitive data.

**End of session.** Save the reviewed output, sign out on a shared workstation and disconnect SSH. Closing the browser does not shut down the server. Leave shutdown to the operator.

Further reading: [client setup](https://github.com/lyakov/trashcan-ai/blob/main/docs/06-serving-and-clients.md) · [notes processing](https://github.com/lyakov/trashcan-ai/blob/main/docs/10-notes-pipeline.md) · [operations](https://github.com/lyakov/trashcan-ai/blob/main/docs/08-operations.md).

## Appendix A. tmux command reference for Omarchy Linux

Use tmux on the Mac Pro to keep a long job running when Windows disconnects. A **session** is a named workspace, a **window** is like a tab and a **pane** is one terminal within a window. Detaching leaves the workspace running. A Mac Pro reboot, shutdown or tmux server exit ends ordinary sessions.

### A.1 Start, detach and reconnect

From **Windows PowerShell**, open a session for meeting notes. The command creates `notes` if missing or attaches to the existing session. The SSH option `-t` requests an interactive terminal.

```powershell
ssh -t trashcan "tmux new-session -A -s notes"
```

1. Look at the pane before typing. If a pipeline is running, leave it alone. If you see an idle Linux prompt, change to the project directory with `cd "$HOME/trashcan-ai"` and start your job.
2. To detach, press **Ctrl+Space**, release both keys, then press lowercase **d**. If Windows intercepts Ctrl+Space, try **Ctrl+B**, release, then **d**. With the direct SSH command above you return to PowerShell.
3. To check an interrupted connection, list sessions first. Attach without creating a replacement using the second command.

```powershell
ssh trashcan "tmux list-sessions"
ssh -t trashcan "tmux attach-session -t notes"
```

If the session is missing, check that you used the same Linux account and host. Inspect the previous job's output and confirm its status before rerunning. A new empty session does not recover a lost process.

### A.2 Keyboard reference

**Prefix** means press Ctrl+Space or Ctrl+B and release. Then type the indicated key. Uppercase letters require Shift. Shortcuts marked **Direct** need no prefix. These bindings follow [Omarchy 4.6.1](https://github.com/omacom/omarchy/blob/v4.6.1/config/tmux/tmux.conf) and [standard tmux commands](https://man.openbsd.org/tmux.1). Local changes and the Windows terminal can affect them.

| Action | Keys |
|---|---|
| Detach safely | Prefix then `d` |
| Show Omarchy shortcuts | Prefix then `?`. Press `q` inside the help viewer to leave. |
| Choose a session | Prefix then `s`, select with arrows, press Enter |
| Browse windows and sessions | Prefix then `w`, select with arrows, press Enter |
| Rename session | Prefix then uppercase `R`, type name, press Enter |
| Previous or next session | Prefix then uppercase `P` or `N` |
| Create a window in the current directory | Prefix then `c` |
| Rename window | Prefix then lowercase `r`, type name, press Enter |
| Next or previous window | Prefix then lowercase `n` or `p` |
| Select window by number | Direct Alt+1 through Alt+9. Windows start at 1. |
| Split left and right | Prefix then `v`. A new pane opens to the right. |
| Split top and bottom | Prefix then `h`. A new pane opens below. |
| Move to another pane | Prefix then an arrow, or direct Ctrl+Alt+arrow |
| Resize a pane | Direct Ctrl+Alt+Shift+arrow in five-cell steps |
| Enlarge the current pane or restore the layout | Prefix then `z` |
| Enter scrollback | Prefix then `[`, then arrows or Page Up and Page Down |
| Copy in vi copy mode | Press `v`, move to select, then `y` to copy into tmux |
| Leave copy mode without copying | Press Escape or `q` while in copy mode |
| Paste the tmux buffer | Prefix then `]`. Check the destination first. |
| Open the tmux command prompt | Prefix then `:`, type a tmux command without the word tmux, press Enter |

**Avoid accidental termination.** Prefix then `x` kills a pane, prefix then `k` kills a window and direct Alt+Escape kills a pane if the terminal passes it through. Omarchy binds these directly. Do not count on a confirmation prompt. Prefix then `q` reloads the configuration. To leave work running, use prefix then `d`.

### A.3 Practical layout for TrashCan AI

In the `notes` session, use prefix then `r` to name the window `pipeline`. Use prefix then `v` and run `trashcan-top` in the new right pane. Return to the left pane with prefix then Left. Start the pipeline there. Toggle prefix then `z` when you need the full screen. Detach and reconnect as shown above.

The tmux copy buffer and Windows clipboard can be separate over SSH. If an Alt shortcut is intercepted, use the prefix alternatives or the window chooser. Avoid copying private output into a shared clipboard.
