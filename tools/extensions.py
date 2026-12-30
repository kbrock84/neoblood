"""Drive the actual terminal in an isolated project and user configuration."""
import json
import os
from pathlib import Path
from shlex import quote
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

repo = Path(__file__).resolve().parents[1]


server = 0


def tm(*args):
    global server
    socket = root / f"tm{server}"
    result = check_output(["tmux", "-S", str(socket), "-f", "/dev/null", *args],
                          cwd=root, text=True, timeout=5)
    # A stopped server may still be unlinking its socket when a test restarts.
    if args[0] == "kill-server":
        server += 1
    return result


def send(*keys):
    tm("send-keys", *keys)


def expect(*parts, absent="", timeout=6):
    end = monotonic() + timeout
    while monotonic() < end:
        grid = tm("capture-pane", "-p")
        if all(s in grid for s in parts) and (not absent or absent not in grid):
            return grid
        sleep(.04)
    raise AssertionError((parts, grid))


def demo():
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    settings = cfg / "extensions.json"
    settings.write_text(json.dumps({"bindings": [{"command": ":files", "keys": "u"}],
                                    "extensions": [{"name": "local", "keys": "xl", "title": "My guard"}]}))
    (cfg / "tools.json").write_text(json.dumps({"extensions": {
        "local": ["blood", "run", str(repo / "examples/guard.blood")]}}))
    file = root / "sample.py"
    file.write_text("first   \nsecond\n")
    home = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    tm("new-session", "-d", "-x", "120", "-y", "28",
       f"export HOME={quote(str(root))} BLOOD_HOME={quote(str(home))}; "
       f"{quote(str(repo / 'neoblood'))} sample.py; echo CLOSED; sleep 5")
    try:
        expect("NORMAL")
        send("Space")
        expect("SPACE", "Key guide")
        send("?")
        expect("KEY GUIDE", "Insert")
        send("word")
        expect("Next word")
        send("Escape")
        expect("NORMAL", "first", absent="KEY GUIDE")
        send("gcc")
        expect("# first", "Applied")
        send("u")
        expect("Unchanged")
        send("vj", "Space", "cc")
        expect("# first", "# second", "Applied")
        send("u")
        expect("Unchanged")
        send("\\", "trim")
        expect("COMMANDS", "Trim trailing")
        send("Enter", "Space", "s")
        expect("Saved")
        assert file.read_text() == "first\nsecond\n"
        send("Space", "xu")
        expect("UPDATES", "Editor and extensions", "Installed packages")
        send("Enter")
        expect("Build and switch", ":yes")
        send(":no", "Enter")
        expect("No changes")
        assert not (root / ".local/bin/neoblood").exists()
        send(":tasks", "Enter")
        # The gallery and the personal config coexist. Prove approval,
        # live registry changes, cancellation and buffer independence.
        send("A!", "Escape")
        expect("NORMAL", "Modified")
        send("Space", "xi")
        expect("LIBRARY", "TypeScript", "Go", "stats")
        send("stats", "Enter")
        expect("Install Blood command")
        send("Enter")
        expect("Install stats", ":yes", absent="STALE")
        send(":no", "Enter")
        expect("No changes")
        link = root / ".local/share/neoblood/extensions/stats/current"
        assert not link.is_symlink()
        send("Space", "xi")
        expect("LIBRARY", "Space/Tab mark")
        send("stats", "Tab")
        expect("1 marked", "[x] stats")
        send("C-u", "dedupe", "Space")
        expect("2 marked", "[x] dedupe")
        send("Enter")
        expect("Review install", "Install stats", "Install dedupe", "y install")
        send("y")
        # Cold Blood startup can exceed the normal UI wait. Invocations get
        # 12 seconds in the adapter, while installation has its own deadline.
        expect("Installed 2/2", absent="STALE", timeout=45)
        assert (link.parents[1] / "dedupe/current/main.blood").is_file()
        assert (link / "main.blood").is_file()
        send(":bind xs :extension stats", "Enter")
        expect("Space xs")
        send("Space", "xs")
        expect("2 words /", timeout=15)
        send(":library", "Enter")
        expect("LIBRARY", "Installed 1.0.0")
        send("stats", "Enter", "remove", "Enter")
        expect("Remove stats", ":yes")
        send(":yes", "Enter")
        expect("Removed stats")
        assert not link.is_symlink()
        send(":tasks", "Enter", "u", "0")
        expect("Unchanged")
        send(":bind", "Enter")
        expect("Use :bind KEYS")
        send(":bind rr :wincmd l", "Enter")
        expect("Space rr  /  :wincmd l")
        send(":bind w :wincmd l", "Enter")
        expect("Shortcut conflict")
        send("Space", "v", "Space", "rr", "j", "Space", "wh")
        expect("VIEW", "EDIT", "1:1", "current bindings", absent="Space w  h j k l")
        send("Space", "rr")
        expect("2:1")
        send("Space", "wo", ":unbind rr", "Enter")
        expect("Unbound Space rr")
        send("Space", "rr")
        expect("No matches")
        send("Escape")
        expect("NORMAL", absent="SPACE")
        send(":bind zz :files", "Enter")
        expect("Shortcut conflict")
        send(":bind uu :unknown", "Enter")
        expect("Unknown command")
        send(":bind rr :extension local", "Enter")
        expect("Space rr  /  :extension local")
        send("Space", "rr")
        expect("No unchecked gutter", timeout=15)
        send(":tasks", "Enter", ":reload", "Enter")
        expect("Loaded")
        send("Space", "x")
        expect("My guard", "xl")
        send("l")
        expect("No unchecked gutter", timeout=15)
        send(":tasks", "Enter")
        settings.write_text('{"bindings":[{"command":":files","keys":"c"}],"extensions":[]}')
        send(":reload", "Enter")
        expect("Invalid extensions.json")
        send("Space", "u")
        expect("FILES", "sample.py")
        send("Escape")
        expect("NORMAL", "first")
        settings.write_text(json.dumps({"bindings": [
            {"command": ":files", "keys": "u"}, {"command": ":files", "keys": "o"}
        ], "extensions": []}))
        send(":reload", "Enter")
        expect("Invalid extensions.json")
        send("Space", "u")
        expect("FILES", "sample.py")
        send("Escape")
        expect("NORMAL", "first")
        send(":q", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nb-extensions-") as tmp:
        root = Path(tmp)
        demo()
    print("Leader, search, comments, undo, trimming, external Blood command and reload passed.")
