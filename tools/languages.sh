#!/usr/bin/env bash
# Private language tools for Neoblood. Keep user config and system packages intact.
set -euo pipefail
node -e 'if (parseInt(process.version.slice(1)) < 22) process.exit(1)' || { echo "Use Node.js 22+"; exit 1; }
root="$HOME/.local/share/neoblood/languages-v1"
mkdir -p "$root/bin"
scratch=$(mktemp -d)
trap 'rm -f "$scratch/clang.zip" "$scratch/marksman"; rmdir "$scratch"' EXIT
fetch() {
    curl -fLsS --retry 3 "$1" -o "$2"
    echo "$3  $2" | shasum -a 256 -c -
}
platform=$(bash tools/platform.sh)
case "$platform" in
    macos-arm64)
        # Use clangd from the selected Xcode toolchain.
        ln -sfn "$(xcrun --find clangd)" "$root/bin/clangd"
        fetch https://github.com/artempyanykh/marksman/releases/download/2026-12-18/marksman-macos "$scratch/marksman" d4ac666180fa1489ac2a9018e0a767cea07805c0ffcb45890477abb4db66b7ab
        ;;
    linux-x86_64)
        fetch https://github.com/clangd/clangd/releases/download/23.1.0/clangd-linux-23.1.0.zip "$scratch/clang.zip" e53b1a96196095faedb7642cf64964f7fb9ad4a0c1f00dd2c172a3d9dcbafdfd
        unzip -qo "$scratch/clang.zip" -d "$root"
        ln -sfn ../clangd_23.1.0/bin/clangd "$root/bin/clangd"
        fetch https://github.com/artempyanykh/marksman/releases/download/2026-12-18/marksman-linux-x64 "$scratch/marksman" 17fefa47545f798cea8b92fe28a4a1e12c9bde016035c0f040a9cca363ca2f84
        ;;
    linux-arm64)
        clangd=$(command -v clangd) || { echo "Install your distribution's clangd for Linux ARM64." >&2; exit 1; }
        ln -sfn "$clangd" "$root/bin/clangd"
        fetch https://github.com/artempyanykh/marksman/releases/download/2026-12-18/marksman-linux-arm64 "$scratch/marksman" 63ee15f8e766cdc1dc9546a15755077af7adf02b46777eb3b579e9ad1b79e7d0
        ;;
esac
install -m 755 "$scratch/marksman" "$root/bin/marksman"
ln -sfn "$(command -v node)" "$root/bin/node"
# Install the same pins that the in-editor extension picker offers.
packages=()
while read -r spec; do packages+=("$spec"); done < <(node -e '
  const catalog = require("./extensions/catalog.json")
  for (const id of ["typescript","python","json","yaml","bash"]) {
    const { source,version,extra=[] } = catalog[id]
    console.log(source+"@"+version)
    for (const other of extra) console.log(other)
  }')
[[ ${#packages[@]} -ge 5 ]]
npm install --prefix "$root" --no-audit --no-fund --ignore-scripts --save-exact "${packages[@]}"
"$root/bin/clangd" --version
DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 "$root/bin/marksman" --version
