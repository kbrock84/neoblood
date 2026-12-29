"""Exercise explicit, one-turn chat attachments in a real terminal."""
import json
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory


def session():
    def rpc(method, **result):
        msg = json.loads(sys.stdin.readline())
        assert msg["method"] == method
        print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], result=result)), flush=True)
    rpc("initialize", protocolVersion=1, agentCapabilities={"promptCapabilities": {"embeddedContext": True}})
    rpc("session/new", sessionId="fixture")
    for turn in range(2):
        req = json.loads(sys.stdin.readline())
        assert req["method"] == "session/prompt"
        blocks = req["params"]["prompt"]
        if not turn:
            assert [b.get("text") for b in blocks] == [
                "check", "@file.c#L2", None, "@file.c", None, "@extra.c", None], blocks
            assert [b["resource"]["text"] for b in blocks if b["type"] == "resource"] == [
                "café", "one\ncafé changed\n", "extra\n"]
        else:
            assert blocks == [{"type": "text", "text": "again"}]
        print(json.dumps(dict(jsonrpc="2.0", method="session/update", params=dict(sessionId="fixture",
            update=dict(sessionUpdate="agent_message_chunk",content=dict(type="text", text=f"context ok {turn}"))))), flush=True)
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=dict(stopReason="end_turn"))), flush=True)
    sys.stdin.readline()


if len(sys.argv) > 1:
    session()
    sys.exit()

import extensions as editor
from extensions import expect, send, tm, repo

sys.path.insert(0, str(repo / "adapters"))
from providers import prompt_blocks
assert prompt_blocks("test", [dict(name="x#L1", text="abc")], False) == [
    dict(type="text", text="test\n\n@x#L1\nabc")]

with TemporaryDirectory(prefix="nb-context-") as tmp:
    editor.root = root = Path(tmp)
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    (cfg / "tools.json").write_text(json.dumps({"agents": {
        "codex": [sys.executable, str(Path(__file__).resolve()), "peer"], "claude": False, "opencode": False}}))
    (root / "file.c").write_text("one\ncafé\n")
    (root / "extra.c").write_text("extra\n")
    tm("new-session", "-d", "-x", "124", "-y", "27",
       f"export HOME={quote(tmp)}; {quote(str(repo / 'neoblood'))} file.c; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("jA changed", "Escape")
        expect("NORMAL", "Modified", "café changed")
        send("03lvhhh", "Space", "as")
        expect("ACP PROVIDERS", "Codex")
        send("Enter")
        expect("INSERT", "1  @file.c#L2")
        send("C-h", "Space", "ai")
        expect("2  @file.c#L2")
        send("Escape")
        expect("Enter send")
        send("Space", "ax")
        expect("ATTACHMENTS")
        send("Down", "Enter")
        expect("Attachment removed", "1  @file.c#L2")
        send("C-h", "Space", "ab")
        expect("2  @file.c")
        send("@", "file.c")
        expect("Unsaved buffer", "café changed")
        send("C-u", "extra")
        expect("ATTACH FILE", "extra.c")
        send("C-v")
        expect("ATTACH FILE", "extra.c")
        send("Enter")
        expect("3  @extra.c")
        send("check", "Escape")
        expect("Enter send")
        send("Enter")
        expect("context ok 0", "ready")
        send("iagain", "Escape")
        expect("Enter send")
        send("Enter")
        expect("context ok 1", "ready")
        send("Space", "aj")
        expect("OPEN CHATS", "New chat")
        send("new", "Enter")
        expect("ACP PROVIDERS", "Codex", "Enter chat")
        send("Enter")
        expect("ACP codex  /  draft", "INSERT")
        assert (root / "file.c").read_text() == "one\ncafé\n"
        send("draft two", "Escape")
        expect("Enter send")
        send(":wqa", "Enter")
        expect("Unsent chat")
        send("Space", "aj")
        expect("OPEN CHATS", "+draft", "ready", "New chat")
        send("Enter")
        expect("context ok 1", "INSERT", absent="draft two")
        # The file can still be in Insert when chat takes focus. If quit is
        # refused, the retry must be a command, never literal file contents.
        send("C-h", "i")
        expect("INSERT", "café changed", absent="Ctrl-H editor")
        send("C-l", "keep", "Escape")
        expect("Enter send", "keep")
        send(":qa", "Enter")
        expect("Unsent chat", "NORMAL", absent="Modified")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")
    assert (root / "file.c").read_text() == "one\ncafé changed\n"
print("Selection, line, unsaved file, project file, context removal, single-turn scope and new chat passed.")
