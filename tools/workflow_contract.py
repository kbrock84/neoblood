"""Exercise the event contract without a CLI, shell, credentials or network."""
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from workflow import events, questions, workflow
from unittest.mock import AsyncMock


class Fixture:
    def __init__(self):
        self.proc = self
        self.stdout = asyncio.StreamReader()
        self.stderr = asyncio.StreamReader()
        self.messages = []

    def emit(self, line):
        self.messages.append(line)

    async def ask(self, _):
        raise AssertionError("Unknown commands cannot reach approval")


async def check():
    for output, consent in [(b"", True), (b"\nStart?\n  y/n/a? ", True),
                            (b"\nStart?\n  y/n/a? ", False)]:
        job = Fixture()
        job.req = {"source": ""}
        job.start = AsyncMock()
        job.wait = AsyncMock(return_value=0)
        job.ask = AsyncMock(return_value=consent)
        job.stdout.feed_eof()
        job.stderr.feed_data(output)
        job.stderr.feed_eof()
        try:
            await workflow(job)
        except ValueError as err:
            assert consent and "Incomplete Braki decisions" in str(err)
        except asyncio.CancelledError:
            assert not consent
        else:
            raise AssertionError("Missing decisions must not finish a workflow")

    for summary, ok in (("passed=2 failed=0", True), ("passed=0 failed=0", False)):
        job = Fixture()
        for name in ("inspect", "approve", "fix", "verify"):
            item = dict(event="finished", step=name, code=0, answer="ok", label=name, result=summary)
            if name == "approve":
                item.update(event="left", answer="yes")
            job.stdout.feed_data(json.dumps(item).encode()+b"\n")
        job.stdout.feed_eof()
        try:
            assert await events(job) and ok
        except ValueError:
            assert not ok
    for event in (dict(event="failed", step="inspect"), dict(event="finished", step="verify",
                  code=0, label="verify", answer="ok", result="passed=2 failed=0")):
        job = Fixture()
        job.stdout.feed_data(json.dumps(event).encode()+b"\n")
        job.stdout.feed_eof()
        try:
            assert not await events(job)
        except ValueError:
            assert event["event"] == "failed"
    job = Fixture()
    job.stderr.feed_data(b"Step wants to run:\n      unknown\nCan I run this?\n  y/n/a? ")
    job.stderr.feed_eof()
    try:
        await questions(job, -1)
    except ValueError:
        pass
    else:
        raise AssertionError("Unsupported prompt accepted")


if __name__ == "__main__":
    asyncio.run(check())
    print("Braki failure, missing steps, zero tests and unrecognized prompts rejected.")
