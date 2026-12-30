"""Project files, disk search and buffer identity through a real terminal."""
from pathlib import Path
import json
import os
from subprocess import Popen, PIPE
from tempfile import TemporaryDirectory
from shlex import quote
import extensions as editor
from extensions import tm, send, expect, repo


def search(root, op, arg):
    with Popen([repo / "neoblood", "--adapter-job"], stdin=PIPE, stdout=PIPE, text=True,
               cwd=root, env=dict(os.environ, HOME=str(root), PATH="/nonexistent")) as proc:
        print(json.dumps(dict(id=1, op=op, arg=arg, path="", source="", rev=1, at=0)),
              file=proc.stdin, flush=True)
        return [json.loads(line) for line in proc.stdout]


def run(root):
    (root / "src").mkdir()
    (root / "src/feature.py").write_text("one\ntwo\nunique phrase\n")
    (root / "src/helper.py").write_text("def test(): pass\n")
    (root / ".gitignore").write_text("ignored/\n")
    (root / ".zshrc").write_text("export SHELL_THEME=night\n")
    for name in (".git", ".blood", "node_modules", ".cache", ".venv", ".neoblood-recovery", ".config"):
        (root / name).mkdir()
        (root / name / "nestedrc").write_text("hidden subtree\n")
    (root / "ignored").mkdir()
    (root / "ignored/private").write_text("unique phrase")
    (root / "link").symlink_to(root / "src")
    (root / "home.txt").write_text("home\n")
    # A bundled bgrep must work with neither Python nor rg on PATH.
    tm("new-session", "-d", "-x", "116", "-y", "28",
       f"HOME={quote(str(root))} PATH=/nonexistent {quote(str(repo / 'neoblood'))} home.txt; sleep 2")
    try:
        expect("NORMAL")
        send("C-p", ".zshrc")
        expect("FIND FILES", ".zshrc", "SHELL_THEME")
        send("C-u", "feature")
        expect("FIND FILES", "src/feature.py")
    finally:
        tm("kill-server")
    tm("new-session", "-d", "-x", "116", "-y", "28",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} home.txt; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("ilive ", "Escape")
        expect("NORMAL", "live home")
        send("Space", "ff")
        screen = expect("FIND FILES", "src/helper.py")
        assert "ignored/private" not in screen and "link/" not in screen
        send(".zshrc")
        expect(".zshrc", "SHELL_THEME")
        send("C-u", "nestedrc")
        listing = expect(".config/nestedrc")
        assert all(f"{name}/nestedrc" not in listing for name in (".git", ".blood", ".cache", ".venv", ".neoblood-recovery", "node_modules"))
        send("C-u", "bogus", "C-u", "ftrpy")
        expect("src/feature.py", "unique phrase", "> ftrpy")
        send("C-v")
        expect("VIEW", "live home", "unique phrase", absent="FIND FILES")
        send("Space", "fbhome")
        expect("BUFFERS", "> home", "home.txt", "Modified", "live home", "unique phrase")
        send("Enter")
        expect("live home", "Modified", absent="BUFFERS")
        send("Space", "fg", "unique phrase")
        expect("GREP", "src/feature.py:3", "unique phrase")
        send("Enter")
        expect("3:1", "src/feature.py", absent="GREP")
        send("ggv", "Space", "fgunique phrase")
        expect("GREP", "src/feature.py:3")
        send("Enter")
        expect("NORMAL", "3:1", absent="GREP")
        send("C-p", "hlpy")
        expect("FIND FILES", "src/helper.py", "def test")
        (root / "src").rename(root / "parked")
        (root / "src").symlink_to(root / "parked")
        send("Enter")
        expect("Parent moved or linked")
        (root / "src").unlink()
        (root / "parked").rename(root / "src")
        tm("resize-window", "-x", "40", "-y", "12")
        expect("FIND FILES", "src/helper.py")
        send("Escape")
        expect("NORMAL", absent="FIND FILES")
        tm("resize-window", "-x", "110", "-y", "26")
        (root / "secret").write_text("private")
        (root / ".gitignore").write_text("ignored/\n**/secret\n")
        hits = search(root, ":find", "")
        paths = [r["before"] for r in hits if r["tag"] == "hit"]
        assert ".zshrc" in paths and ".config/nestedrc" in paths
        assert "ignored/private" not in paths and "secret" not in paths, paths
        assert sum("nestedrc" in p for p in paths) == 1
        custom = root / "custom finder"
        custom.write_text("""#!/bin/sh
test "$1" = --mine && test "$2" = :grep && test "$3" = 'keep my spaces' || exit 2
echo '{"path":"../bad","line":7}'
echo '{"path":"src/feature.py","line":3,"text":"custom hit"}'
""")
        custom.chmod(0o755)
        config = root / ".config/neoblood/tools.json"
        config.parent.mkdir(exist_ok=True)
        config.write_text(json.dumps({"commands":{"finder":[str(custom), "--mine"]}}))
        hits = search(root, ":grep", "keep my spaces")
        assert [r["text"] for r in hits if r["tag"] == "hit"] == ["custom hit"], hits
        config.write_text(json.dumps({"commands":{"search":["/missing-tool"]}}))
        assert search(root, ":find", "")[-1]["tag"] == "error"
        config.unlink()
        send("C-p", "test", "C-c")
        expect("NORMAL", absent="FIND FILES")
        send("q")
        expect("live home")
        send(":q!", "Enter")
        expect("CLOSED")
        assert (root / "home.txt").read_text() == "home\n"
    finally:
        tm("kill-server")


with TemporaryDirectory(prefix="nb-find-") as tmp:
    editor.root = Path(tmp)
    run(editor.root)
print("Find, grep, split, unsaved buffers, resize, ignores and cancellation passed.")
