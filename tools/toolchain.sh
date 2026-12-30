#!/usr/bin/env bash
# With no argument, prepare the editor and its runtime tools. Other builds
# request their own version and receive an absolute path without changing it.
set -euo pipefail
unset BLOOD_TOOLCHAIN
root="$PWD/.blood"
version=${1:-$(sed -n 's/^ *toolchain: "\([0-9.]*\)"$/\1/p' package.blood)}
case "$(uname -sm)" in
    "Linux x86_64") platform=linux-x86_64 ;;
    "Darwin arm64") platform=macos-arm64 ;;
    *) echo "Use Linux x86-64 or Apple Silicon macOS" >&2; exit 1 ;;
esac
sha=$(awk -v file="blood-$version-$platform.tar.gz" '$2 == file {print $1}' tools/blood.sha256)
if [[ ! $sha =~ ^[0-9a-f]{64}$ ]]; then
    echo "Missing verified Blood release for $version on $platform" >&2
    exit 1
fi

cache="$root/toolchains/$version-$platform"
# Probe outside the project so an unrelated launcher never interprets its pin.
matches() {
    [[ -x "$1" && $(cd / && "$1" --version 2>/dev/null) == "blood $version "* ]]
}
compiler="$cache/blood"
if ! matches "$compiler"; then
    compiler="${BLOOD_HOME:-$HOME/.blood}/toolchains/v$version/blood"
    if ! matches "$compiler"; then
        compiler=$(command -v blood || true)
    fi
fi
if ! matches "$compiler"; then
    echo "Fetching Blood $version for $platform into .blood/toolchains" >&2
    mkdir -p "$root/toolchains"
    stage=$(mktemp -d "$root/toolchains/download.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    url="https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-$platform.tar.gz"
    curl -fsSL --retry 3 "$url" -o "$stage/blood.tar.gz"
    (cd "$stage" && echo "$sha  blood.tar.gz" | shasum -a 256 -c - >&2)
    mkdir "$stage/release"
    tar -xzf "$stage/blood.tar.gz" -C "$stage/release"
    matches "$stage/release/blood" || { echo "Unexpected Blood version" >&2; exit 1; }
    if [[ ! -d "$cache" ]]; then mv "$stage/release" "$cache"; fi
    compiler="$cache/blood"
    matches "$compiler" || { echo "Check the compiler cache at $cache" >&2; exit 1; }
fi
compiler=$(realpath "$compiler")
if [[ $# -gt 0 ]]; then printf '%s\n' "$compiler"; exit; fi

mkdir -p "$root/bin"
link="$root/bin/blood"
if [[ -e "$link" && ! -L "$link" ]]; then
    echo "Refusing to replace $link. Set BLOOD=/path/to/blood to skip setup." >&2
    exit 1
fi
if [[ -L "$link" ]]; then
    if [[ $(readlink "$link") == "$compiler" ]]; then exit; fi
    unlink "$link"
fi
ln -s "$compiler" "$link"
