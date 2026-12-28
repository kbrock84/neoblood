"""Braki remains the only dispatcher. Consume its events and relay decisions."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]


async def plan(job):
    graph = Path(job.req["arg"] or ROOT / "workflows/deliver.braki").resolve()
    if graph.suffix != ".braki" or not graph.is_file():
        raise ValueError("Expected a .braki file")
    proc = await job.start(["braki", "run", str(graph), "--plan", "--agent", "gpt"],
                           stderr=asyncio.subprocess.STDOUT)
    while line := await proc.stdout.readline():
        job.emit(line.decode(errors="replace").rstrip())
    if await proc.wait():
        raise ValueError("Cannot plan this graph")
    job.emit("Quick runner / TUI approval covers the whole run.")


async def questions(job, fd):
    # Both CLIs currently write prompts to stderr without a final newline.
    # Only the bundled, fixed graph uses this compatibility path. No input
    # is ever manufactured from event text, command output or agent prose.
    expected = ["Start repair.braki in a temporary project?",
                "Run once? grep -n gutter src/viewport.blood",
                "Try the guard and test the temporary copy?",
                "Run once? sed -i.bak 's/cols - gutter/cols - std.num.min(cols, gutter)/' src/viewport.blood",
                "Run once? blood test"]
    pending = b""
    while block := await job.proc.stderr.read(4096):
        pending += block
        if len(pending) > 32768:
            raise ValueError("Unexpected Braki prompt")
        permission = pending.endswith(b"  y/n/a? ")
        choice = pending.endswith(b"  which? ")
        if not (permission or choice):
            continue
        text = pending.decode(errors="replace")
        pending = b""
        if permission and "\nStart?\n" in text:
            job.emit("/ PLAN    Inspect  >  Decide  >  Guard  >  Test")
            job.emit("Only the temporary viewport project is changed.")
            ask = expected[0] if len(expected) == 5 else ""
        elif permission and "\nCan I run this?\n" in text:
            detail = text.split("\nCan I run this?\n")[-2].split("wants to run:\n")[-1].strip()
            if not detail.isprintable() or len(detail) > 256:
                raise ValueError("Unsupported command prompt")
            ask = "Run once? " + detail
        elif choice and "Try the guard?" in text and "1. yes" in text and "2. no" in text:
            ask = "Try the guard and test the temporary copy?"
        else:
            raise ValueError("Unknown prompt / run stopped")
        if not expected or ask != expected.pop(0):
            raise ValueError("Unexpected Braki decision")
        answer = await job.ask(ask)
        os.write(fd, b"y\n" if answer else b"n\n")
        if not answer:
            job.emit("/ Declined")
            return False
    if pending:
        text = pending.decode(errors="replace")
        if text.endswith("? "):
            raise ValueError("Unexpected request")
    if expected:
        raise ValueError("Incomplete Braki decisions")
    return True


async def events(job):
    completed = []
    async for line in job.proc.stdout:
        event = json.loads(line)
        step = event.get("step")
        tag = event.get("event")
        if tag == "started":
            job.emit("/ " + event["label"])
        elif tag == "left" and step == "approve":
            if event["answer"] == "yes":
                completed.append("approve")
            job.emit("Decision   /   " + event["answer"])
        elif tag == "finished":
            if event.get("answer") == "failed" or event.get("code") not in (None, 0):
                job.emit("! " + event.get("errors", "Command failed")[:400])
                raise ValueError("Braki step failed")
            if event.get("code") != 0 or event.get("answer") != "ok":
                raise ValueError("Missing step result")
            if step == "verify" and not {"passed=2", "failed=0"} <= set(event["result"].split()):
                raise ValueError("Expected two passing tests")
            completed.append(step)
            job.emit("+ " + event["label"] + "    " + str(event.get("result", ""))[:400])
        elif tag == "failed":
            raise ValueError("Braki reported a failed step")
    return completed == ["inspect", "approve", "fix", "verify"]


async def workflow(job):
    with tempfile.TemporaryDirectory(prefix="nb-run-") as folder:
        root = Path(folder)
        source = root / "src/viewport.blood"
        source.parent.mkdir()
        source.write_text(job.req["source"])
        (root / "package.blood").write_text('Package { name: "viewport", toolchain: "0.0.22" }\n')
        graph = root / "repair.braki"
        raw = (ROOT / "examples/repair.braki").read_bytes()
        if hashlib.sha256(raw).hexdigest() != "5fa00c4768b7f9da1d6ad3756c85482e1552acff45e14e889dd68e743f2b925c":
            raise ValueError("Unexpected graph / reinstall repair.braki")
        graph.write_bytes(raw)
        master, slave = os.openpty()
        try:
            await job.start(["braki", "run", graph.name, "--json"], cwd=root,
                            stdin=slave, stderr=asyncio.subprocess.PIPE)
            reader = asyncio.create_task(questions(job, master))
            log = asyncio.create_task(events(job))
            try:
                approved, passed = await asyncio.gather(reader, log)
            finally:
                reader.cancel()
                log.cancel()
                await asyncio.gather(reader, log, return_exceptions=True)
            if not approved:
                raise asyncio.CancelledError
            if await job.proc.wait():
                raise ValueError("Run ended without approval or failed")
        finally:
            os.close(slave)
            os.close(master)
        if not passed:
            raise ValueError("Incomplete workflow results")
        before = "    cols - gutter"
        after = "    cols - std.num.min(cols, gutter)"
        text = job.req["source"]
        if source.read_text() != text.replace(before, after, 1):
            raise ValueError("Unexpected workflow artifact")
        job.propose(len(text.split(before, 1)[0].encode()), before, after)
