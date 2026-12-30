"""Opt-in ACP handshakes only. Never send a prompt or file context."""
import argparse
import json
from pathlib import Path
import socket
import sys
import subprocess
import tempfile

binary = Path(__file__).resolve().parents[1] / "neoblood"
defaults = ("opencode", "codex", "claude")
presets = defaults + ("cursor",)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("providers", nargs="*", metavar="PROVIDER", help=", ".join(presets))
options = parser.parse_args()
providers = options.providers or defaults
if not set(providers) <= set(presets):
    parser.error("choose from " + ", ".join(presets))

def native(provider):
    with tempfile.TemporaryDirectory() as directory:
        client, peer = socket.socketpair()
        with client, peer, subprocess.Popen([binary, "--adapter-job"], stdin=peer, stdout=peer, cwd=directory,
                                             start_new_session=True) as process:
            peer.close()
            client.settimeout(70)
            request = dict(id=1, op=":acp", arg=provider, source="", path="", at=0, rev=0)
            ready = False
            try:
                client.sendall(json.dumps(request).encode() + b"\n")
                with client.makefile("rb") as reader:
                    for line in reader:
                        msg = json.loads(line)
                        ready |= msg["text"] == "+ Session ready"
                        if msg["tag"] == "error":
                            print(provider, msg["text"])
                            return False
                        if msg["tag"] == "done" and ready:
                            print(provider, "Session ready")
                            return True
                return False
            finally:
                client.close()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()


if not binary.is_file():
    sys.exit("Build Neoblood first with make build")
sys.exit(0 if all([native(provider) for provider in providers]) else 1)
