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
case "$version-$platform" in
    0.0.27-linux-x86_64) sha=cf8ed8424b7a6bf28425c3464ba9f4d4c005bd0a3c424a14df612ece0e28878a ;;
    0.0.27-macos-arm64)  sha=cc95dee3f8a31e936fe7514a99278d6b0498cbb72079a117b37cb08515e1ce2a ;;
    0.0.25-linux-x86_64) sha=0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84 ;;
    0.0.25-macos-arm64)  sha=d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566 ;;
    0.0.23-linux-x86_64) sha=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a ;;
    0.0.23-macos-arm64)  sha=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355 ;;
    0.0.22-linux-x86_64) sha=f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b ;;
    0.0.22-macos-arm64)  sha=c25990eff1787df0a1be04a66173f5f46c32d0c9c90766ec3b28a70d6f17d5c4 ;;
    *) echo "Missing verified Blood release for $version on $platform" >&2; exit 1 ;;
esac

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
