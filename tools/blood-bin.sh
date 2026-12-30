#!/usr/bin/env bash
# Download official binaries for this checkout only. User overrides bypass the
# host detection and download, including on machines without a release build.
set -euo pipefail
name=$1
case "$name" in
    bgrep)
        version=0.1.9
        tool=${BGREP:-}
        baseline=5978cab207bc2549862cc77b6cad35e3d65152338894b054bedbbc08f52f4802
        avx2=329abdc0d96467cb97d56cbfdc4f8c64dff051c97ae284deccbf1e81ac6d37fb
        apple=dee688d0274f37107aac96eafc5f37cba7df2dbac00aa06e11bc685c518c37d1 ;;
    bdiff)
        version=0.2.3
        tool=${BDIFF:-}
        baseline=6b31becdeb24bfbe01e07db2b17e50bd51c1e8a1a8bbcfad7e912bf2e41e80fe
        avx2=92367abea7a68dbb9edf1ae4f6e6d8b837afddb7a297a1764a532da2a3359eb4
        apple=7c450f7bcfaa6114b34a739760f8db919687e616243263a175ca1d3cadf923ee ;;
    *) echo 'Expected bgrep or bdiff' >&2; exit 2 ;;
esac
mkdir -p .blood/bin
if [[ -z "$tool" ]]; then
    case "$(uname -sm)" in
        "Linux x86_64")
            platform=linux-x64-baseline
            sha=$baseline
            if grep -qw avx2 /proc/cpuinfo; then platform=linux-x64; sha=$avx2; fi ;;
        "Darwin arm64") platform=macos-arm64; sha=$apple ;;
        *) echo "Supply an absolute path via BGREP and BDIFF for this host" >&2; exit 1 ;;
    esac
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
