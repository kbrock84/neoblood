"""Drive a live editor, two scripted ACP sessions and the bundled Braki CLI."""
import json
import os
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory
from time import sleep


def peer(name):
    def reply(**result):
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=result)), flush=True)

    def emit(**row):
        data = json.dumps(row) + "\n"
        update = dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=data))
        print(json.dumps(dict(jsonrpc="2.0", method="session/update",
                              params=dict(sessionId=name, update=update))), flush=True)

    req = json.loads(input())
    if name == "offline":
        return
    reply(protocolVersion=1, agentCapabilities={})
    req = json.loads(input())
    reply(sessionId=name)
    for turn, line in enumerate(sys.stdin):
        req = json.loads(line)
        text = req["params"]["prompt"][0]["text"]
        assert "private buffer" not in text
        if name == "helper":
            assert "Workflow-first chat" not in text and text.endswith("Plan a safe check")
            assert "chat secret" not in text and "driver" not in text
            emit(stage=1, id="helper", name="Helper step", tool="run", text="echo child")
        elif turn == 0 and text.endswith("crowded"):
            emit(stage=1, id="saved", name="Retained plan", tool="run", text="echo saved")
        elif turn == 0 and text.endswith("draft task"):
            assert "Build a complete workflow" in text
            emit(stage=1, id="hold", name="Waiting", tool="run", text="echo ignored")
            sleep(15)
        elif turn == 0:
            assert text == "chat secret"
            emit(message="ordinary reply")
        elif turn == 1:
            assert "Build a complete workflow" in text and text.endswith("first task")
            emit(stage=1, id="pr", name="PR link", tool="input", text="https://github.com/kbrock84/neoblood/pull/175")
            emit(stage=2, id="one", name="My step", tool="run", text="echo finished ${pr}")
            while not (Path.home() / "release").exists():
                sleep(.03)
        elif turn == 2:
            assert "Last workflow status: done" in text and text.endswith("why")
            emit(message="Just explaining")
        elif turn == 3 or turn == 4:
            assert "helper" in text
            emit(delegate="helper", text="Plan a safe check")
        elif turn == 5:
            emit(stage=1, id="stale", name="Partial", tool="run", text="echo stale")
            emit(delegate="helper", text="Plan a safe check")
        elif turn == 6:
            assert "Validation failed" in text
            emit(delegate="unknown", text="Plan a safe check")
        elif turn == 7:
            emit(delegate="offline", text="Plan while offline")
        elif turn == 8:
            assert "Workflow mode is off" in text
            emit(message="back to ordinary")
        else:
            raise AssertionError(text)
        reply(stopReason="end_turn")


if len(sys.argv) > 1:
    peer(sys.argv[1])
    sys.exit()

import extensions
from extensions import expect, repo, send, tm


def setup(root):
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    cmd = [sys.executable, str(Path(__file__).resolve())]
    (cfg / "tools.json").write_text(json.dumps({"agents": {n: cmd + [n] for n in ("driver", "helper", "offline")}}))
    (root / "note.txt").write_text("private buffer\n")


def check(root):
    tm("new-session", "-d", "-x", "138", "-y", "34",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("C-l")
        expect("ACP PROVIDERS", "driver")
        send("driver", "Enter")
        expect("INSERT", "driver")
        send("chat secret", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("ordinary reply", "ready")
        send("Space", "wf")
        expect("WORKFLOW", "driver")
        catalog = root / "catalog/models.json"
        catalog.parent.mkdir(exist_ok=True)
        catalog.write_text("invalid")
        send("i", "first task", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("braki harnesses", "ready", "first task")
        catalog.unlink()
        send("Enter")
        expect("BRAKI  /  BUILDER", "My step", "echo finished", absent="Start project workflow")
        send("Escape")
        expect("WORKFLOW", absent="BRAKI  /  BUILDER")
        (root / "release").touch()
        expect("Plan checked", "ready", absent="Start project workflow")
        send("Space", "af")
        expect("Start project workflow", "Chat ", "My step")
        send("y", "Enter")
        expect("Designer suggestion", "pull/175")
        send("BSpace", "6", "Enter")
        expect("Run once in project?", "echo finished", "pull/176")
        send("y", "Enter")
        expect("2/2 done", "return to chat")
        send("i")
        expect("INSERT", "WORKFLOW", "Braki run")
        send("why", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("Just explaining", "ready", absent="Start project workflow")
        send("i", "ask helper", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("Send this workflow brief", "Plan a safe check")
        send("n")
        expect("Delegation declined", "ready")
        send("i", "ask helper", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("Send this workflow brief", "Plan a safe check")
        send("y")
        expect("Start project workflow", "Helper step")
        send("d")
        expect("return to chat")
        send("i", "bad plan", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("listed delegate", "ready", absent="Start project workflow")
        send("i", "try offline", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("Send this workflow brief", "Plan while offline")
        send("y")
        expect("Designer offline", "Peer disconnected", "ready")
        send(":workflow off", "Enter")
        expect("Workflow off", absent="WORKFLOW")
        send("i", "last", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("back to ordinary", "ready")
        send("C-h", "C-l")
        expect("INSERT")
        send("Escape")
        expect("NORMAL")
        send("Space", "aj")
        expect("OPEN CHATS")
        send("Up", "Enter")
        expect("ACP PROVIDERS", "driver", "Draft only")
        send("driver", "Enter")
        expect("INSERT", "draft", absent="WORKFLOW")
        send("Escape")
        expect("NORMAL")
        send(":workflow on", "Enter")
        expect("WORKFLOW")
        send("i", "draft task", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("BRAKI  /  BUILDER", "Waiting", "echo ignored")
        send("x")
        expect("cancelled", absent="Start project workflow")
        send("C-h", ":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


def queue_limit(root):
    tm("new-session", "-d", "-x", "138", "-y", "34",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        for n in range(1, 9):
            send(":chat driver", "Enter")
            expect(f"{n} / {n}", "ACP driver  /  ready")
        send("C-l", "crowded", "Escape")
        expect("NORMAL", "crowded")
        send("Space", "wf")
        expect("WORKFLOW")
        send("Enter")
        expect("Task queue full", "plan kept")
        send("C-h", ":next", "Enter")
        expect("1 / 8")
        send(":cancel", "Enter")
        expect("cancelled")
        for _ in range(7):
            send(":next", "Enter")
        expect("8 / 8", "plan kept")
        send("Space", "af")
        expect("Start project workflow", "Retained plan")
        # Let Neoblood finish saving sessions before removing the test HOME.
        send("e")
        expect("private buffer", "NORMAL")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


# A normal exit persists chats. A fresh HOME keeps the queue test empty.
for scenario in (check, queue_limit):
    with TemporaryDirectory(prefix="nb-chat-workflow-") as tmp:
        extensions.root = Path(tmp)
        os.environ["BRAKI_HOME"] = str(extensions.root / "catalog")
        setup(extensions.root)
        scenario(extensions.root)
print("Chat toggle, streaming, real run, follow-up, delegation and ordinary ACP passed.")
