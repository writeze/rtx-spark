#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_NAME="RTX Spark"
APP_BUNDLE="$ROOT_DIR/dist/${APP_NAME}.app"
CONTENTS="$APP_BUNDLE/Contents"
MACOS_DIR="$CONTENTS/MacOS"
RES_DIR="$CONTENTS/Resources"

# Ensure AppIcon.icns exists
if [ ! -f "$ROOT_DIR/assets/icons/AppIcon.icns" ]; then
  "$ROOT_DIR/scripts/make_icns.sh"
fi

rm -rf "$APP_BUNDLE"
mkdir -p "$MACOS_DIR" "$RES_DIR"

swiftc -O \
  -module-cache-path /tmp/swift-module-cache \
  -framework SwiftUI -framework AppKit \
  "$ROOT_DIR/macos/RTXSparkApp.swift" \
  -o "$MACOS_DIR/RTXSpark"

cp "$ROOT_DIR/assets/icons/AppIcon.icns" "$RES_DIR/AppIcon.icns"

# Bundle self-contained deployment payload for first-command in-app RTX bootstrap
mkdir -p "$RES_DIR/payload/daemon" "$RES_DIR/payload/scripts" "$RES_DIR/payload/assets/icons/brand"
DAEMON_PY_MODULES=(spark_daemon.py ssh_channel.py desktop_win.py)
for mod in "${DAEMON_PY_MODULES[@]}"; do
  if [ -f "$ROOT_DIR/daemon/$mod" ]; then
    cp "$ROOT_DIR/daemon/$mod" "$RES_DIR/payload/daemon/"
  else
    echo "[INFO] Optional daemon module not present yet, skipping: daemon/$mod"
  fi
done
cp "$ROOT_DIR/daemon/mobile_pwa.html" "$RES_DIR/payload/daemon/"
cp "$ROOT_DIR/scripts/install_windows_rtx.ps1" "$RES_DIR/payload/scripts/"
cp "$ROOT_DIR/assets/icons/AppIcon-1024.png" "$RES_DIR/payload/assets/icons/"
if [ -f "$ROOT_DIR/assets/icons/brand/rtx-spark-favicon.svg" ]; then
  cp "$ROOT_DIR/assets/icons/brand/rtx-spark-favicon.svg" "$RES_DIR/payload/assets/icons/brand/"
fi

cat > "$CONTENTS/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>zh_CN</string>
  <key>CFBundleLocalizations</key>
  <array>
    <string>zh_CN</string>
    <string>en</string>
  </array>
  <key>CFBundleExecutable</key>
  <string>RTXSpark</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundleIdentifier</key>
  <string>dev.rtxspark.macos</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>RTX Spark</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>2.0.0</string>
  <key>CFBundleVersion</key>
  <string>2.0.0</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>LSUIElement</key>
  <true/>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSLocalNetworkUsageDescription</key>
  <string>RTX Spark 需要访问本地网络以连接局域网内的 RTX 工作站，用于实时状态监测与受控任务派发。</string>
  <key>NSAppTransportSecurity</key>
  <dict>
    <key>NSAllowsLocalNetworking</key>
    <true/>
    <key>NSAllowsArbitraryLoads</key>
    <true/>
  </dict>
</dict>
</plist>
PLIST

codesign --force --deep --sign - --identifier dev.rtxspark.macos "$APP_BUNDLE" >/dev/null 2>&1 || true

echo "Built $APP_BUNDLE"
