#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="$ROOT/.native/bin"
TMP_DIR="$ROOT/.native/downloads"
mkdir -p "$BIN_DIR" "$TMP_DIR"

download_and_verify() {
  local url="$1"
  local filename="$2"
  local sha256="$3"
  local path="$TMP_DIR/$filename"

  curl --fail --location --silent --show-error "$url" --output "$path"
  echo "$sha256  $path" | sha256sum --check --status
  printf '%s\n' "$path"
}

echo "Installing pinned Xray validator"
XRAY_ZIP="$(download_and_verify \
  "https://github.com/XTLS/Xray-core/releases/download/v26.11.9/Xray-linux-64.zip" \
  "Xray-linux-64.zip" \
  "b651f7e1d9966ee2c1b1ee1bf8b52c72771824d3065dce96bbc8bcc19ed95f82")"
unzip -p "$XRAY_ZIP" xray > "$BIN_DIR/xray"
chmod +x "$BIN_DIR/xray"
"$BIN_DIR/xray" version | head -n 1

echo "Installing pinned Mihomo validator"
MIHOMO_GZ="$(download_and_verify \
  "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.35/mihomo-linux-amd64-compatible-v1.19.35.gz" \
  "mihomo-linux-amd64-compatible-v1.19.35.gz" \
  "798912cbd19709af3851cfa774870c60750f6475d78dbf3379b56c68cd81ed6f")"
gzip --decompress --stdout "$MIHOMO_GZ" > "$BIN_DIR/mihomo"
chmod +x "$BIN_DIR/mihomo"
"$BIN_DIR/mihomo" -v

echo "Installing pinned sing-box validator"
SING_BOX_TAR="$(download_and_verify \
  "https://github.com/SagerNet/sing-box/releases/download/v1.14.9/sing-box-1.14.9-linux-amd64.tar.gz" \
  "sing-box-1.14.9-linux-amd64.tar.gz" \
  "24cadd90f6907ea0c5786a7dd61a3bfc1aa6b6fd0c4455fcf8737b57f6018f33")"
mkdir -p "$TMP_DIR/sing-box"
tar -xzf "$SING_BOX_TAR" -C "$TMP_DIR/sing-box"
SING_BOX_BIN="$(find "$TMP_DIR/sing-box" -type f -name sing-box -print -quit)"
test -n "$SING_BOX_BIN"
install -m 0755 "$SING_BOX_BIN" "$BIN_DIR/sing-box"
"$BIN_DIR/sing-box" version
