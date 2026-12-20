#!/usr/bin/env bash
# Download a model tier from Hugging Face and point its stable link at it.
# See docs/05-models.md.
#
# Usage: ./scripts/download-models.sh <fast|code|quality|embed>
#        ./scripts/download-models.sh <try-qwen4|try-gemma|try-maple>   # Phase 9 trials
#
# Each tier = Hugging Face repo + file pattern. If a repo renames its files,
# adjust the pattern here and commit the change.

set -euo pipefail

MODELS_DIR="${MODELS_DIR:-/srv/llm/models}"

declare -A REPO PATTERN
REPO[fast]="unsloth/Qwen3.5-4B-GGUF";           PATTERN[fast]="*Q4_K_M*.gguf"
REPO[code]="unsloth/Qwen3.5-9B-GGUF";           PATTERN[code]="*Q4_K_M*.gguf"
REPO[quality]="unsloth/Qwen3.6-35B-A3B-GGUF";   PATTERN[quality]="*Q4_K_M*.gguf"
REPO[embed]="nomic-ai/nomic-embed-text-v1.5-GGUF"; PATTERN[embed]="*Q8_0*.gguf"
# Phase 9 trial models (docs/09-update-2026-12.md). Kept only if chosen.
REPO[try-qwen4]="unsloth/Qwen4-35B-A3B-GGUF";     PATTERN[try-qwen4]="UD-Q4_K_M/*.gguf"        # 35 GB, 2 parts
REPO[try-gemma]="unsloth/gemma-4-26B-A4B-it-GGUF"; PATTERN[try-gemma]="*UD-Q4_K_M.gguf"        # 17 GB
REPO[try-maple]="deepgrove/maple-preview-GGUF";    PATTERN[try-maple]="maple-preview-TQ1_0-head-Q4_K.gguf"  # 5 GB

tier="${1:-}"
if [ -z "$tier" ] || [ -z "${REPO[$tier]:-}" ]; then
  echo "Usage: $0 <fast|code|quality|embed|try-qwen4|try-gemma|try-maple>" >&2
  exit 1
fi

command -v uvx >/dev/null || { echo "Missing uvx: sudo pacman -S --needed uv" >&2; exit 1; }
[ -w "$MODELS_DIR" ] || { echo "$MODELS_DIR is not writable. See docs/04-build-llama-cpp.md 4.3 (llama group, then log in again)." >&2; exit 1; }

repo="${REPO[$tier]}"
pattern="${PATTERN[$tier]}"
target="$MODELS_DIR/$(echo "$repo" | tr '/' '_')"

echo "Tier:    $tier"
echo "Repo:    https://huggingface.co/$repo"
echo "Pattern: $pattern"
echo "Folder:  $target"
df -h "$MODELS_DIR" | tail -1

# Exclude vision projector files; this setup uses text only.
uvx --from huggingface_hub hf download "$repo" \
  --include "$pattern" --exclude "*mmproj*" --exclude "*mtp*" --exclude "MTP/*" \
  --local-dir "$target"

# Pick the file to link. Split models: llama.cpp loads the rest from part 1.
file="$(find "$target" -name '*.gguf' ! -name '*mmproj*' ! -iname '*mtp*' | sort | head -1)"
if [ -z "$file" ]; then
  echo "No matching .gguf found. Check the file names at https://huggingface.co/$repo and adjust PATTERN[$tier]." >&2
  exit 1
fi

ln -sfn "$file" "$MODELS_DIR/$tier.gguf"
echo
echo "Linked $MODELS_DIR/$tier.gguf -> $file"

# Split models: llama.cpp finds part 2 by swapping the part number in the
# name it was given, so a plain "$tier.gguf" link cannot load them. Add one
# link per part with the part number kept, and point presets at part 1.
if [[ "$file" =~ -00001-of-([0-9]{5})\.gguf$ ]]; then
  total="${BASH_REMATCH[1]}"
  for part in "${file%-00001-of-*}"-*-of-"$total".gguf; do
    n="$(echo "$part" | sed -E 's/.*-([0-9]{5})-of-[0-9]{5}\.gguf$/\1/')"
    ln -sfn "$part" "$MODELS_DIR/$tier-$n-of-$total.gguf"
    echo "Linked $MODELS_DIR/$tier-$n-of-$total.gguf -> $part"
  done
  echo "Split model: in models.ini use model = $MODELS_DIR/$tier-00001-of-$total.gguf"
fi
du -h "$file" | cut -f1
