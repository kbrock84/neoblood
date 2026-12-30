"""Local chat import and native session loading with synthetic data and an offline ACP peer."""
import json
import os
from pathlib import Path
from shlex import quote
import sqlite3
import subprocess
from types import SimpleNamespace
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import extensions as editor
from extensions import expect, repo, send, tm
from peer import read, reply, update


def worker(op, arg, root=None):
    frame = dict(id=9, op=op, arg=arg, path="", at=0, rev=1, source="")
    with subprocess.Popen([repo / "neoblood", "--adapter-job"], cwd=root or Path.home(),
                          text=True, stdin=-1, stdout=-1, start_new_session=True) as process:
        process.stdin.write(json.dumps(frame) + "\n")
        process.stdin.flush()
        replies = [json.loads(line) for line in process.stdout]
        assert replies and replies[-1]["id"] == 9, replies
        if process.wait(timeout=5) or replies[-1]["tag"] != "done":
            raise ValueError(replies[-1]["text"])
        return replies[:-1]


def discover(here=None):
    return [SimpleNamespace(token=row["text"], **json.loads(row["before"]))
            for row in worker(":history", "here" if here else "all", here) if row["tag"] == "history"]


def excerpt(chat):
    return worker(":transcript", chat.token)[0]["before"]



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
            db.execute("INSERT INTO cursorDiskKV VALUES (?,?)", (key, json.dumps(value).encode()))
    args = [sys.executable, str(Path(__file__).resolve()), "--peer"]
    write(home / ".config/neoblood/tools.json", dict(agents={"claude": args, "probe": args, "grok": False, "codex": False}))
    items = discover()
    assert len(items) == 4, [x.source for x in items]
    assert all(c.date for c in items)
    assert next(c.folder for c in items if c.source == "Cursor") == str(here)
    samples = {c.source: excerpt(c) for c in items}
    assert not list(user.rglob("*.vscdb-*")), "Preview created SQLite sidecars"
    assert all("PRIVATE" not in value for value in samples.values())
    assert "one answer" in samples["Grok Build"] and "Codex task" in samples["Codex"]
    assert "Parser ready" in samples["Cursor"]
    assert {x.source for x in discover(here)} == {"Cursor", "Grok Build"}
    assert [i.source for i in items if i.identity] == ["Claude Code"]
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
    saved = [c for c in discover() if c.source == "Neoblood"]
    assert len(saved) == 2 and any("restored reply" in excerpt(c) for c in saved)


def boundaries(home):
    folder = home / ".local/share/neoblood/imports"
    file = folder / "Manual export.md"
    folder.mkdir(parents=True)
    file.write_text("start" + "界" * 40000 + "\x1b[31mend")
    (folder / "Link.md").symlink_to(file)
    os.mkfifo(folder / "Pipe.txt")
    items = [c for c in discover() if c.source == "Export"]
    assert len(items) == 1 and not items[0].identity
    sample = excerpt(items[0])
    assert len(sample.encode()) <= 65536 and "Earlier content omitted" in sample and sample.endswith("end")
    assert "\x1b" not in sample and "start" not in sample
    ticket = json.loads(items[0].token)
    try:
        worker(":transcript", json.dumps(dict(ticket, relative="../Manual export.md")))
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpected provider-relative path")
    file.write_text("different conversation")
    try:
        excerpt(items[0])
    except ValueError:
        pass
    else:
        raise AssertionError("Selected a changed export")
    # Event and response representations of the same turn must only appear once.
    lines = [dict(type="response_item", payload=dict(type="message", role="user",
                  content=[dict(type="input_text", text="duplicate")])),
             dict(type="event_msg", payload=dict(type="user_message", message="original"))]
    write(home / ".codex/sessions/2026/12/28/rollout-two.jsonl", *lines)
    event = next(c for c in discover() if c.title == "original")
    text = excerpt(event)
    assert "User: original" in text and "duplicate" not in text


def archives(home):
    # A pre-existing native archive contains rendered blocks and tool messages.
    file = home / ".local/share/neoblood/sessions/anonymous.json"
    def line(block, tone, text):
        return dict(block=block, parts=[dict(tone=tone, text=text)])

    content = [line("", "prompt", "> Rain check"), line("tool", "dim", "PRIVATE"),
               line("heading", "rose", "CRITICAL"), line("list", "dim", "note"),
               line("quote", "dim", "quote"), line("code", "green", "value")]
    write(file, dict(path=str(home), selected=0, chats=[dict(
        provider="claude", feed=dict(lines=content), resume="saved", project=True)]))
    file.chmod(0o600)
    selected = next(c for c in discover() if c.title == "Rain check")
    assert not selected.session, "Mismatched directory identity should disable resume"
    body = excerpt(selected)
    assert "PRIVATE" not in body and "User: Rain check" in body
    for label in ("CRITICAL", "note", "quote", "value"):
        assert "Assistant: " + label in body, body
    file.chmod(0o644)
    assert all(c.title != "Rain check" for c in discover())

    win = home / "win"
    write(win / ".claude/projects/tool/windows.jsonl", dict(
        cwd=r"C:\dev\test", sessionId="windows", role="user", content="Windows task"))
    with patch.dict(os.environ, NEOBLOOD_WINDOWS_HOME=str(win)):
        item = next(c for c in discover() if c.title == "Windows task")
        assert item.folder == "/mnt/c/dev/test" and not item.session
        assert "Windows task" in excerpt(item)
    with patch.dict(os.environ, NEOBLOOD_HISTORY="0"):
        try:
            discover()
        except ValueError as error:
            assert "disabled" in str(error)
        else:
            raise AssertionError("Disabled history still visible")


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
                archives(home)
        print("External transcripts, folder scope, explicit context transfer and native session load passed.")
