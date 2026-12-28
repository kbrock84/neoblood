"""Exercise a real editor and Braki runner with a deterministic streaming ACP peer."""
import json
import os
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory
from time import sleep


def peer():
    def reply(req, **result):
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=result)), flush=True)

    def chunk(text):
        update = dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=text))
        print(json.dumps(dict(jsonrpc="2.0", method="session/update",
                              params=dict(sessionId="local", update=update))), flush=True)

    def step(stage, key, name, tool, text):
        line = json.dumps(dict(stage=stage, id=key, name=name, tool=tool, text=text)) + "\n"
        chunk(line[:9])
        chunk(line[9:])

    reply(json.loads(input()), protocolVersion=1, agentCapabilities={})
    req = json.loads(input())
    assert Path(req["params"]["cwd"]).resolve() == Path.cwd().resolve() != Path.home().resolve()
    reply(req, sessionId="local")
    req = json.loads(input())
    prompt = req["params"]["prompt"][0]["text"]
    assert "private buffer" not in prompt
    if prompt.endswith("rework"):
        assert 'opencode("Review"' in prompt and "Previous draft:" in prompt
        step(1, "save", "Record result", "run", "touch marker")
    elif prompt.endswith("invalid"):
        step(2, "gap", "Gap", "run", "false")
    else:
        assert prompt.endswith("inspect changes")
        step(1, "scope", "Pin revision", "run", "git rev-parse --short HEAD")
        while not (Path.home() / "release").exists():
            sleep(.04)
        step(2, "lint", "Lint", "run", "make check")
        step(2, "read", "Review", "opencode", "Review the diff at ${scope}")
        step(3, "join", "Summarize", "claude", "Summarize the changes.")
    reply(req, stopReason="end_turn")


if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions
from extensions import expect, repo, send, tm


def choose():
    expect("ACP PROVIDERS", "streamer")
    send("streamer", "Enter")
    expect("Describe a workflow", "streamer")


def check(root):
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    peer_cmd = [sys.executable, str(Path(__file__).resolve()), "peer"]
    (cfg / "tools.json").write_text(json.dumps({"agents": {"streamer": peer_cmd}}))
    (root / "note.txt").write_text("private buffer\n")
    tm("new-session", "-d", "-x", "138", "-y", "34",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("Space", "af")
        expect("Build a workflow")
        send("b")
        expect("ACP PROVIDERS", "streamer", "AGENTS  /  BRAKI")
        send("Escape")
        expect("Build a workflow", absent="ACP PROVIDERS")
        send("b")
        choose()
        send("do not send", "Escape")
        expect("NORMAL", "do not send")
        send(":q", "Enter")
        expect("Build a workflow", absent="Building")
        send("b")
        choose()
        send("inspect changes", "Escape")
        expect("NORMAL", "inspect changes")
        send(":w", "Enter")
        expect("Describe a workflow", "inspect changes", absent="Building")
        send("Enter")
        expect("Building", "Pin revision", "git rev-parse", absent="Summarize")
        send("r")
        expect("Building", absent="Start project workflow")
        send("x")
        expect("Cancelled", "i retry", absent="Plan ready")
        send("i")
        expect("Describe a workflow", "inspect changes")
        send("Enter")
        expect("Building", "Pin revision", absent="Summarize")
        (root / "release").touch()
        expect("Plan ready", "Pin revision", "Review", "Summarize", "OpenCode")
        send("k")
        expect("Review the diff at ${scope}")
        tm("resize-window", "-x", "69", "-y", "15")
        expect("Plan ready", "Review")
        tm("resize-window", "-x", "138", "-y", "34")
        send("e")
        expect("workflow-", "Draft / :w save")
        assert not list(root.glob("*.braki"))
        send(":w", "Enter")
        expect("Saved")
        graph, = root.glob("*.braki")
        assert "{scope} > {lint}, {read}" in graph.read_text()
        assert "{lint}, {read} > {join}" in graph.read_text()
        send("Space", "af")
        expect("Plan ready")
        send("i")
        expect("What should change?")
        send("rework", "Enter")
        expect("Plan ready", "Record result", absent="Summarize")
        send("r")
        expect("Start project workflow", "Allow once")
        send("d")
        expect("Declined", absent="Allow once")
        assert not (root / "marker").exists()
        send("n")
        expect("i retry", "Cancelled")
        send("n")
        expect("Plan ready", "Summarize")
        send("n")
        expect("Plan ready", "Record result")
        send("r")
        expect("Start project workflow", "Allow once")
        assert not (root / "marker").exists()
        send("y", "Enter")
        expect("touch marker", "Allow once")
        assert not (root / "marker").exists()
        send("y", "Enter")
        expect("1/1 done")
        assert (root / "marker").is_file()
        send("Escape")
        expect("NORMAL")
        send("Space", "wb")
        choose()
        send("invalid", "Enter")
        expect("Use consecutive stages", "i retry")
        send("i")
        expect("invalid", "Describe a workflow")
        send("Escape")
        expect("NORMAL", "Describe a workflow")
        send("Escape")
        expect("i retry")
        send("Escape")
        expect("NORMAL")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


def graphics(root):
    from graphics_pty import frames, session, wait_for

    (root / "release").unlink()
    with session(cols=120, rows=32, args=(str(root / "note.txt"),), HOME=str(root), quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"private buffer")
        os.write(fd, b" wb")
        wait_for(fd, b"streamer")
        os.write(fd, b"streamer\r")
        wait_for(fd, b"Describe a workflow")
        os.write(fd, b"inspect changes\r")
        partial = list(frames(wait_for(fd, b"f=24,")))
        assert partial and partial[-1][0]["c"] == "120"
        (root / "release").touch()
        # The status row is flushed before the renderer sends the image.
        ready = wait_for(fd, b"Plan ready")
        if b"f=24," not in ready:
            ready += wait_for(fd, b"f=24,")
        final = list(frames(ready))
        assert final and final[-1][1] != partial[-1][1]
        os.write(fd, b"\x1b")
        wait_for(fd, b"a=d,d=I")


with TemporaryDirectory(prefix="nb-builder-ui-") as tmp:
    extensions.root = Path(tmp)
    check(extensions.root)
    graphics(extensions.root)
    print("Streaming builder, graph review, source, revision, approval, execution and retry passed.")
