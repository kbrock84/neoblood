"""Project files, disk search and buffer identity through a real terminal."""
from pathlib import Path
from subprocess import run as execute
import sys
from tempfile import TemporaryDirectory
from shlex import quote
import extensions as editor
from extensions import tm, send, expect, repo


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
    # Force the fallback even when rg and python3 are installed globally.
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
        scan = [sys.executable, "-I", str(repo / "adapters/scan.py")]
        (root / "secret").write_text("private")
        (root / ".gitignore").write_text("ignored/\n**/secret\n")
        paths = execute(scan + [""], cwd=root, check=True, capture_output=True).stdout
        assert b".zshrc" in paths and b".config/nestedrc" in paths and paths.count(b"nestedrc") == 1
        assert b"src/feature.py" in paths and b"ignored/private" not in paths and b"secret" not in paths
        (root / ".ignore").symlink_to(root / ".gitignore")
        assert execute(scan + ["unique"], cwd=root, capture_output=True).returncode == 3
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
