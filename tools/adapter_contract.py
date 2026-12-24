"""Local adapter contract checks. No provider accounts or installed tools needed."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import language
from main import Job


async def check():
    job = Job(dict(source="x", arg="stub", at=0, rev=1, path="file.c", op=":hover"), None)
    job.emit = Mock()
    for pos in (False, True, 0.0):
        try:
            job.propose(pos, "", "value")
        except ValueError:
            continue
        raise AssertionError("Non-integer offset reached the shared channel")
    job.emit.assert_not_called()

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
    asyncio.run(check())
    print("Extension offsets, blocked writes and language server shutdown passed.")
