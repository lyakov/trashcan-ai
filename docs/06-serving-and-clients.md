# Phase 6: Serving and clients

**Goal:** The model servers start at boot and require an API key. Open WebUI (chat and RAG), a command-line helper and an agent tool all connect to them.
**Time:** 1 to 2 hours.

```
 Other computer / Mac Pro desktop
   |  browser :3000        CLI / agents :8080
   v                         |
 Open WebUI (Podman) --------+-----> llama-server router :8080  (fast | code | code-think | quality)
   |  embeddings                      llama-server embed  :8081  (CPU)
   +-------------------------------->
```

---

## 6.1 API key

**Why:** Anything on your network could otherwise use the models. One shared key is enough for a home setup.

```bash
# Server side: key file readable only by root and the llama group
openssl rand -hex 32 | sudo tee /etc/trashcan/api-keys > /dev/null
sudo chown root:llama /etc/trashcan/api-keys
sudo chmod 0640 /etc/trashcan/api-keys

# Client side: keep a copy in your own environment file
mkdir -p ~/.config/trashcan && chmod 700 ~/.config/trashcan
echo "TRASHCAN_API_KEY=$(sudo cat /etc/trashcan/api-keys)" > ~/.config/trashcan/env
echo "TRASHCAN_HOST=http://127.0.0.1:8080" >> ~/.config/trashcan/env
chmod 600 ~/.config/trashcan/env
```

Never commit the key. `.gitignore` already excludes `.env` files.

---

## 6.2 Model server services

```bash
cd ~/trashcan-ai
sudo install -m 0644 config/systemd/llama-server.service /etc/systemd/system/
sudo install -m 0644 config/systemd/llama-embed.service  /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now llama-server.service llama-embed.service
systemctl status llama-server llama-embed --no-pager
```

**What the units do:**
- `llama-server.service`: router on port **8080**, presets from `/etc/trashcan/models.ini`, at most **one model loaded at a time** (`--models-max 1`, because two models will not fit in VRAM together), API key required, runs as `llama`, starts after the tuning service.
- `llama-embed.service`: embedding model on port **8081**, CPU only, same key.
- Both restart automatically if they crash and start at boot. Because you power the Mac on only when you need it, starting at boot is what you want.

Logs: `journalctl -u llama-server -f`

**Test:**

```bash
source ~/.config/trashcan/env
curl -s "$TRASHCAN_HOST/v1/models" -H "Authorization: Bearer $TRASHCAN_API_KEY" | jq '.data[].id'

curl -s "$TRASHCAN_HOST/v1/chat/completions" \
  -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"code","messages":[{"role":"user","content":"Say hello in five words."}]}' \
  | jq -r '.choices[0].message.content'

curl -s http://127.0.0.1:8081/v1/embeddings \
  -H "Authorization: Bearer $TRASHCAN_API_KEY" -H "Content-Type: application/json" \
  -d '{"input":"test sentence"}' | jq '.data[0].embedding | length'
```

Expected: the list shows `fast`, `code`, `code-think`, `quality`; the chat returns text (the first call takes longer while the model loads); the embedding length is a number such as 768.

**Test from your Windows PC:** see section 6.6. If it fails from Windows but works on the Mac Pro, check the firewall rules from Phase 3.2.

---

## 6.3 Open WebUI (browser chat and RAG)

**Why a container:** Open WebUI is a Python web app with many dependencies. Running it in Podman keeps them off the base system, and the data lives in one volume you can back up.

```bash
sudo pacman -S --needed podman
loginctl enable-linger "$USER"   # lets your user services start at boot without a desktop login

# Settings file (contains the API key, so it stays out of git)
cp ~/trashcan-ai/clients/open-webui/open-webui.env.example ~/.config/trashcan/open-webui.env
sed -i "s/CHANGE_ME/$(sudo cat /etc/trashcan/api-keys)/g" ~/.config/trashcan/open-webui.env
chmod 600 ~/.config/trashcan/open-webui.env

# Podman "quadlet": a container described as a systemd user service
mkdir -p ~/.config/containers/systemd
cp ~/trashcan-ai/clients/open-webui/open-webui.container ~/.config/containers/systemd/
systemctl --user daemon-reload
systemctl --user start open-webui.service    # first start pulls a large image; be patient
systemctl --user status open-webui.service --no-pager
```

Open **http://trashcan:3000** in the browser on your Windows PC (this works because of the hosts file entry from Phase 3.1.4), or `http://localhost:3000` on the Mac Pro. **The first account you create becomes the admin.** Create it right away.

**Check the settings** in Admin Panel > Settings:

| Area | Setting | Value |
|---|---|---|
| Connections | OpenAI API | `http://host.containers.internal:8080/v1`, with the key. Ollama API off |
| Documents | Embedding engine | OpenAI, URL `http://host.containers.internal:8081/v1`, with the key |
| Documents | Chunk size / overlap | 1000 / 100 |
| Documents | Top K | 4 |
| Models | Default model | `code` for everyday use (fast, thinking off); pick `quality` per chat when facts matter, or `code-think` for a hard coding problem |
| Interface | Title Auto-Generation | **Off** |
| Interface | Follow-Up Auto-Generation | **Off** |
| Interface | Chat Tags Auto-Generation | **Off** |

**Why turn off the three Interface options:** with them on, Open WebUI sends extra requests to the model after every answer (a chat title, tags, follow-up suggestions). Each one waits behind your next question, and with `quality` each includes thinking. Pointing them at the `fast` model instead is worse: only one model is loaded at a time, so every background request would unload your chat model, load `fast`, then reload your model. Chats get plain titles instead. (Set 2026-12-18.)

**Important:** Open WebUI reads these environment settings on the first start only and stores them in its database. After that, change them in the Admin Panel, not in the env file.

**Why these RAG numbers:** Reading input is the slowest thing this machine does (no AVX2). Four chunks of about 1000 characters keeps the prompt small, so answers start in seconds rather than minutes. Avoid pasting whole long documents into a chat; upload them so they are chunked and searched instead.

**If Open WebUI cannot reach the models:** test from inside the container with `podman exec open-webui python3 -c "import urllib.request;print(urllib.request.urlopen('http://host.containers.internal:8080/health').read())"`. If that fails, replace `host.containers.internal` with the Mac Pro's LAN IP in the Admin Panel.

---

## 6.4 Command-line helper

`scripts/ask` sends one question to a tier and prints the answer:

```bash
mkdir -p ~/.local/bin && ln -sf ~/trashcan-ai/scripts/ask ~/.local/bin/ask
ask "What does THP do in one sentence?"           # uses the code tier
ask -m quality "Compare B-trees and LSM trees."
cat notes.txt | ask -m fast "Summarize this:"
```

It reads `~/.config/trashcan/env` on the Mac Pro. Use it inside `ssh trashcan`, or use the Windows version in section 6.6.

---

## 6.5 Agent tools

**Expect slow first turns.** Agent tools send a large system prompt and tool list on every request, often 10,000 to 30,000 tokens. The server caches the prompt, so later turns are faster, but the first one can take minutes. Use the `code` tier for agents (thinking off); `quality` and `code-think` are too slow for agent loops on this machine.

**Per-request thinking (tested 2026-12-18):** a request to `code` with `"chat_template_kwargs": {"enable_thinking": true}` is ignored: the preset's `reasoning-budget = 0` wins (no thinking, 4 tokens). To get thinking on the 9B model, request `"model": "code-think"` instead.

**Option A: OpenCode (recommended first).** OpenCode works with any OpenAI-compatible server and runs on Windows as well as on the Mac Pro. A starting config is in `clients/opencode/opencode.jsonc.example`; on Windows it goes in `C:\Users\<you>\.config\opencode\`, with `baseURL` set to `http://trashcan:8080/v1`. OpenCode's config format has changed between versions, so check it against the current OpenCode provider documentation before use.

**Option B: Claude Code pointed at the local server (experimental).** llama-server also offers an Anthropic-compatible Messages API, so Claude Code can be pointed at it. `clients/claude-local.sh` sets the environment for one session only:

```bash
~/trashcan-ai/clients/claude-local.sh      # starts Claude Code using the local "code" model
```

Keep this separate from your normal Claude Code (the one managing this project), which uses Anthropic's models. Claude Code's prompts are large, so this will be slow; treat it as an experiment.

---

## 6.6 Using the models from Windows

Everything in this phase can be done from your Windows PC: run the Mac Pro commands inside `ssh trashcan`, and use these for the Windows side.

**Store the API key on Windows** as a user environment variable. This reads it from the Mac Pro over SSH, so you do not have to copy it by hand:

```powershell
$k = ssh trashcan "grep -oP '(?<=TRASHCAN_API_KEY=).*' ~/.config/trashcan/env"
[Environment]::SetEnvironmentVariable('TRASHCAN_API_KEY', $k, 'User')
```

Close and reopen PowerShell so the variable loads.

**Test the API from Windows.** Use `curl.exe`, not `curl`: in Windows PowerShell 5, `curl` is a different command with different options.

```powershell
curl.exe -s http://trashcan:8080/v1/models -H "Authorization: Bearer $env:TRASHCAN_API_KEY"
```

**Expected:** JSON listing `fast`, `code`, `code-think` and `quality`. Without the key header you should get an authorization error, which proves the key is required.

**Command-line helper for Windows** (`clients/windows/ask.ps1`):

```powershell
mkdir $env:USERPROFILE\bin -Force
scp trashcan:~/trashcan-ai/clients/windows/ask.ps1 $env:USERPROFILE\bin\
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned    # once, allows your own scripts to run
& $env:USERPROFILE\bin\ask.ps1 "Say hello in five words."
& $env:USERPROFILE\bin\ask.ps1 -m quality "Explain RAG in three sentences."
```

**Why `RemoteSigned`:** Windows blocks all `.ps1` scripts by default. `RemoteSigned` for your user only allows scripts you create or copy yourself, while still blocking unsigned scripts downloaded from the internet. If Windows marks the copied file as downloaded, run `Unblock-File $env:USERPROFILE\bin\ask.ps1`.

**Open WebUI:** http://trashcan:3000 in any browser on the PC.

**Agent tools on Windows:** OpenCode can run on Windows against `http://trashcan:8080/v1` (section 6.5). The experimental Claude Code wrapper (`clients/claude-local.sh`) is for the Mac Pro side; run it inside `ssh trashcan`.

---

## 6.7 Commit

Mark Phase 6 done in the README and commit.

## Exit criteria

- [ ] Both services active and enabled; `/v1/models` lists the three tiers with the key, and refuses without it
- [ ] Works from the Windows PC: `curl.exe` test, Open WebUI in the browser, `ask.ps1`
- [ ] Open WebUI loads on port 3000, admin account created, chat works with `code` and `quality`
- [ ] A test PDF or text file uploaded to Open WebUI, and a question about it answered correctly
- [ ] `ask` works
- [ ] One agent tool connected and completed a simple task

Next: [Phase 7: Benchmarks](07-benchmarks.md)
