"""Replay Cursor-shaped tool requests through the real editor. Never run a tool."""
import json
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from peer import read, reply, sid, update


def provider():
    def ask(number, tool, decision):
        options = [dict(kind=kind, name=name, optionId=f"{kind}-{number}") for kind, name in (
            ("allow_always", "Always"), ("allow_once", "Allow once"), ("reject_once", "No"))]
        reply(id=number, method="session/request_permission",
              params=dict(sessionId=sid, toolCall=tool, options=options))
        answer = read()
        assert answer["id"] == number
        result = dict(outcome="selected", optionId=f"{decision}-{number}") if decision else dict(outcome="cancelled")
        assert answer["result"]["outcome"] == result

    def event(event_type, session=sid, **fields):
        reply(method="session/update", params=dict(sessionId=session, update=dict(
            sessionUpdate=event_type, toolCallId="long", **fields)))

    reply(id=read()["id"], result={"protocolVersion": 1})
    reply(id=read()["id"], result={"sessionId": sid})
    turn = read()
    assert turn["method"] == "session/prompt"
    for i in (1, 2):
        ask(i, dict(toolCallId=str(i), title="Read metadata", rawInput={"request": i}), "allow_once")
    event("tool_call", title="Build sample", kind="execute", rawInput={"command": "superseded"})
    event("tool_call_update", rawInput={"command": "echo " + "b" * 2600 + " END_OF_REQUEST"})
    event("tool_call_update", session="another", rawInput={"command": "foreign"})
    ask(3, dict(toolCallId="long", rawInput=None), "allow_once")
    ask(4, dict(toolCallId="other", title="Second action", kind="execute", rawInput={"command": "echo test"}), "reject_once")
    update("decisions received")
    reply(id=turn["id"], result={"stopReason": "end_turn"})
    turn = read()
    assert turn["method"] == "session/prompt"
    ask(5, dict(toolCallId="long"), None)  # An ID cannot reuse the previous turn.
    ask(6, dict(toolCallId="empty", title="No input", kind="execute"), None)
    update("same conversation")
    reply(id=turn["id"], result={"stopReason": "end_turn"})
    read()


def exercise(root):
    editor.root = root
    config = root / ".config/neoblood"
    config.mkdir(parents=True)
    client = [sys.executable, str(Path(__file__).resolve()), "peer"]
    (config / "tools.json").write_text(json.dumps({"agents": {"cursor": client}}))
    tm("new-session", "-d", "-x", "118", "-y", "24",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} note; echo CLOSED; sleep 2")
    try:
        expect("NORMAL")
        send(":chat cursor first", "Enter")
        for i in (1, 2):
            screen = expect("Allow once? Read metadata", f'"request":{i}')
            assert screen.count("Allow once?") == 1
            send(":yes", "Enter")
        screen = expect(":permission review")
        assert screen.count("Approved once / Read metadata") == 2
        send(":yes", "Enter")
        expect("PERMISSION", "Space next", "Build sample", "echo b", absent="END_OF_REQUEST")
        send("y")
        expect("PERMISSION", "Space next")
        send("Escape")
        expect(":permission review", absent="PERMISSION")
        send("Space", "ap")
        expect("PERMISSION", "Space next")
        send("Space")
        expect("END_OF_REQUEST", "y allow once")
        tm("resize-window", "-x", "80", "-y", "16")
        expect("PERMISSION", "END_OF_REQUEST", "y allow once")
        send("k")
        expect("Space next", absent="END_OF_REQUEST")
        send("Space")
        expect("END_OF_REQUEST", "y allow once")
        tm("resize-window", "-x", "118", "-y", "24")
        expect("END_OF_REQUEST", "y allow once")
        send("y")
        expect("Approved once / Build sample", "Second action", "command")
        send("C-l", "draft", "Escape")
        expect("draft", "Space ap", "Enter send")
        send("Space", "ap")
        expect("PERMISSION", "y allow once", "echo test")
        send("n")
        expect("draft", "decisions received")
        send("C-h")
        expect("Declined / Second action", "decisions received", "reply in this session", absent="Allow once?")
        send(":say follow-up", "Enter")
        expect("same conversation", "missing tool details", "missing command", absent="Timed out")
    finally:
        tm("kill-server")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        provider()
    else:
        with TemporaryDirectory() as home:
            exercise(Path(home))
        print("Interactive ACP approvals, full command review and same-session follow-up passed.")
