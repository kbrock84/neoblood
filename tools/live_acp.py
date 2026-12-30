"""Opt-in ACP handshakes only. Never send a prompt or file context."""
import argparse
import json
from pathlib import Path
import socket
import sys
import subprocess
import tempfile

worker = Path(__file__).resolve().parents[1] / "adapters/main.py"
defaults = ("opencode", "codex", "claude")
presets = defaults + ("cursor",)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--legacy", action="store_true", help="test the Python compatibility worker")
parser.add_argument("providers", nargs="*", metavar="PROVIDER", help=", ".join(presets))
options = parser.parse_args()
providers = options.providers or defaults
if not set(providers) <= set(presets):
    parser.error("choose from " + ", ".join(presets))

def native(provider):
    binary = worker.parents[1] / "neoblood"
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


if not options.legacy:
    if not (worker.parents[1] / "neoblood").is_file():
        sys.exit("Build Neoblood first with make build")
    sys.exit(0 if all([native(provider) for provider in providers]) else 1)


with tempfile.TemporaryDirectory() as directory:
    client, peer = socket.socketpair()
    with peer:
        process = subprocess.Popen([sys.executable, "-I", "-u", worker],
                                   stdin=peer, stdout=peer, cwd=directory)
    try:
        with client, client.makefile("rb") as reader:
            client.settimeout(70)
            pending = dict(enumerate(providers, start=1))
            ready = set()
            for task, name in pending.items():
                request = dict(id=task, op=":acp", arg=name, source="", path="", at=0, rev=0)
                client.sendall(json.dumps(request).encode() + b"\n")
            while pending:
                msg = json.loads(reader.readline())
                task = msg["id"]
                if msg["text"] == "+ Session ready":
                    ready.add(task)
                if msg["tag"] in ("error", "done"):
                    name = pending.pop(task)
                    if msg["tag"] == "error":
                        ready.discard(task)
                        print(name, msg["text"], flush=True)
                    elif task in ready:
                        print(name, "Session ready", flush=True)
            if len(ready) != len(providers):
                raise SystemExit("ACP handshake failed")
    finally:
        process.wait(timeout=6)
