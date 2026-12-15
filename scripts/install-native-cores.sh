#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="$ROOT/.native/bin"
TMP_DIR="$ROOT/.native/downloads"
PIN_FILE="$ROOT/ci/native-cores.json"

mkdir -p "$BIN_DIR" "$TMP_DIR"

json_value() {
  python - "$PIN_FILE" "$1" <<'PY'
import json
import sys
from pathlib import Path

value = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
for segment in sys.argv[2].split("."):
    value = value[segment]
print(value)
PY
}

download_and_verify() {
  local url="$1"
  local filename="$2"
  local sha256="$3"
  local path="$TMP_DIR/$filename"

  curl --fail --location --silent --show-error "$url" --output "$path"
  echo "$sha256  $path" | sha256sum --check --status
  printf '%s\n' "$path"
}

echo "Installing pinned Xray validator $(json_value validators.xray.version)"
XRAY_ZIP="$(download_and_verify \
  "$(json_value validators.xray.asset)" \
  "Xray-linux-64.zip" \
  "$(json_value validators.xray.sha256)")"
unzip -p "$XRAY_ZIP" xray > "$BIN_DIR/xray"
chmod +x "$BIN_DIR/xray"
"$BIN_DIR/xray" version | head -n 1

echo "Installing pinned Mihomo validator $(json_value validators.mihomo.version)"
MIHOMO_GZ="$(download_and_verify \
  "$(json_value validators.mihomo.asset)" \
  "mihomo-linux-amd64-compatible.gz" \
  "$(json_value validators.mihomo.sha256)")"
gzip --decompress --stdout "$MIHOMO_GZ" > "$BIN_DIR/mihomo"
chmod +x "$BIN_DIR/mihomo"
"$BIN_DIR/mihomo" -v

echo "Installing pinned sing-box validator $(json_value validators.sing_box.version)"
SING_BOX_TAR="$(download_and_verify \
  "$(json_value validators.sing_box.asset)" \
  "sing-box-linux-amd64.tar.gz" \
  "$(json_value validators.sing_box.sha256)")"
mkdir -p "$TMP_DIR/sing-box"
tar -xzf "$SING_BOX_TAR" -C "$TMP_DIR/sing-box"
SING_BOX_BIN="$(find "$TMP_DIR/sing-box" -type f -name sing-box -print -quit)"
test -n "$SING_BOX_BIN"
install -m 0755 "$SING_BOX_BIN" "$BIN_DIR/sing-box"
"$BIN_DIR/sing-box" version
