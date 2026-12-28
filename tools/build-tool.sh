#!/usr/bin/env bash
# Build one pinned CLI, keeping sources and extra compilers temporary.
set -euo pipefail
tool=$1
case "$tool" in
    braki)
        repo=braki
        rev=833f9dc4a8b10ef2c902692b710b8c95e9732cab
        version=0.0.25
        mac_sha=d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566
        sha=0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84
        ;;
    drip)
        repo=drip.blood
        rev=82c44dbaa696c531302b1a6b93a7592472e0cfbf
        version=0.0.23
        mac_sha=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355
        sha=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a
        ;;
    *) echo "Expected braki or drip" >&2; exit 2 ;;
esac

case "$(uname -sm)" in
    "Linux x86_64") platform=linux-x86_64 ;;
    "Darwin arm64") platform=macos-arm64; sha=$mac_sha ;;
    *) echo "Use Linux x86-64 or Apple Silicon macOS" >&2; exit 1 ;;
esac
root="$PWD/.blood"
key="$tool-$rev-$version-$platform"
mkdir -p "$root/bin"
if [[ -x "$root/bin/$tool" && $(readlink "$root/bin/$tool") == "../$key" ]]; then
    echo "Using cached $tool at $rev"
    exit 0
fi

if [[ $tool == braki ]] && ! command -v "${NODE:-node}" >/dev/null; then
    echo "Braki's build needs Node.js 22.12+ on PATH or NODE=/path/to/node" >&2
    exit 1
fi
echo "Building $repo at $rev with Blood $version"
stage=$(mktemp -d "$root/build-$tool.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cd "$stage"
git init -q --bare source.git
git -C source.git fetch -q --no-tags --depth=1 "https://github.com/kbrock84/$repo.git" "$rev"
mkdir src
git -C source.git archive "$rev" | tar -x -C src

compiler="${BLOOD_HOME:-$HOME/.blood}/toolchains/v$version/blood"
if [[ ! -x "$compiler" ]]; then
    url="https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-$platform.tar.gz"
    curl -fsSL --retry 3 "$url" -o blood.tar.gz
    echo "$sha  blood.tar.gz" | shasum -a 256 -c -
    mkdir compiler
    tar -xzf blood.tar.gz -C compiler
    compiler="$stage/compiler/blood"
fi

cd src
if [[ $tool == braki ]]; then
    "${NODE:-node}" blood/assets.mjs
    cd blood
    entry=(braki_cli.main)
else
    entry=(--release)
fi
cp package.lock "$stage/locked"
"$compiler" pkg fetch
cmp "$stage/locked" package.lock
"$compiler" build "${entry[@]}" -o "$stage/$tool"
cmp "$stage/locked" package.lock
# A failed update must leave the previous executable usable.
ln -s "../$key" "$stage/link"
python3 - "$stage/$tool" "$root/$key" "$stage/link" "$root/bin/$tool" <<'PYTHON'
import os, sys
_, binary, target, link, launcher = sys.argv
os.replace(binary, target)
os.replace(link, launcher)
PYTHON
