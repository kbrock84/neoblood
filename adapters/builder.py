"""Translate isolated ACP turns into staged graphs. Braki owns final verification."""
import asyncio
import json
from pathlib import Path
import re
import tempfile

from parallel import TOOLS, follow
from builder_settings import catalog, choice, settings_for_step


SPEC = """Help design a Braki workflow. Reply ONLY in JSON Lines, one object per line, no Markdown.
Do not run tools or commands or modify files. You can ask a clarifying question, explain the existing
plan or discuss alternatives by returning just {"message":"your response"}. When proposing changes,
start with one short {"message":"what changed and why"} and send a complete replacement, for example:
{"stage":1,"id":"scope","name":"Scope","tool":"run","text":"git status --short"}
{"stage":2,"id":"diff","name":"Diff","tool":"run","text":"git diff --check"}
{"stage":2,"id":"test","name":"Tests","tool":"run","text":"make test"}
Use 1-5 consecutive stages in order. Each stage waits for ALL steps in the previous one.
Use 1-4 independent steps per stage. A one-stage plan must have just one step.
Follow each parallel stage with a single join if more steps follow.
Use unique lowercase identifiers, ASCII labels (1-24 chars), printable ASCII text (1-150 chars).
Use a literal executable and arguments for run, without pipes, redirects, chaining or shell syntax.
Refer to prior results in agent prompts as ${scope}. Only set "edit":true on agents explicitly asked to edit.
For agent prompts set "tool" to an installed harness's exact agent ID (gpt is Codex).
Verify every harness, model and effort against the local list below. Use optional "model" and
"effort" strings with exact IDs from that harness and model. Effort requires an explicit model.
Omit both for CLI defaults. Never silently substitute defaults or guess IDs if a choice is unavailable.
In that case explain the missing setting or tool and ask how to proceed. The ACP designer's settings
are separate from workflow settings. Keep the latest verified draft's settings unless asked to change them.
"""


class Builder:
    def __init__(self, job):
        self.job = job
        self.config = job.req.get("builder", {})
        self.available = {}
        self.required = set()
        self.pending = ""
        self.message = ""
        self.size = 0
        self.stages = []
        self.ids = set()
        self.lines = ["diagram[Neoblood workflow](right dark)"]

    def prompt(self, text):
        prior = self.job.req.get("source", "")
        history = self.config.get("history", [])
        # Removing the inserted sentence also removes the picker constraint.
        self.required = {item for item in self.config.get("choices", []) if item in text}
        if self.required.difference(catalog(self.available)):
            raise ValueError("Harness settings changed / choose :harnesses again")
        prompt = SPEC + "\nInstalled workflow harnesses and catalog models:\n" + json.dumps(self.available)
        if history:
            prompt += "\nRecent conversation (context):\n" + json.dumps(history, ensure_ascii=False)
        if prior:
            prompt += "\nPrevious draft:\n" + prior
        return prompt + "\nUser request:\n" + text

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
            raise ValueError("Expected one workflow record per line / i retry") from None
        if isinstance(row, dict) and row.keys() == {"message"}:
            message = row["message"]
            if (self.message or self.stages or not isinstance(message, str) or not message.strip()
                    or not message.replace("\n", " ").isprintable() or len(message.encode()) > 2048):
                raise ValueError("Expected one short message before the workflow")
            self.message = message.strip()
            self.job.emit(self.message, "message")
            return
        if not isinstance(row, dict) or row.keys() - {"stage", "id", "name", "tool", "text", "edit", "model", "effort"}:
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
        options = settings_for_step(self.available, tool, row)
        self.required.discard(choice(tool, options))
        if edit:
            options.append("can edit")
        if stage > len(self.stages):
            self.stages.append([])
        group = self.stages[-1]
        if len(group) >= 4 or (group and stage > 1 and len(self.stages[-2]) > 1):
            raise ValueError("Use up to four branches followed by one join")
        self.ids.add(key)
        group.append("{" + key + "}")
        suffix = "(" + ", ".join(options) + ")" if options else ""
        self.lines.append(f'{key} = {tool}({json.dumps(name)}, {json.dumps(text)})' + suffix)
        provider = "local" if tool == "run" else TOOLS[tool]
        detail = provider + (" +edit" if edit else "")
        if "model" in row:
            detail += " / " + row["model"] + (" / " + row["effort"] if "effort" in row else "")
        self.job.emit(name, "step", stage-1, detail, text)

    def source(self):
        self.step(self.pending.strip())
        self.pending = ""
        if not self.stages:
            if self.message:
                return None
            raise ValueError("No workflow steps / i retry")
        if self.required:
            raise ValueError("Missing selected workflow settings / " + sorted(self.required)[0])
        edges = [", ".join(a) + " > " + ", ".join(b) for a, b in zip(self.stages, self.stages[1:])]
        return "\n".join([*self.lines, "", *edges]) + "\n"


async def draft(job, source=None):
    # Planning never grants permission. Re-check the exact source before
    # attaching the runner in case a CLI or user setting has changed.
    building = job.req["op"] == ":builder"
    if not building:
        source = job.req["source"]
    if not source or len(source.encode()) > 32768:
        raise ValueError("Invalid draft size")
    with tempfile.TemporaryDirectory(prefix="nb-builder-") as folder:
        graph = Path(folder) / "draft.braki"
        graph.write_text(source, encoding="utf-8")
        job.emit("Checking graph and harnesses with Braki")
        proc = await job.start(["braki", "run", str(graph), "--plan", "--verify"], stderr=asyncio.subprocess.PIPE)
        output, error = await proc.communicate()
        if proc.returncode:
            # Braki writes the human-readable plan before the actual error.
            # Missing program diagnostics follow its header as a bulleted list.
            lines = (error or output).decode(errors="replace").strip().splitlines()
            reason = lines[-1] if lines else "Invalid plan"
            raise ValueError("Braki / " + reason.removeprefix("braki: ").removeprefix("- ")[:160])
        if building:
            job.emit("", "draft", before=source)
        else:
            await follow(job, graph, Path.cwd(), [])
