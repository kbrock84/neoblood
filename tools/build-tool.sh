#!/usr/bin/env bash
# Build one pinned CLI, keeping only the executable and cached compiler.
set -euo pipefail
tool=$1
case "$tool" in
    braki)
        repo=braki
        rev=9402819994286163d7eaf40ea6c338c9f4d46e4f
        version=0.0.25
        ;;
    drip)
        repo=drip.blood
        rev=82c44dbaa696c531302b1a6b93a7592472e0cfbf
        version=0.0.23
        ;;
    *) echo "Expected braki or drip" >&2; exit 2 ;;
esac

case "$(uname -sm)" in
    "Linux x86_64") platform=linux-x86_64 ;;
    "Darwin arm64") platform=macos-arm64 ;;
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
    echo "Braki needs Node.js 22.12+ on PATH or NODE=/path/to/node. Use make build for the editor alone." >&2
    exit 1
fi
echo "Building $repo at $rev with Blood $version"
unset BLOOD_TOOLCHAIN
compiler=$(bash tools/toolchain.sh "$version")
stage=$(mktemp -d "$root/build-$tool.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cd "$stage"
git init -q --bare source.git
git -C source.git fetch -q --no-tags --depth=1 "https://github.com/kbrock84/$repo.git" "$rev"
mkdir src
git -C source.git archive "$rev" | tar -x -C src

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
# Both renames stay within .blood. Never move into a directory target.
for target in "$root/$key" "$root/bin/$tool"; do
    [[ ! -d "$target" ]] || { echo "Unexpected directory $target" >&2; exit 1; }
done
mv -f "$stage/$tool" "$root/$key"
mv -f "$stage/link" "$root/bin/$tool"
