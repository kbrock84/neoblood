"""Verify streaming Markdown, heartbeat frames and folding real ACP tool updates."""
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory
from time import sleep
import sys
import json


def peer():
    def reply(request, **result):
        print(json.dumps(dict(jsonrpc="2.0", id=request["id"], result=result)), flush=True)

    def event(kind, **values):
        print(json.dumps(dict(jsonrpc="2.0", method="session/update", params=dict(
            sessionId="demo", update=dict(sessionUpdate=kind, **values)))), flush=True)

    reply(json.loads(input()), protocolVersion=1, agentCapabilities={})
    reply(json.loads(input()), sessionId="demo", configOptions=[
        dict(id=k, category=k, type="select", currentValue=v, options=[dict(value=v)])
        for k, v in [("model", "local"), ("thought_level", "high")]])
    turn = json.loads(input())
    assert turn["method"] == "session/prompt"
    event("tool_call", toolCallId="abc", title="Read viewport.c", status="in_progress")
    sleep(1.2)
    event("tool_call_update", toolCallId="abc", status="completed", content=[
        dict(type="content", content=dict(type="text", text="Read 12 lines / no changes"))])
    event("tool_call", toolCallId="def", title="Check bounds", status="completed",
          locations=[dict(path="tests/bounds.c")])
    for chunk in ["## Keep the gutter visible\n\n- Clamp **negative** widths.\n- Keep `cols` unchanged.\n\n``",
                  "`c\nint available(int cols) {\n    return cols > 4 ? cols - 4 : 0;\n}\n```\n\n",
                  "> Tested at the narrowest width."]:
        event("agent_message_chunk", content=dict(type="text", text=chunk))
        sleep(.18)
    reply(turn, stopReason="end_turn")
    sys.stdin.readline()


if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions as editor
from extensions import expect, send, tm, repo

sys.path.insert(0, str(repo / "adapters"))
from transcript import render
from unittest.mock import patch
from importlib.util import find_spec

# The worker launches the system interpreter in isolated mode, which can
# have a different package set to a developer's active virtual environment.
from subprocess import run
import os
interpreter = os.environ.get("NEOBLOOD_PYTHON", "/usr/bin/python3") if sys.platform == "darwin" else "/usr/bin/python3"
rich = run([interpreter, "-I", "-c",
            "from importlib.util import find_spec;raise SystemExit(not all(find_spec(m) for m in ('markdown_it','pygments')))"]).returncode == 0
with patch("transcript.markdown", side_effect=ImportError):
    assert json.loads(render("## untouched"))[0]["parts"][0]["text"] == "## untouched"

if find_spec("markdown_it") and find_spec("pygments"):
    assert "https://example.org/2" in render("[the PR](https://example.org/2)")
    for lang, code in [("blood", "pub fn main() {}"), ("braki", "diagram[Hello]"), ("python", "def f(): return True"), ("js", "let x = 2;"), ("rust", "let x = true;")]:
        sample = json.loads(render(f"```{lang}\n{code}\n```"))
        assert any(part["tone"] == "key" for row in sample for part in row["parts"])
assert "\033" not in render("\033[31mhello")

with TemporaryDirectory(prefix="nb-feed-") as tmp:
    editor.root = root = Path(tmp)
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    (cfg / "tools.json").write_text(json.dumps({"agents": {
        "local": [sys.executable, str(Path(__file__).resolve()), "peer"]}}))
    (root / "viewport.c").write_text("int available(int cols) {\n    return cols - 4;\n}\n")
    tm("new-session", "-d", "-x", "132", "-y", "31",
       f"export HOME={quote(tmp)}; {quote(str(repo / 'neoblood'))} viewport.c; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send(":chat local Check the gutter", "Enter")
        frame = expect("running  Read viewport.c")
        sleep(.3)
        later = expect("running  Read viewport.c")
        assert later.splitlines()[1] != frame.splitlines()[1]
        expect("completed  Read viewport.c", "narrowest width", "/ end_turn")
        if rich:
            grid = expect("completed  Read viewport.c", "Keep the gutter visible", "• Clamp negative",
                          "◆ c", "return cols > 4", "narrowest width", "/ end_turn", absent="Read 12 lines")
            assert grid.count("Read viewport.c") == 1 and "**negative**" not in grid
            colors = next(row for row in tm("capture-pane", "-p", "-e").splitlines() if "return" in row and "?" in row)
            assert colors.count("\033[") >= 5, colors
        else:
            expect("## Keep the gutter visible", "**negative**", "return cols > 4")
        send("Space", "ao")
        expect("TOOL CALLS", "Check bounds", "Read viewport.c")
        send("read", "Enter")
        expect("Read 12 lines / no changes", "▾ completed")
        send("C-l", "Escape")
        expect("Enter send")
        send("Space", "ao")
        expect("TOOL CALLS")
        send("read", "Enter")
        expect("Enter send", "▸ completed", absent="Read 12 lines")
        tm("resize-window", "-x", "62", "-y", "20")
        expect("Enter send")
    finally:
        tm("kill-server")
print("Animated progress, tool folding and highlighted Markdown passed.")
