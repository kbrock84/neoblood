"""Verify streaming protocol and review boundaries without network or agent binaries."""
import asyncio
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from builder import Builder
from providers import Session


def row(index, **overrides):
    return json.dumps(dict(stage=1, id=f"s{index}", name=f"Task {index}", tool="run", text="git status") | overrides)


def reject(reply):
    try:
        builder = Builder(Mock())
        builder.feed(reply)
        builder.source()
    except ValueError:
        return
    raise AssertionError("Invalid workflow accepted")


async def check():
    job = Mock(req={"op": ":builder", "source": ""})
    s = Session(job, Path.cwd())
    s.sid = "here"
    s.send = AsyncMock()
    updates = dict(sessionId="here", update=dict(sessionUpdate="agent_message_chunk",
                                                content=dict(type="text", text=row(1) + "\n")))
    await s.update(dict(method="session/update", params=updates))
    await s.update(dict(method="session/update", params=dict(updates, sessionId="elsewhere")), prompting=True)
    job.emit.assert_not_called()
    await s.update(dict(id=10, method="session/request_permission", params={"sessionId": "here"}), prompting=True)
    assert s.send.call_args.kwargs["result"]["outcome"]["outcome"] == "cancelled"
    job.ask.assert_not_called()
    for char in "```jsonl\n" + row(1) + "\n" + row(2, tool="claude", edit=True) + "\n":
        s.builder.feed(char)
    job.emit.assert_called_with("Task 2", "step", 0, "Claude +edit", "git status")
    s.builder.feed(row(3, stage=2, tool="gpt", text="Review ${s2}"))
    source = s.builder.source()
    assert 's2 = claude("Task 2", "git status")(can edit)' in source
    assert "{s1}, {s2} > {s3}" in source
    reject("")
    reject("not JSON")
    reject("x" * 32769)
    reject(row(1, stage=True))
    reject(row(1, id="bad id"))
    reject(row(1, text="hello\nnext"))
    reject(row(1, tool="unknown"))
    reject(row(1, edit=True))
    reject(row(1) + "\n" + row(1))
    reject(row(1) + "\n" + row(2, stage=3))
    reject("\n".join(row(i) for i in range(5)))
    reject("\n".join(row(i, stage=i//2+1) for i in range(4)))
    reject("\n".join(row(i, stage=i+1) for i in range(6)))


asyncio.run(check())
print("Builder stream boundaries, prompt isolation, invalid stages and edit scopes passed.")
