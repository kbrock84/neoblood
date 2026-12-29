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
        screen = expect("Allow once? Read metadata", '"request":1', "Ctrl-L review")
        assert screen.count("Allow once?") == 1
        # Attaching a line and dismissing a picker must return typing to
        # the draft. Neither action is a request to review a tool.
        send("Space", "ai")
        expect("INSERT", "@note#L1", '"request":1', absent="APPROVAL")
        send("yn")
        expect("1  yn", '"request":1')
        send("BSpace", "BSpace", "C-h", "Space", "am")
        expect("MODELS")
        send("Escape")
        expect("INSERT", '"request":1', absent="APPROVAL")
        send("Escape")
        expect("Enter send")
        send("Space", "ax")
        expect("ATTACHMENTS")
        send("Enter")
        expect("Enter send", absent="@note#L1")
        send("i", "C-l")
        screen = expect("APPROVAL", "y Allow once", "n Deny", '"request":1')
        x, y, visible = map(int, tm("display-message", "-p", "#{cursor_x} #{cursor_y} #{cursor_flag}").split())
        assert visible and screen.splitlines()[y][x:].startswith("y Allow once")
        send("Escape")
        expect("INSERT", "Ctrl-L review tool")
        send("my draft")
        expect("my draft")
        send("Escape")
        expect("Enter send")
        send("0d", "C-l")
        expect("APPROVAL")
        send("C-h")
        expect("NORMAL", "Ctrl-L review")
        send("Space", "am")
        expect("MODELS")
        send("Escape")
        expect("INSERT", "my draft", absent="cancel motion")
        send("Escape")
        expect("Enter send")
        send("A", "C-h")
        expect("Ctrl-L review", absent="APPROVAL")
        send("Space", "aj")
        expect("OPEN CHATS", "cursor")
        send("Enter")
        expect("APPROVAL", '"request":1')
        send("y")
        expect("my draft", '"request":2', "Ctrl-L review tool")
        send("yn")
        expect("my draftyn", '"request":2')
        send("C-h")
        expect("Ctrl-L review", '"request":2')
        send(":yes", "Enter")
        screen = expect(":permission review")
        assert screen.count("Approved once / Read metadata") == 2
        send("C-l")
        expect("APPROVAL", "Space next", "Build sample", absent="END_OF_REQUEST")
        send("y")
        expect("APPROVAL", "Space next", absent="END_OF_REQUEST")
        send("Space")
        expect("APPROVAL", "Space next", absent="Build sample")
        send("Space")
        expect("APPROVAL", "END_OF_REQUEST", "y Allow once")
        send("C-h")
        expect(":permission review", absent="APPROVAL")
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
        expect("Approved once / Build sample", "Second action", "command", "118x24")
        # Cycling tasks is distinct from moving into chat. Cancelling a
        # pane command must leave n bound to next task, never to deny.
        send(":git", "Enter")
        expect(":git")
        send("C-w", "l")
        expect("TASKS", "Esc edit", ":git")
        send("n")
        expect("TASKS", "Second action")
        send("C-w")
        expect("Ctrl-W", "move", "cycle")
        send("Escape")
        expect("TASKS", "Second action", "Esc edit", absent="Ctrl-W")
        send("Space", "az")
        expect("APPROVAL", "NEOBLOOD  /  CHAT")
        send("C-h")
        expect("NORMAL", "Second action", absent="Esc edit")
        send("C-w", "l")
        expect("APPROVAL", "Second action", "n Deny")
        send("C-g")
        expect("APPROVAL", "Second action", absent="NEOBLOOD  /  CHAT")
        send("Escape")
        expect("my draft", "INSERT")
        send("Escape")
        expect("my draft", "Space ap", "Enter send")
        send("Space", "ap")
        expect("PERMISSION", "y allow once", "echo test")
        send("Escape")
        expect("my draft", "Ctrl-L review tool")
        send("C-l")
        expect("APPROVAL", "Second action")
        tm("resize-window", "-x", "36", "-y", "10")
        expect("APPROVAL", "n Deny", "Esc draft", "echo test")
        send("C-g")
        expect("APPROVAL", "NEOBLOOD  /  CHAT")
        tm("resize-window", "-x", "118", "-y", "24")
        expect("APPROVAL", "echo test", "y Allow once")
        send("n")
        expect("my draftyn", "decisions received")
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
