#!/usr/bin/env bash
# Use the same executable as a normal launch. Optional clients stay private to this process.
set -euo pipefail
tools="$HOME/.local/share/neoblood/clients-v1"
if [[ ${1:-} == install ]]; then
    command -v node >/dev/null || { echo "Use Linux Node.js 22+ in WSL." >&2; exit 1; }
    npm install --prefix "$tools" --no-audit --no-fund --ignore-scripts --save-exact \
        @opencode/cli-linux-x64@2.6.7 @agentclientprotocol/codex-acp@2.18.0 \
        @agentclientprotocol/claude-agent-acp@0.119.2
    mkdir -p "$tools/bin"
    ln -sfn "$(command -v node)" "$tools/bin/node"
    exit
fi
exec bash tools/neoblood --demo
