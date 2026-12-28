"""Drive linked and independent worktrees, two ACP sessions and an editor restart."""
import json
import os
from pathlib import Path
from shlex import quote
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def peer():
    def send(**payload):
        print(json.dumps(dict(jsonrpc="2.0", **payload)), flush=True)

    def read(method):
        msg = json.loads(input())
        assert msg["method"] == method
        return msg

    init = read("initialize")
    assert init["params"]["clientCapabilities"]["_meta"]["neoblood.dev/worktree"]
    send(id=init["id"], result=dict(protocolVersion=1, agentCapabilities={"loadSession": True}))
    req = json.loads(input())
    method = req["method"]
    assert req["params"]["cwd"] == str(Path.cwd())
    with (Path.home() / "events").open("a") as log:
        print(method, Path.cwd(), file=log)
    if method == "session/new":
        send(id=req["id"], result=dict(sessionId="probe"))
    else:
        assert method == "session/load" and req["params"]["sessionId"] == "probe"
        send(id=req["id"], result={})
    while True:
        prompt = read("session/prompt")
        text = prompt["params"]["prompt"][0]["text"]
        if text == "suggest":
            for name, valid in (("other", False), ("repos/src/modules/side tree", True)):
                send(id=83, method="_neoblood/worktree", params=dict(sessionId="probe", path=str(Path.home() / name)))
                assert json.loads(input())["result"]["requested"] == valid
        send(method="session/update", params=dict(sessionId="probe", update=dict(
            sessionUpdate="agent_message_chunk", content=dict(type="text", text="echo " + text))))
        send(id=prompt["id"], result=dict(stopReason="end_turn"))


if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions as editor
from extensions import expect, send, tm, repo
sys.path.insert(0, str(repo / "adapters"))
import worktrees


def git(root, *args):
    return subprocess.check_output(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.org",
                                    *args], cwd=root, text=True)


def start():
    tm("new-session", "-d", "-x", "144", "-y", "33",
       f"export HOME={quote(str(home))} SHELL=/bin/sh NEOBLOOD_HISTORY=1; {quote(str(repo/'neoblood'))}; echo CLOSED; sleep 5")
    expect("Key guide")


def step(want, *keys):
    send(*keys)
    return expect(want)


def terminals():
    from time import monotonic, sleep

    start()
    try:
        step("side tree", "Space", "pw")
        step("Worktree /", "main", "Enter")
        # Confirm the child has started in this worktree before parking it.
        # The interactive input path is exercised separately in test_terminal.
        step("park-ready", ":term echo park-ready; while [ ! -f go ]; do sleep 0.1; done; "
                           "seq 1 12000; pwd > pending; mv pending done", "Enter")
        expect("TERMINAL", "park-ready")
        step("scrollback", "C-\\", "C-n")
        step("side tree", "Space", "pw")
        step("Worktree /", "back", "Enter")
        step("Pending workspace", ":qa", "Enter")
        (a / "go").touch()
        end = monotonic() + 10
        while monotonic() < end and not (a / "done").is_file():
            sleep(.05)
        assert (a / "done").read_text().strip() == str(a)
        step("12000", "Space", "pp")
        step("CLOSED", ":qa!", "Enter")
    finally:
        tm("kill-server")


def files():
    start()
    try:
        assert "elsewhere" not in step("side tree", "Space", "pw")
        step("elsewhere", "C-g")
        step("feature/back", "side")
        step("src/modules/side tree", "C-f")
        expect("feature/back", absent="* src/modules")
        step("* src/modules", "C-f")
        step("Worktree /", "C-u", "main", "Enter")
        step("initial", ":e readme.txt", "Enter")
        send("A1", "Escape")
        expect("NORMAL", "Modified", "initial1")
        step("side tree", "Space", "pw")
        step("Worktree /", "back", "Enter")
        step("side", ":e readme.txt", "Enter")
        send("A2", "Escape")
        expect("NORMAL", "Modified", "side2")
        step("Pending workspace", ":qa", "Enter")
        step("initial1", "Space", "pp")
        step("Saved", ":w", "Enter")
        step("WORKTREES", "Space", "pw")
        send("Escape")
        expect("initial1", absent="WORKTREES")
        assert (a / "readme.txt").read_text() == "initial1\n"
        assert (b / "readme.txt").read_text() == "side\n"
        step("side2", "Space", "pp")
        step("Saved", ":w", "Enter")
        assert (b / "readme.txt").read_text() == "side2\n"
        stale = root / "replaced"
        git(root, "init", "-qb", "retired", str(stale))
        step("WORKTREES", "Space", "pw")
        step("retired", "C-r")
        stale.rename(home / "archived")
        stale.symlink_to(a, target_is_directory=True)
        step("Worktree changed", "retired", "Enter")
        step("OPEN WORKSPACES", "Space", "po")
        step("initial1", "Enter")
        step("Create scratch", ":worktree add scratch new-tree", "Enter")
        step("Created new-tree", ":yes", "Enter")
        assert git(a / "new-tree", "branch", "--show-current").strip() == "scratch"
        step("main/new-tree", "Space", "pw")
        send("Escape")
        expect("Created new-tree", absent="WORKTREES")
        step("CLOSED", ":qa", "Enter")
    finally:
        tm("kill-server")


def sessions():
    start()
    events = home / "events"
    try:
        step("side tree", "Space", "pw")
        step("Worktree /", "main", "Enter")
        step("echo suggest", ":chat probe suggest", "Enter")
        assert "Agent target" in step("feature/back", "Space", "aw")
        step("AGENT WORKTREE", "Enter")
        send("Enter")
        expect("echo suggest", absent="AGENT WORKTREE")
        assert len(events.read_text().splitlines()) == 1
        step("feature/back", "Space", "aw")
        step("AGENT WORKTREE", "Enter")
        step("Assigned", "Down", "Down", "Enter")
        step("Enter send", "hi", "Escape")
        step("echo hi", "Enter")
        step("Worktree /", "C-h", "Space", "pp")
        main_chat = step("echo other", ":chat probe other", "Enter")
        assert "echo hi" not in main_chat
        step("ALL CHATS", "Space", "ag")
        step("echo hi", "back", "Enter")
        step("Enter send", "next", "Escape")
        step("echo next", "Enter")
        # A visible message chunk can precede the end of the ACP turn.
        expect("/  ready")
        step("CLOSED", "C-h", ":qa", "Enter")
    finally:
        tm("kill-server")
    log = events.read_text().splitlines()
    assert len(log) == 3 and log[1] == f"session/new {b}" and "nb-acp-" in log[0] and "nb-acp-" in log[2], log
    files = list((home / ".local/share/neoblood/sessions").glob("*.json"))
    assert len(files) == 2 and all(f.stat().st_mode & 0o077 == 0 for f in files)
    archives = {json.loads(f.read_text())["path"]: f.read_text() for f in files}
    assert "echo other" not in archives[str(b)] and "echo suggest" not in archives[str(a)]
    start()
    try:
        step("side tree", "Space", "pg")
        step("Worktree /", "side", "Enter")
        step("echo next", "C-l")
        step("Enter send", "again", "Escape")
        step("Confirm access", "Enter")
        assert events.read_text().splitlines() == log
        step("feature/back", "Space", "aw")
        step("AGENT WORKTREE", "side", "Enter")
        step("Assigned /", "Down", "Down", "Enter")
        step("Enter send", "Escape")
        step("echo again", "Enter")
        assert events.read_text().splitlines() == log + [f"session/load {b}"]
        step("feature/back", "Space", "aw")
        step("AGENT WORKTREE", "main", "Enter")
        step("Moved /", "Down", "Enter")
        step("Enter send", "isolated", "Escape")
        step("echo isolated", "Enter")
        assert events.read_text().splitlines()[-1].startswith("session/new ") and "nb-acp-" in events.read_text().splitlines()[-1]
        # A visible message chunk can precede the end of the ACP turn.
        expect("/  ready")
        step("CLOSED", "C-h", ":qa", "Enter")
    finally:
        tm("kill-server")


with TemporaryDirectory(prefix="nb-tree-") as tmp:
    home = Path(tmp).resolve()
    editor.root = root = home / "repos"
    a, b = root / "main", root / "src/modules/side tree"
    a.mkdir(parents=True)
    git(a, "init", "-qb", "main")
    (a / "readme.txt").write_text("initial\n")
    git(a, "add", ".")
    git(a, "commit", "-qm", "first")
    git(a, "worktree", "add", "-qb", "feature/back", str(b))
    (b / "readme.txt").write_text("side\n")
    git(a, "worktree", "add", "-qb", "elsewhere", str(home / "extra"))
    git(a, "worktree", "add", "-qb", "linked", str(root / ".blood/known"))
    (root / "loop").symlink_to(root, target_is_directory=True)
    cfg = home / ".config/neoblood"
    cfg.mkdir(parents=True)
    (cfg / "tools.json").write_text(json.dumps({"agents": {"probe": [sys.executable, str(Path(__file__).resolve()), "--peer"]}}))
    with patch.dict(os.environ, HOME=str(home)):
        query = dict(base=str(root), global_view=False, refresh=True)
        rows, limited = worktrees.listing(query)
        assert not limited and len(rows) == 3 and any(r[2:4] == ("feature/back", "1 changed") for r in rows)
        with patch.object(worktrees, "scan", side_effect=AssertionError("unexpected rescan")):
            warm, _ = worktrees.listing(dict(query, refresh=False))
            assert warm == rows
            rows, _ = worktrees.listing(dict(query, global_view=True, refresh=False, pin=str(b)))
            assert rows[0][6] and rows[0][1] == str(b) and any(r[2] == "elsewhere" for r in rows)
    terminals()
    files()
    sessions()
    print("Worktree discovery, cached global list, creation, isolated edits, ACP handoff and resume passed")
