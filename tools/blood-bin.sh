#!/usr/bin/env bash
# Download official binaries for this checkout only. User overrides bypass the
# host detection and download, including on machines without a release build.
set -euo pipefail
name=$1
case "$name" in
    bgrep) tool=${BGREP:-} ;;
    bdiff) tool=${BDIFF:-} ;;
    *) echo 'Expected bgrep or bdiff' >&2; exit 2 ;;
esac
mkdir -p .blood/bin
if [[ -z "$tool" ]]; then
    read -r _ version baseline avx2 apple < <(awk -v name="$name" '$1 == name {print}' tools/binaries.lock)
    case "$(uname -sm)" in
        "Linux x86_64")
            platform=linux-x64-baseline
            sha=$baseline
            if grep -qw avx2 /proc/cpuinfo; then platform=linux-x64; sha=$avx2; fi ;;
        "Darwin arm64") platform=macos-arm64; sha=$apple ;;
        *) echo "Supply an absolute path via BGREP and BDIFF for this host" >&2; exit 1 ;;
    esac
    [[ $sha =~ ^[0-9a-f]{64}$ && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
    key="$name-$version-$platform"
    tool="$PWD/.blood/$key/$name"
    if [[ ! -x "$tool" ]]; then
        tmp=$(mktemp -d .blood/binary.XXXXXXXX)
        trap 'rm -rf -- "$tmp"' EXIT
        echo "Fetching $key"
        curl -fsSL --retry 3 "https://anoma.ly/release/$name/files/$sha/$key.tar.gz" -o "$tmp/archive"
        (cd "$tmp" && echo "$sha  archive" | shasum -a 256 -c - >&2)
        mkdir "$tmp/files"
        tar xzf "$tmp/archive" -C "$tmp/files" "$name" LICENSE UNICODE-LICENSE.txt
        mkdir -p ".blood/$key"
        mv -f "$tmp/files/"* ".blood/$key/"
    fi
fi
link=".blood/bin/$name"
[[ "$tool" = /* && -f "$tool" && -x "$tool" && "$tool" != "$PWD/$link" ]] || { echo "Supply an absolute executable for $name" >&2; exit 1; }
if [[ -e "$link" && ! -L "$link" ]]; then
    echo "Refusing to replace $link" >&2
    exit 1
fi
ln -sfn "$tool" "$link"
