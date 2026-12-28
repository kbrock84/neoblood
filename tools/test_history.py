"""Local chat import and native session loading with synthetic data and an offline ACP peer."""
import json
import os
from pathlib import Path
from shlex import quote
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import extensions as editor
from extensions import expect, repo, send, tm
from peer import read, reply, update

sys.path.insert(0, str(repo / "adapters"))
import history


def peer():
    record = Path.home() / "traffic"
    req = read()
    assert req["method"] == "initialize"
    record.touch()
    reply(id=req["id"], result={"protocolVersion": 1, "agentCapabilities": {"loadSession": True}})
    req = read()
    if req["method"] == "session/load":
        assert req["params"]["sessionId"] == "external"
        assert Path.cwd() == Path.home() / "other project"
        assert req["params"]["cwd"] == str(Path.cwd())
        mode = "restored"
        reply(id=req["id"], result={})
    else:
        assert req["method"] == "session/new" and Path.cwd().name.startswith("nb-acp-")
        mode = "fresh"
        reply(id=req["id"], result={"sessionId": "new"})
    while True:
        request = read()
        assert request["method"] == "session/prompt"
        text = request["params"]["prompt"][0]["text"]
        with record.open("a") as f:
            print(json.dumps([mode, text]), file=f)
        update(mode + " reply", request["params"]["sessionId"])
        reply(id=request["id"], result={"stopReason": "end_turn"})


def write(file, *records):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(o) + "\n" for o in records))


def fixtures(home, here):
    other = home / "other project"
    other.mkdir()
    claude = home / ".claude/projects/test/external.jsonl"
    write(claude, dict(type="user", cwd=str(other), sessionId="external",
                       message=dict(role="user", content="Design red panels")),
          dict(type="assistant", message=dict(role="assistant", content=[
              dict(type="thinking", text="PRIVATE"), dict(type="text", text="Use deep black") ])),
          dict(type="user", message=dict(role="user", content=[dict(type="tool_result", content="PRIVATE")])))
    grok = home / ".grok/sessions/temp/one"
    write(grok / "summary.json", dict(info=dict(id="g1", cwd=str(here)), session_summary="Grok task"))
    def chunk(kind, text):
        return dict(params=dict(update=dict(sessionUpdate=kind, content=dict(type="text", text=text))))
    write(grok / "updates.jsonl", chunk("user_message_chunk", "Grok task"),
          chunk("agent_message_chunk", "one "), chunk("agent_message_chunk", "answer"),
          chunk("agent_thought_chunk", "PRIVATE"))
    codex = home / ".codex/sessions/2026/12/28/rollout-one.jsonl"
    write(home / ".codex/session_index.jsonl", dict(id="c1", thread_name="Codex task"))
    write(codex, dict(type="session_meta", payload=dict(cwd=str(other), id="c1")),
          dict(type="response_item", payload=dict(type="message", role="developer", content=[
              dict(type="input_text", text="PRIVATE")])),
          dict(type="response_item", payload=dict(type="message", role="user", content=[
              dict(type="input_text", text="Codex task")])))
    user = home / ("Library/Application Support/Cursor/User" if sys.platform == "darwin" else ".config/Cursor/User")
    workspace = user / "workspaceStorage/example"
    write(workspace / "workspace.json", dict(folder=here.as_uri()))
    with sqlite3.connect(workspace / "state.vscdb") as db:
        db.execute("CREATE TABLE ItemTable (key TEXT, value TEXT)")
        db.execute("INSERT INTO ItemTable VALUES (?,?)",
                   ("composer.composerData", json.dumps(dict(allComposers=[dict(composerId="abc", name="Fix parser")]))))
    (user / "globalStorage").mkdir()
    with sqlite3.connect(user / "globalStorage/state.vscdb") as db:
        db.execute("CREATE TABLE cursorDiskKV (key TEXT PRIMARY KEY, value BLOB)")
        for key, value in [
            ("composerData:abc", dict(fullConversationHeadersOnly=[dict(bubbleId="a"), dict(bubbleId="b")])),
            ("bubbleId:abc:a", dict(type=1, text="Check edge cases")),
            ("bubbleId:abc:b", dict(type=2, text="Parser ready", thinking="PRIVATE")),
            ("composerData:empty", dict(fullConversationHeadersOnly=[])),
        ]:
            db.execute("INSERT INTO cursorDiskKV VALUES (?,?)", (key, json.dumps(value)))
    args = [sys.executable, str(Path(__file__).resolve()), "--peer"]
    write(home / ".config/neoblood/tools.json", dict(agents={"claude": args, "probe": args, "grok": False}))
    items = history.discover("", {"claude"})
    assert len(items) == 4, [x.source for x in items]
    samples = {c.source: history.excerpt(c) for c in items}
    assert all("PRIVATE" not in value for value in samples.values())
    assert "one answer" in samples["Grok Build"] and "Codex task" in samples["Codex"]
    assert "Parser ready" in samples["Cursor"]
    assert {x.source for x in history.discover(str(here), set())} == {"Cursor", "Grok Build"}
    assert [i.source for i in items if i.directory] == ["Claude Code"]
    return samples


def exercise(home, here, sample):
    record = home / "traffic"
    editor.root = here
    (here / "note").write_text("keep this edit\n")
    tm("new-session", "-d", "-x", "125", "-y", "32",
       f"HOME={quote(str(home))} NEOBLOOD_HISTORY=1 {quote(str(repo / 'neoblood'))} note; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Space", "ah")
        expect("ALL FOLDERS", "Fix parser", "Grok task", "Design red panels", "Codex task")
        send("C-g")
        expect("HERE", "Fix parser", "Grok task", absent="Design red panels")
        send("parser", "Enter")
        expect("TRANSCRIPT", "Check edge cases", "Parser ready", "Context only")
        tm("resize-window", "-x", "42", "-y", "13")
        expect("Enter new chat")
        tm("resize-window", "-x", "125", "-y", "32")
        send("Enter")
        expect("ACP PROVIDERS", "probe")
        send("probe", "Enter")
        expect("Attached locally", "history-Cursor.txt")
        assert not record.exists()
        send("continue", "Escape")
        expect("Enter send")
        send("Enter")
        expect("fresh reply", "ready")
        assert json.loads(record.read_text()) == ["fresh", "continue\n\n@history-Cursor.txt\n" + sample]
        send("i", "second", "Escape")
        expect("Enter send", "second")
        send("Enter")
        expect("fresh reply", "second", "ready")
        assert json.loads(record.read_text().splitlines()[-1]) == ["fresh", "second"]
        send("Space", "ah")
        expect("HISTORY", "Design red panels")
        # A path match must not outrank a conversation title.
        send("red", "Enter")
        expect("Use deep black", "Ctrl-R resume")
        tm("resize-window", "-x", "44", "-y", "26")
        send("C-r")
        dialog = expect("RESUME ORIGINAL", "Allow folder reads and edits")
        # The approval must display the complete path even when it wraps.
        assert "".join(str(home / "other project").split()) in "".join(dialog.split()), dialog
        tm("resize-window", "-x", "125", "-y", "32")
        send("n")
        expect("TRANSCRIPT")
        send("C-r", "y")
        expect("Resume on send")
        assert len(record.read_text().splitlines()) == 2
        send("next", "Escape")
        expect("Enter send")
        send("Enter")
        expect("restored reply", "ready")
        assert json.loads(record.read_text().splitlines()[-1]) == ["restored", "next"]
        send("C-h", "Space", "pp")
        expect("keep this edit")
        send("C-h", ":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")
    sessions = home / ".local/share/neoblood/sessions"
    assert len(list(sessions.glob("*.json"))) == 2
    saved = [c for c in history.discover("", {"probe", "claude"}) if c.source == "Neoblood"]
    assert len(saved) == 2 and any("restored reply" in history.excerpt(c) for c in saved)


def boundaries(home):
    folder = home / ".local/share/neoblood/imports"
    file = folder / "Manual export.md"
    folder.mkdir(parents=True)
    file.write_text("start" + "界" * 40000 + "\x1b[31mend")
    (folder / "Link.md").symlink_to(file)
    os.mkfifo(folder / "Pipe.txt")
    items = [c for c in history.discover("", set()) if c.source == "Export"]
    assert len(items) == 1 and not items[0].directory
    sample = history.excerpt(items[0])
    assert len(sample.encode()) <= 65536 and "Earlier content omitted" in sample and sample.endswith("end")
    assert "\x1b" not in sample and "start" not in sample
    file.write_text("different conversation")
    try:
        history.excerpt(items[0])
    except ValueError:
        pass
    else:
        raise AssertionError("Selected a changed export")
    # Event and response representations of the same turn must only appear once.
    lines = [dict(type="response_item", payload=dict(type="message", role="user",
                  content=[dict(type="input_text", text="duplicate")])),
             dict(type="event_msg", payload=dict(type="user_message", message="original"))]
    assert list(history.messages("Codex", "\n".join(map(json.dumps, lines)).encode())) == [("User", "original")]


if __name__ == "__main__":
    if "--peer" in sys.argv:
        peer()
    else:
        with TemporaryDirectory(prefix="nb-history-") as temp:
            home = Path(temp).resolve()
            folder = home / "red editor"
            folder.mkdir()
            with patch.dict(os.environ, HOME=str(home), CLAUDE_CONFIG_DIR="", GROK_HOME="", CODEX_HOME="",
                            NEOBLOOD_WINDOWS_HOME=""):
                samples = fixtures(home, folder)
                exercise(home, folder, samples["Cursor"])
                boundaries(home)
        print("External transcripts, folder scope, explicit context transfer and native session load passed.")
