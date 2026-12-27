#!/usr/bin/env bash
# Build one pinned CLI, keeping sources and extra compilers temporary.
set -euo pipefail
tool=$1
case "$tool" in
    braki)
        repo=braki
        rev=09a55ca3bfd1deffe82879350dd7970c1b27f3c6
        version=0.0.20
        sha=84c56ebaf9043debfb346ecb1e1463bfe58f95ad533884f2b26b890d7d7d91c7
        ;;
    drip)
        repo=drip.blood
        rev=82c44dbaa696c531302b1a6b93a7592472e0cfbf
        version=0.0.23
        sha=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a
        ;;
    *) echo "Expected braki or drip" >&2; exit 2 ;;
esac

root="$PWD/.blood"
key="$tool-$rev-$version"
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
    url="https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-linux-x86_64.tar.gz"
    curl -fsSL --retry 3 "$url" -o blood.tar.gz
    echo "$sha  blood.tar.gz" | sha256sum -c -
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
mv -T "$stage/$tool" "$root/$key"
ln -s "../$key" "$stage/link"
mv -T "$stage/link" "$root/bin/$tool"
