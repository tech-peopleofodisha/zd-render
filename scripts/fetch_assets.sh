#!/usr/bin/env bash
# Fetch only the Microsoft Rocketbox files our videos use (MIT licence, github.com/microsoft/Microsoft-Rocketbox).
# Usage: scripts/fetch_assets.sh [dest]   -> dest/Assets/...   (union of every videos/*/assets.txt)
set -euo pipefail
DEST=${1:-rbx}
if [ ! -d "$DEST/.git" ]; then
  git clone --depth 1 --filter=blob:none --no-checkout https://github.com/microsoft/Microsoft-Rocketbox.git "$DEST"
  git -C "$DEST" sparse-checkout init --no-cone
fi
cat videos/*/assets.txt | sort -u | xargs git -C "$DEST" sparse-checkout set
git -C "$DEST" checkout -q
du -sh "$DEST/Assets"
