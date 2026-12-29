"""Offline checks for structured Braki events. No executables required."""
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from parallel import board, relay


def contract():
    steps = [dict(step=i, label=f"Test {i}", what="runs a command", edits=False) for i in range(4)]
    plan = dict(steps=steps, edges=[[0, 1], [0, 2], [1, 3], [2, 3]], conditional=False)
    assert [r["stage"] for r in board(plan)] == [0, 1, 1, 2]
    for change in [dict(conditional=True), dict(edges=[[0, 1], [1, 0]]),
                   dict(edges=[[0, 1], [0, 2], [1, 3]]), dict(steps=[dict(steps[0], edits=True)]),
                   dict(steps=[dict(steps[0], label="bad\nlabel")])]:
        try:
            board(plan | change)
        except ValueError:
            continue
        raise AssertionError(change)


async def exchange(provider, model, edits=False):
    plan = dict(type="plan", steps=[dict(step=0, label="Review", what=provider, edits=edits)],
                edges=[], conditional=False)
    if provider == "opencode":
        assert board(plan)[0]["tool"] == "OpenCode"
    start = dict(type="question", kind="permission", id=1, step=None)
    ask = dict(type="question", kind="permission", id=2, step=0, agent=provider,
               prompt="Review the code " + "x" * 300 + " END", edits=edits, model=model)
    if model:
        ask["effort"] = "high"
    run = dict(type="started", step=0)
    done = dict(type="finished", step=0, seconds=0.1, result="x" * 9000, code=None)
    end = dict(type="ended", worked=True)
    good = [start, ask, run, done, end]
    for events in [good, [start, run], [start, ask, run, end], [start, ask, run, done],
                   [start, dict(ask, id=1)], [start, dict(ask, edits=not edits)], [start, dict(ask, agent="other")],
                   [start, dict(ask, prompt="bad\ntext")],
                   [start, ask, run, run], [start, ask, run, dict(done, code=1), end]]:
        stdout = asyncio.StreamReader()
        for item in [dict(type="hello", version=1), plan, *events]:
            stdout.feed_data(json.dumps(item).encode() + b"\n")
        stdout.feed_eof()
        proc = SimpleNamespace(stdout=stdout, stdin=Mock(drain=AsyncMock()), wait=AsyncMock(return_value=0))
        job = SimpleNamespace(emit=Mock(), ask=AsyncMock(return_value=True))
        try:
            await relay(job, proc, False)
        except ValueError:
            assert events is not good
        else:
            assert events is good
            assert job.ask.await_count == 2
            assert f"Review / {provider}@{model or 'default'}" in job.ask.call_args.args[0]
            assert (" / effort high / " in job.ask.call_args.args[0]) == bool(model)
            assert job.ask.call_args.args[0].endswith(ask["prompt"])
            assert ("Git worktree" in job.ask.call_args_list[0].args[0]) == edits
            assert ("can edit the Git worktree" if edits else "read only") in job.ask.call_args.args[0]
            assert "more in :log" in job.emit.call_args_list[3].args[0]
            assert "Braki run notes" in job.emit.call_args.args[0]


contract()
for provider in ("gpt", "claude", "grok", "opencode"):
    for edits in (False, True):
        asyncio.run(exchange(provider, "localdev/tiny" if provider == "opencode" else "", edits))
print("Parallel plan, scope, approval, duplicate and missing event checks passed")
