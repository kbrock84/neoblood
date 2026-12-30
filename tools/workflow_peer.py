"""Black-box native worker harness. All fake subprocesses use an isolated HOME."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

EDITOR = Path(__file__).resolve().parents[1] / "neoblood"
HELLO = dict(type="hello", version=1)
START = dict(type="question", id=1, kind="permission", step=None)


def send(obj):
    print(json.dumps(obj), flush=True)


def braki(script):
    assert sys.argv[2] == "one fixed argument"
    argv = sys.argv[3:]
    with (Path.home() / "invocations").open("a") as log:
        print(json.dumps(argv), file=log)
    if argv in (["harnesses", "--json"], ["harnesses", "--sync-codex", "--json"], ["harnesses", "--sync-agy", "--json"]):
        send({"harnesses": script["harnesses"], "grokOverride": script.get("manual_grok", False)})
    elif argv == ["harnesses", "--sync-grok", "--json"]:
        if "synced" not in script:
            sys.exit("braki: Cannot read Cursor Unified models")
        send({"harnesses": script["synced"]})
    elif "--plan" in argv:
        if script.get("reject"):
            sys.exit("braki: Unsupported option")
        if "git status | wc" in Path(argv[1]).read_text():
            sys.exit("braki: '|' needs a shell, and commands don't run in one")
        print("custom plan")
    else:
        assert argv[0] == "run" and argv[2] == "--stdio"
        for item in script["events"]:
            send(item)
            if item["type"] == "question":
                answer = sys.stdin.readline()
                if not answer or json.loads(answer)["answer"] != "yes":
                    return
        if script.get("patch"):
            src = Path("src/viewport.blood")
            src.write_text(src.read_text().replace("cols - gutter", "cols - std.num.min(cols, gutter)"))


def acp(script):
    def reply(req, **values):
        send(dict(jsonrpc="2.0", id=req["id"], result=values))

    def chunk(text, sid="local"):
        update = dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=text))
        send(dict(jsonrpc="2.0", method="session/update", params=dict(sessionId=sid, update=update)))

    reply(json.loads(input()), protocolVersion=1, agentCapabilities={})
    opts = [dict(type="select", id="model", currentValue="old",
                 options=[dict(value="old"), dict(value="selected")])]
    reply(json.loads(input()), sessionId="local", configOptions=opts)
    req = json.loads(input())
    if req["method"] == "session/set_config_option":
        # Deliberately ignore the chosen model.
        reply(req, configOptions=opts)
        return
    for turn in ("reply", "repair"):
        if turn not in script:
            break
        if turn == "repair":
            req = json.loads(input())
        assert req["method"] == "session/prompt" and req["params"]["sessionId"] == "local"
        assert len(req["params"]["prompt"]) == 1 and req["params"]["prompt"][0]["type"] == "text"
        with (Path.home() / "prompt").open("a") as log:
            log.write(("\n" if turn == "repair" else "") + req["params"]["prompt"][0]["text"])
        chunk("foreign\n", sid="elsewhere")
        text = script[turn]
        for i in range(0, len(text), 7):
            chunk(text[i:i+7])
        # Even after an invalid record the client must drain the turn and deny tools.
        send(dict(jsonrpc="2.0", method="session/request_permission", id=77, params=dict(sessionId="local")))
        assert json.loads(input())["result"]["outcome"]["outcome"] == "cancelled"
        if script.get("auth_error"):
            send(dict(jsonrpc="2.0", id=req["id"], error=dict(code=-32000, message="authenticate")))
            return
        reply(req, stopReason=script.get("stop", "end_turn"))


if __name__ == "__main__":
    (acp if sys.argv[1] == "acp" else braki)(json.loads((Path.home() / "test.json").read_text()))
    sys.exit()


def exercise(op, arg="", source="", builder=None, answer=":yes", home=None, **script):
    def packet(command):
        return json.dumps(dict(id=1, op=command, arg=arg, source=source, path="", rev=1, at=0,
                               builder=builder or {}, auto_approve=True)) + "\n"

    with (tempfile.TemporaryDirectory() if home is None else nullcontext(home)) as tmp:
        root = Path(tmp).resolve()
        config = root / ".config/neoblood"
        config.mkdir(parents=True, exist_ok=True)
        peer = [sys.executable, str(Path(__file__).resolve())]
        (config / "tools.json").write_text(json.dumps(dict(
            agents={"peer": peer + ["acp"]}, commands={"braki": peer + ["braki", "one fixed argument"]})))
        (root / "test.json").write_text(json.dumps(script))
        (root / "demo.braki").touch()
        env = dict(os.environ, HOME=str(root), PATH="/usr/bin:/bin")
        with subprocess.Popen([EDITOR, "--adapter-job"], env=env, cwd=root, text=True,
                              stdin=-1, stdout=-1, start_new_session=True) as worker:
            replies = []
            signal.alarm(15)
            try:
                worker.stdin.write(packet(op))
                worker.stdin.flush()
                for line in worker.stdout:
                    item = json.loads(line)
                    replies.append(item)
                    if item["tag"] == "ask":
                        assert op != ":builder", "Design turns may not grant tools"
                        worker.stdin.write(packet(answer))
                        worker.stdin.flush()
                assert replies and (worker.wait(3) == 0) == (replies[-1]["tag"] == "done"), replies
            finally:
                signal.alarm(0)
                if worker.poll() is None:
                    worker.kill()
        log = root / "invocations"
        prompt = root / "prompt"
        invocations = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return replies, invocations, prompt.read_text() if prompt.exists() else ""
