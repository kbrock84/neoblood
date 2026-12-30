"""Drive linked and independent worktrees, two ACP sessions and an editor restart."""
import json
import os
from pathlib import Path
from shlex import quote
import subprocess
import sqlite3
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


def identity(path):
    st = path.stat()
    return f"{st.st_dev}:{st.st_ino}"


def worker(op, params):
    frame = dict(id=5, op=op, arg=json.dumps(params), path="", at=0, rev=1, source="")
    with subprocess.Popen([repo / "neoblood", "--adapter-job"], cwd=root, text=True,
                          stdin=-1, stdout=-1, start_new_session=True) as process:
        process.stdin.write(json.dumps(frame) + "\n")
        process.stdin.flush()
        replies = [json.loads(line) for line in process.stdout]
        assert replies and replies[-1]["id"] == 5, replies
        if process.wait(timeout=5) or replies[-1]["tag"] != "done":
            raise ValueError(replies[-1]["text"])
        return replies[:-1]


def listing(params):
    rows = []
    limited = False
    for row in worker(":worktrees", dict({"pin": ""}, **params)):
        if row["tag"] == "tree":
            rows.append((row["text"], row["before"], *row["after"].split("\n"),
                         bool(row["at"] & 1), bool(row["at"] & 2)))
        elif row["tag"] == "log":
            limited |= row["text"].startswith("Scan limit")
    return rows, limited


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


def removal_checks():
    old = root / "deep/old checkout"
    git(a, "worktree", "add", "-qb", "old", str(old))
    listing(dict(base=str(root), global_view=True, refresh=True))
    selected = dict(path=str(old), identity=identity(old), branch="old", open_paths=[])

    def refuse(message, **args):
        try:
            worker(":worktree-remove", dict(selected, **args))
        except ValueError as error:
            assert message in str(error), error
        else:
            raise AssertionError("Unexpected removal")
        assert old.exists() and a.exists()

    refuse("linked", path=str(a), identity=identity(a), branch="main")
    refuse("Selection changed", identity="stale")
    refuse("Close", open_paths=[str(old / "scratch")])
    git(a, "worktree", "lock", "--reason", "busy", str(old))
    refuse("Locked")
    git(a, "worktree", "unlock", str(old))
    git(old, "switch", "-qc", "another-branch")
    refuse("Branch changed")
    git(old, "switch", "-q", "old")
    for name in ("readme.txt", "untracked"):
        (old / name).write_text("preserve")
        refuse("changes")
        assert (old / name).read_text() == "preserve"
        if name == "readme.txt":
            git(old, "restore", name)
        else:
            (old / name).unlink()
    (a / ".git/info/exclude").write_text("local-cache\n")
    (old / "local-cache").write_text("untracked but important")
    refuse("ignored")
    assert (old / "local-cache").read_text() == "untracked but important"
    (old / "local-cache").unlink()
    git(old, "update-index", "--assume-unchanged", "readme.txt")
    refuse("Index hides")
    git(old, "update-index", "--no-assume-unchanged", "readme.txt")
    (old / "nested").mkdir()
    (old / "nested/file").write_text("tracked")
    git(old, "add", "nested/file")
    git(old, "commit", "-qm", "tracked directory")
    git(old, "init", "-qb", "inside", "nested")
    refuse("nested checkout")
    (old / "nested/.git").rename(home / "preserved-repository")
    old.rename(home / "moved")
    old.symlink_to(home / "moved", target_is_directory=True)
    refuse("changed")
    old.unlink()
    (home / "moved").rename(old)
    worker(":worktree-remove", selected)
    assert not old.exists() and git(a, "branch", "--list", "old").strip() == "old"
    git(a, "worktree", "add", "--detach", "-q", str(old))
    git(old, "commit", "-q", "--allow-empty", "-m", "keep this commit")
    listing(dict(base=str(root), global_view=True, refresh=True))
    selected.update(identity=identity(old), branch="@" + git(old, "rev-parse", "HEAD")[:8])
    refuse("Detached commit")
    git(old, "branch", "rescued")
    worker(":worktree-remove", selected)
    assert not old.exists()


def removal_picker():
    paths = [root / f"nested/cleanup-{i}" for i in range(3)]
    for i, path in enumerate(paths):
        git(a, "worktree", "add", "-qb", f"cleanup-{i}", str(path))
    start()
    try:
        step("cleanup-2", "Space", "pw")
        step("Filter  /  x", "xx")
        tm("resize-window", "-x", "44", "-y", "26")
        dialog = step("Ctrl-Y remove", "C-u", "cleanup", "Down", "x")
        assert str(paths[1]) in "".join(dialog.split()), dialog
        tm("resize-window", "-x", "144", "-y", "33")
        step("x remove", "Escape")
        assert paths[1].exists()
        step("Ctrl-Y remove", "x")
        step("Removed worktree", "C-y")
        expect("/nested/cleanup-2", "Filter  /  cleanup", absent="cleanup-1")
        assert not paths[1].exists() and paths[2].exists()
        step("Ctrl-Y remove", "x")
        step("Removed worktree", "C-y")
        expect("/nested/cleanup-0", absent="cleanup-2")
        assert not paths[2].exists() and paths[0].exists()
        step("Worktree /", "Enter")
        step("elsewhere", "Space", "px")
        step("Ctrl-Y remove", "cleanup", "Enter")
        step("Close the workspace", "C-y")
        assert paths[0].exists()
        send("Escape")
        expect("NORMAL", absent="WORKTREES")
        send("Space", "pp")
        expect("NORMAL", absent="cleanup-0")
        step("Remove worktree", ":worktree remove", "Enter")
        expect("elsewhere")
        step("Ctrl-Y remove", "cleanup", "Enter")
        step("Close the workspace", "C-y")
        assert paths[0].exists()
        step("Ctrl-Y remove", "C-u", "elsewhere", "x")
        step("Ctrl-U clear filter", "C-y")
        assert not (home / "extra").exists()
        assert git(a, "branch", "--list", "elsewhere").strip() == "elsewhere"
        send("Escape")
        expect("NORMAL", absent="WORKTREES")
        step("CLOSED", ":qa", "Enter")
    finally:
        tm("kill-server")

    # An unsaved relative buffer can live in a checkout we never switched to.
    start()
    try:
        step("initial", ":e nested/cleanup-0/readme.txt", "Enter")
        send("A-edit", "Escape")
        expect("NORMAL", "Modified", "initial-edit")
        step("x remove", "Space", "pw")
        expect("feature/back", "nested/cleanup-0")
        step("Ctrl-Y remove", "cleanup", "x")
        step("Close the workspace", "C-y")
        send("Escape")
        expect("Modified", "initial-edit", absent="WORKTREES")
        assert (paths[0] / "readme.txt").read_text() == "initial\n"
        step("CLOSED", ":qa!", "Enter")
    finally:
        tm("kill-server")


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
        step("Yanked", "0yiw")
        step("side tree", "Space", "pw")
        step("Worktree /", "back", "Enter")
        step("side", ":e readme.txt", "Enter")
        step("initial1side", "0P")
        send("u")
        expect("side", absent="initial1side")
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
        # Two relative names in different workspaces must not alias. Block a
        # stale parked write and retry without switching away from the editor.
        step("initial1", ":e readme.txt", "Enter")
        send("A-main", "Escape")
        expect("NORMAL", "initial1-main", "Modified")
        step("side2", "Space", "pp")
        send("A-side", "Escape")
        expect("NORMAL", "side2-side", "Modified")
        (a / "readme.txt").write_text("external\n")
        step("File changed on disk", ":wqa", "Enter")
        assert (a / "readme.txt").read_text() == "external\n"
        assert (b / "readme.txt").read_text() == "side2\n"
        (a / "readme.txt").write_text("initial1\n")
        step("CLOSED", ":wqa", "Enter")
        assert (a / "readme.txt").read_text() == "initial1-main\n"
        assert (b / "readme.txt").read_text() == "side2-side\n"
    finally:
        tm("kill-server")


def sessions():
    start()
    events = home / "events"
    try:
        step("side tree", "Space", "pw")
        step("Worktree /", "main", "Enter")
        step("echo suggest", ":chat probe suggest", "Enter")
        expect("/  ready")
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
        expect("/  ready", "Enter send")
        step("CLOSED", ":qa", "Enter")
    finally:
        tm("kill-server")
    log = events.read_text().splitlines()
    assert len(log) == 3 and log[1] == f"session/new {b}" and "nb-acp-" in log[0] and "nb-acp-" in log[2], log
    files = list((home / ".local/share/neoblood/sessions").glob("*.json"))
    assert len(files) == 2 and all(f.stat().st_mode & 0o077 == 0 for f in files)
    archives = {json.loads(f.read_text())["path"]: f.read_text() for f in files}
    assert "echo other" not in archives[str(b)] and "echo suggest" not in archives[str(a)]
    # Entering the workspace from the splash shows the saved chat, without reconnecting it.
    tm("new-session", "-d", "-c", str(b), "-x", "80", "-y", "24",
       f"HOME={quote(str(home))} NEOBLOOD_HISTORY=1 {quote(str(repo/'neoblood'))}; echo CLOSED; sleep 5")
    try:
        expect("Agent workspace")
        send("a")
        expect("ACP probe", "Build a workflow", "Ctrl-L", absent="demo")
        step("NORMAL", "Escape")
        step("echo next", "C-l")
        assert events.read_text().splitlines() == log
        step("CLOSED", "C-h", ":qa", "Enter")
    finally:
        tm("kill-server")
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
        expect("/  ready")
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
        rows, limited = listing(query)
        assert not limited and len(rows) == 3 and any(r[2:4] == ("feature/back", "1 changed") for r in rows)
        # A linked worktree outside the scan root now has a warm global entry.
        # Opening a second checkout inside the cache interval must not rescan.
        hidden = root / "uncached"
        git(root, "init", "-qb", "uncached", str(hidden))
        with sqlite3.connect(home / ".local/share/neoblood/worktrees.db") as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            warm, _ = listing(dict(query, refresh=False))
            assert warm == rows
            rows, _ = listing(dict(query, global_view=True, refresh=False, pin=str(b)))
            assert rows[0][6] and rows[0][1] == str(b) and any(r[2] == "elsewhere" for r in rows)
        hidden.rename(home / "outside-cache")
    terminals()
    files()
    sessions()
    with patch.dict(os.environ, HOME=str(home)):
        removal_checks()
    removal_picker()
    print("Safe linked worktree removal, confirmation, protected open workspaces and repeat cleanup passed")
    print("Worktree discovery, cached global list, creation, isolated edits, ACP handoff and resume passed")
