"""Check Braki event handling over real pipes with a custom argv command."""
import json
from workflow_peer import exercise, HELLO, START


def run(plan, *events):
    replies, calls, _ = exercise(":parallel", "demo.braki", events=[HELLO, plan, *events])
    assert len(calls) == 1 and calls[0][-1] == "--stdio"
    return replies


steps = [dict(step=i, label=f"Test {i}", what="runs a command", edits=False) for i in range(4)]
board = dict(type="plan", steps=steps, edges=[[0, 1], [0, 2], [1, 3], [2, 3]], conditional=False)
assert [r["stage"] for r in json.loads(run(board)[0]["text"])] == [0, 1, 1, 2]
# A connected input cannot disappear, substitute for an approval, or report
# a receipt before the runner has collected its value.
linked = dict(board, steps=[dict(steps[0], what="input"), steps[1]], edges=[[0, 1]])
for frame in [dict(type="input", step=0),
              dict(type="question", id=2, kind="value", step=1, question="Test 1"),
              dict(type="question", id=2, kind="permission", step=1, command="echo test")]:
    trace = run(linked, START, frame)
    assert trace[-1]["tag"] == "error" and sum(r["tag"] == "ask" for r in trace) == 1
label = "Navigation et persistance du café — états"
long_board = dict(board, steps=[dict(steps[0], label=label), *steps[1:]])
assert json.loads(run(long_board)[0]["text"])[0]["name"] == label
for change in [dict(conditional=True), dict(edges=[[0, 1], [1, 0]]),
               dict(edges=[[0, 1], [0, 2], [1, 3]]), dict(steps=[dict(steps[0], edits=True)], edges=[]),
               dict(steps=[dict(steps[0], label="bad\nlabel")], edges=[]),
               dict(steps=[dict(steps[0], label="é" * 129)], edges=[]),
               dict(steps=[steps[0], steps[0]], edges=[])]:
    assert run(board | change, START)[0]["tag"] == "error", change

for agent in ("gpt", "claude", "grok", "opencode"):
    for edits in (False, True):
        model = "localdev/tiny" if agent == "opencode" else ""
        plan = dict(type="plan", steps=[dict(step=0, label="Review", what=agent, edits=edits)],
                    edges=[], conditional=False)
        ask = dict(type="question", kind="permission", id=2, step=0, agent=agent,
                   prompt="Review " + "x" * 300 + " END", edits=edits, model=model)
        if model:
            ask["effort"] = "high"
        begin = dict(type="started", step=0)
        done = dict(type="finished", step=0, seconds=0.1, result="x" * 9000, code=None)
        end = dict(type="ended", worked=True)
        rows = run(plan, START, ask, begin, done, end)
        assert rows[-1]["tag"] == "done", rows[-1]
        if agent == "gpt" and not edits:
            bad = dict(ask, prompt="bad\ntext")
            assert run(plan, START, bad, begin, done, end)[-1]["tag"] == "error"
            unicode_rows = run(plan, START, dict(ask, prompt="Café — end"), begin, done, end)
            assert unicode_rows[-1]["tag"] == "done"
            assert any(r["tag"] == "ask" and r["text"].endswith(r"Caf\u00e9 \u2014 end") for r in unicode_rows)
        if agent == "opencode":
            assert json.loads(rows[0]["text"])[0]["tool"] == "OpenCode"
        start, prompt = [row["text"] for row in rows if row["tag"] == "ask"]
        assert f"Review / {agent}@" + (model or "default") in prompt
        assert (" / effort high / " in prompt) == bool(model)
        assert prompt.endswith(ask["prompt"]) and ("Git worktree" in start) == edits
        assert ("can edit the Git worktree" if edits else "read only") in prompt
        assert any("more in :log" in r["text"] for r in rows)
        assert "Braki run notes" in rows[-2]["text"]
        for invalid in [[begin], [ask, begin, end], [ask, begin, done], [dict(ask, id=1)],
                        [dict(ask, edits=not edits)], [dict(ask, agent="other")],
                        [dict(ask, prompt="bad\ntext")], [ask, begin, begin],
                        [ask, begin, dict(done, code=1), end]]:
            assert run(plan, START, *invalid)[-1]["tag"] == "error", invalid

print("Native Braki plan, scope, approval, duplicate and missing event checks passed")
