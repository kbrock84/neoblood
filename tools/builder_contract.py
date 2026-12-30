"""Native builder stream boundaries, isolated prompt, and settings verification."""
import json
import os
from pathlib import Path
import tempfile
from workflow_peer import exercise

harnesses = [
    dict(agent="gpt", installed=True, models=[dict(id="test-gpt", efforts=["high"])]),
    dict(agent="claude", installed=True, models=[]),
    dict(agent="opencode", installed=True, models=[dict(id="tiny", efforts=[])]),
    dict(agent="grok", installed=False, models=[]),
]


def row(index, **changes):
    return json.dumps(dict(stage=1, id=f"s{index}", tool="run", name=f"Task {index}", text="git status") | changes)


def design(text, ok=False, **config):
    rows, calls, prompt = exercise(":builder", "peer main", source="Previous verified workflow", builder=config,
                                   harnesses=harnesses, reply=text)
    assert (rows[-1]["tag"] == "done") == ok, (text, rows[-1])
    assert calls[0] == ["harnesses", "--json"]
    if ok and rows[-2]["tag"] == "draft":
        assert calls[1][-2:] == ["--plan", "--verify"]
    else:
        assert len(calls) == 1 and all(r["tag"] != "draft" for r in rows)
    return rows, prompt


rows, prompt = design("```jsonl\n" + row(1) + "\n" + row(2, tool="claude", edit=True)
                      + "\n" + row(3, stage=2, tool="gpt", text="Review ${s2}"), True,
                      history=[dict(user="Review only", assistant="Which branch?")])
source = rows[-2]["before"]
assert 's2 = claude("Task 2", "git status")(can edit)' in source and "{s1}, {s2} > {s3}" in source
assert "Review only" in prompt and "Which branch?" in prompt and prompt.endswith("main")
assert "Previous verified workflow" in prompt and "test-gpt" in prompt and "grok" not in prompt
assert any(r["tag"] == "step" and r["before"] == "Claude +edit" for r in rows)
assert design('{"message":"Should I add a check?"}', True)[0][-2]["tag"] == "message"

field = json.dumps(dict(stage=1, id="pr", tool="input", name="PR link"))
preview = row(2, stage=2, text="gh pr view -- ${pr}")
rows, _ = design(field + "\n" + preview, True)
assert 'pr = input("PR link")' in rows[-2]["before"]
for bad in (field, field + "\n" + row(2), row(1) + "\n" + row(2, stage=2, tool="input"),
            row(1, tool="input", model="test-gpt") + "\n" + preview,
            row(1, tool="input", text="a\nb") + "\n" + preview):
    design(bad)

for text in ['{"message":""}', '{"message":"Why?", "stage":1}', row(1) + '\n{"message":"after steps"}',
             '{"message":"one"}\n{"message":"two"}', "", "not JSON", "x" * 32769, row(1, stage=True),
             row(1, id="bad id"), row(1, text="hello\nnext"), row(1, tool="unknown"), row(1, edit=True),
             row(1) + "\n" + row(1), row(1) + "\n" + row(2, stage=3),
             "\n".join(row(i) for i in range(5)), "\n".join(row(i, stage=i//2+1) for i in range(4)),
             "\n".join(row(i, stage=i+1) for i in range(6)), row(1, model="test-gpt"), row(1, tool="grok"),
             row(1, tool="gpt", effort="high"), row(1, tool="gpt", model="missing"),
             row(1, tool="gpt", model="test-gpt", effort="low"), row(1, tool="opencode", model="tiny")]:
    design(text)

sentence = "Use gpt (model test-gpt, effort high)."
for apply in (True, False):
    choice = dict(model="test-gpt", effort="high", edit=True) if apply else {}
    rows, _, _ = exercise(":builder", "peer " + sentence, builder=dict(choices=[sentence]), harnesses=harnesses,
                          reply=row(1, tool="gpt", **choice))
    if apply:
        assert "(model test-gpt, effort high, can edit)" in rows[-2]["before"]
    else:
        assert "Missing selected" in rows[-1]["text"]


# Unified model brands stay on the same Grok harness, including the join.
ids = ["grok-4.7", "gemini-4-neon", "gpt-6.3-astra"]
cold = [dict(agent="grok", installed=True, models=[])]
warm = [dict(cold[0], models=[dict(id=m, efforts=[]) for m in ids])]
lookup = ["harnesses", "--json"]
refresh = ["harnesses", "--sync-grok", "--json"]
turn = "\n".join(row(i, stage=2 if i == 4 else 1, tool="grok", model=m)
                 for i, m in enumerate(ids + ids[-1:], 1))
for catalog_in, expected in [(cold, [lookup, refresh]), (warm, [lookup])]:
    rows, calls, prompt = exercise(":builder", "peer Use Cursor for this review.", harnesses=catalog_in,
                                   synced=warm, reply=turn)
    assert calls[:-1] == expected and calls[-1][-2:] == ["--plan", "--verify"], (rows, calls)
    assert "Cursor Unified" in prompt and all(m in prompt for m in ids)
    draft = rows[-2]["before"]
    assert draft.count(" = grok(") == 4 and draft.count("(model gpt-6.3-astra)") == 2
    assert "{s1}, {s2}, {s3} > {s4}" in draft and all(f"(model {m})" in draft for m in ids)
rows, calls, _ = exercise(":builder-harnesses", "sync-grok", harnesses=cold, synced=warm)
assert calls == [refresh] and all(any(r["text"] == f"Use grok (model {m})." for r in rows) for m in ids)
rows, calls, _ = exercise(":builder-harnesses", harnesses=cold, manual_grok=True)
assert calls == [lookup] and any(r["tag"] == "override" for r in rows)
# A failed lookup should not stall every new worker. The invocation log spans
# all four requests in this temporary home.
with tempfile.TemporaryDirectory() as home:
    rows, calls, _ = exercise(":builder-harnesses", harnesses=cold, home=home)
    assert calls == [lookup, refresh] and any(r["tag"] == "hint" and "retry" in r["text"] for r in rows)
    _, calls, _ = exercise(":builder-harnesses", harnesses=cold, home=home)
    assert calls == [lookup, refresh, lookup]
    rows, calls, _ = exercise(":builder-harnesses", "sync-grok", harnesses=cold, synced=warm, home=home)
    assert calls[-1] == refresh and rows[-1]["tag"] == "done"
    os.utime(Path(home) / ".local/share/neoblood/grok-discovery.failed", (1, 1))
    rows, calls, _ = exercise(":builder-harnesses", harnesses=cold, synced=warm, home=home)
    assert calls[-2:] == [lookup, refresh] and any("gpt-6.3-astra" in r["text"] for r in rows)
rows, calls, _ = exercise(":builder", "peer local", harnesses=cold, reply=row(1))
assert calls[:2] == [lookup, refresh] and rows[-2]["tag"] == "draft"
rows, calls, _ = exercise(":builder", "peer unavailable", harnesses=warm, reply=row(1, tool="grok", model="unknown"))
assert calls == [lookup] and rows[-1]["tag"] == "error"
rows, calls, _ = exercise(":builder-harnesses", "sync-grok", harnesses=warm)
assert calls == [refresh] and rows[-1]["tag"] == "error"

gemini = dict(model="gemini-test", effort="low")
agys = [dict(agent="agy", installed=True, models=[dict(id=gemini["model"], efforts=["low"])])]
rows, calls, _ = exercise(":builder-harnesses", "sync-agy", harnesses=agys)
assert calls == [["harnesses", "--sync-agy", "--json"]]
assert any(r["text"] == "Use agy (model gemini-test, effort low)." for r in rows)
rows, calls, _ = exercise(":builder", "peer review", harnesses=agys, reply=row(1, tool="agy", **gemini))
assert 'agy("Task 1", "git status")(model gemini-test, effort low)' in rows[-2]["before"], rows
assert calls[-1][-2:] == ["--plan", "--verify"]

luna = dict(model="gpt-6-luna", effort="high")
catalog = [dict(agent="gpt", installed=True, models=[dict(id=luna["model"], efforts=["low", "high"])]),
           dict(agent="claude", installed=True, models=[])]
requirement = "Use gpt (model gpt-6-luna, effort high) for every gpt step."
rows, calls, _ = exercise(":builder-harnesses", "sync-codex", harnesses=catalog)
assert calls == [["harnesses", "--sync-codex", "--json"]]
assert any(r["text"] == "Use gpt (model gpt-6-luna, effort high)." for r in rows)
for settings in (luna, {}, dict(model=luna["model"], effort="low")):
    reply = "\n".join([row(1, tool="gpt", **luna), row(2, tool="gpt", **settings), row(3, tool="claude", stage=2)])
    rows, calls, prompt = exercise(":builder", "peer " + requirement, builder=dict(choices=[requirement]),
                                   harnesses=catalog, reply=reply)
    assert calls[0] == ["harnesses", "--json"] and prompt.endswith(requirement)
    if settings == luna:
        assert rows[-2]["before"].count("(model gpt-6-luna, effort high)") == 2
        assert calls[1][-2:] == ["--plan", "--verify"]
    else:
        assert "Step s2 does not match" in rows[-1]["text"] and len(calls) == 1
rows, calls, _ = exercise(":builder", "peer " + requirement, builder=dict(choices=[requirement]),
                          harnesses=catalog, reply=row(1, tool="claude"))
assert "Missing selected" in rows[-1]["text"] and len(calls) == 1
rows, calls, prompt = exercise(":builder", "peer " + requirement, builder=dict(choices=[requirement]),
                               harnesses=harnesses, reply=row(1))
assert "settings changed" in rows[-1]["text"] and not prompt and len(calls) == 1

for other in (requirement.replace("high", "low"), "Use gpt (CLI defaults)."):
    rows, calls, prompt = exercise(":builder", "peer " + requirement + " " + other,
                                   builder=dict(choices=[requirement, other]), harnesses=catalog, reply=row(1))
    assert "Conflicting gpt settings" in rows[-1]["text"] and not prompt and len(calls) == 1
one = "Use gpt (model gpt-6-luna, effort high)."
for choices in ([one, requirement], [requirement, one], [requirement, requirement]):
    rows, calls, _ = exercise(":builder", "peer " + " ".join(choices), builder=dict(choices=choices),
                              harnesses=catalog, reply=row(1, tool="gpt", **luna))
    assert rows[-2]["tag"] == "draft" and calls[1][-2:] == ["--plan", "--verify"]
rows, prompt = design(row(1), model="selected")
assert "did not confirm model" in rows[-1]["text"] and not prompt
rows, calls, _ = exercise(":run-draft", source='run("Safe", "echo hello")', reject=True)
assert len(calls) == 1 and calls[0][-2:] == ["--plan", "--verify"] and "Unsupported option" in rows[-1]["text"]
rows, calls, _ = exercise(":builder-harnesses", harnesses=[])
assert rows[-1]["tag"] == "error" and "braki harnesses" in rows[-1]["text"]

# Stream until an invalid record, drain the response, then replace the whole
# candidate in one follow-up on the same isolated session. No execution.
bad = '{"message":"First"}\n' + row(1) + "\nnot JSON\n" + row(2, stage=2)
rows, calls, prompt = exercise(":builder", "peer main", harnesses=harnesses, reply=bad,
                               repair='{"message":"Fixed"}\n' + row(3))
assert [r["tag"] for r in rows if r["tag"] != "log"] == [
    "settings", "message", "step", "discard", "repair", "message", "step", "draft", "done"], rows
diagnostic = next(r["text"] for r in rows if r["tag"] == "repair")
assert "one workflow record" in diagnostic and f"record 3 / {diagnostic}" in prompt
assert "s3 =" in rows[-2]["before"] and "s1 =" not in rows[-2]["before"]
assert len(calls) == 2 and calls[1][-2:] == ["--plan", "--verify"]

rows, calls, prompt = exercise(":builder", "peer main", harnesses=harnesses,
                               reply=row(1, text="git status | wc"), repair=row(1))
assert "needs a shell" in prompt and rows[-2]["tag"] == "draft"
assert len(calls) == 3 and all(c[-2:] == ["--plan", "--verify"] for c in calls[1:])

# A corrected candidate still has to honor every explicit setting, including
# choices that were already satisfied by a discarded step on the first turn.
rows, calls, _ = exercise(":builder", "peer " + requirement, builder=dict(choices=[requirement]),
                          harnesses=catalog, reply=row(1, tool="gpt", **luna) + "\n" + row(2, stage=3),
                          repair=row(3))
assert "Missing selected" in rows[-1]["text"] and len(calls) == 1
assert sum(r["tag"] == "repair" for r in rows) == 1

rows, calls, _ = exercise(":builder", "peer main", harnesses=harnesses, reply=bad, repair=row(1, stage=3))
assert "consecutive stages" in rows[-1]["text"] and sum(r["tag"] == "repair" for r in rows) == 1
assert "one workflow record" in design(bad)[0][-1]["text"]  # one-turn peer disconnected
for invalid in (dict(reply=row(1, tool="grok")), dict(reply=row(1, tool="gpt", model="missing")),
                dict(reply=row(1), reject=True), dict(reply=bad, stop="cancelled"), dict(reply=bad, auth_error=True)):
    rows, calls, _ = exercise(":builder", "peer main", harnesses=harnesses, repair=row(2), **invalid)
    assert rows[-1]["tag"] == "error" and not any(r["tag"] == "repair" for r in rows), rows
print("Native builder stream boundaries, prompt isolation, settings and edit scopes passed.")
