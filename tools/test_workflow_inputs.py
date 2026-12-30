"""Exercise Braki's real input protocol without a network, user files or a live model."""
import json
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory

import extensions
from extensions import tm, expect, send, repo

URL = "https://github.com/kbrock84/neoblood/pull/"
GRAPH = '''diagram[Review](right dark)
pr = input("PR link")
area = input("Focus", "UX")
show = run("Preview", "echo ${pr} ${area}")
'''


def peer():
    def reply(r, **data):
        print(json.dumps(dict(jsonrpc="2.0", id=r["id"], result=data)), flush=True)
    reply(json.loads(input()), protocolVersion=1, agentCapabilities={})
    if sys.argv[1] == "offline":
        return
    reply(json.loads(input()), sessionId="demo")
    request = json.loads(input())
    assert request["method"] == "session/prompt"
    text = request["params"]["prompt"][0]["text"]
    assert "unrelated editor text" not in text
    if text.startswith("Suggest a single workflow input value"):
        assert "PR link" in text and "PR 175" in text
        result = URL + "175"
    else:
        assert '"tool":"input"' in text and "build a reusable review" in text
        records = [dict(stage=1, id="pr", name="PR  link", tool="input", text=URL+"175"),
                   dict(stage=2, id="check", name="Preview", tool="run", text="echo ${pr}")]
        result = "\n".join(map(json.dumps, records))
    update = dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=result))
    print(json.dumps(dict(jsonrpc="2.0", method="session/update",
                          params=dict(sessionId="demo", update=update))), flush=True)
    reply(request, stopReason="end_turn")


def approve():
    expect("Allow once")
    send("y", "Enter")


def saved():
    send(":parallel review.braki", "Enter")
    expect("Start project workflow")
    approve()
    expect("INPUT", "PR link", "Required", "Tab ask agent")


def focus(url, offline=False):
    send("Enter")
    expect("Focus", "Default", ">UX")
    if offline:
        send("Tab")
        expect("ACP PROVIDERS", "offline")
        send("offline", "Enter")
        expect("Agent unavailable", ">UX")
    send("Enter")
    expect("Allow once", url + " UX")
    approve()
    expect("3/3 done", "+ Finished")
    send("e")
    expect("NORMAL")


def test(root):
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    cmd = [sys.executable, str(Path(__file__).resolve())]
    (cfg / "tools.json").write_text(json.dumps({"agents": {
        "fixture": cmd + ["peer"], "offline": cmd + ["offline"]}}))
    file = root / "review.braki"
    file.write_text(GRAPH)
    (root / "pr.braki").write_text((repo / "examples/pr-review.braki").read_text())
    (root / "unused.braki").write_text('x = input("Unused")\ncheck = gpt("Check", "Inspect the project")\n')
    for name, script in {
        "gh": """[ "$1" = --version ] && exit 0
[ "$*" = 'pr diff -- https://github.com/kbrock84/neoblood/pull/175' ] || exit 2
printf '%s\\n' '-before' '+after'
""",
        "codex": """[ "$1" = --version ] && exit 0
echo '{"type":"item.completed","item":{"type":"agent_message","text":"Review complete"}}'
""",
    }.items():
        tool = root / name
        tool.write_text("#!/bin/sh\n" + script)
        tool.chmod(0o755)
    (root / "note.txt").write_text("unrelated editor text")
    tm("new-session", "-d", "-x", "142", "-y", "36",
       'PATH="$PWD:$PATH" HOME="$PWD" '
       f"{quote(str(repo / 'neoblood'))} note.txt")
    try:
        expect("NORMAL")
        send(":parallel unused.braki", "Enter")
        expect("Start project workflow")
        approve()
        expect("Send once?", "Inspect the project")
        approve()
        expect("1/1 done", "Review complete", "skipped")
        send("e")
        expect("NORMAL")
        send(":parallel pr.braki", "Enter")
        expect("Start project workflow")
        approve()
        expect("INPUT", "PR link")
        send(URL+"175", "Enter")
        expect("gh pr diff --", URL+"175")
        approve()
        expect("Send once?", "-before", "+after")
        approve()
        expect("3/3 done", "Review complete")
        send("e")
        expect("NORMAL")
        saved()
        tm("set-buffer", "one\ntwo")
        tm("paste-buffer", "-p")
        expect("Paste skipped")
        send("Enter")
        expect("A value is required")
        tm("set-buffer", URL+"174")
        tm("paste-buffer", "-p")
        expect(">"+URL+"174")
        focus(URL+"174")
        saved()
        send("PR 175", "Tab")
        expect("ACP PROVIDERS", "fixture", "Send field label")
        send("fixture", "Enter")
        expect("Suggested by fixture", ">"+URL+"175")
        send("BSpace", "3")
        focus(URL+"173", offline=True)
        saved()
        send("Escape")
        expect("cancelled")
        assert file.read_text() == GRAPH
        send("b")
        expect("ACP PROVIDERS", "fixture")
        send("fixture", "Enter")
        expect("Describe a workflow")
        send("build a reusable review", "Escape")
        expect("NORMAL")
        send("Enter")
        expect("Plan ready", "Input", "Preview")
        send("r")
        expect("Start project workflow")
        approve()
        expect("Designer suggestion", ">"+URL+"175")
        send("Enter")
        expect("Allow once", URL+"175")
        approve()
        expect("2/2 done")
        send("i")
        expect("INSERT", "Plan ready")
        send("C-h", "e")
        expect('pr = input("PR link")', 'echo ${pr}', absent=URL)
    finally:
        tm("kill-server")


if sys.argv[1:]:
    peer()
else:
    with TemporaryDirectory(prefix="nb-workflow-inputs-") as tmp:
        extensions.root = Path(tmp)
        test(extensions.root)
    print("Workflow inputs, edited ACP suggestion, reusable draft and real Braki approvals passed.")
