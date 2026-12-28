"""Drive linked and independent worktrees, two ACP sessions and an editor restart."""
import os
from pathlib import Path
from shlex import quote
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


import extensions as editor
from extensions import expect, send, tm, repo
sys.path.insert(0, str(repo / "adapters"))
import worktrees


def git(root, *args):
    return subprocess.check_output(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.org",
                                    *args], cwd=root, text=True)


def start():
    tm("new-session", "-d", "-x", "144", "-y", "33",
       f"export HOME={quote(str(home))} NEOBLOOD_HISTORY=1; {quote(str(repo/'neoblood'))}; echo CLOSED; sleep 5")
    expect("Key guide")


def step(want, *keys):
    send(*keys)
    return expect(want)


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
    with patch.dict(os.environ, HOME=str(home)):
        query = dict(base=str(root), global_view=False, refresh=True)
        rows, limited = worktrees.listing(query)
        assert not limited and len(rows) == 3 and any(r[2:4] == ("feature/back", "1 changed") for r in rows)
        with patch.object(worktrees, "scan", side_effect=AssertionError("unexpected rescan")):
            warm, _ = worktrees.listing(dict(query, refresh=False))
            assert warm == rows
            rows, _ = worktrees.listing(dict(query, global_view=True, refresh=False, pin=str(b)))
            assert rows[0][6] and rows[0][1] == str(b) and any(r[2] == "elsewhere" for r in rows)
    files()
    print("Worktree discovery, cached global list, creation, isolated edits and stale selection passed")
