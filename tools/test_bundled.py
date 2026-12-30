"""Check the pinned Braki language server and Drip worker in a clean project."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

from unittest.mock import AsyncMock, Mock, patch

from test_languages import test as symbols
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from main import Job
from parallel import parallel


async def demo_without_path():
    # Match a worker started before the bundle existed. Stop at the first
    # approval so the test cannot authorize any commands.
    job = Job(dict(arg="", source=""), None)
    job.emit = Mock()
    job.ask = AsyncMock(return_value=False)
    with patch.dict(os.environ, PATH=os.defpath, NEOBLOOD_SYSTEM_TOOLS="0"):
        try:
            await asyncio.wait_for(parallel(job), 10)
        except ValueError as exc:
            assert str(exc) == "Declined", exc
        else:
            raise AssertionError("Expected the demo to stop on rejection")
    job.ask.assert_awaited_once()
    assert any(call.args[1:2] == ("graph",) for call in job.emit.call_args_list)


def drip(*args):
    out = subprocess.check_output(["drip", *args], timeout=5)
    if args[0] != "init":
        reply = json.loads(out)
        assert reply["ok"], reply
        return reply


def exercise():
    asyncio.run(demo_without_path())
    assert asyncio.run(symbols("braki", "diagram[Test](down)\npulse = [Pulse]\n{pulse} > [Test]\n"))
    drip("init")
    server = subprocess.Popen(["drip", "serve"])
    try:
        for _ in range(100):
            if Path(".drip/control.sock").exists() or server.poll() is not None:
                break
            sleep(.03)
        assert drip("ping")["dispatch"]
        drip("start", "sample", "viewport")
        for _ in range(100):
            task = drip("status", "sample")["task"]
            if task["state"] == "done":
                break
            sleep(.03)
        assert task["state"] == "done" and task["result"] == 8, task
    finally:
        server.terminate()
        try:
            server.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == "__main__":
    tools = Path(__file__).resolve().parents[1] / ".blood/bin"
    os.environ["PATH"] = str(tools) + os.pathsep + os.environ["PATH"]
    with TemporaryDirectory() as project:
        os.environ["HOME"] = project
        os.chdir(project)
        exercise()
    print("Bundled Braki symbols and Drip task passed")
