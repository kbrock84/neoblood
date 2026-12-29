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
    event("tool_call", toolCallId="ghi", title="Run tests", status="failed")
    for chunk in ["## Keep the gutter visible\n\n- Clamp **negative** widths.\n- Keep `cols` unchanged.\n\n``",
                  "`c\nint available(int cols) {\n    return cols > 4 ? cols - 4 : 0;\n}\n```\n\n",
                  "> Tested at the narrowest width.\n\n| File | Δ | Phase | Owner | Result |\n",
                  "| :--- | ---: | :---: | --- | --- |\n| `src/a.c` | 1 | Run | 李 | **OK** |\n",
                  "| lib/viewport.c | 120 | Done | | ready |\n"]:
        event("agent_message_chunk", content=dict(type="text", text=chunk))
        sleep(.18)
    reply(turn, stopReason="end_turn")
    again = json.loads(input())
    assert again["method"] == "session/prompt"
    event("tool_call", toolCallId="abc", title="Retry checks", status="completed",
          content=[dict(type="content", content=dict(type="text", text="Retry output"))])
    event("agent_message_chunk", content=dict(type="text", text="Saving the retry result."))
    event("tool_call", toolCallId="def", title="Save report", status="in_progress")
    reply(again, stopReason="end_turn")
    large = json.loads(input())
    text = "| Column | Total |\n|---|---:|\n" + "".join(f"| {j} | x |\n" for j in range(280))
    event("agent_message_chunk", content=dict(type="text", text=text))
    reply(large, stopReason="end_turn")
    review = json.loads(input())
    event("tool_call", toolCallId="first", title="Read trace", status="completed", content=[
        dict(type="content", content=dict(type="text", text="Selected output"))])
    event("agent_message_chunk", content=dict(type="text", text="\n".join(f"marker {i}" for i in range(40))))
    event("tool_call", toolCallId="last", title="Run check", status="pending")
    print(json.dumps(dict(jsonrpc="2.0", id=72, method="session/request_permission", params=dict(sessionId="demo",
          toolCall=dict(toolCallId="last", title="Run check", rawInput={"example": "x" * 160}),
          options=[dict(kind="allow_once", optionId="yes", name="Allow once"),
                   dict(kind="reject_once", optionId="no", name="Deny")]))), flush=True)
    assert json.loads(input())["result"]["outcome"]["optionId"] == "no"
    reply(review, stopReason="end_turn")
    sys.stdin.readline()


if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions as editor
from extensions import expect, send, tm, repo

sys.path.insert(0, str(repo / "adapters"))
from transcript import render, tool_event
from history import archived
from unittest.mock import patch
from contextlib import nullcontext
from importlib.util import find_spec

# Rich blocks remain usable in the isolated system interpreter on macOS.
table = "| File | Count | State |\n|:---|---:|:---:|\n| a \\| b | | **OK** |"

def wide_table(name, count):
    def row(prefix):
        return "|".join(f"{prefix}{i}" for i in range(20)) + "\n"
    return row(name) + "|".join(["---"] * 20) + "\n" + row(name[0]) * count


for optional in (True, False):
    with patch("transcript.parser", side_effect=ImportError) if not optional else nullcontext():
        rows = json.loads(render(table))
        assert [row["block"] for row in rows] == ["table_head", "table"]
        assert [p["tone"] for p in rows[1]["parts"] if p["tone"].startswith("cell:")] == [
            "cell:left", "cell:right", "cell:center"]
        assert "a | b" in str(rows) and "**" not in str(rows)
        assert "table_head" not in render("```txt\n" + table + "\n```")
        assert "heading" in render("## heading")
        assert "## heading" not in render("## heading")
        long = "| Column | Total |\n|---|---:|\n" + "".join(f"| {j} | x |\n" for j in range(280))
        clipped = json.loads(render(long))
        assert len(clipped) == 192 and clipped[0]["block"] == "table_head"
        assert clipped[1]["parts"][1]["text"] == "89" and clipped[-1]["parts"][1]["text"] == "279"

        packet = render(wide_table("First", 1) + "\n" + wide_table("Second", 180))
        retained = json.loads(packet)
        assert len(packet.encode()) <= 190000 and retained[0]["parts"][1]["text"] == "Second0"
        assert retained[1]["parts"][1]["text"] == "S0"
        for text in ["2 * 3 * 4 = 24", "Review *.c and *.h", r"Literal \*text\*"]:
            assert text.replace("\\", "") in render(text)
        for text, needle in [("START " + "`x` " * 3900, "START"),
                             ("```python\nDATA = [" + "1," * 3800 + "]\nprint(len(DATA))\n```", "DATA = [")]:
            heavy = json.loads(render(text + "\nDone."))
            plain = "".join(p["text"] for row in heavy for p in row["parts"])
            assert needle in plain and "Done." in plain
        for marker in ("1.", "1)", ">", "-", "##"):
            assert "CRITICAL" in render(table + "\n" + marker + ("A" if marker == ">" else " A") + " | B | CRITICAL")
        blocks = json.loads(render(table + "\n## A | B | CRITICAL\n\n- note\n\n> quote\n\n`value`"))
        history = list(archived({"feed": {"lines": blocks}}))
        for label in ["CRITICAL", "note", "quote", "value"]:
            assert any(who == "Assistant" and label in value for who, value in history), history

if find_spec("markdown_it") and find_spec("pygments"):
    assert "https://example.org/2" in render("[the PR](https://example.org/2)")
    for lang, code in [("blood", "pub fn main() {}"), ("braki", "diagram[Hello]"), ("python", "def f(): return True"), ("js", "let x = 2;"), ("rust", "let x = true;")]:
        sample = json.loads(render(f"```{lang}\n{code}\n```"))
        assert any(part["tone"] == "key" for row in sample for part in row["parts"])
assert "\033" not in render("\033[31mhello")

raw = dict(toolCallId="output", rawOutput={"stdout": "one\n", "stderr": "two", "env": "hidden"})
detail = json.loads(tool_event(raw, "sample", {}))["detail"]
assert "one" in detail and "two" in detail and "hidden" not in detail
for block in (dict(type="terminal", terminalId="T5"), dict(type="content", content=dict(type="text", text=""))):
    assert "one" in json.loads(tool_event(dict(raw, content=[block]), "sample", {}))["detail"]
assert "truncated" in json.loads(tool_event(dict(raw, rawOutput="a"*2500), "sample", {}))["detail"]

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
        grid = expect("▸ 3 tool calls", "1 failed", "2 done", "Keep the gutter visible", "• Clamp negative",
                      "◆ c", "return cols > 4", "narrowest width", "/ end_turn", "lib/viewport.c",
                      "╭", "┼", "╯", absent="Read viewport.c")
        assert "**negative**" not in grid and "Read 12 lines" not in grid
        # Count on-screen cells, including the wide name and empty owner field.
        table_rows = [row.split("│")[1:-1] for row in grid.splitlines() if row.count("│") == 6]
        assert len(table_rows) == 3 and table_rows[1][1].endswith(" 1 ") and table_rows[2][1].endswith("120 ")
        assert not table_rows[2][3].strip()
        sizes = [[len(col) + col.count("李") for col in row] for row in table_rows]
        assert sizes[0] == sizes[1] == sizes[2], sizes
        colors = next(row for row in tm("capture-pane", "-p", "-e").splitlines() if "return" in row and "?" in row)
        assert colors.count("\033[") >= 5, colors
        # History and draft are separate buffers. Navigation and folds never send.
        send("C-l", "keep", "Enter", "Up", "Up")
        expect("HISTORY", "keep", "Enter fold")
        send("i", "Down", "BSpace", "Up")
        expect("HISTORY", "keep")
        send("PageUp", "PageDown", "/proj", "Enter")
        expect("HISTORY", "No match", "keep")
        send("/negative", "Enter", "viw")
        expect("VISUAL", "keep")
        send("C-g")
        expect("VISUAL", "Ctrl-G restore")
        send("y")
        expect("HISTORY", "Yanked")
        send("C-g", "G")
        expect("HISTORY", "Ctrl-G expand")
        send("[", "Enter")
        expect("▾ 3 tool calls", "HISTORY", "Read viewport.c")
        send("]", "Enter")
        expect("Read 12 lines / no changes", "HISTORY")
        send("y")
        expect("Yanked", "HISTORY")
        send("Enter")
        expect("▸ completed", absent="Read 12 lines")
        send("[", "Enter")
        expect("▸ 3 tool calls", "HISTORY", absent="Read viewport.c")
        send("i", " writing")
        expect("INSERT", "keep writing")
        send("Escape")
        expect("Enter send", "keep writing")
        send("p")
        expect("keep writingRead 12 lines / no changes")
        send("0D", "k")
        expect("HISTORY")
        send("gg", "Vj")
        expect("VISUAL", "y yank")
        send("y")
        expect("Yanked")
        send("G", "j")
        expect("Enter send", absent="HISTORY")
        send("C-k")
        expect("HISTORY")
        send("C-j")
        expect("Enter send", absent="HISTORY")
        send("C-h")
        expect("reply in this session")
        send("Space", "av")
        expect("▾ 3 tool calls", "completed  Read viewport.c", "failed  Run tests", absent="Read 12 lines")
        send("Space", "av")
        expect("▸ 3 tool calls", absent="Check bounds")
        send("Space", "ao")
        expect("TOOL CALLS", "Expand 3 tool calls", "Check bounds", "Read viewport.c")
        send("read", "Enter")
        expect("Read 12 lines / no changes", "▾ completed")
        send("C-l", "Escape")
        expect("Enter send", "Space av tool group")
        send("Space", "ao")
        expect("TOOL CALLS")
        send("read", "Enter")
        expect("Enter send", "▸ completed", absent="Read 12 lines")
        send("Space", "ao")
        expect("Collapse 3 tool calls")
        send("Enter")
        expect("▸ 3 tool calls", "Enter send", absent="Check bounds")
        send(":toolgroup", "Enter")
        expect("▾ 3 tool calls", "Enter send", "Check bounds")
        send("Space", "av")
        expect("▸ 3 tool calls", "Enter send", absent="Check bounds")
        send("C-g")
        expect("Ctrl-G restore", "lib/viewport.c", "╯")
        tm("resize-window", "-x", "36", "-y", "22")
        expect("Ctrl-G restore", "File  lib/viewport.c", "Result  ready", "Owner  李", absent="┼")
        tm("resize-window", "-x", "132", "-y", "31")
        expect("Enter send", "lib/viewport.c", "┼", "╯", absent="Result  ready")
        send("C-h")
        expect("reply in this session")
        send(":say retry", "Enter")
        expect("▸ 3 tool calls", "▸ 2 tool calls", "1 stopped", "reply in this session", absent="Save report")
        send(":toolgroup", "Enter")
        grid = expect("▾ 2 tool calls", "Retry checks", "stopped  Save report", absent="Read viewport.c")
        assert grid.index("Retry checks") < grid.index("Saving the retry result.") < grid.index("Save report")
        send("Space", "ao")
        expect("Collapse 2 tool calls", "Expand 3 tool calls")
        send("read", "Enter")
        expect("Read 12 lines / no changes", "Retry checks", absent="Retry output")
        send(":say table", "Enter")
        expect("279", "╯", "reply in this session", absent="Save report")
        send("C-l")
        expect("INSERT", "279")
        tm("send-keys", "-l", "\x1b[<64;121;8M"*85)
        expect("Column", "Total", absent="279")
        tm("send-keys", "-l", "\x1b[<65;121;8M"*85)
        expect("279")
        send(*(["PageUp"] * 16))
        expect("Column", "Total", "┼", "╭", absent="279")
        send("C-h", ":say review", "Enter")
        expect("Allow once? Run check")
        send("Space", "av")
        expect("▾ 2 tool calls", "Read trace", "Allow once? Run check")
        send("Space", "ao")
        expect("TOOL CALLS")
        send("trace", "Enter")
        expect("Read trace", "Selected output", "Allow once? Run check")
        send("C-l")
        expect("APPROVAL")
        send("Escape")
        expect("Ctrl-L review tool")
        send(*(["PageUp"] * 20))
        expect("Column", "Total", "╭")
        send("C-l")
        expect("APPROVAL")
        send("n")
        expect("ready", absent="APPROVAL")
        # The former output key can now authorize tools. Never advertise
        # it as a shortcut for browsing results after a remap.
        send("C-h", ":unbind ao", "Enter", ":bind ao :autoapprove", "Enter", ":bind ay :tools", "Enter")
        send("C-l", "Escape")
        expect("Space ay outputs", absent="ao outputs")
        send("Space", "ay")
        expect("TOOL CALLS", "Read trace", absent="AUTO ON")
    finally:
        tm("kill-server")
print("Streaming Markdown, table reflow, tool groups, repeated IDs and individual output passed.")
