# Phase 4: Build llama.cpp

**Goal:** A llama.cpp build that uses both D700s through Vulkan and matches this CPU, installed for a dedicated service account, pinned to a known-good version.
**Time:** About 1 hour (the build itself takes 10 to 20 minutes).

---

## 4.1 Why build from source

| Constraint | Consequence |
|---|---|
| The Xeon E5-2697 v2 (Ivy Bridge) has AVX and F16C but **no AVX2 or FMA** | Most prebuilt x86 binaries assume AVX2 and crash with `Illegal instruction`. Building on the machine with `GGML_NATIVE=ON` compiles for exactly this CPU |
| ROCm dropped GCN 1.0 | Vulkan through Mesa RADV is the only GPU path |
| Arch is a rolling distribution | A build pinned to one llama.cpp version keeps behavior stable while the OS moves |

**Not used:** Omarchy 4.6's built-in local model feature. Its catalog only runs on recent AMD, NVIDIA and Intel chips and marks every model unavailable on other hardware.

---

## 4.2 Build dependencies

```bash
sudo pacman -S --needed base-devel cmake git curl \
  vulkan-headers vulkan-icd-loader shaderc spirv-headers
```

| Package | Why |
|---|---|
| `base-devel`, `cmake` | Compiler and build system |
| `vulkan-headers`, `vulkan-icd-loader` | Vulkan development files |
| `shaderc` | Provides `glslc`, which compiles llama.cpp's Vulkan shaders |
| `spirv-headers` | Needed by the shader build |

---

## 4.3 Service account and folders

**Why a dedicated account:** The model server listens on the network. Running it as its own unprivileged user (`llama`) limits what a bug in it could touch. It never runs as root.

```bash
# System user with no login shell; video/render groups give it GPU access
sudo useradd --system --create-home --home-dir /var/lib/llama \
  --shell /usr/bin/nologin --groups video,render llama

# Model storage: group-writable so you can download models without sudo
sudo install -d -o llama -g llama -m 2775 /srv/llm/models
sudo usermod -aG llama "$USER"

# Config folder for the server
sudo install -d -o root -g llama -m 0750 /etc/trashcan
```

Log out and back in (or reconnect SSH) so your new `llama` group membership applies. Check with `id`.

---

## 4.4 Build

The build script clones llama.cpp to `~/src/llama.cpp`, checks out the version you ask for, and builds a static, Vulkan-enabled binary set:

Run it inside tmux (`tmux new -A -s build`), because the build takes 10 to 20 minutes:

```bash
cd ~/trashcan-ai && git pull
./scripts/build-llama.sh
```

This builds the newest llama.cpp release and prints `No LLAMA_REF given; using newest release tag: bNNNN`.

**Only if you need a specific version** (for example to go back to the pinned one later), run this **instead**, replacing `bNNNN` with a real tag from github.com/ggml-org/llama.cpp/releases:

```text
LLAMA_REF=bNNNN ./scripts/build-llama.sh
```

**What the key flags mean** (see the script):

| Flag | Meaning |
|---|---|
| `-DGGML_VULKAN=ON` | Build the Vulkan GPU backend |
| `-DGGML_NATIVE=ON` | Compile for this CPU only (AVX, no AVX2) |
| `-DBUILD_SHARED_LIBS=OFF` | Self-contained binaries, so they can be copied to `/opt` safely |
| `-DCMAKE_BUILD_TYPE=Release` | Release build (full compiler speed settings, no debug info) |

The script finishes by printing the devices llama.cpp can see and writing the exact version to `config/llama/PINNED`.

**Expected device list:**

```
Available devices:
  Vulkan0: AMD FirePro D700 (RADV TAHITI) (6144 MiB, ... free)
  Vulkan1: AMD FirePro D700 (RADV TAHITI) (6144 MiB, ... free)
```

The script also prints the CPU target, which should be `march=native`. If you get `Illegal instruction`, the build did not detect the CPU correctly; delete `~/src/llama.cpp/build` and run the script again. If only one Vulkan device shows, go back to Phase 2.

---

## 4.5 Install

```bash
./scripts/install-llama.sh
/opt/llama.cpp/bin/llama-server --version
```

**What it does:** copies `llama-server`, `llama-bench` and `llama-cli` into `/opt/llama.cpp/bin/` and keeps the previous version in `/opt/llama.cpp.prev/`, so a bad upgrade is a one-command rollback (Phase 8).

---

## 4.6 Pin the version

The build wrote the version into `config/llama/PINNED`. Commit it:

```bash
git add config/llama/PINNED
git commit -m "Pin llama.cpp $(head -1 config/llama/PINNED)"
git push
```

**Why pin:** The router presets, the benchmark numbers and the model choices are only valid for the build they were tested on. Upgrading llama.cpp becomes a deliberate step (Phase 8), not a side effect.

---

## Exit criteria

- [ ] `llama` service user exists with `video` and `render` groups
- [ ] `/srv/llm/models` and `/etc/trashcan` exist with the right owners
- [ ] `llama-server --list-devices` shows Vulkan0 and Vulkan1 (both D700)
- [ ] Binaries installed in `/opt/llama.cpp/bin`
- [ ] `config/llama/PINNED` committed

Next: [Phase 5: Models](05-models.md)
