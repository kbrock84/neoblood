"""Drive the terminal without any GitHub or ACP accounts or edits."""
import hashlib
import json
import os
import sqlite3
import subprocess
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from peer import read, reply, update


def github(args, root):
    assert os.environ["GH_PROMPT_DISABLED"] == "1"
    assert os.environ["GH_HOST"] == "github.com"
    assert os.environ["GH_PAGER"] == "cat"
    assert args[:1] == ["api"] or args == ["repo", "view", "--json", "nameWithOwner"]
    if args[0] == "repo":
        return {"nameWithOwner": "Example/Test"}
    endpoint = args[-1].removeprefix("repos/example/test/").removesuffix("?per_page=100")
    pr = dict(number=42, title="Change greeting", user=dict(login="dev"),
              changed_files=2, head=dict(sha="b"*40), base=dict(sha="a"*40))
    if endpoint == "pulls/42":
        assert len(args) == 2
        if (root / "stale").exists():
            if (root / "started").exists():
                pr["head"]["sha"] = "d" * 40
            (root / "started").touch()
        return pr
    assert args[1:-1] == ["--method", "GET", "--paginate", "--slurp"]
    first = dict(id=1, user=dict(login="one"), created_at="2026-01-01")
    inline = dict(first, path="ui/a.blood", side="LEFT", line=1, body="Remove old call?")
    return {
        "pulls": [[pr]],
        "pulls/42/files": [[dict(filename="ui/a.blood", status="modified", additions=1, deletions=1,
                                  patch="@@ -1 +1 @@\n-old()\n+hello()")],
                           [dict(filename="core/b.blood", status="added", additions=1, deletions=0,
                                 patch="@@ -0,0 +1 @@\n+pub fn hello() {}")]],
        "issues/42/comments": [[dict(first, body="Edited" if (root / "edited").exists() else "First question")],
                               [dict(first, id=2, body="Second question")]],
        "pulls/42/reviews": [[dict(first, state="APPROVED", body="Review summary")]],
        "pulls/42/comments": [[inline, dict(inline, id=2, in_reply_to_id=1, body="Inline reply")],
                              [dict(inline, id=3, line=None, original_line=7, diff_hunk="old code here")]]
    }[endpoint]


def braki(args):
    assert args == ["review", "-", "--json", "--no-open"]
    assert "+hello()" in sys.stdin.read()
    if (Path(sys.argv[2]) / "bad-map").exists():
        return dict(version=1, files=[dict(path="wrong")], symbols=[], links=[])
    return dict(version=1, files=[dict(path="ui/a.blood"), dict(path="core/b.blood")],
                symbols=[], limited=False, links=[dict(file=0, to=1, name="hello", side="RIGHT", line=1, target=1)])


def provider(root):
    msg = read()
    assert msg["method"] == "initialize"
    reply(id=msg["id"], result=dict(protocolVersion=1, agentCapabilities={}))
    msg = read()
    assert msg["method"] == "session/new" and not list(Path.cwd().iterdir())
    reply(id=msg["id"], result=dict(sessionId="local"))
    msg = read()
    prompt = msg["params"]["prompt"][0]["text"]
    assert "Inline reply" in prompt and "+hello()" in prompt and "my private draft" not in prompt
    comments = json.loads(prompt.rsplit("\n", 1)[1])["comments"]
    current = next(c for c in comments if c["body"] == "Inline reply")
    historical = next(c for c in comments if c["outdated"])
    assert (current["side"], current["line"], current["outdated"]) == ("LEFT", 1, False)
    assert (historical["side"], historical["line"]) == ("LEFT", 7)
    (root / "called").write_text(prompt)
    line = 200 if (root / "invalid").exists() else 1
    update(json.dumps([dict(path="ui/a.blood", title="Check callers", line=line,
                            side="RIGHT", text="Check the signature", related=["core/b.blood"])]))
    reply(id=msg["id"], result={"stopReason": "end_turn"})


def native(root, op, **query):
    env = dict(os.environ, HOME=str(root), NEOBLOOD_PYTHON="/missing")
    request = dict(id=1, op=":pr", arg=op, rev=0, at=0, source=json.dumps(query), path="")
    with subprocess.Popen([repo / "neoblood", "--adapter-job"], cwd=root,
                          stdin=-1, stdout=-1, env=env, text=True) as process:
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()
        frames = [json.loads(line) for line in process.stdout]
        assert frames and (process.wait(timeout=5) == 0) == (frames[-1]["tag"] == "done"), frames
        return frames


def check_legacy(root):
    db = root / ".local/share/neoblood/reviews"
    db.mkdir(mode=0o700, parents=True)
    comment = dict(key="discussion-1", title="@one  /  discussion", body="First question", path="",
                   line=0, side="RIGHT", outdated=False, when="2026-01-01", previous="")
    digest = hashlib.sha256(json.dumps(comment, sort_keys=True).encode()).hexdigest()
    old = dict(key="old", title="You  /  local draft", body="Saved earlier", path="", side="RIGHT", line=0)
    with sqlite3.connect(db / "notes.db") as conn:
        conn.execute("CREATE TABLE hidden (pr, id, PRIMARY KEY(pr,id))")
        conn.execute("CREATE TABLE drafts (pr, head, note)")
        conn.execute("INSERT INTO hidden VALUES (?,?)", ("example/test#42", digest))
        conn.execute("INSERT INTO drafts VALUES (?,?,?)", ("example/test#42", "b"*40, json.dumps(old)))
    (root / "bad-map").touch()
    frames = native(root, "load", body="#42")
    (root / "bad-map").unlink()
    rows = [json.loads(f["before"]) for f in frames if f["tag"] == "pr_item"]
    assert any(c["kind"] == "Drafts" and c["body"] == "Saved earlier" for c in rows), frames
    assert any(c["kind"] == "Hidden" and c["key"] == digest for c in rows), frames
    assert not any(c["links"] for c in rows if c["kind"] == "Map")
    assert frames[-2]["text"] == "Graph does not match the patch"
    (root / "stale").touch()
    frames = native(root, "load", body="example/test#42")
    assert len(frames) == 1 and "PR changed while reading" in frames[0]["text"], frames
    (root / "stale").unlink()
    with sqlite3.connect(db / "notes.db") as conn:
        conn.execute("DELETE FROM hidden")
        conn.execute("DELETE FROM drafts")


def exercise(root):
    editor.root = root
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    tool = [sys.executable, str(Path(__file__).resolve())]
    commands = {name: tool + [name, str(root)] for name in ("gh", "braki")}
    (cfg / "tools.json").write_text(json.dumps({
        "commands": commands, "agents": {"codex": tool + ["peer", str(root)]}}))
    check_legacy(root)
    original = root / "note"
    original.write_text("unrelated local changes\n")
    tm("new-session", "-d", "-x", "116", "-y", "34",
       f"export HOME={quote(str(root))} NEOBLOOD_PYTHON=/missing; "
       f"{quote(str(repo / 'neoblood'))} note; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Space", "pr")
        expect("Open  1/1", "Change greeting")
        send("Enter")
        expect("Map  1/2", "uses hello", "core/b.blood")
        send("b")
        expect("Areas  1/2", "Possible dependencies", "core")
        send("m", "Enter")
        expect("GIT DIFF", "ui/a.blood", "RIGHT L1")
        send("q", "o")
        expect("GIT DIFF", "core/b.blood", "pub fn hello", "RIGHT L1")
        send("Escape")
        expect("Map  1/2")
        send("i")
        expect("Inbox  1/6", "First question")
        send("d")
        expect("Inbox  1/5", "Second question")
        send("r")
        expect("Map  1/2")
        send("x")
        expect("Hidden  1/1", "First question")
        send("d")
        expect("Hidden  0/0")
        send("i", "d")
        expect("Inbox  1/5")
        (root / "edited").touch()
        send("r")
        expect("Map  1/2")
        send("i")
        expect("Inbox  1/6", "Edited")
        send("G", "Enter")
        expect("OUTDATED", "old code here", absent="GIT DIFF")
        send("q", "k")
        expect("Inline reply", "LEFT L1")
        send("Enter")
        expect("GIT DIFF", "old()", "hello()")
        send("s")
        expect("SIDE BY SIDE")
        send("u", "n", "my private draft", "Enter")
        expect("Drafts  1/1", "my private draft", "LEFT L1")
        send("a")
        expect("ACP PROVIDERS", "Codex")
        send("codex", "Enter")
        expect("Share patch & ALL comments")
        send("n")
        expect("Drafts  1/1", absent="Share patch & ALL comments")
        assert not (root / "called").exists()
        for invalid in (True, False):
            if invalid:
                (root / "invalid").touch()
            else:
                (root / "invalid").unlink()
            send("a", "codex")
            expect("ACP PROVIDERS", "Codex")
            send("Enter")
            expect("Share patch & ALL comments")
            send("y")
            if invalid:
                expect("invalid tour", "Drafts  1/1")
        expect("Tour  1/1", "Check the signature", "agent link")
        send("o")
        expect("core/b.blood", "GIT DIFF")
        send("q", "c")
        expect("ACP PROVIDERS", "Codex")
        send("codex", "Enter")
        expect("INSERT", "example/test#42")
        send("C-h", "Space", "pr")
        expect("Tour  1/1")
        tm("resize-window", "-x", "58", "-y", "18")
        send("v")
        expect("Drafts  1/1", "my private draft")
        send("q")
        expect("NORMAL")
        send(":pr https://github.com/example/test/pull/42", "Enter")
        expect("Map  1/2", "example/test#42")
        send("v")
        expect("Drafts  1/1", "my private draft")
        assert original.read_text() == "unrelated local changes\n"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp))
        print("GitHub inbox, change map, drafts, tour and chat passed")
    elif sys.argv[1] == "peer":
        provider(Path(sys.argv[2]))
    elif sys.argv[1] == "gh":
        print(json.dumps(github(sys.argv[3:], Path(sys.argv[2]))))
    else:
        print(json.dumps(braki(sys.argv[3:])))
