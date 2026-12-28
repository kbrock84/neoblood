"""Check the pinned Braki language server and Drip worker in a clean project."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import sleep

from test_languages import test as symbols


def drip(*args):
    out = subprocess.check_output(["drip", *args], timeout=5)
    if args[0] != "init":
        reply = json.loads(out)
        assert reply["ok"], reply
        return reply


def exercise():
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
