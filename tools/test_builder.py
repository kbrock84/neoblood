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

    commands = dict(sessionUpdate="available_commands_update",
                    availableCommands=[dict(name="review", description="Review workflow")])
    notice = json.dumps(dict(jsonrpc="2.0", method="session/update",
                             params=dict(sessionId="local", update=commands)))
    late = (Path.home() / "late-skills").exists()
    if not late:
        print(notice, flush=True)
    reply(req, sessionId="local", configOptions=options())
    if late:
        print(notice, flush=True)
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
    elif prompt.endswith("repair my plan"):
        step(1, "start", "First partial step", "run", "git status")
        step(3, "broken", "Skipped stage", "gpt", "Check forms")
        while not (Path.home() / "finish-bad-reply").exists():
            sleep(.04)
        reply(req, stopReason="end_turn")
        req = json.loads(input())
        assert req["params"]["sessionId"] == "local"
        assert "consecutive stages" in req["params"]["prompt"][0]["text"]
        while not (Path.home() / "allow-correction").exists():
            sleep(.04)
        chunk(json.dumps({"message": "Repaired the **join**."}) + "\n")
        step(1, "first", "Navigation and layout on a narrow screen", "gpt",
             "Check back navigation, validation and saved preferences. " * 6 + "Café — END")
    elif prompt.endswith("broken again"):
        step(1, "temp", "Bad partial draft", "run", "true")
        step(3, "gap", "Gap", "run", "false")
        reply(req, stopReason="end_turn")
        req = json.loads(input())
        step(1, "temp", "Still partial", "run", "true")
        step(3, "gap", "Gap", "run", "false")
    elif prompt.endswith("rework"):
        assert "Previous draft:" in prompt
        assert 'opencode("Review"' in prompt or ('run("Record result"' in prompt and "inspect changes" in prompt)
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
    (cfg / "tools.json").write_text(json.dumps({"agents": {"streamer": peer_cmd, "helper": peer_cmd}}))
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
        submit()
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
        submit("rework")
        expect("Plan ready", "Record result", absent="Summarize")
        send("r")
        expect("Start project workflow", "Allow once")
        send("d")
        expect("Declined", absent="Allow once")
        assert not (root / "marker").exists()
        send("n")
        expect("Plan ready", "Record result", "Turn 3", absent="i retry")
        send("p")
        expect("Plan ready", "Summarize", "P newer")
        send("P")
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
        submit("invalid")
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


def submit(*keys):
    send(*keys, "Escape")
    expect("NORMAL")
    send("Enter")


def dialogue(root):
    tm("new-session", "-d", "-x", "120", "-y", "32",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4")
    try:
        expect("private buffer")
        send("Space", "wb")
        choose()
        send("explain", "Enter", "this flow", "Escape")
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
        send("cursor")
        expect("> cursor", "Use grok (model gpt-6.3-astra)", "^X Grok/Cursor")
        send("C-u", "neon", "C-x")
        expect("> neon", "Use grok (model gemini-4-neon)", "^X Grok/Cursor")
        send("Escape")
        expect("NORMAL", "changed files", absent="WORKFLOW HARNESSES")
        send(":harnesses cursor", "Enter")
        send("grok-4.7")
        expect("> grok-4.7", "Use grok (model grok-4.7)", "^X Grok/Cursor")
        send("C-u")
        send("gemini-demo", "C-g")
        expect("> gemini-demo", "gemini-demo, effort low", "^G agy")
        send("C-u", "gpt-6-luna", "C-r")
        expect("> gpt-6-luna", "gpt-6-luna, effort max", "^R sync Codex")
        catalog = root / "catalog/models.json"
        original = catalog.read_text()
        catalog.write_text(json.dumps(dict(json.loads(original), gpt=[])))
        send("C-r")
        expect("models.json overrides", absent="Use gpt (model gpt-6-luna")
        catalog.write_text(original)
        tm("resize-window", "-x", "120", "-y", "32")
        send("C-u", "test/model", "high", "C-a")
        expect("changed files Use opencode", "for every", "opencode step.", "INSERT")
        submit()
        expect("Building", "Check edits", "I added a read-only review.", "i follow-up")
        submit("itry a bad step")
        expect("message kept", "try a bad step", "NORMAL")
        send("C-g")
        expect("Which files should I review?", "I added a read-only review.", "try a bad step")
        send("C-g")
        (root / "finish-turn").touch()
        expect("Plan ready", "test/model / high", "try a bad step", "NORMAL")
        send("Enter")
        expect("Choose a catalog model", "i retry", "Previous plan")
        send("r")
        expect("i retry", absent="Start project workflow")
        send("p")
        expect("Plan ready", "Check edits")
        send("P")
        expect("Choose a catalog model")
        (root / "unavailable").touch()
        send("i", "Escape")
        expect("NORMAL", "try a bad step")
        submit("dd", "ikeep the review")
        expect("Model unavailable", "i retry")
        assert not (root / "unexpected-prompt").exists()
        (root / "unavailable").unlink()
        send("i")
        expect("INSERT", "keep the review")
        submit()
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
        expect("clarify Use opencode", "effort high).")
        submit()
        expect("What scope?", "Building")
        send("ilocal")
        expect("INSERT", "local")
        (root / "reply").touch()
        expect("Agent reply", "local Use opencode", "effort high).")
        submit(" files")
        expect("Missing selected workflow settings", "i retry")
        send("i", "Escape")
        expect("NORMAL", "local files Use opencode", "effort high).")
        submit("0cwother")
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


def recovery(root):
    tm("new-session", "-d", "-x", "140", "-y", "36",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} note.txt; sleep 4")
    try:
        expect("private buffer")
        send("Space", "wb")
        choose()
        submit("repair my plan")
        expect("Preview discarded", "consecutive stages", absent="First partial step")
        (root / "finish-bad-reply").touch()
        frame = expect("Correcting draft", "consecutive stages", "Sent to designer", absent="First partial step")
        assert all(line.find("Sent to designer") >= 84 for line in frame.splitlines() if "Sent to designer" in line)
        send("C-l", "keep this")
        expect("keep this", "INSERT")
        (root / "allow-correction").touch()
        expect("Plan ready", "Navigation and layout", "Repaired the", "keep this")
        send("Up")
        expect("HISTORY", "i type")
        send("i", "Escape")
        expect("NORMAL", "keep this", absent="BUILDER MODELS")
        send("Space", "am")
        expect("BUILDER MODELS", "deliberate")
        send("Escape")
        expect("NORMAL", "keep this", absent="BUILDER MODELS")
        send("Space", "aj")
        expect("OPEN CHATS", "Workflow builder", "repair my plan")
        send("builder")
        expect("> builder", "repair my plan", absent="New chat")
        send("Escape")
        expect("NORMAL", "keep this", absent="OPEN CHATS")
        send(":designer", "Enter")
        expect("ACP PROVIDERS", "helper")
        send("helper", "Enter")
        expect("DESIGNER   /   helper", "keep this", absent="ACP PROVIDERS")
        tm("resize-window", "-x", "80", "-y", "28")
        send("A", "!", "Escape")
        expect("Next send to helper", "keep this!", "NORMAL")
        send("dd", "i/")
        expect("BUILDER SKILLS", "/review")
        send("Escape")
        expect("INSERT", absent="BUILDER SKILLS")
        (root / "late-skills").touch()
        tm("resize-window", "-x", "140", "-y", "36")
        send("BSpace", "/")
        expect("BUILDER SKILLS", "/review")
        send("Enter")
        expect("INSERT", "/review", absent="BUILDER SKILLS")
        send("@")
        expect("PATH ONLY", "note.txt")
        send("note.txt")
        expect("> note.txt", "private buffer")
        send("Enter")
        expect("/review @note.txt", absent="PATH ONLY")
        submit("Escape", "dd", "ibroken again")
        expect("Draft rejected", "Previous plan", "consecutive stages", absent="Still partial")
        send("r")
        expect("i retry", absent="Start project workflow")
        send("p")
        expect("Plan ready", "Navigation and layout")
        send("Enter")
        expect("STEP DETAILS", "Navigation and layout", "Café — END")
        tm("resize-window", "-x", "80", "-y", "20")
        # The wide popup already fits the whole step. Wait for the narrow
        # layout to expose scrolling before asking it to jump to the end.
        expect("STEP DETAILS", "Navigation and layout", "j/k scroll", absent="Café — END")
        send("G")
        expect("STEP DETAILS", "Café — END")
        send("Escape")
        expect("Plan ready", absent="STEP DETAILS")
    finally:
        tm("kill-server")


def sessions(root):
    home = root / "chats"
    cfg = home / ".config/neoblood"
    cfg.mkdir(parents=True)
    (cfg / "tools.json").write_bytes((root / ".config/neoblood/tools.json").read_bytes())
    command = f"HOME={quote(str(home))} {quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 4"
    tm("new-session", "-d", "-x", "140", "-y", "36", command)
    try:
        expect("private buffer")
        send("Space", "wb")
        choose()
        submit("inspect changes")
        expect("Building", "Pin revision")
        send("i", "draft A", "Escape")
        expect("NORMAL", "draft A")
        send("Space", "aj")
        expect("OPEN CHATS", "Workflow builder", "+draft")
        send("new", "Enter")
        expect("ACP PROVIDERS", "helper", "Draft only / connect on send")
        send("helper", "Enter")
        expect("INSERT", "helper", absent="BRAKI  /  BUILDER")
        send("draft B", "Escape")
        expect("NORMAL", "draft B")
        (home / "release").touch()
        send("Space", "aj", "builder")
        expect("OPEN CHATS", "inspect changes")
        send("Enter")
        expect("Plan ready", "Summarize", "draft A", "INSERT", absent="draft B")
        send("Escape")
        expect("NORMAL")
        send("dd")
        submit("irework")
        expect("Turn 2", "Plan ready", "Record result")
        send("Space", "aj")
        expect("OPEN CHATS", "helper", "Workflow builder")
        send("helper", "Enter")
        expect("draft B", "INSERT", absent="BRAKI  /  BUILDER")
        send("C-h")
        expect("private buffer")
        send(":chats builder", "Enter")
        frame = expect("OPEN CHATS", "inspect changes", "Turn 2")
        assert sum("#" in line and "Workflow builder / streamer" in line for line in frame.splitlines()) == 1, frame
        send("Enter")
        expect("Record result", "INSERT")
        send("C-h", "Escape")
        expect("private buffer")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")
    archive, = (home / ".local/share/neoblood/sessions").glob("*.json")
    tm("new-session", "-d", "-x", "140", "-y", "36", command)
    try:
        expect("private buffer")
        send("Space", "ah")
        expect("HISTORY", "inspect changes", "Enter to open workflow builder")
        send("builder")
        frame = expect("> builder", "Enter to open workflow builder")
        assert frame.count("inspect changes") == 1, frame
        send("Enter")
        expect("Saved chat", "Continue workflow", "rework", absent="Plan ready")
        submit("rework")
        expect("Turn 3", "Plan ready", "Record result")
        send("b")
        choose()
        send("another workflow", "C-h", "n")
        expect("Turn 3", "Plan ready", "Record result")
        send("n")
        expect("another workflow", "i CHAT", absent="Record result")
        # Let the editor finish saving and release the history lock before
        # replacing the archive for the full-workspace case below.
        send("C-h", "Escape")
        expect("private buffer")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")
    # Even a full set of archived conversations must have a way to make room.
    data = json.loads(archive.read_text())
    data["chats"] = [data["chats"][0]] * 24
    archive.write_text(json.dumps(data))
    tm("new-session", "-d", "-x", "140", "-y", "36", command)
    try:
        expect("private buffer")
        send("Space", "wb")
        expect("ACP PROVIDERS", "streamer")
        send("streamer", "Enter")
        expect("Workspace full", ":delete-chat")
        send("C-l")
        expect("Saved chat", "INSERT")
        send("Escape")
        expect("NORMAL")
        send(":delete-chat", "Enter")
        expect(":delete-chat! removes", "Saved chat")
        send(":delete-chat!", "Enter")
        expect("Removed workflow builder chat", "private buffer")
        assert len(json.loads(archive.read_text())["chats"]) == 23
        send("Space", "wb")
        choose()
        expect("Describe a workflow", "INSERT")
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
        os.write(fd, b"inspect changes\x1b")
        wait_for(fd, b"NORMAL")
        os.write(fd, b"\r")
        partial = list(frames(wait_for(fd, b"f=24,")))
        assert partial and partial[-1][0]["c"] == "72"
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
    for name in ("opencode", "claude", "codex", "grok", "agy"):
        tool = root / name
        tool.write_text(f"""#!/bin/sh
if [ "$1" = --version ]; then echo '{name} v2.6.7'; exit 0; fi
if [ "{name}" = grok ] && [ "$1" = models ]; then
    printf 'Available models:\\n  * grok-4.7 (default)\\n  - gpt-6.3-astra\\n  - gemini-4-neon\\n'
    exit 0
fi
if [ "{name}" = agy ] && [ "$1" = models ]; then
    printf 'gemini-demo-low\\tGemini Demo (Low)\\n'
    exit 0
fi
if [ "{name}" = codex ] && [ "$1" = app-server ]; then
    exec {quote(sys.executable)} {quote(str(Path(__file__).resolve()))} models
fi
touch "$HOME/agent-started"
exit 13
""")
        tool.chmod(0o755)
    check(extensions.root)
    sessions(root)
    dialogue(root)
    clarification(root)
    recovery(root)
    graphics(extensions.root)
    assert not (root / "agent-started").exists()
    print("Streaming builder, graph review, source, revision, approval, execution and retry passed.")
