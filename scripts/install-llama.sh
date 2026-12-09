#!/usr/bin/env bash
# Install the llama.cpp build into /opt/llama.cpp, keeping the previous
# install in /opt/llama.cpp.prev for rollback (docs/08-operations.md 8.4).

set -euo pipefail

SRC="${SRC:-$HOME/src/llama.cpp}"
DEST=/opt/llama.cpp
BINS=(llama-server llama-bench llama-cli)

for b in "${BINS[@]}"; do
  [ -x "$SRC/build/bin/$b" ] || { echo "Missing $SRC/build/bin/$b. Run scripts/build-llama.sh first." >&2; exit 1; }
done

if [ -d "$DEST" ]; then
  echo "Keeping current install as $DEST.prev"
  sudo rm -rf "$DEST.prev"
  sudo mv "$DEST" "$DEST.prev"
fi

sudo install -d -m 0755 "$DEST/bin"
for b in "${BINS[@]}"; do
  sudo install -m 0755 "$SRC/build/bin/$b" "$DEST/bin/$b"
done
( cd "$SRC" && echo "$(git describe --tags --always) $(git rev-parse --short HEAD)" ) | sudo tee "$DEST/VERSION" >/dev/null

echo "Installed: $(cat "$DEST/VERSION")"
"$DEST/bin/llama-server" --version 2>&1 | tail -2

if systemctl is-active --quiet llama-server 2>/dev/null; then
  echo "llama-server is running; restart it to use the new build: sudo systemctl restart llama-server llama-embed"
fi
