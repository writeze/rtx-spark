#!/usr/bin/env bash
set -euo pipefail

# One-step interactive SSH deploy from macOS to a Windows RTX workstation.
# Uses your normal interactive SSH login (does NOT touch or upgrade any read-only monitor key).
#
# Usage:
#   ./scripts/deploy_to_rtx.sh [--lan] <user@rtx-lan-ip> [media_root_1] [media_root_2 ...]
# Example:
#   ./scripts/deploy_to_rtx.sh alice@192.168.1.50 "D:\Media" "C:\Users\alice\Desktop"

LAN_ARG=""
if [[ ${1:-} == --lan ]]; then LAN_ARG="-Lan"; shift; fi
if [ $# -lt 1 ]; then
  echo "Usage: $0 [--lan] <user@rtx-host> [media_root ...]" >&2
  exit 1
fi

TARGET="$1"
shift
if [[ ${1:-} == --lan ]]; then LAN_ARG="-Lan"; shift; fi
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "1/3 Creating target directories on ${TARGET}..."
encode_powershell() {
  printf '%s' "$1" | iconv -f UTF-8 -t UTF-16LE | base64 | tr -d '\r\n'
}
SETUP='foreach ($sub in @("daemon","scripts","assets\icons")) { New-Item -ItemType Directory -Force -Path (Join-Path $env:USERPROFILE "rtx-spark\$sub") | Out-Null }'
ssh "$TARGET" "powershell.exe -NoProfile -EncodedCommand $(encode_powershell "$SETUP")"

echo "2/3 Copying daemon, PWA, icon, and Windows installer..."
DAEMON_PY_MODULES=(spark_daemon.py ssh_channel.py desktop_win.py)
DAEMON_UPLOAD_FILES=("$ROOT_DIR/daemon/mobile_pwa.html")
for mod in "${DAEMON_PY_MODULES[@]}"; do
  if [ -f "$ROOT_DIR/daemon/$mod" ]; then
    DAEMON_UPLOAD_FILES=("$ROOT_DIR/daemon/$mod" "${DAEMON_UPLOAD_FILES[@]}")
  else
    echo "[INFO] Optional daemon module not present yet, skipping: daemon/$mod"
  fi
done
scp "${DAEMON_UPLOAD_FILES[@]}" "${TARGET}:rtx-spark/daemon/"
scp "$ROOT_DIR/assets/icons/AppIcon-1024.png" "${TARGET}:rtx-spark/assets/icons/"
scp "$ROOT_DIR/scripts/install_windows_rtx.ps1" "${TARGET}:rtx-spark/scripts/"

MEDIA_ARGS=""
if [ $# -gt 0 ]; then
  JOINED=""
  for m in "$@"; do
    DATA=$(printf '%s' "$m" | base64 | tr -d '\r\n')
    if [ -n "$JOINED" ]; then JOINED="${JOINED},"; fi
    JOINED="${JOINED}([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$DATA')))"
  done
  MEDIA_ARGS="-MediaRoots ${JOINED}"
fi

echo "3/3 Starting RTX Spark Daemon on Windows..."
# Avoid a second round of quoting by the remote login shell.
COMMAND="& (Join-Path \$env:USERPROFILE 'rtx-spark\\scripts\\install_windows_rtx.ps1') -RegisterStartup ${LAN_ARG} ${MEDIA_ARGS}"
ENCODED=$(encode_powershell "$COMMAND")
ssh -t "$TARGET" "powershell.exe -NoProfile -ExecutionPolicy Bypass -EncodedCommand $ENCODED"
