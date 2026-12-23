"""Run the same finite, offline Braki graph with either installed CLI."""
import os
from pathlib import Path
import shutil
from shlex import quote
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

repo = Path(__file__).resolve().parents[1]


def tm(*args):
    return check_output(["tmux", "-S", str(root / "sock"), "-f", "/dev/null", *args],
                        cwd=root, text=True, timeout=5)


def send(*args):
    tm("send-keys", *args)


def expect(*parts, timeout=22):
    end = monotonic() + timeout
    while monotonic() < end:
        screen = tm("capture-pane", "-p")
        if all(x in screen for x in parts):
            return screen
        sleep(.06)
    raise AssertionError((parts, screen))


def start():
    tools = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    tm("new-session", "-d", "-x", "142", "-y", "32",
       f"export HOME={quote(str(root))} BLOOD_HOME={quote(str(tools))}; "
       f"{quote(str(repo / 'neoblood'))} --demo; echo CLOSED; sleep 2")
    expect("NORMAL")
    send("W")
    expect("Start repair.braki")


def advance():
    send(":yes", "Enter")
    expect("Run once? grep -n gutter")
    send(":yes", "Enter")
    expect("Try the guard and test")
    send(":yes", "Enter")
    expect("Run once? sed -i")
    send(":yes", "Enter")
    expect("Run once? blood test")
    send(":yes", "Enter")


def run():
    start()
    try:
        send("Y")
        expect("Start repair.braki")
        send("W")
        expect("Already queued")
        send(":no", "Enter")
        expect("Declined")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")
    start()
    try:
        send("ilive", "Escape")
        expect("livecols", "NORMAL", "STALE")
        send(":cancel", "Enter")
        expect("cancelled")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")
    start()
    try:
        advance()
        expect("PATCH", "Verify")
        send(":log", "Enter")
        screen = expect("Finished", "PATCH", "passed=2", "Verify")
        assert screen.index("+ Inspect") < screen.index("+ Guard") < screen.index("+ Verify")
        send(":accept", "Enter")
        expect("Applied / u undo", "cols - std.num.min")
        send("u")
        expect("cols - gutter")
        send(":plan", "Enter")
        expect("Finished", ":plan", "2 / 2")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")


if __name__ == "__main__":
    if not shutil.which("braki"):
        raise SystemExit("Put the Rust or Blood braki executable on PATH")
    with TemporaryDirectory(prefix="nb-braki-") as tmp:
        root = Path(tmp)
        run()
    print("Braki refusal, duplicate suppression, cancellation, typing, event order and approval passed.")
