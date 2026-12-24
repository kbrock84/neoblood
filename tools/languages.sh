#!/usr/bin/env bash
# Private Linux x64 tools for Neoblood. Keep user config and system packages intact.
set -euo pipefail
[[ $(uname -sm) == "Linux x86_64" ]] || { echo "Requires Linux x86-64"; exit 1; }
node -e 'if (parseInt(process.version.slice(1)) < 22 || process.platform !== "linux") process.exit(1)' || { echo "Use Linux Node.js 22+"; exit 1; }
root="$HOME/.local/share/neoblood/languages-v1"
mkdir -p "$root/bin"
scratch=$(mktemp -d)
trap 'rm -f "$scratch/clang.zip" "$scratch/marksman"; rmdir "$scratch"' EXIT
fetch() {
    curl -fLsS --retry 3 "$1" -o "$2"
    echo "$3  $2" | sha256sum -c -
}
fetch https://github.com/clangd/clangd/releases/download/23.1.0/clangd-linux-23.1.0.zip "$scratch/clang.zip" e53b1a96196095faedb7642cf64964f7fb9ad4a0c1f00dd2c172a3d9dcbafdfd
unzip -qo "$scratch/clang.zip" -d "$root"
ln -sfn ../clangd_23.1.0/bin/clangd "$root/bin/clangd"
fetch https://github.com/artempyanykh/marksman/releases/download/2026-12-18/marksman-linux-x64 "$scratch/marksman" 17fefa47545f798cea8b92fe28a4a1e12c9bde016035c0f040a9cca363ca2f84
install -m 755 "$scratch/marksman" "$root/bin/marksman"
ln -sfn "$(command -v node)" "$root/bin/node"
npm install --prefix "$root" --no-audit --no-fund --ignore-scripts --save-exact \
    typescript@5.9.3 typescript-language-server@6.1.0 pyright@1.1.414 \
    vscode-langservers-extracted@4.10.0 yaml-language-server@2.0.0 bash-language-server@5.8.1
"$root/bin/clangd" --version
DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 "$root/bin/marksman" --version
