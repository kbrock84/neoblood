"""Exercise the Braki picker with a disposable TUI and, optionally, real Braki."""
import json
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory
from time import sleep
import sys
import extensions as editor
from extensions import expect, send, tm, repo


def run(root, live):
    name = "-quick check.braki"
    graph = root / name
    graph.write_bytes((repo / "workflows/quick-check.braki").read_bytes())
    (root / "home.txt").write_text("home\n")
    (root / "decoy.braki.txt").touch()
    (root / "linked.braki").symlink_to(graph)
    (root / ".gitignore").write_text("ignored.braki\n")
    (root / "ignored.braki").touch()
    env = f"HOME={quote(str(root))}"
    calls = root / "calls"
    config = root / ".config/neoblood"
    config.mkdir(parents=True)
    (config / "extensions.json").write_text(json.dumps({"workflows": [
        {"name": "quick", "title": "Check now", "keys": "wg", "path": name},
        {"name": "linked", "title": "Linked", "path": "linked.braki"}]}))
    if not live:
        # Both the plan and foreground review must honor the same fixed argv.
        cli = root / "my runner"
        cli.write_text("""#!/usr/bin/python3
import json, os, sys
assert sys.argv.pop(1) == "fixed arg"
with open('calls','a') as log:
    print(json.dumps(sys.argv[1:]),file=log)
if '--plan' in sys.argv:
    print('Offline plan')
else:
    assert os.isatty(0) and os.isatty(1)
    print('REVIEW STUB',flush=True)
    sys.exit(0 if os.read(0,1) == b'q' else 2)
""")
        cli.chmod(0o755)
        (config / "tools.json").write_text(json.dumps({"commands": {
            "braki": [str(cli), "fixed arg"], "search": [str(repo / ".blood/bin/bgrep")]}}))
        env += f" NEOBLOOD_SYSTEM_TOOLS=1 PATH={quote(str(root))}"
    tm("new-session", "-d", "-x", "116", "-y", "26",
       f"{env} {quote(str(repo / 'neoblood'))} home.txt; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("ilive ", "Escape")
        expect("NORMAL", "live home")
        send("Space", "ww")
        screen = expect("BRAKI", name, "Check Braki", "Ctrl-O")
        assert "ignored.braki" not in screen and "linked.braki" not in screen and "decoy" not in screen
        tm("resize-window", "-x", "36", "-y", "12")
        expect("Approval covers the whole run", "^V edit")
        tm("resize-window", "-x", "116", "-y", "26")
        expect("Ctrl-O")
        send("Escape")
        expect("live home", absent="BRAKI")
        assert not calls.exists()
        send(":braki", "Enter", "quick")
        expect("BRAKI", name, "> quick")
        send("C-o")
        expect(":plan", name, "Finished", "TUI approval covers", "Quick check would run" if live else "Offline plan")
        send(":tasks", "Enter", "Space", "ww")
        expect("BRAKI", name, "Ctrl-O")
        send("Enter")
        if live:
            expect("REVIEW", "Quick check", "braki --version")
            send("n")
            expect("q close")
            send("q")
            expect("NORMAL", "live home")
            send("Space", "ww")
            expect("BRAKI", name, "Ctrl-O")
            send("Enter")
            expect("REVIEW", "Quick check", "braki --version")
            # Braki guards new questions against stray Enter for 400 ms.
            sleep(.5)
            send("y")
            expect("Enter run")
            send("Enter")
            expect("DONE", "Ready", "q close")
        else:
            expect("REVIEW STUB")
            assert [json.loads(s) for s in calls.read_text().splitlines()] == [
                ["run", str(graph.resolve()), "--plan", "--agent", "gpt"],
                ["run", "./" + name, "--tui", "--agent", "gpt"]]
        tm("resize-window", "-x", "98", "-y", "24")
        send("q")
        expect("NORMAL", "live home", "Braki closed")
        send(":braki linked", "Enter")
        expect("Expected a regular file")
        send(":braki bogus", "Enter")
        expect("Unknown Braki command")
        for keys in [(":braki quick", "Enter"), ("Space", "wg"), (":commands", "Enter", "Check now", "Enter")]:
            send(*keys)
            if live:
                expect("REVIEW", "Quick check")
                send("n")
                expect("q close")
            else:
                expect("REVIEW STUB")
            send("q")
            expect("NORMAL", "live home", "Braki stopped" if live else "Braki closed")
        send("u")
        expect("home", absent="live home")
        send("Space", "ww")
        expect("BRAKI", name, "Ctrl-O")
        send("C-v")
        expect("EDIT", "VIEW", "Quick check")
        send("ix", "Escape")
        expect("NORMAL", "xdiagram")
        send(":braki quick", "Enter")
        expect("Save this workflow first")
        send("Space", "ww")
        expect("BRAKI", name, "Ctrl-O")
        send("Enter")
        expect("Save this workflow first")
        send("Escape")
        expect("NORMAL", absent="BRAKI")
        send("C-w", "l", "Space", "ww")
        expect("BRAKI", name, "Ctrl-O")
        send("C-o")
        expect("Save this workflow first")
        if not live:
            assert len(calls.read_text().splitlines()) == 5
            send("Escape")
            expect("NORMAL", absent="BRAKI")
            send("C-w", "h", "u", "C-w", "o", "Space", "ww")
            expect("BRAKI", name, "Ctrl-O")
            send("Enter")
            expect("REVIEW STUB")
            send("n")
            expect("NORMAL", "exit 2")
            cli.unlink()
            send("Space", "ww")
            expect("BRAKI", name, "Ctrl-O")
            send("Enter")
            expect("NORMAL", "Install braki")
    finally:
        tm("kill-server")


with TemporaryDirectory(prefix="nb-quick-") as tmp:
    editor.root = Path(tmp)
    run(editor.root, "--live" in sys.argv)
print("Braki picker, plan, terminal review, return to editing and dirty graph checks passed.")
