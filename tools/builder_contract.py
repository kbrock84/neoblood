"""Verify streaming protocol and review boundaries without network or agent binaries."""
import asyncio
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from builder import Builder, draft
from builder_settings import configure_designer, harnesses
from providers import Session


def row(index, **overrides):
    return json.dumps(dict(stage=1, id=f"s{index}", name=f"Task {index}", tool="run", text="git status") | overrides)


def reject(reply, available=None):
    try:
        builder = Builder(Mock(req={}))
        builder.available = available or {}
        builder.feed(reply)
        builder.source()
    except ValueError:
        return
    raise AssertionError("Invalid workflow accepted")


async def check():
    job = Mock(req={"op": ":builder", "source": ""})
    s = Session(job, Path.cwd())
    s.builder.available = {"claude": [], "gpt": []}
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
    # A question never promotes an older graph or a partial plan to a runnable draft.
    ask = Builder(Mock(req={"source": source, "builder": {"history": [
        {"user": "Review only", "assistant": "Which branch?"}]}}))
    prompt = ask.prompt("main")
    assert "Review only" in prompt and "Which branch?" in prompt and source in prompt and prompt.endswith("main")
    ask.feed('{"message":"Should I add a check?"}')
    assert ask.source() is None
    reject('{"message":""}')
    reject('{"message":"Why?", "stage":1}')
    reject(row(1) + '\n{"message":"after steps"}')
    reject('{"message":"one"}\n{"message":"two"}')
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


async def settings():
    catalog = {"gpt": [{"id": "test-gpt", "efforts": ["high"]}]}
    reject(row(1, model="test-gpt"))
    reject(row(1, tool="gpt"))
    reject(row(1, tool="gpt", effort="high"), catalog)
    reject(row(1, tool="gpt", model="missing"), catalog)
    reject(row(1, tool="gpt", model="test-gpt", effort="low"), catalog)
    reject(row(1, tool="opencode", model="tiny"), {"opencode": [{"id": "tiny", "efforts": []}]})
    sentence = "Use gpt (model test-gpt, effort high)."
    job = Mock(req={"builder": {"choices": [sentence]}, "op": ":builder"})
    for use in (True, False):
        builder = Builder(job)
        builder.available = catalog
        assert "test-gpt" in builder.prompt(sentence)
        if use:
            builder.feed(row(1, tool="gpt", model="test-gpt", effort="high", edit=True))
            assert "(model test-gpt, effort high, can edit)" in builder.source()
        else:
            builder.feed(row(1, tool="gpt"))
            try:
                builder.source()
            except ValueError as error:
                assert "Missing selected" in str(error)
            else:
                raise AssertionError("Silently dropped an explicit picker choice")

    session = Session(job, Path.cwd())
    opts = [dict(type="select", id="model", currentValue="old",
                 options=[dict(value="old"), dict(value="selected")])]
    session.controls.configure(opts)
    session.call = AsyncMock(return_value={"configOptions": opts})
    session.builder.config["model"] = "selected"
    try:
        await configure_designer(session, session.builder)
    except ValueError as error:
        assert "did not confirm model" in str(error)
    else:
        raise AssertionError("ACP did not apply the selected model")

    # A legacy Braki binary or failed verification cannot reach run --stdio.
    job.start = AsyncMock(return_value=Mock(returncode=1, communicate=AsyncMock(
        return_value=(b"", b"Draft would run in /somewhere\n\nbraki: Unsupported option"))))
    try:
        await harnesses(job)
    except ValueError as error:
        assert "braki harnesses" in str(error)
    else:
        raise AssertionError("Accepted unavailable discovery")
    job.start.reset_mock()
    job.req = {"op": ":run-draft", "source": 'run("Safe", "echo hello")'}
    try:
        await draft(job)
    except ValueError as error:
        assert "Unsupported option" in str(error)
    else:
        raise AssertionError("Started a run after failed verification")
    assert job.start.await_count == 1 and job.start.call_args.args[0][-2:] == ["--plan", "--verify"]


asyncio.run(check())
asyncio.run(settings())
print("Builder stream boundaries, prompt isolation, invalid stages and edit scopes passed.")
