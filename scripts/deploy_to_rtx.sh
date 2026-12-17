#!/usr/bin/env bash
set -euo pipefail

# One-step interactive SSH deploy from macOS to a Windows RTX workstation.
# Uses your normal interactive SSH login (does NOT touch or upgrade any read-only monitor key).
#
# Usage:
#   ./scripts/deploy_to_rtx.sh <user@rtx-lan-ip> [media_root_1] [media_root_2 ...]
# Example:
#   ./scripts/deploy_to_rtx.sh alice@192.168.1.50 "D:\Media" "C:\Users\alice\Desktop"

if [ $# -lt 1 ]; then
  echo "Usage: $0 <user@rtx-host> [media_root ...]" >&2
  exit 1
fi

TARGET="$1"
shift
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "1/3 Creating target directories on ${TARGET}..."
ssh "$TARGET" 'powershell.exe -NoProfile -Command "New-Item -ItemType Directory -Force -Path \"$env:USERPROFILE\rtx-spark\daemon\",\"$env:USERPROFILE\rtx-spark\scripts\",\"$env:USERPROFILE\rtx-spark\assets\icons\" | Out-Null"'

echo "2/3 Copying daemon, PWA, icon, and Windows installer..."
scp "$ROOT_DIR/daemon/spark_daemon.py" "$ROOT_DIR/daemon/mobile_pwa.html" "${TARGET}:rtx-spark/daemon/"
scp "$ROOT_DIR/assets/icons/AppIcon-1024.png" "${TARGET}:rtx-spark/assets/icons/"
scp "$ROOT_DIR/scripts/install_windows_rtx.ps1" "${TARGET}:rtx-spark/scripts/"

MEDIA_ARGS=""
if [ $# -gt 0 ]; then
  JOINED=""
  for m in "$@"; do
    ESCAPED="${m//\'/\'\'}"
    if [ -n "$JOINED" ]; then JOINED="${JOINED},"; fi
    JOINED="${JOINED}'${ESCAPED}'"
  done
  MEDIA_ARGS="-MediaRoots ${JOINED}"
fi

echo "3/3 Starting RTX Spark Daemon on Windows (LAN-only firewall + token)..."
ssh -t "$TARGET" "powershell.exe -ExecutionPolicy Bypass -File \"\$env:USERPROFILE\\rtx-spark\\scripts\\install_windows_rtx.ps1\" -RegisterStartup ${MEDIA_ARGS}"
