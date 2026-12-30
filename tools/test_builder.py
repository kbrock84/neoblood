"""Exercise a real editor and Braki runner with a deterministic streaming ACP peer."""
import json
import os
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory
from time import sleep


LONG_MODEL = "openrouter/anthropic/claude-sonnet-4.6"
REQUIRED = f"Use opencode (model {LONG_MODEL}, effort high)."


def peer():
    def reply(req, **result):
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=result)), flush=True)

    def chunk(text):
        update = dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=text))
        print(json.dumps(dict(jsonrpc="2.0", method="session/update",
                              params=dict(sessionId="local", update=update))), flush=True)

    def step(stage, key, name, tool, text, **options):
        line = json.dumps(dict(stage=stage, id=key, name=name, tool=tool, text=text, **options)) + "\n"
        chunk(line[:9])
        chunk(line[9:])

    reply(json.loads(input()), protocolVersion=1, agentCapabilities={})
    req = json.loads(input())
    assert Path(req["params"]["cwd"]).resolve() == Path.cwd().resolve() != Path.home().resolve()
    model, effort = "fast", "low"

    def options():
        models = ["fast"] if (Path.home() / "unavailable").exists() else ["fast", "deliberate"]
        rows = [dict(type="select", id="model", currentValue=model,
                     options=[dict(value=choice) for choice in models])]
        if model == "deliberate":
            rows.append(dict(type="select", id="depth", category="thought_level", currentValue=effort,
                             options=[dict(value="low"), dict(value="high")]))
        return rows

    reply(req, sessionId="local", configOptions=options())
    while (line := sys.stdin.readline()):
        req = json.loads(line)
        if req["method"] != "session/set_config_option":
            break
        params = req["params"]
        if params["configId"] == "model":
            model = params["value"]
        else:
            assert params["configId"] == "depth" and model == "deliberate"
            effort = params["value"]
        reply(req, configOptions=options())
    else:
        return
    assert req["method"] == "session/prompt"
    prompt = req["params"]["prompt"][0]["text"]
    assert "private buffer" not in prompt
    assert "test/model" in prompt
    if (Path.home() / "unavailable").exists():
        (Path.home() / "unexpected-prompt").touch()
    if model == "deliberate":
        assert effort == "high"
        if prompt.endswith("explain\nthis flow"):
            chunk(json.dumps({"message": "Which files should I review?"}))
        elif prompt.endswith("Use opencode (model test/model, effort high) for every opencode step."):
            assert "Which files should I review?" in prompt and "changed files" in prompt
            chunk(json.dumps({"message": "I added a read-only review."}) + "\n")
            step(1, "read", "Check edits", "opencode", "Review changes", model="test/model", effort="high")
            while not (Path.home() / "finish-turn").exists():
                sleep(.04)
        elif prompt.endswith("try a bad step"):
            assert 'opencode("Check edits"' in prompt
            step(1, "bad", "Bad step", "gpt", "Review changes", model="unlisted")
        else:
            assert prompt.endswith("keep the review")
            assert 'opencode("Check edits"' in prompt and "Which files should I review?" in prompt
            assert "I added a read-only review." in prompt and "try a bad step" not in prompt
            step(1, "read", "Revised review", "opencode", "Review diff", model="test/model", effort="high")
    elif prompt.endswith("clarify " + REQUIRED):
        chunk(json.dumps({"message": "What scope?"}) + "\n")
        while not (Path.home() / "reply").exists():
            sleep(.04)
    elif prompt.endswith("local files " + REQUIRED):
        step(1, "read", "Dropped model", "opencode", "Review files")
    elif prompt.endswith("other files " + REQUIRED):
        step(1, "read", "Inspect all test changes", "opencode", "x" * 146 + " END",
             model=LONG_MODEL, effort="high")
    elif prompt.endswith("rework"):
        assert 'opencode("Review"' in prompt and "Previous draft:" in prompt
        step(1, "save", "Record result", "run", "touch marker")
    elif prompt.endswith("invalid"):
        step(2, "gap", "Gap", "run", "false")
    else:
        assert prompt.endswith("inspect changes")
        step(1, "scope", "Pin revision", "run", "git rev-parse --short HEAD")
        while not (Path.home() / "release").exists():
            sleep(.04)
        step(2, "lint", "Lint", "run", "make check")
        step(2, "read", "Review", "opencode", "Review the diff at ${scope}")
        step(3, "join", "Summarize", "claude", "Summarize the changes.")
    reply(req, stopReason="end_turn")


if sys.argv[1:] == ["models"]:
    for method in ("initialize", "initialized", "model/list"):
        req = json.loads(input())
        assert req["method"] == method
        if method == "initialized":
            continue
        model = dict(model="gpt-6-luna", hidden=False, supportedReasoningEfforts=[dict(reasoningEffort="max")])
        result = dict(data=[model]) if method == "model/list" else {}
        print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=result)), flush=True)
    sys.exit()
if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions
from extensions import expect, repo, send, tm


def choose():
    # The previous graph can already show the provider name behind the picker.
    expect("ACP PROVIDERS", "streamer", "Build a Braki workflow")
    send("streamer", "Enter")
    expect("Describe a workflow", "streamer", "INSERT", absent="ACP PROVIDERS")


def check(root):
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    peer_cmd = [sys.executable, str(Path(__file__).resolve()), "peer"]
    (cfg / "tools.json").write_text(json.dumps({"agents": {"streamer": peer_cmd}}))
    (root / "note.txt").write_text("private buffer\n")
    tm("new-session", "-d", "-x", "138", "-y", "34",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("Space", "af")
        expect("Build a workflow")
        send("b")
        expect("ACP PROVIDERS", "streamer", "AGENTS  /  BRAKI")
        send("Escape")
        expect("Build a workflow", absent="ACP PROVIDERS")
        send("b")
        choose()
        send("do not send!", "BSpace")
        expect("INSERT", "do not send", absent="do not send!")
        send("C-h")
        expect("i CHAT", "do not send", absent="INSERT")
        send("i", "Escape")
        expect("NORMAL", "do not send")
        for partial in ("d", ":mod"):
            send(partial, "C-h")
            expect("i CHAT", "do not send")
            send("i", "word", "Escape")
            expect("NORMAL", "do not sendword", absent=":modword")
            send("u")
            expect("NORMAL", "do not send", absent="sendword")
        send(":q", "Enter")
        expect("Unsent builder prompt", "do not send", ":q! discard")
        send(":qa", "Enter")
        expect("Unsent builder prompt", "do not send", ":qa! discard")
        send("C-h")
        expect("i CHAT")
        send("Escape")
        expect("private buffer", absent="BRAKI  /  BUILDER")
        send(":wqa", "Enter")
        expect("Unsent builder prompt", "Space af")
        send("Space", "af")
        expect("i CHAT", "do not send")
        send("i", "Escape")
        expect("NORMAL", "do not send")
        send(":q!", "Enter")
        expect("Build a workflow", absent="Building")
        send("b")
        choose()
        send("inspect changes", "Escape")
        expect("NORMAL", "inspect changes")
        send(":w", "Enter")
        expect("Describe a workflow", "inspect changes", absent="Building")
        send("Enter")
        expect("Building", "Pin revision", "git rev-parse", absent="Summarize")
        send("r")
        expect("Building", absent="Start project workflow")
        send("x")
        expect("Cancelled", "i retry", absent="Plan ready")
        send("i")
        expect("Describe a workflow", "inspect changes")
        send("Enter")
        expect("Building", "Pin revision", absent="Summarize")
        (root / "release").touch()
        expect("Plan ready", "Pin revision", "Review", "Summarize", "OpenCode")
        send("k")
        expect("Review the diff at ${scope}")
        tm("resize-window", "-x", "69", "-y", "15")
        expect("Plan ready", "Review")
        tm("resize-window", "-x", "138", "-y", "34")
        send("e")
        expect("workflow-", "Draft / :w save")
        assert not list(root.glob("*.braki"))
        send(":w", "Enter")
        expect("Saved")
        graph, = root.glob("*.braki")
        assert "{scope} > {lint}, {read}" in graph.read_text()
        assert "{lint}, {read} > {join}" in graph.read_text()
        send("Space", "af")
        expect("Plan ready")
        send("i")
        expect("What should change?")
        send("rework", "Enter")
        expect("Plan ready", "Record result", absent="Summarize")
        send("r")
        expect("Start project workflow", "Allow once")
        send("d")
        expect("Declined", absent="Allow once")
        assert not (root / "marker").exists()
        send("n")
        expect("i retry", "Cancelled")
        send("n")
        expect("Plan ready", "Summarize")
        send("n")
        expect("Plan ready", "Record result")
        send("r")
        expect("Start project workflow", "Allow once")
        assert not (root / "marker").exists()
        send("y", "Enter")
        expect("touch marker", "Allow once")
        assert not (root / "marker").exists()
        send("y", "Enter")
        expect("1/1 done")
        assert (root / "marker").is_file()
        send("Escape")
        expect("NORMAL")
        send("Space", "wb")
        choose()
        send("invalid", "Enter")
        expect("Use consecutive stages", "i retry")
        send("i")
        expect("invalid", "Describe a workflow")
        send("Escape")
        expect("NORMAL", "Describe a workflow")
        send("A temporary", "Escape")
        expect("NORMAL", "invalid temporary")
        send(":q!", "Enter")
        expect("i retry", absent="temporary")
        send("i", "Escape")
        expect("NORMAL", "1  invalid", absent="temporary")
        send("dd")
        expect("NORMAL", "Describe a workflow", absent="1  invalid")
        send("C-h", "b")
        choose()
        send("Escape")
        expect("NORMAL", "Describe a workflow", absent="i retry")
        send(":qa", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


def dialogue(root):
    tm("new-session", "-d", "-x", "120", "-y", "32",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("Space", "wb")
        choose()
        send("explain", "C-o", "this flow", "Escape")
        expect("NORMAL", "explain", "this flow")
        send(":model", "Enter")
        expect("BUILDER MODELS", "deliberate", "Provider default")
        send("deliberate", "Enter")
        expect("Next   deliberate", "this flow")
        send(":effort", "Enter")
        expect("BUILDER EFFORT", "low", "high")
        send("high", "Enter")
        expect("effort high", "this flow")
        send("Enter")
        expect("Agent reply", "Which files should I review?", "deliberate / high", "i reply")
        send("r")
        expect("Agent reply", absent="Start project workflow")
        send("ichanged files", "Escape")
        expect("NORMAL", "changed files")
        send(":harnesses", "Enter")
        expect("WORKFLOW HARNESSES", "test/model, effort high", absent="gpt-6-luna")
        tm("resize-window", "-x", "80", "-y", "32")
        send("gpt-6-luna", "C-r")
        expect("> gpt-6-luna", "gpt-6-luna, effort max", "^R sync Codex")
        catalog = root / "catalog/models.json"
        original = catalog.read_text()
        catalog.write_text(json.dumps(dict(json.loads(original), gpt=[])))
        send("C-r")
        expect("models.json overrides", absent="Use gpt (model gpt-6-luna")
        catalog.write_text(original)
        tm("resize-window", "-x", "120", "-y", "32")
        send("C-u", "test/model", "high", "C-a")
        expect("changed files Use opencode", "for every opencode step.", "INSERT")
        send("Enter")
        expect("Building", "Check edits", "I added a read-only review.", "i follow-up")
        send("itry a bad step", "Enter")
        expect("message kept", "try a bad step", "INSERT")
        send("C-g")
        expect("Which files should I review?", "I added a read-only review.", "try a bad step")
        send("C-g")
        (root / "finish-turn").touch()
        expect("Plan ready", "test/model / high", "try a bad step", "INSERT")
        send("Enter")
        expect("Choose a catalog model", "i retry", "Previous plan")
        send("r")
        expect("i retry", absent="Start project workflow")
        send("p")
        expect("Plan ready", "Check edits")
        send("n")
        expect("Choose a catalog model")
        (root / "unavailable").touch()
        send("i", "Escape")
        expect("NORMAL", "try a bad step")
        send("dd", "ikeep the review", "Enter")
        expect("Model unavailable", "i retry")
        assert not (root / "unexpected-prompt").exists()
        (root / "unavailable").unlink()
        send("i")
        expect("INSERT", "keep the review")
        send("Enter")
        expect("Plan ready", "Revised review", "test/model / high")
        send("c")
        expect("Which files should I review?", "changed files", "I added a read-only review.", "keep the review")
        send("c", "r")
        expect("Start project workflow")
        send("y", "Enter")
        expect("opencode@test/model", "effort high", "Review diff")
        send("d")
        expect("Declined", "i refine draft")
        send("i")
        expect("What should change?", "INSERT", "Revised review")
        send("Escape")
        expect("NORMAL", "Revised review")
        send("Escape")
        expect("i revise")
        catalog = root / "catalog/models.json"
        contents = catalog.read_text()
        catalog.write_text("{}")
        send("r")
        expect("Braki /", "test/model", "braki harnesses", "i refine draft", absent="Start project workflow")
        catalog.write_text(contents)
        send("Escape")
        expect("NORMAL")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


def clarification(root):
    tm("new-session", "-d", "-x", "120", "-y", "32",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("Space", "wb")
        choose()
        send("clarify", "Escape")
        expect("NORMAL", "clarify")
        send(":harnesses", "Enter")
        expect("WORKFLOW HARNESSES", "openrouter/anthropic")
        send("sonnethigh", "Enter")
        expect("clarify " + REQUIRED)
        send("Enter")
        expect("What scope?", "Building")
        send("ilocal")
        expect("INSERT", "local")
        (root / "reply").touch()
        expect("Agent reply", "local " + REQUIRED)
        send(" files", "Enter")
        expect("Missing selected workflow settings", "i retry")
        send("i", "Escape")
        expect("NORMAL", "local files " + REQUIRED)
        send("0cwother", "Enter")
        expect("Plan ready", "Inspect all test changes")
        send("r")
        expect("Start project workflow")
        tm("resize-window", "-x", "36", "-y", "10")
        expect("Allow once")
        send("y", "Enter")
        expect("Review full request")
        send("p")
        expect("PERMISSION", "Space next", "effort high")
        send("y", "Enter", "Space")
        expect("Space next", "xxxxxxxxx")
        send("Space")
        expect(" END", "y + Enter")
        send("k")
        expect("Space next")
        send("Space")
        expect(" END", "y + Enter")
        send("y")
        expect("Enter confirm")
        send("d")
        expect("Declined")
        assert not (root / "agent-started").exists()
    finally:
        tm("kill-server")


def graphics(root):
    from graphics_pty import frames, session, wait_for

    (root / "release").unlink()
    with session(cols=120, rows=32, args=(str(root / "note.txt"),), HOME=str(root), quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"private buffer")
        os.write(fd, b" wb")
        wait_for(fd, b"streamer")
        os.write(fd, b"streamer\r")
        wait_for(fd, b"Describe a workflow")
        os.write(fd, b"inspect changes\r")
        partial = list(frames(wait_for(fd, b"f=24,")))
        assert partial and partial[-1][0]["c"] == "120"
        (root / "release").touch()
        # The status row is flushed before the renderer sends the image.
        ready = wait_for(fd, b"Plan ready")
        if b"f=24," not in ready:
            ready += wait_for(fd, b"f=24,")
        final = list(frames(ready))
        assert final and final[-1][1] != partial[-1][1]
        os.write(fd, b"\x1b")
        wait_for(fd, b"a=d,d=I")


with TemporaryDirectory(prefix="nb-builder-ui-") as tmp:
    extensions.root = Path(tmp)
    root = extensions.root
    os.environ["PATH"] = str(root) + os.pathsep + os.environ["PATH"]
    os.environ["BRAKI_HOME"] = str(root / "catalog")
    (root / "catalog").mkdir()
    (root / "catalog/models.json").write_text(json.dumps({"opencode": [
        {"id": "test/model", "efforts": ["high"]}, {"id": LONG_MODEL, "efforts": ["high"]}]}))
    for name in ("opencode", "claude", "codex", "grok"):
        tool = root / name
        tool.write_text(f"""#!/bin/sh
if [ "$1" = --version ]; then echo '{name} v2.6.7'; exit 0; fi
if [ "{name}" = codex ] && [ "$1" = app-server ]; then
    exec {quote(sys.executable)} {quote(str(Path(__file__).resolve()))} models
fi
touch "$HOME/agent-started"
exit 13
""")
        tool.chmod(0o755)
    check(extensions.root)
    dialogue(root)
    clarification(root)
    graphics(extensions.root)
    assert not (root / "agent-started").exists()
    print("Streaming builder, graph review, source, revision, approval, execution and retry passed.")
