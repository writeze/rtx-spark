#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SRC_PNG="${1:-$ROOT_DIR/assets/icons/brand/AppIcon-obsidian-1024.png}"
OUT_ICNS="${2:-$ROOT_DIR/assets/icons/AppIcon.icns}"

TMP_DIR="$(mktemp -d /tmp/rtx-spark-icon.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

MASTER_PNG="$TMP_DIR/master_1024.png"
ICONSET="$TMP_DIR/AppIcon.iconset"
mkdir -p "$ICONSET"

# If SRC_PNG is already a pre-framed 1024x1024 Apple squircle (transparent corner alpha == 0),
# use it directly; otherwise wrap square raw artwork with make_icns.swift.
IS_PREFRAMED="$(python3 - "$SRC_PNG" <<'PY'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA")
print("1" if im.size == (1024, 1024) and im.getpixel((0, 0))[3] == 0 else "0")
PY
)"
if [ "$IS_PREFRAMED" = "1" ]; then
  cp "$SRC_PNG" "$MASTER_PNG"
  echo "Using pre-framed 1024x1024 macOS icon master: $SRC_PNG"
else
  swiftc -O -module-cache-path /tmp/swift-module-cache "$ROOT_DIR/scripts/make_icns.swift" -o "$TMP_DIR/make_icns"
  "$TMP_DIR/make_icns" "$SRC_PNG" "$MASTER_PNG"
fi
cp "$MASTER_PNG" "$ROOT_DIR/assets/icons/AppIcon-1024.png"

for size in 16 32 64 128 256 512 1024; do
  sips -s format png -z "$size" "$size" "$MASTER_PNG" --out "$TMP_DIR/icon_${size}.png" >/dev/null
done

# Pack standard Apple PNG-chunk .icns (works cleanly across macOS versions and sandboxes)
python3 - "$TMP_DIR" "$OUT_ICNS" <<'PY'
import os, struct, sys

tmp_dir, out_path = sys.argv[1], sys.argv[2]
mapping = [
    (b"icp4", 16),
    (b"icp5", 32),
    (b"icp6", 64),
    (b"ic07", 128),
    (b"ic08", 256),
    (b"ic09", 512),
    (b"ic10", 1024),
    (b"ic11", 32),   # 16@2x
    (b"ic12", 64),   # 32@2x
    (b"ic13", 256),  # 128@2x
    (b"ic14", 512),  # 256@2x
]
chunks = []
for ostype, size in mapping:
    with open(os.path.join(tmp_dir, f"icon_{size}.png"), "rb") as f:
        data = f.read()
    chunks.append(ostype + struct.pack(">I", len(data) + 8) + data)
body = b"".join(chunks)
icns = b"icns" + struct.pack(">I", len(body) + 8) + body
with open(out_path, "wb") as f:
    f.write(icns)
print(f"Packed {out_path} ({len(icns)} bytes, {len(chunks)} representations)")
PY

sips -g pixelWidth -g pixelHeight "$OUT_ICNS"
