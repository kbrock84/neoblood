"""Attached runs. Braki owns execution, including all fork/join decisions."""
import asyncio
import json
from pathlib import Path
import tempfile
from time import monotonic

TOOLS = {"runs a command": "local", "gpt": "Codex", "claude": "Claude", "grok": "Grok", "opencode": "OpenCode"}

# Only these literal commands in the private fixture get plan-level approval.
# Project workflows always require Braki's per-command review.
GROUPS = [
    [("Snapshot", "wc -l src/viewport.blood")],
    [("Signature", "grep -n available src/viewport.blood"),
     ("Coverage", "grep -n assert src/viewport.blood"),
     ("Underflow", "grep -n 'cols - gutter' src/viewport.blood")],
    [("Guard", "sed -i.bak 's/cols - gutter/cols - std.num.min(cols, gutter)/' src/viewport.blood")],
    [(name, f"python3 -I check.py {cols} {gutter}") for name, cols, gutter in
     [("Standard", 80, 6), ("Narrow", 4, 6), ("Equal", 6, 6), ("Empty", 0, 0)]],
    [("Verify", "blood test")],
]

CHECK = """from pathlib import Path
import subprocess, sys
a, b = map(int, sys.argv[1:])
root = Path(f'case-{a}-{b}')
(root / 'src').mkdir(parents=True)
(root / 'package.blood').write_bytes(Path('package.blood').read_bytes())
code = Path('src/viewport.blood').read_text().split('test "')[0]
test = f'test "bounds" {{ assert available({a}, {b}) == {max(0,a-b)} }}'
(root / 'src/viewport.blood').write_text(code + test)
result = subprocess.run(['blood', 'test'], cwd=root, capture_output=True, text=True)
if result.returncode or 'passed=1' not in (result.stdout + result.stderr).split():
    sys.exit('Blood check failed')
print(f'{a} columns, {b} gutter -> {max(0,a-b)}')
"""


def fixture(root, source):
    (root / "src").mkdir()
    (root / "src/viewport.blood").write_text(source)
    (root / "package.blood").write_text('Package { name: "viewport" }\n')
    (root / "check.py").write_text(CHECK)
    lines = ["diagram[Guard viewport widths](down)"]
    prior, args = [], []
    for stage, group in enumerate(GROUPS):
        names = []
        for lane, (label, command) in enumerate(group):
            name = f"s{stage}_{lane}"
            lines.append(f'{name} = run("{label}", "{command}")')
            if label != "Verify":
                args.extend(["--allow", command])
            names.append("{" + name + "}")
        lines.extend(f"{src} > {dst}" for src in prior for dst in names)
        prior = names
    graph = root / "parallel.braki"
    graph.write_text("\n".join(lines) + "\n")
    return graph, args


def board(plan):
    """Bound the first view to complete fork/join stages. Never invent edges."""
    steps = {s["step"]: s for s in plan["steps"]}
    if len(steps) != len(plan["steps"]) or set(steps) != set(range(len(steps))):
        raise ValueError("Expected distinct Braki step IDs")
    if not 1 <= len(steps) <= 20 or plan.get("conditional") is not False:
        raise ValueError("Use 1-20 unconditional steps")
    for step in steps.values():
        if step["what"] not in TOOLS or type(step.get("edits")) is not bool:
            raise ValueError("Expected a supported step and an explicit edit scope")
        if step["what"] == "runs a command" and step["edits"]:
            raise ValueError("Only agent steps can request edits")
    parents = {i: set() for i in steps}
    for a, b in plan["edges"]:
        if a not in steps or b not in steps:
            raise ValueError("Unsupported graph edge")
        parents[b].add(a)
    rows, prior, remaining = [], set(), set(steps)
    for stage in range(5):
        group = sorted(i for i in remaining if parents[i] == prior)
        if not 1 <= len(group) <= 4 or (len(group) > 1 and len(prior) > 1):
            break
        for i in group:
            s = steps[i]
            label = s["label"]
            if not 1 <= len(label) <= 24 or not label.isascii() or not label.isprintable():
                raise ValueError("Use short printable ASCII labels")
            rows.append(dict(index=i, stage=stage, name=label, tool=TOOLS[s["what"]]))
        prior = set(group)
        remaining -= prior
        if not remaining:
            return rows
    raise ValueError("Use up to five stages with up to four branches per fork and a single join")


async def worktree_log(job, stream):
    # Braki v1 reports retained edits on stderr. Only structured stdout can ask
    # for permission or change run status.
    async for line in stream:
        if line.startswith((b"working in a copy: ", b"changes are on the branch braki/")):
            job.emit(line.decode(errors="replace").strip())


async def follow(job, graph, root, allow):
    proc = await job.start(["braki", "run", str(graph), "--stdio", *allow], cwd=root, stderr=asyncio.subprocess.PIPE)
    notes = asyncio.create_task(worktree_log(job, proc.stderr))
    try:
        await relay(job, proc, bool(allow))
    finally:
        # Braki's cancellation handler tears down child jobs. Let it run before
        # the adapter's final process-group cleanup or temporary file removal.
        # Stay within the 500 ms exit budget in nb_stop().
        if proc.returncode is None:
            try:
                proc.stdin.close()
                await asyncio.wait_for(proc.wait(), .3)
            except (ProcessLookupError, asyncio.TimeoutError):
                notes.cancel()
        await asyncio.gather(notes, return_exceptions=True)


async def relay(job, proc, demo):
    hello = await proc.stdout.readline()
    if not hello or json.loads(hello) != {"type": "hello", "version": 1}:
        raise ValueError("Install Braki with run --stdio v1")
    plan = json.loads(await proc.stdout.readline())
    if plan.get("type") != "plan":
        raise ValueError("Missing Braki plan")
    rows = board(plan)
    job.emit(json.dumps(rows, separators=(",", ":")), "graph")
    names = {row["index"]: row["name"] for row in rows}
    agents = {s["step"]: s for s in plan["steps"] if s["what"] != "runs a command"}
    editing = any(s["edits"] for s in agents.values())
    starts, finished = {}, set()
    origin = None
    question = 0
    approved = set()
    denied = False
    success = False
    async for line in proc.stdout:
        event = json.loads(line)
        kind, i = event["type"], event.get("step")
        if kind == "question":
            if event["kind"] != "permission" or event["id"] != question + 1:
                raise ValueError("Unexpected Braki decision")
            question += 1
            if i is None and question == 1:
                if demo:
                    prompt = "Run grep, wc, sed and Python/Blood checks on a temporary demo copy?"
                elif editing:
                    prompt = ("Start project workflow in a separate Git worktree at HEAD? "
                              "Agents can request edits. Each step needs approval.")
                else:
                    prompt = "Start project workflow? Each command and agent needs approval."
            elif i in names and question > 1:
                if i in agents:
                    agent = agents[i]
                    if event.get("agent") != agent["what"] or event.get("edits") is not agent["edits"]:
                        raise ValueError("Agent scope changed")
                    model = event["model"] or "default"
                    if event.get("effort"):
                        model += " / effort " + event["effort"]
                    scope = "can edit the Git worktree" if agent["edits"] else "read only"
                    prompt = f'{agent["what"]}@{model} / {scope}. May send files (billable). Send once? ' + event["prompt"]
                else:
                    folder = "temp" if demo else "Git worktree" if editing else "project"
                    prompt = f"Run once in {folder}? " + event["command"]
                prompt = f"{names[i]} / {prompt}"
                # Long questions use the editor's permission pager. Preserve every
                # byte, including the selected model, effort and expanded prompt.
                if not prompt.isascii() or not prompt.isprintable():
                    raise ValueError("Request is not printable ASCII / refused")
                job.emit("waiting", "waiting", i)
            else:
                raise ValueError("Unknown question target")
            answer = await job.ask(prompt)
            proc.stdin.write(json.dumps(dict(id=question, answer="yes" if answer else "no")).encode() + b"\n")
            await proc.stdin.drain()
            if answer and i is not None:
                approved.add(i)
            denied = not answer
        elif kind == "started":
            if i not in names or i in starts or denied or not question or (not demo and i not in approved):
                raise ValueError("Unexpected or repeated step")
            now = monotonic()
            origin = origin or now
            starts[i] = int((now-origin)*1000)
            job.emit("> " + names[i], "started", i, str(starts[i]))
        elif kind == "finished":
            if (i not in starts or i in finished or event.get("answer") == "failed"
                    or event.get("code") != (None if i in agents else 0)):
                raise ValueError("Braki command failed")
            duration = max(1, round(1000*event["seconds"]))
            if duration > 1_800_000:
                raise ValueError("Invalid step time")
            result = str(event.get("result", ""))
            if demo and names[i] == "Verify" and not {"passed=2", "failed=0"} <= set(result.split()):
                raise ValueError("Expected two passing tests")
            finished.add(i)
            # Keep the per-node preview short. The dock has a scrollable,
            # bounded log and Braki retains the full output in its run notes.
            preview = result[:480] + (" ... [more in :log]" if len(result) > 480 else "")
            job.emit("+ " + names[i] + "  " + preview, "finished", i, str(duration))
            for pos in range(480, min(len(result), 8192), 1800):
                job.emit(result[pos:min(pos + 1800, 8192)])
            if len(result) > 8192:
                job.emit("[Output clipped at 8192 characters / see Braki run notes]")
        elif kind == "ended":
            success = event["worked"] is True
            break
        elif kind in ("failed", "rejected"):
            raise ValueError("Declined" if denied else "Braki stopped / " + names.get(i, "decision"))
    if await proc.wait() or not success or finished != set(names) or denied:
        if not question:
            if editing:
                raise ValueError("Preflight failed / check Git HEAD, Braki and provider CLIs")
            raise ValueError("Preflight failed / check Braki and provider CLIs")
        raise ValueError("Declined" if denied else "Run incomplete")


async def parallel(job):
    path = job.req["arg"]
    if path:
        graph = Path(path).resolve()
        if not graph.is_file() or graph.suffix != ".braki":
            raise ValueError("Expected a trusted .braki file")
        await follow(job, graph, Path.cwd(), [])
        return
    with tempfile.TemporaryDirectory(prefix="nb-parallel-") as folder:
        root = Path(folder)
        source = job.req["source"]
        graph, allow = fixture(root, source)
        await follow(job, graph, root, allow)
        before, after = "cols - gutter", "cols - std.num.min(cols, gutter)"
        if (root / "src/viewport.blood").read_text() != source.replace(before, after, 1):
            raise ValueError("Unexpected guard patch")
        job.propose(source.encode().index(before.encode()), before, after)
