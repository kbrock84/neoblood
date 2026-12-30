#!/usr/bin/env bash
# Use the same executable as a normal launch. Optional clients stay private to this process.
set -euo pipefail
tools="$HOME/.local/share/neoblood/clients-v1"
if [[ ${1:-} == install ]]; then
    command -v node >/dev/null || { echo "Use Node.js 22+." >&2; exit 1; }
    target=$(bash tools/platform.sh)
    case "$target" in
        linux-x86_64) target=linux-x64 ;;
        macos-arm64) target=darwin-arm64 ;;
    esac
    packages=()
    while read -r name version; do
        packages+=("${name/PLATFORM/$target}@$version")
    done < tools/clients.lock
    npm install --prefix "$tools" --no-audit --no-fund --ignore-scripts --save-exact "${packages[@]}"
    mkdir -p "$tools/bin"
    ln -sfn "$(command -v node)" "$tools/bin/node"
    exit
fi
exec bash tools/neoblood --demo
