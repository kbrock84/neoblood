"""Drive a real terminal and a disposable, changing ACP session."""
import json
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory


def peer():
    def read(method):
        msg = json.loads(sys.stdin.readline())
        assert msg["method"] == method, msg["method"]
        return msg

    def reply(request, **result):
        print(json.dumps(dict(jsonrpc="2.0", id=request["id"], result=result)), flush=True)

    def notice(kind, **fields):
        print(json.dumps(dict(jsonrpc="2.0", method="session/update", params=dict(
            sessionId="fixture", update=dict(sessionUpdate=kind, **fields)))), flush=True)

    def settings(model, effort=None):
        result = [dict(id="engine", type="select", category="model", currentValue=model,
                       options=[dict(group="local", name="Local", options=[
                           dict(value="a", name="Swift"), dict(value="b", name="Deep")])])]
        if effort:
            result.append(dict(id="budget", type="select", category="thought_level", currentValue=effort,
                               options=[dict(value="lo", name="Low"), dict(value="hi", name="High")]))
        return result

    reply(read("initialize"), protocolVersion=1, agentCapabilities={})
    reply(read("session/new"), sessionId="fixture", configOptions=settings("a"))
    notice("available_commands_update", availableCommands=[dict(name="inspect", description="Inspect code")])
    for key, value, options in [("engine", "b", settings("b", "lo")), ("budget", "hi", settings("b", "hi"))]:
        msg = read("session/set_config_option")
        assert msg["params"] == dict(sessionId="fixture", configId=key, value=value)
        reply(msg, configOptions=options)
    notice("available_commands_update", availableCommands=[dict(name="trace", description="Trace execution")])
    msg = read("session/prompt")
    assert msg["params"]["prompt"] == [dict(type="text", text="/trace example")]
    notice("agent_message_chunk", content=dict(type="text", text="Received exact command"))
    reply(msg, stopReason="end_turn")
    sys.stdin.readline()


if len(sys.argv) > 1:
    peer()
    sys.exit()

import extensions as editor
from extensions import expect, send, tm, repo

with TemporaryDirectory(prefix="nb-options-") as tmp:
    editor.root = root = Path(tmp)
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    (cfg / "tools.json").write_text(json.dumps({"agents": {
        "codex": [sys.executable, str(Path(__file__).resolve()), "peer"], "claude": False, "opencode": False}}))
    (root / "file.c").write_text("int test;\n")
    tm("new-session", "-d", "-x", "124", "-y", "26",
       f"export HOME={quote(tmp)}; {quote(str(repo / 'neoblood'))} file.c; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Space", "am")
        expect("ACP PROVIDERS", "Codex")
        send("Enter")
        expect("MODELS", "Swift", "Deep", "Local")
        send("Escape")
        expect("INSERT", absent="MODELS")
        send("Escape")
        expect("NORMAL", "Space am")
        send("Space", "ae")
        expect("EFFORT", "No effort control")
        send("Escape")
        expect("NORMAL", "Space am", absent="EFFORT")
        send("Space", "am")
        expect("MODELS", "Deep")
        send("deep", "Enter")
        expect("ready   Deep   Low")
        expect("NORMAL", "Space am")
        send("Space", "ae")
        expect("EFFORT", "Low", "High")
        send("high", "Enter")
        expect("ready   Deep   High")
        send("i", "/")
        expect("SKILLS", "/trace", "Trace execution", absent="/inspect")
        send("tra", "Enter", "example")
        expect("INSERT", "/trace example")
        send("Escape")
        expect("NORMAL", "Enter send")
        send("Enter")
        expect("Received exact command", "ready")
        send("i", "check /tmp/test.c")
        expect("SKILLS", "tmp/test.c")
        send("Escape")
        expect("check /tmp/test.c", "INSERT")
    finally:
        tm("kill-server")
print("Session choices, changing effort and updated slash commands passed.")

sys.path.insert(0, str(repo / "adapters"))
from controls import Controls
from unittest.mock import Mock
choices = Controls(Mock(req={"op": ":chat"}))
choices.configure([], {"availableModels": [{"modelId": "old"}], "currentModelId": "old"})
choices.update(dict(sessionUpdate="config_option_update", configOptions=[]))
assert choices.selects["model"][1] == "old"
