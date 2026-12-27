"""Exercise actual Git and the terminal with an isolated local ACP peer."""
from pathlib import Path
import json
import os
from shlex import quote
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / "adapters"))
from review import parse_notes, parse_diff
from main import Job
from unittest.mock import Mock


def tm(*args):
    return check_output(["tmux", "-S", str(root / "sock"), "-f", "/dev/null", *args],
                        cwd=root, text=True, timeout=5)


def send(*keys):
    tm("send-keys", *keys)


def expect(*parts, absent=""):
    until = monotonic() + 6
    while monotonic() < until:
        text = tm("capture-pane", "-p")
        if all(s in text for s in parts) and (not absent or absent not in text):
            return text
        sleep(.05)
    raise AssertionError((parts, text))


for bad in ["not-json", '[{"line":true,"text":"abc"}]', '[{"line":3,"text":"x"}]',
            '[{"line":1,"text":"\\u001b"}]', '[{"line":2,"end":1,"text":"x"}]']:
    try:
        parse_notes(bad, "a\nb\n")
    except ValueError:
        continue
    raise AssertionError(bad)
assert len(parse_diff("@@ -1,2 +1,1 @@\n-a\n-b\n+c\n")) == 3

try:
    parse_diff("@@ -0,0 +1,6000 @@\n" + "+a\n" * 6000)
except ValueError as exc:
    assert "5000" in str(exc)
else:
    raise AssertionError("Unbounded review")

writer = Mock()
job = Job({"id": 1}, writer)
try:
    job.emit("", "diff", before='"' * 300000)
except ValueError as exc:
    assert "512 KiB" in str(exc)
else:
    raise AssertionError("Oversized frame")
writer.write.assert_not_called()

with TemporaryDirectory(prefix="nb-review-") as temp:
    root = Path(temp)
    config = root / ".config/neoblood"
    config.mkdir(parents=True)
    (config / "tools.json").write_text(json.dumps({"agents": {
        "local-review": [sys.executable, str(repo / "tools/peer.py")]}}))
    path = root / "test file.c"
    original = "int width(int cols) {\n    return cols - 4;\n}\n"
    path.write_text(original)
    def git(*args):
        return check_output(["git", *args], cwd=root, env=dict(os.environ, HOME=temp))
    git("init", "-q")
    git("add", path.name)
    git("-c", "user.name=Test", "-c", "user.email=test@local", "commit", "-qm", "base")
    disk = original.replace("4", "3")
    path.write_text(disk)
    git("add", path.name)
    tm("new-session", "-d", "-x", "116", "-y", "26",
       f"export HOME={quote(temp)}; {quote(str(repo / 'neoblood'))} {quote(path.name)}; echo CLOSED; sleep 3")
    try:
        expect("NORMAL", "return cols - 3;")
        send("jf3r2")
        expect("Modified", "return cols - 2;")
        send("Space", "r", "v")
        expect("REVIEW BUFFER", "local-review", "Enter sends buffer")
        send("local-review", "Enter")
        expect("3 notes", "◆ local-review", "Clamp the result", "return cols - 2;")
        send("Space", "r", "p")
        expect("AGENT NOTE", "Check the input")
        send("Space", "r", "n")
        expect("AGENT NOTE", "Clamp the result")
        send("Space", "r", "o")
        expect("AGENT NOTE", "2/3", "Clamp the result")
        tm("resize-window", "-x", "38", "-y", "10")
        send("n")
        expect("3/3", "Check bounds")
        send("jjjjjjjj")
        assert "last word" in " ".join(expect("word").split())
        send("k")
        expect("3/3", absent="word")
        send("p")
        expect("2/3", "Clamp the result")
        tm("resize-window", "-x", "116", "-y", "26")
        send("Escape")
        expect("NORMAL", "Clamp the result")
        send("Space", "r", "t")
        expect("Notes hidden", absent="Clamp the result")
        send("Space", "r", "t")
        expect("Clamp the result")
        send("Space", "g", "d")
        expect("GIT DIFF", "UNIFIED", "return cols - 4;", "return cols - 2;", "Clamp the result")
        send("Tab")
        screen = expect("SIDE BY SIDE", "HEAD", "BUFFER", "Clamp the result")
        assert any("cols - 4;" in row and "cols - 2;" in row for row in screen.splitlines())
        tm("resize-window", "-x", "36", "-y", "10")
        expect("SIDE BY SIDE", "Tab layout")
        send("u")
        expect("UNIFIED", "Tab layout")
        tm("resize-window", "-x", "116", "-y", "26")
        send("Space", "g", "d")
        expect("AGENT NOTE", absent="GIT DIFF")
        send("Space", "g", "v")
        expect("SIDE BY SIDE", "cols - 2;")
        send("jj", "Enter")
        expect("NORMAL", "AGENT NOTE", absent="GIT DIFF")
        assert path.read_text() == disk
        send(":w", "Enter")
        expect("Saved", "Clamp the result")
        assert path.read_text() == original.replace("4", "2")
        assert git("show", ":" + path.name).decode() == disk
        send("x")
        expect("Review stale", absent="Clamp the result")
        send(":q!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")

print("Line notes, review validation, Git HEAD versus unsaved buffer, layouts and clean writes passed.")
