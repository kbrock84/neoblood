"""A patch requires complete, ordered Braki v1 decisions and passing tests."""
from workflow_peer import exercise, HELLO, START

commands = ["grep -n gutter src/viewport.blood", "", "sed -i.bak 's/cols - gutter/cols - std.num.min(cols, gutter)/' src/viewport.blood", "blood test"]
steps = [dict(step=i, label=name, edits=False, what="ask" if i == 1 else "runs a command",
              text=commands[i] if i < 4 else "") for i, name in enumerate(
                  ["Inspect", "Try the guard?", "Guard", "Verify", "A", "B", "C", "D", "E"])]
plan = dict(type="plan", steps=steps, conditional=True, edges=[])
events = [HELLO, plan, START]
for i, command in enumerate(commands):
    if i == 1:
        events += [dict(type="question", kind="choice", step=1, id=3, question="Try the guard?"),
                   dict(type="left", step=1, answer="yes")]
    else:
        events += [dict(type="question", kind="permission", step=i, id=i+2, command=command),
                   dict(type="started", step=i),
                   dict(type="finished", step=i, seconds=0.1, code=0, answer="ok", result="passed=2 failed=0")]
events.append(dict(type="ended", worked=True))

rows, calls, _ = exercise(":plan", "demo.braki")
assert rows[0]["text"] == "custom plan" and calls[0][-3:] == ["--plan", "--agent", "gpt"]
for attempt in [events, [], [HELLO, plan, START], events[:-2] + events[-1:], events[:-1],
                events[:3] + [dict(events[3], command="unknown")],
                [HELLO, dict(plan, steps=[dict(steps[0],text="unknown"), *steps[1:]]), START,
                 dict(events[3], command="unknown")],
                events[:3] + [dict(type="failed", step=0)],
                events[:-2] + [dict(events[-2], result="passed=0 failed=0"), events[-1]]]:
    rows, _, _ = exercise(":flow", events=attempt, patch=True, source="    cols - gutter")
    assert (rows[-1]["tag"] == "done") == (attempt is events), rows[-1]
    assert any(r["tag"] == "patch" for r in rows) == (attempt is events)
    assert all("unknown" not in r["text"] for r in rows if r["tag"] == "ask")
print("Native Braki failures, missing decisions, zero tests and unexpected commands rejected.")
