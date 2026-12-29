"""Local adapter contract checks. No provider accounts or installed tools needed."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import language
from discover import discover
from main import Job
from providers import agent, available_providers, permission, Session


def check_cursor():
    # Exercise discovery, CLI selection and the real worker without any installed agent.
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp, PATH=tmp):
        root = Path(tmp)
        cursor = root / "cursor-agent"
        generic = root / "agent"
        generic.write_text("#!/bin/sh\nexit 1\n")
        generic.chmod(0o755)
        assert "cursor" not in available_providers({})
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
        assert "cursor" in available_providers({})
        assert "cursor" not in available_providers({"cursor": False})
        assert not calls.exists()
        cmd = [sys.executable, str(Path(__file__).with_name("live_acp.py").resolve()), "cursor"]

        def handshake():
            return subprocess.run(cmd, timeout=15, capture_output=True, text=True)

        result = handshake()
        assert result.returncode == 0 and "cursor Session ready" in result.stdout, result
        assert calls.read_text().splitlines() == ["help acp", "acp --trust"]
        # A command in tools.json is explicit even when it spells the default.
        config = root / ".config/neoblood/tools.json"
        config.parent.mkdir(parents=True)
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
        assert before == ["help acp", "acp --trust", "help acp", "acp", "help acp", "acp --trust"] + ["help acp"] * 2
        # A unified Grok alias must neither appear in the picker nor run as Cursor.
        (root / "grok").symlink_to(cursor)
        assert "cursor" not in available_providers({})
        assert "Cursor ACP unavailable" in handshake().stdout
        assert calls.read_text().splitlines() == before
        # A pinned Cursor can coexist with the alias and runs exactly as configured.
        (root / "signed-out").unlink()
        agents = {"cursor": [str(pinned), "acp"]}
        config.write_text(json.dumps({"agents": agents}))
        assert "cursor" in available_providers(agents)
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


async def check():
    # Assigning or reconnecting to a real checkout must not inherit the
    # temporary workspace's automatic Cursor trust.
    with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "cwd", return_value=Path(tmp)):
        (Path(tmp) / ".git").mkdir()
        job = Mock(req=dict(op=":chat", arg="cursor", project=True, resume="previous"))
        job.argv = lambda group, name, default: default
        job.start = AsyncMock(side_effect=FileNotFoundError("stop before launching"))
        with patch("providers.check_cursor", new=AsyncMock()):
            try:
                await agent(job)
            except FileNotFoundError:
                pass
        job.start.assert_awaited_once()
        assert job.start.await_args.args[0] == ["cursor-agent", "acp"]
        assert job.start.await_args.kwargs["cwd"] == tmp

    with patch.object(Path, "is_file", return_value=False):
        assert language.preset("c")[0].endswith("/clangd")
        assert language.preset("markdown")[-2].endswith("/marksman")
        assert language.preset("typescript") is None
        assert language.preset("braki") == ["braki", "lsp"]
    with patch.object(Path, "is_file", return_value=True):
        binary, command = language.preset("braki")
        assert binary.endswith("/languages-v1/bin/braki") and command == "lsp"

    stream = asyncio.StreamReader()
    stream.feed_eof()
    fallback = SimpleNamespace(stdout=stream, wait=AsyncMock(return_value=4))
    limited = SimpleNamespace(req=dict(op=":find", arg="never"), emit=Mock(),
                              start=AsyncMock(side_effect=[FileNotFoundError(), fallback]))
    await discover(limited)
    limited.emit.assert_called_once_with("50,000 paths scanned / open a smaller folder")
    job = Job(dict(source="x", arg="stub", at=0, rev=1, path="file.c", op=":hover"), None)
    job.emit = Mock()
    for pos in (False, True, 0.0):
        try:
            job.propose(pos, "", "value")
        except ValueError:
            continue
        raise AssertionError("Non-integer offset reached the shared channel")
    job.emit.assert_not_called()

    once = dict(optionId="one", name="Read this file", kind="allow_once")
    request = dict(options=[once], toolCall=dict(title="Inspect"))
    option, prompt = permission(request)
    assert option == "one" and once["name"] in prompt and "Inspect" in prompt
    assert not permission(dict(request, options=[once, dict(once, optionId="two")]))
    assert not permission(dict(request, toolCall=dict(kind="execute", title="Run", locations=["a"])))
    assert not permission(dict(request, options=[dict(once, kind="allow_always")]))
    session = Session(job, ".")
    job.req["source"] = "a\nb\n"
    session.context = True
    session.call = AsyncMock(return_value={"stopReason": "end_turn"})
    session.snapshot = Mock(return_value="a\nc\r\n")
    await session.prompt("edit")
    assert job.emit.call_args_list[0].args[1:] == ("patch", 2, "b\n", "c\n")

    idle = Session(job, ".")
    idle.send = AsyncMock()
    idle.sid = "session"
    job.proc = SimpleNamespace(stdout=asyncio.StreamReader())
    job.proc.stdout.feed_data(b'{"id":7,"method":"session/request_permission","params":{"sessionId":"session"}}\n')
    followup = asyncio.get_running_loop().create_future()
    followup.set_result("next")
    assert await idle.wait_for_prompt(followup) == "next"
    idle.send.assert_awaited_once_with(id=7, result={"outcome": {"outcome": "cancelled"}})
    idle.send.reset_mock()
    job.proc.stdout.feed_data(b'{"id":8,"method":"session/request_permission","params":{"sessionId":"session"}}')
    asyncio.get_running_loop().call_later(.02, job.proc.stdout.feed_data, b"\n")
    assert await idle.wait_for_prompt(followup) == "next"
    idle.send.assert_awaited_once_with(id=8, result={"outcome": {"outcome": "cancelled"}})
    job.ask = AsyncMock(return_value=True)
    await idle.update(dict(id=9, method="session/request_permission", params=dict(request, sessionId="session")))
    job.ask.assert_not_awaited()
    job.proc.stdout.feed_eof()
    try:
        await idle.wait_for_prompt(asyncio.get_running_loop().create_future())
    except EOFError:
        pass
    else:
        raise AssertionError("Idle EOF must end the session")

    proc = SimpleNamespace(stdin=Mock(), stdout=Mock(), wait=AsyncMock())
    proc.stdin.drain = AsyncMock()
    job.start = AsyncMock(return_value=proc)
    job.argv = Mock(return_value=["fixture"])
    messages = [
        {"id": 1, "result": {"capabilities": {"hoverProvider": True}}},
        {"id": 2, "result": None}, {"id": 3, "result": None},
    ]
    with patch.object(language, "read_lsp", side_effect=messages) as read:
        await language.check(job)
        assert read.await_count == 3
        proc.wait.assert_awaited_once()
        proc.stdin.close.assert_called_once()
        job.emit.assert_called_with("No documentation here", "hover")

    messages[1]["result"] = {"contents": [{"language": "c", "value": "int x"}, "A count."]}
    with patch.object(language, "read_lsp", side_effect=messages):
        await language.check(job)
        job.emit.assert_called_with("int x\nA count.", "hover")

    # Vue requests arrive as one array argument. Without a reply the server stalls.
    proc.stdin.write.reset_mock()
    frames = [
        {"id": 1, "result": {"capabilities": {"diagnosticProvider": {}}}},
        {"id": 11, "method": "workspace/configuration", "params": {"items": [{}, {}]}},
        {"method": "tsserver/request", "params": [[7, "_vue:projectInfo", {"file": "sample.vue"}]]},
        {"id": 2, "result": {"kind": "full", "items": [{"range": {"start": {"line": 2}}, "message": "bad tag"}]}},
        {"id": 3, "result": None},
    ]
    ts = AsyncMock(return_value={"configFileName": "tsconfig.json"})
    with patch.dict(job.req, op=":lsp", path="sample.vue"), patch.object(language, "read_lsp", side_effect=frames):
        await language.session(job, Path("sample.vue").resolve(), "vue", ["fixture"], ts=ts)
    ts.assert_awaited_once_with("_vue:projectInfo", {"file": "sample.vue"})
    packets = [json.loads(call.args[0].split(b"\r\n\r\n")[1]) for call in proc.stdin.write.call_args_list]
    assert any(m.get("id") == 11 and m["result"] == [None, None] for m in packets)
    assert any(m.get("method") == "tsserver/response" and m["params"] == [[7, ts.return_value]] for m in packets)
    job.emit.assert_any_call("! L3   bad tag")
    job.emit.assert_any_call("1 diagnostic")

    # A completed launcher can leave a helper attached to the same job.
    job.proc = SimpleNamespace(pid=12345, returncode=0, wait=AsyncMock())
    with patch.dict("main.HANDLERS", {":hover": AsyncMock()}), patch("main.os.killpg") as cleanup:
        await job.run()
        cleanup.assert_called_once()
        assert cleanup.call_args.args[0] == job.proc.pid
        job.proc.wait.assert_awaited_once()

    async def blocked():
        await asyncio.Event().wait()

    proc.stdin.drain.side_effect = blocked
    with patch.object(language, "EXTENSION_SECONDS", .03):
        try:
            async with asyncio.timeout(1) as outer:
                await language.extension(job)
        except TimeoutError:
            assert not proc.stdout.readline.called
            assert not outer.expired()
        else:
            raise AssertionError("Unresponsive extension must time out")


if __name__ == "__main__":
    check_cursor()
    asyncio.run(check())
    print("Cursor ACP, extension offsets, blocked writes and language server shutdown passed.")
