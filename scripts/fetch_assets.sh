#!/usr/bin/env bash
# Fetch only the files our videos use, from the union of every videos/*/assets.txt:
#   /Assets/...        Microsoft Rocketbox avatars and clips (MIT)        -> $1 (default rbx)
#   cmu:<sub>_<clip>   CMU motion-capture BVH files (no use restrictions) -> $2 (default cmu)
#   ph:<kind>:<id>     Poly Haven models, textures, HDRIs (CC0)           -> $PH_CACHE
# Usage: scripts/fetch_assets.sh [rbx_dir] [cmu_dir]
set -euo pipefail
RBXD=${1:-rbx}; CMUD=${2:-cmu}
ALL=$(mktemp); cat videos/*/assets.txt | sed 's/\r$//' | sort -u > "$ALL"

if [ ! -d "$RBXD/.git" ]; then
  git clone --depth 1 --filter=blob:none --no-checkout https://github.com/microsoft/Microsoft-Rocketbox.git "$RBXD"
  git -C "$RBXD" sparse-checkout init --no-cone
fi
grep '^/' "$ALL" | xargs git -C "$RBXD" sparse-checkout set
git -C "$RBXD" checkout -q
du -sh "$RBXD/Assets"

if grep -q '^cmu:' "$ALL"; then
  if [ ! -d "$CMUD/.git" ]; then
    git clone --depth 1 --filter=blob:none --no-checkout https://github.com/sfd158/cmu-mocap.git "$CMUD"
    git -C "$CMUD" sparse-checkout init --no-cone
  fi
  grep '^cmu:' "$ALL" | sed 's/^cmu://' | while read -r c; do printf '/data/%03d/%s.bvh\n' "$((10#${c%%_*}))" "$c"; done \
    | xargs git -C "$CMUD" sparse-checkout set
  git -C "$CMUD" checkout -q
  ls "$CMUD"/data/*/*.bvh | wc -l
fi

if grep -q '^ph:' "$ALL"; then
  python3 engine/ph.py prefetch "$ALL"
fi
rm -f "$ALL"
