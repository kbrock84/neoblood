#!/usr/bin/env bash
# Canonical Blood release ID used by the compiler, bundled tools and demos.
set -eu
host=$(uname -sm)
case "$host" in
    "Linux x86_64") echo linux-x86_64 ;;
    "Linux aarch64"|"Linux arm64") echo linux-arm64 ;;
    "Darwin arm64") echo macos-arm64 ;;
    *) echo "Unsupported host $host. Use Linux x86-64, Linux ARM64 or Apple Silicon macOS." >&2; exit 1 ;;
esac
