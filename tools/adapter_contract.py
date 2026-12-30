"""Check ACP discovery and extension validation with the real native worker."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from unittest.mock import patch

EDITOR = Path(__file__).resolve().parents[1] / "neoblood"


def worker(op, arg="", *, answers=(), expected="done", **kwargs):
    """Start only the compiled worker, in the caller's temporary HOME."""
    request = dict(id=1, arg=arg, source="", path="", at=0, rev=1)
    request.update(kwargs)
    decisions = iter(answers)
    with subprocess.Popen([EDITOR, "--adapter-job"], text=True, cwd=Path.home(),
                          stdin=-1, stdout=-1, start_new_session=True) as proc:
        def send(command):
            proc.stdin.write(json.dumps(dict(request, op=command)) + "\n")
            proc.stdin.flush()

        try:
            send(op)
            replies = []
            for line in proc.stdout:
                row = json.loads(line)
                assert row["id"] == 1, row
                replies.append(row)
                if row["tag"] == "ask":
                    answer = next(decisions, None)
                    assert answer is not None, replies
                    send(":yes" if answer else ":no")
            assert replies and replies[-1]["tag"] == expected, replies
            assert proc.wait(timeout=5) == (0 if expected == "done" else 1)
            assert next(decisions, None) is None, replies
            return replies
        finally:
            if proc.poll() is None:
                proc.kill()


def available_providers():
    return [e["text"] for e in worker(":providers") if e["tag"] == "provider"]


def check_cursor():
    # Exercise discovery, CLI selection and the real worker without any installed agent.
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp, PATH=tmp):
        root = Path(tmp)
        cursor = root / "cursor-agent"
        generic = root / "agent"
        generic.write_text("#!/bin/sh\nexit 1\n")
        generic.chmod(0o755)
        assert "cursor" not in available_providers()
        cursor.write_text(f"#!{sys.executable}\n" + """
import json
from pathlib import Path
import sys
with (Path.home() / "calls").open("a") as f:
    print(*sys.argv[1:], file=f)
if sys.argv[1:] == ["help", "acp"]:
    print("Usage: agent acp [options]")
    sys.exit(0)
assert sys.argv[1:] in (["acp"], ["acp", "--trust"])
if "--trust" in sys.argv:
    import os
    assert Path(os.environ["PWD"]) == Path.cwd()
    assert Path.cwd().name.startswith("nb-acp-") and not list(Path.cwd().iterdir())
for method, result in [
    ("initialize", dict(protocolVersion=1, authMethods=[dict(id="cursor_login")])),
    ("session/new", dict(sessionId="local")),
]:
    msg = json.loads(input())
    assert msg["method"] == method
    if method == "session/new":
        assert msg["params"]["cwd"] == str(Path.cwd())
        failure = Path.home() / "rejection"
        if failure.exists():
            error = json.loads(failure.read_text())
            print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], error=error)), flush=True)
            break
    if method == "session/new" and (Path.home() / "signed-out").exists():
        error = dict(code=-32000, message="https://example.invalid/private")
        print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], error=error)), flush=True)
        break
    print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], result=result)), flush=True)
sys.stdin.read()
""")
        cursor.chmod(0o755)
        calls = root / "calls"
        assert "cursor" in available_providers()
        config = root / ".config/neoblood/tools.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"agents": {"cursor": False}}))
        assert "cursor" not in available_providers()
        config.unlink()
        assert not calls.exists()
        cmd = [sys.executable, str(Path(__file__).with_name("live_acp.py").resolve()), "cursor"]

        def handshake():
            return subprocess.run(cmd, timeout=15, capture_output=True, text=True)

        result = handshake()
        assert result.returncode == 0 and "cursor Session ready" in result.stdout, result
        assert calls.read_text().splitlines() == ["help acp", "acp --trust"]
        # Reassigning a real workspace must not inherit temporary directory trust.
        (root / ".git").mkdir()
        replies = worker(":chat", "cursor", project=True, resume="previous", expected="error")
        assert "Session loading unavailable" in replies[-1]["text"]
        assert calls.read_text().splitlines()[-2:] == ["help acp", "acp"]
        # A command in tools.json is explicit even when it spells the default.
        config.write_text(json.dumps({"agents": {"cursor": ["cursor-agent", "acp"]}}))
        result = handshake()
        assert result.returncode == 0 and calls.read_text().splitlines()[-2:] == ["help acp", "acp"], result
        config.unlink()
        (root / "signed-out").touch()
        result = handshake()
        assert result.returncode and "cursor-agent login" in result.stdout, result
        assert "example.invalid" not in result.stdout + result.stderr
        pinned = root / "approved build" / "cursor-agent"
        pinned.parent.mkdir()
        cursor.rename(pinned)
        # Neither a generic help page nor a failed probe can authorize a launch.
        for output, status in [("Usage: grok [OPTIONS] [PROMPT]...", 0), ("Usage: agent acp [options]", 1)]:
            cursor.write_text(f"""#!/bin/sh
echo "$@" >> "$HOME/calls"
echo "{output}"
exit {status}
""")
            cursor.chmod(0o755)
            assert "Cursor ACP unavailable" in handshake().stdout
        before = calls.read_text().splitlines()
        assert before == ["help acp", "acp --trust"] + ["help acp", "acp"] * 2 + ["help acp", "acp --trust"] + ["help acp"] * 2
        # A unified Grok alias must neither appear in the picker nor run as Cursor.
        (root / "grok").symlink_to(cursor)
        assert "cursor" not in available_providers()
        assert "Cursor ACP unavailable" in handshake().stdout
        assert calls.read_text().splitlines() == before
        # A pinned Cursor can coexist with the alias and runs exactly as configured.
        (root / "signed-out").unlink()
        agents = {"cursor": [str(pinned), "acp"]}
        config.write_text(json.dumps({"agents": agents}))
        assert "cursor" in available_providers()
        result = handshake()
        assert result.returncode == 0 and "cursor Session ready" in result.stdout, result
        assert calls.read_text().splitlines() == before + ["acp"]

        # Pinned clients keep their argv. Explain trust only when Cursor
        # names it, and never leak its raw error, path or login URL.
        failure = root / "rejection"
        for message, data, expected in [
            ("Invalid request: Workspace Trust Required: /private/foo", {}, "Cursor workspace trust required"),
            ("Invalid request", {"message": "Workspace Trust Required: /private/foo"}, "Cursor workspace trust required"),
            ("Invalid request", {"message": "Other issue /private/foo"}, "session/new failed / RPC -32600"),
        ]:
            failure.write_text(json.dumps(dict(code=-32600, message=message, data=data)))
            result = handshake()
            assert result.returncode and expected in result.stdout, result
            assert "/private/foo" not in result.stdout + result.stderr
        assert calls.read_text().splitlines() == before + ["acp"] * 4


def check_agy():
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp, PATH=tmp):
        root = Path(tmp)
        assert "agy" not in available_providers()
        agy = root / "agy"
        agy.write_text(f"#!{sys.executable}\n" + """
import json, sys
from pathlib import Path
assert sys.argv[1:] == ["acp"]
Path.home().joinpath("called").touch()
config = [dict(type="select", id=k, category=k, currentValue=v, options=[dict(value=v, name=v)])
          for k, v in (("model","gemini-test"),("thought_level","low"))]
for method, result in [
    ("initialize", dict(protocolVersion=1)),
    ("session/new", dict(sessionId="session", configOptions=config)),
]:
    msg = json.loads(input())
    assert msg["method"] == method
    reply = dict(jsonrpc="2.0", id=msg["id"])
    if method == "session/new" and (Path.home() / "signed-out").exists():
        reply["error"] = dict(code=-32000, message="private")
    else:
        reply["result"] = result
    print(json.dumps(reply), flush=True)
sys.stdin.read()
""")
        agy.chmod(0o755)
        assert "agy" in available_providers() and not (root / "called").exists()
        assert any(row["text"] == "gemini-test" for row in worker(":acp", "agy"))
        (root / "signed-out").touch()
        error = worker(":acp", "agy", expected="error")[-1]["text"]
        assert "agy login" in error and "private" not in error
        config = root / ".config/neoblood/tools.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"agents": {"agy": False}}))
        assert "agy" not in available_providers()


def check_extensions():
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
        home = Path(tmp)
        config = home / ".config/neoblood/tools.json"
        config.parent.mkdir(parents=True)
        tool = home / "fixture"
        config.write_text(json.dumps({"extensions": {"example": [str(tool)]}}))

        def propose(offset, expected):
            result = dict(kind="propose", revision=1, at=offset, before="b\n", after="c\n")
            tool.write_text("#!/bin/sh\ncat >/dev/null\nprintf %s '" + json.dumps(result) + "'\n")
            tool.chmod(0o755)
            return worker(":extension", "example", source="éb\n", expected=expected)

        for offset in (False, True, 1, -1, 2.5):
            propose(offset, "error")
        reply = propose(2, "done")[0]
        assert (reply["tag"], reply["at"], reply["before"], reply["after"]) == ("patch", 2, "b\n", "c\n")


if __name__ == "__main__":
    signal.alarm(60)
    check_cursor()
    check_agy()
    check_extensions()
    print("Native agy and Cursor discovery, trust, session diagnostics and extension offsets passed.")
