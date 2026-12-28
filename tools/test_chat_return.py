"""Exercise the actual editor with disposable, account-free ACP providers."""
import json
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from peer import read, reply, update


def provider(name, record):
    def receive():
        msg = read()
        with record.open("a") as log:
            print(name, msg["method"], file=log)
        return msg

    request = receive()
    assert request["method"] == "initialize"
    load = name in ("cursor", "opencode")
    reply(id=request["id"], result={"protocolVersion": 1, "agentCapabilities": {"loadSession": load}})
    request = receive()
    if request["method"] == "session/load":
        assert load and request["params"]["sessionId"] == "local"
        if name == "opencode":
            reply(id=request["id"], error={"code": -32602, "message": "Unknown session"})
            return
        update("replayed history")
        reply(id=request["id"], result={})
    else:
        assert request["method"] == "session/new"
        reply(id=request["id"], result={"sessionId": "local"})
    while True:
        request = receive()
        assert request["method"] == "session/prompt"
        assert request["params"]["sessionId"] == "local"
        prompt = request["params"]["prompt"]
        assert len(prompt) == 1
        text = prompt[0]["text"]
        update(f"answer {name} {text}")
        reply(id=request["id"], result={"stopReason": "end_turn"})
        if name == "claude" and text == "first":
            return


def exercise(root):
    record = root / "calls"
    editor.root = root
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    names = ("cursor", "codex", "claude", "opencode")
    commands = {name: [sys.executable, str(Path(__file__).resolve()), name, str(record)] for name in names}
    (cfg / "tools.json").write_text(json.dumps({"agents": commands}))
    (root / "note.md").write_text("keep this file\n")
    tm("new-session", "-d", "-x", "144", "-y", "32",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} note.md; echo CLOSED; sleep 2")
    try:
        expect("NORMAL")
        # Another live conversation must never take focus over the visible chat.
        send(":chat codex first", "Enter")
        expect("answer codex first", "reply in this session")
        for name in ("cursor", "claude", "opencode", "codex"):
            if name == "codex":
                send("Space", "aj", "codex", "Enter")
                expect("answer codex first", "INSERT")
                send("C-h")
            else:
                send(f":chat {name} first", "Enter")
            if name == "claude":
                expect("Peer disconnected", "Ctrl-L reopen chat")
            else:
                expect(f"answer {name} first", "reply in this session")
                send(":cancel", "Enter")
                expect("Cancelled", "Ctrl-L reopen chat", absent="reply in this session")
            calls = record.read_text()
            send("Space", "aj")
            expect("OPEN CHATS", name, "/ reopen", "New chat")
            if name in ("cursor", "opencode"):
                send("Escape")
                expect("NORMAL", absent="OPEN CHATS")
                send("C-l")
            else:
                send(name, "Enter")
            expect(f"ACP {name}  /  draft", "INSERT", f"answer {name} first", absent="ACP PROVIDERS")
            send("second", "Escape")
            expect("Enter send", "second")
            assert record.read_text() == calls
            send("Enter")
            if name == "opencode":
                expect("draft kept", "second", "error")
                assert record.read_text().splitlines()[-1] == "opencode session/load"
                send("Enter")
            expect(f"answer {name} second", f"ACP {name}  /  ready", absent="replayed history")
            send("C-h")
            expected = "session/load" if name == "cursor" else "session/new"
            assert record.read_text().splitlines()[-2:] == [f"{name} {expected}", f"{name} session/prompt"]
        send("Space", "aj", "new", "Enter")
        expect("ACP PROVIDERS", "Cursor Agent")
        send("Escape")
        expect("NORMAL", absent="ACP PROVIDERS")
        send(":qa!", "Enter")
        expect("CLOSED")
        assert (root / "note.md").read_text() == "keep this file\n"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        provider(sys.argv[1], Path(sys.argv[2]))
    else:
        with TemporaryDirectory(prefix="nb-return-") as tmp:
            exercise(Path(tmp))
        print("Chat focus, cancellation, disconnect, session load and local transcript fallback passed.")
