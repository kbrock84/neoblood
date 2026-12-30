#!/usr/bin/env bash
# Default file and content search. Override per job in ~/.config/neoblood/tools.json.
set -euo pipefail
mkdir -p .blood/bin
if [[ -n "${BGREP:-}" ]]; then
    tool=$BGREP
else
    case "$(uname -sm)" in
        "Linux x86_64")
            platform=linux-x64-baseline
            sha=5978cab207bc2549862cc77b6cad35e3d65152338894b054bedbbc08f52f4802
            if grep -qw avx2 /proc/cpuinfo; then
                platform=linux-x64
                sha=329abdc0d96467cb97d56cbfdc4f8c64dff051c97ae284deccbf1e81ac6d37fb
            fi ;;
        "Darwin arm64")
            platform=macos-arm64
            sha=dee688d0274f37107aac96eafc5f37cba7df2dbac00aa06e11bc685c518c37d1 ;;
        *) echo 'Set BGREP to an installed bgrep or rg-compatible executable' >&2; exit 1 ;;
    esac
    key="bgrep-0.1.9-$platform"
    tool="$PWD/.blood/$key/bgrep"
    if [[ ! -x "$tool" ]]; then
        tmp=$(mktemp -d .blood/bgrep.XXXXXXXX)
        trap 'rm -rf -- "$tmp"' EXIT
        echo "Fetching Blood search tool $key"
        curl -fsSL --retry 3 "https://anoma.ly/release/bgrep/files/$sha/$key.tar.gz" -o "$tmp/archive"
        (cd "$tmp" && echo "$sha  archive" | shasum -a 256 -c - >&2)
        mkdir "$tmp/files"
        tar xzf "$tmp/archive" -C "$tmp/files" bgrep LICENSE UNICODE-LICENSE.txt
        mv "$tmp/files" ".blood/$key"
    fi
fi
[[ "$tool" = /* && -f "$tool" && -x "$tool" ]] || { echo 'Set BGREP to an absolute executable path' >&2; exit 1; }
if [[ -e .blood/bin/bgrep && ! -L .blood/bin/bgrep ]]; then
    echo 'Refusing to replace .blood/bin/bgrep' >&2
    exit 1
fi
ln -sfn "$tool" .blood/bin/bgrep
