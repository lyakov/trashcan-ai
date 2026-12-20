#!/usr/bin/env bash
# Build llama.cpp for the Mac Pro 6,1: Vulkan (RADV) + native CPU flags
# (Ivy Bridge: AVX, no AVX2). See docs/04-build-llama-cpp.md.
#
# Usage:
#   ./scripts/build-llama.sh                 # newest release tag
#   LLAMA_REF=b1234 ./scripts/build-llama.sh # exact tag or commit
#   SRC=~/src/llama.cpp                      # source folder (default)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${SRC:-$HOME/src/llama.cpp}"
LLAMA_REF="${LLAMA_REF:-}"
JOBS="${JOBS:-$(nproc)}"

if [ "$(id -u)" -eq 0 ]; then
  echo "Run this as your normal user, not root." >&2
  exit 1
fi

for tool in git cmake glslc; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. See docs/04-build-llama-cpp.md section 4.2." >&2; exit 1; }
done

if [ ! -d "$SRC/.git" ]; then
  mkdir -p "$(dirname "$SRC")"
  git clone --filter=blob:none https://github.com/ggml-org/llama.cpp "$SRC"
fi

cd "$SRC"
git fetch --tags --force origin

if [ -z "$LLAMA_REF" ]; then
  # No pipe here: "git tag | head -1" fails under pipefail with thousands of tags.
  LLAMA_REF="$(git for-each-ref --sort=-v:refname --count=1 --format='%(refname:short)' 'refs/tags/b[0-9]*')"
  [ -n "$LLAMA_REF" ] || { echo "Could not find any llama.cpp release tag (bNNNN)." >&2; exit 1; }
  echo "No LLAMA_REF given; using newest release tag: $LLAMA_REF"
fi
if ! git rev-parse --verify --quiet "${LLAMA_REF}^{commit}" >/dev/null; then
  echo "Unknown llama.cpp version '$LLAMA_REF'. Use a real release tag (see https://github.com/ggml-org/llama.cpp/releases) or a commit hash." >&2
  exit 1
fi
echo "Checking out $LLAMA_REF"
git checkout --quiet --detach "$LLAMA_REF"

# Clean build so CPU detection and options are applied fresh.
rm -rf build
cmake -B build \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_VULKAN=ON \
  -DGGML_NATIVE=ON \
  -DBUILD_SHARED_LIBS=OFF \
  -DLLAMA_BUILD_TESTS=OFF

cmake --build build --config Release -j "$JOBS" \
  --target llama-server llama-bench llama-cli llama-perplexity

echo
echo "== CPU target (expect march=native: the compiler detects AVX/F16C and no AVX2 on this Xeon)"
grep -rho 'march=[a-z0-9-]*' build --include=flags.make | sort -u || true
echo "   The GGML_AVX*/FMA cache options are ignored when GGML_NATIVE=ON, so they are not shown."
echo "   Runtime check: the first model load prints a 'CPU : ... AVX = 1 | AVX2 = 0' line."
echo
echo "== Devices"
./build/bin/llama-server --list-devices

commit="$(git rev-parse --short HEAD)"
{
  echo "$LLAMA_REF"
  echo "# commit $commit, built $(date -I) on $(hostname)"
} > "$REPO_DIR/config/llama/PINNED"

echo
echo "Built llama.cpp $LLAMA_REF ($commit). Version written to config/llama/PINNED."
echo "Next: ./scripts/install-llama.sh"
