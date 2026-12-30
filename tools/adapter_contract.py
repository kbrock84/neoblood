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
from permissions import ToolCalls, permission
from providers import agent, available_providers, Session


def check_cursor(legacy=True):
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

        if legacy:
            cmd.append("--legacy")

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


async def check_auto_approval():
    job = Job(dict(id=7, op=":chat", source=""), None)
    job.emit = Mock()
    job.ask = AsyncMock()
    session = Session(job, ".")
    session.sid = "local"
    session.send = AsyncMock()
    job.set_approval("on")
    # The caller can authorize opaque inputs. Match the option kind rather
    # than a particular provider ID, order, display label or input schema.
    once = dict(kind="allow_once", optionId="exit-plan-default")
    request = dict(id=5, method="session/request_permission", params=dict(
        sessionId="local", toolCall=dict(toolCallId="42"),
        options=[dict(kind="allow_always", optionId="exit-plan-bypass"), once]))
    await session.update(request, prompting=True)
    session.send.assert_awaited_with(id=5, result={"outcome": {"outcome": "selected", "optionId": "exit-plan-default"}})
    for prompting, overrides in [(False, {}), (True, {"sessionId": "foreign"}), (True, {"toolCall": None}),
                                 (True, {"options": [once, dict(once, optionId="second")]})]:
        await session.update(dict(request, params=request["params"] | overrides), prompting=prompting)
        if "sessionId" in overrides:
            assert "error" in session.send.await_args.kwargs
        else:
            session.send.assert_awaited_with(id=5, result={"outcome": {"outcome": "cancelled"}})
    job.ask.assert_not_awaited()
    for op in (":review", ":builder", ":parallel", ":install", ":worktree"):
        other = Job(dict(id=8, op=op), None)
        other.set_approval("on")
        assert not other.req.get("auto_approve")


async def check_permission_cancel():
    writer = Mock()
    writer.transport.get_write_buffer_size.return_value = 0
    job = Job(dict(id=13, op=":chat", source=""), writer)
    job.proc = SimpleNamespace(stdout=asyncio.StreamReader())
    session = Session(job, ".")
    session.send = AsyncMock()
    session.sid = "session"
    tool = dict(toolCallId="1", kind="execute", title="Run", rawInput={"argv": ["echo", "ok"]})
    options = [dict(kind="allow_once", optionId="one")]
    msg = dict(id=7, method="session/request_permission", params=dict(sessionId="session", options=options, toolCall=tool))
    job.proc.stdout.feed_data(json.dumps(msg).encode() + b"\n")
    turn = asyncio.create_task(session.prompt("test"))
    await asyncio.sleep(0)
    assert job.answer and json.loads(writer.write.call_args.args[0])["tag"] == "ask"
    turn.cancel()
    try:
        await turn
    except asyncio.CancelledError:
        pass
    else:
        raise AssertionError("Cancellation did not stop the turn")
    sent = [a.kwargs for a in session.send.await_args_list]
    assert sent[1:] == [dict(id=7, result={"outcome": {"outcome": "cancelled"}}),
                        dict(method="session/cancel", params={"sessionId": "session"})]
    assert job.answer is None and not session.calls.pending


async def check_chat_feed():
    writer = Mock()
    writer.transport.get_write_buffer_size.return_value = 0
    job = Job(dict(id=7, op=":chat", source=""), writer)
    session = Session(job, ".")
    session.sid = "local"
    session.call = AsyncMock(return_value={"stopReason": "end_turn"})

    async def tool(kind, ident, status):
        update = dict(sessionUpdate=kind, toolCallId=ident, status=status)
        await session.update(dict(method="session/update", params=dict(sessionId="local", update=update)))
        return json.loads(json.loads(writer.write.call_args.args[0])["before"])["id"]

    original = await tool("tool_call", "a", "in_progress")
    await session.prompt("next turn")
    assert await tool("tool_call_update", "a", "completed") == original
    assert await tool("tool_call", "a", "pending") != original

    row = "|".join(map(str, range(20))) + "\n"
    table = row + "|".join(["---"] * 20) + "\n" + row * 180
    for i in range(3):
        session.streaming = table
        await tool("tool_call", str(i), "completed")
    assert job.sent >= len(table.encode()) * 3
    assert all(len(call.args[0]) <= 524288 for call in writer.write.call_args_list)
    job.emit("> next", "prompt")
    assert job.sent < 1024
    try:
        job.emit("", "markdown", before="x" * 524288, markdown_bytes=10)
    except ValueError as exc:
        assert "512 KiB" in str(exc)
    else:
        raise AssertionError("Formatted frames must still fit on the wire")


async def check():
    # Surface a useful location and version without logging exception arguments.
    broken = Job(dict(id=1, op=":library"), None)
    broken.emit = Mock()
    with patch("library.catalog", side_effect=TypeError("private data")):
        await broken.run()
    message, tag = broken.emit.call_args.args
    assert tag == "error" and "TypeError / library.py:" in message
    assert sys.version.split()[0] in message and "private data" not in message

    await check_chat_feed()
    await check_auto_approval()
    await check_permission_cancel()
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
    option, reject, prompt = permission(request, request["toolCall"])
    assert reject is None
    assert option == "one" and once["name"] in prompt and "Inspect" in prompt
    for invalid in (dict(request, options=[once, dict(once, optionId="two")]),
                    dict(request, toolCall=dict(kind="execute", title="Run", locations=["a"])),
                    dict(request, toolCall=dict(kind="execute", title="Run", rawInput={"cwd": "/tmp"})),
                    dict(request, options=[once, dict(once, kind="reject_once")]),
                    dict(request, options=[dict(once, kind="allow_always")])):
        try:
            permission(invalid, invalid["toolCall"])
        except ValueError:
            continue
        raise AssertionError("Unreviewable tool request")
    calls = ToolCalls()
    first = dict(toolCallId="1", title="One", kind="execute", rawInput={"command": "echo ok"})
    calls.resolve(first)
    calls.resolve(dict(first, toolCallId="2", title="Two"))
    _, _, prompt = permission(request, calls.resolve(dict(toolCallId="1", rawInput={"command": "a\nb\x1b[0m"})))
    assert prompt.isascii() and prompt.isprintable() and "One" in prompt and "echo ok" not in prompt
    assert r"a\nb\u001b[0m" in prompt
    calls.resolve(dict(toolCallId="1", status="completed"))
    assert not calls.resolve(dict(toolCallId="1"))
    assert calls.resolve(dict(toolCallId="2"))["title"] == "Two"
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

    async def expect_timeout():
        try:
            await language.extension(job)
        except asyncio.TimeoutError:
            assert not proc.stdout.readline.called
        else:
            raise AssertionError("Unresponsive extension must time out")

    with patch.object(language, "EXTENSION_SECONDS", .03):
        await asyncio.wait_for(expect_timeout(), 1)


if __name__ == "__main__":
    check_cursor()
    if (Path(__file__).resolve().parents[1] / "neoblood").is_file():
        check_cursor(legacy=False)
    asyncio.run(check())
    print("Cursor ACP, extension offsets, blocked writes and language server shutdown passed.")
