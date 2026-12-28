"""Translate streaming ACP records into the same staged graphs the runner displays."""
import asyncio
import json
from pathlib import Path
import re
import tempfile

from parallel import TOOLS, follow


SPEC = """Design a Braki workflow. Return ONLY JSON Lines, one complete step per line, no Markdown.
Do not run anything, use tools or modify files. Example response:
{"stage":1,"id":"scope","name":"Scope","tool":"run","text":"git status --short"}
{"stage":2,"id":"check","name":"Check","tool":"gpt","text":"Review the changed files for regressions."}
{"stage":2,"id":"test","name":"Tests","tool":"run","text":"make test"}
{"stage":3,"id":"summary","name":"Summary","tool":"claude","text":"Summarize the review and test results."}
Use 1-5 consecutive stages in order. Each stage waits for ALL steps in the previous one.
Use 1-4 independent steps per stage. Follow each parallel stage with a single join if more steps follow.
Use unique lowercase identifiers, ASCII labels (1-24 chars), printable ASCII text (1-150 chars).
Tools: run (local command), gpt (Codex), claude, grok, opencode (agent prompts).
Use a literal executable and arguments for run, without pipes, redirects, chaining or shell syntax. Refer to prior results in agent prompts as ${scope} if needed.
Only add "edit":true on agent steps explicitly asked to edit. Return a complete replacement on revisions.
"""


class Builder:
    def __init__(self, job):
        self.job = job
        self.pending = ""
        self.size = 0
        self.stages = []
        self.ids = set()
        self.lines = ["diagram[Neoblood workflow](right dark)"]

    def prompt(self, text):
        prior = self.job.req.get("source", "")
        return SPEC + ("\nPrevious draft:\n" + prior if prior else "") + "\nUser request:\n" + text

    def feed(self, chunk):
        self.size += len(chunk.encode())
        if self.size > 32768:
            raise ValueError("Workflow reply exceeds 32 KiB")
        self.pending += chunk
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            self.step(line.strip())

    def step(self, line):
        if not line or line in ("```", "```json", "```jsonl"):
            return
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            raise ValueError("Expected one workflow step per line / i retry") from None
        if not isinstance(row, dict) or row.keys() - {"stage", "id", "name", "tool", "text", "edit"}:
            raise ValueError("Unexpected workflow fields")
        stage, key, name, tool, text = (row.get(k) for k in ("stage", "id", "name", "tool", "text"))
        edit = row.get("edit", False)
        if type(stage) is not int or not 1 <= stage <= 5 or stage not in (len(self.stages), len(self.stages)+1):
            raise ValueError("Use consecutive stages 1-5")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", key) or key in self.ids:
            raise ValueError("Use unique lowercase step IDs")
        if not all(isinstance(s, str) and s.isascii() and s.isprintable() and s.strip() for s in (name, text)) or \
                len(name) > 24 or len(text) > 150:
            raise ValueError("Use short ASCII labels and prompts up to 150 characters")
        if not isinstance(tool, str) or tool not in ("run", "gpt", "claude", "opencode", "grok") or \
                type(edit) is not bool or (edit and tool == "run"):
            raise ValueError("Unsupported workflow tool or edit scope")
        if stage > len(self.stages):
            self.stages.append([])
        group = self.stages[-1]
        if len(group) >= 4 or (group and stage > 1 and len(self.stages[-2]) > 1):
            raise ValueError("Use up to four branches followed by one join")
        self.ids.add(key)
        group.append("{" + key + "}")
        self.lines.append(f'{key} = {tool}({json.dumps(name)}, {json.dumps(text)})' + ("(can edit)" if edit else ""))
        provider = "local" if tool == "run" else TOOLS[tool]
        self.job.emit(name, "step", stage-1, provider + (" +edit" if edit else ""), text)

    def source(self):
        self.step(self.pending.strip())
        self.pending = ""
        if not self.stages:
            raise ValueError("No workflow steps / i retry")
        edges = [", ".join(a) + " > " + ", ".join(b) for a, b in zip(self.stages, self.stages[1:])]
        return "\n".join([*self.lines, "", *edges]) + "\n"


async def draft(job, source=None):
    # Planning uses Braki's non-executing mode. Starting the exact reviewed
    # source is a separate editor request with the usual per-step approvals.
    building = job.req["op"] == ":builder"
    if not building:
        source = job.req["source"]
    if not source or len(source.encode()) > 32768:
        raise ValueError("Invalid draft size")
    with tempfile.TemporaryDirectory(prefix="nb-builder-") as folder:
        graph = Path(folder) / "draft.braki"
        graph.write_text(source, encoding="utf-8")
        if building:
            job.emit("Checking graph with Braki")
            proc = await job.start(["braki", "run", str(graph), "--plan"], stderr=asyncio.subprocess.STDOUT)
            output, _ = await proc.communicate()
            if proc.returncode:
                reason = output.decode(errors="replace").strip().splitlines()
                raise ValueError("Braki / " + (reason[0][:160] if reason else "Invalid plan"))
            job.emit("", "draft", before=source)
        else:
            await follow(job, graph, Path.cwd(), [])
