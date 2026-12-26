"""Real Braki process and terminal. The three agent executables are local fixtures."""
from pathlib import Path
from shlex import quote
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import os

repo = Path(__file__).resolve().parents[1]


def tm(*args):
    return check_output(["tmux", "-S", str(tmp / "sock"), "-f", "/dev/null", *args],
                        cwd=tmp, text=True, timeout=5)


def send(*keys):
    tm("send-keys", *keys)


def expect(*parts):
    end = monotonic() + 15
    while monotonic() < end:
        screen = tm("capture-pane", "-p")
        if all(s in screen for s in parts):
            return screen
        sleep(.05)
    raise AssertionError((parts, screen))


def run():
    home = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    # No credentials or real provider on the search path before these fixtures.
    for name in ["codex", "claude", "grok"]:
        tool = tmp / name
        tool.write_text("""#!/bin/sh
if [ "$1" = "--version" ]; then exit 0; fi
touch "started-$(basename "$0")"
if [ "$(basename "$0")" = codex ]; then
  echo '{"type":"item.completed","item":{"type":"agent_message","text":"Codex reply"}}'
else
  echo '{"type":"result","result":"Review passed","is_error":false}'
fi
""")
        tool.chmod(0o755)
    # Use the same agent prompts as the project example in a disposable folder.
    text = (repo / "examples/parallel-review.braki").read_text()
    (tmp / "review.braki").write_text(text.replace("git status --short", "echo scope").replace("git diff --check", "echo checked"))
    tm("new-session", "-d", "-x", "136", "-y", "34",
       f'export HOME="$PWD" BLOOD_HOME={quote(str(home))} PATH="$PWD:$PATH"; '
       f'{quote(str(repo / "neoblood"))} --demo; echo CLOSED; sleep 2')
    expect("NORMAL")
    send("Space", "a", "f")
    expect("No attached runs")
    send("r")
    expect("Snapshot", "Allow once")
    send("d")
    expect("Declined")
    send("r")
    expect("Allow once")
    send("x")
    expect("Cancelled")
    send("r")
    expect("Snapshot", "Allow once")
    send("yy")
    expect("9/10 done", "blood test", "Allow once")
    send("t")
    expect("4 Standard", "5 Verify")
    tm("resize-window", "-x", "36", "-y", "10")
    expect("Allow once", "5 Verify")
    tm("resize-window", "-x", "136", "-y", "34")
    send("g")
    expect("02 / x3", "04 / x4")
    send("y")
    expect("10/10 done", "Patch ready")
    send("h", "j")
    expect("Narrow / done")
    send("e")
    expect("PATCH", ":accept")
    send(":accept", "Enter")
    expect("Applied", "std.num.min")
    send("u")
    expect("cols - gutter")
    send(":parallel review.braki", "Enter")
    expect("Start project workflow")
    for phrase in ["echo scope", "gpt@", "claude@", "grok@"]:
        assert not list(tmp.glob("started-*"))
        send("y")
        expect(phrase, "Allow once")
    send("y")
    expect("echo checked", "4/5 done")
    assert len(list(tmp.glob("started-*"))) == 3
    send("y")
    expect("5/5 done")
    send("e", ":parallel review.braki", "Enter")
    expect("Start project workflow")
    send("y")
    expect("echo scope")
    send("y")
    expect("gpt@")
    tm("resize-window", "-x", "36", "-y", "10")
    expect("Review question in editor")
    send("y")
    tm("resize-window", "-x", "136", "-y", "34")
    expect("gpt@", "Allow once")
    send("d")
    expect("Declined")
    send("e", "q")
    expect("CLOSED")


with TemporaryDirectory(prefix="nb-agents-") as folder:
    tmp = Path(folder)
    try:
        run()
    finally:
        tm("kill-server")
print("Parallel workspace checks passed")
