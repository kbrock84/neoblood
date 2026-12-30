"""One ACP stdio process per conversation. Project cwd requires an explicit assignment."""
import asyncio
import json
import os
import re
import shutil
import stat
import sys
import time
from pathlib import Path
from urllib.parse import quote
import tempfile
from controls import Controls
from permissions import ToolCalls, describe, one_time_options, permission
from builder import Builder, draft
from builder_settings import configure_designer, confirmed_settings, harnesses
from worktrees import requested_target
from transcript import render, tool_event
from review import parse_notes, review_prompt

PRESETS = {
    "opencode": ["opencode", "acp"],
    "codex": ["codex-acp"],
    "claude": ["claude-agent-acp"],
    "cursor": ["cursor-agent", "acp"],
    "grok": ["grok", "agent", "stdio"],
}


def client_env():
    # Private clients are a fallback for ACP only, including direct binary launches.
    root = Path.home() / ".local/share/neoblood/clients-v1"
    modules = root / "node_modules"
    target = "darwin-arm64" if sys.platform == "darwin" else "linux-x64"
    paths = [os.environ.get("PATH", os.defpath), str(root / "bin"),
             str(modules / f"@opencode/cli-{target}/bin"), str(modules / ".bin")]
    return dict(os.environ, PATH=os.pathsep.join(paths))


def grok_alias(executable, path):
    # Grok Build can install cursor-agent as another name for its own executable.
    grok = shutil.which("grok", path=path)
    return executable and grok and os.path.samefile(executable, grok)


def available_providers(entries):
    """Resolve the same overrides and private client paths as agent(), without launching them."""
    if not isinstance(entries, dict):
        raise ValueError("Check agents in tools.json")
    path = client_env()["PATH"]
    for name, args in (PRESETS | entries).items():
        if (not name or len(name) > 96 or not name.isprintable() or "@" in name or
                any(c.isspace() for c in name) or not isinstance(args, list) or not args or
                not all(isinstance(x, str) and x and "\0" not in x for x in args)):
            continue
        # Clients start in a private directory. A project-relative path cannot resolve there.
        if "/" in args[0] and not os.path.isabs(args[0]):
            continue
        executable = shutil.which(args[0], path=path)
        if name == "cursor" and args == PRESETS["cursor"] and grok_alias(executable, path):
            continue
        if executable:
            yield name


async def check_cursor(job, executable, directory, env):
    # Some unified launchers treat "acp" as a prompt. Check the subcommand
    # before staging any text. Only probe on an explicit connection.
    path = env["PATH"]
    if not grok_alias(shutil.which(executable, path=path), path):
        probe = await job.start([executable, "help", "acp"], cwd=directory, env=env,
                                stdin=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.STDOUT)

        async def read_help():
            supported = False
            async for line in probe.stdout:
                if re.match(rb"Usage: (?:cursor-)?agent acp(?:\s|$)", line):
                    supported = True
            return await probe.wait() == 0 and supported

        supported = await asyncio.wait_for(read_help(), 10)
        job.proc = None
        if supported:
            return
    raise ValueError("Cursor ACP unavailable / set agents.cursor to the legacy Cursor CLI in tools.json")


def prompt_blocks(text, attachments, embedded):
    blocks = [{"type": "text", "text": text}]
    if len(attachments) > 8 or sum(len(a["text"].encode()) for a in attachments) > 65536:
        raise ValueError("Too much context")
    for item in attachments:
        ref, source = item["name"], item["text"]
        # Use a private URI. The provider has no access to the source path via ACP.
        if embedded:
            blocks.append({"type": "text", "text": "@" + ref})
            blocks.append({"type": "resource", "resource": {
                "uri": "neoblood://snapshot/" + quote(ref, safe=""), "text": source, "mimeType": "text/plain"}})
        else:
            blocks[0]["text"] += f"\n\n@{ref}\n{source}"
    return blocks


class Session:
    def __init__(self, job, directory):
        self.job = job
        self.login_hint = "Authenticate in the provider CLI, then reconnect"
        self.cursor_trust_hint = ""
        self.sid = None
        self.procid = 0
        self.directory = Path(directory).resolve()
        self.file = self.directory / "buffer.txt"
        self.context = False
        self.embedded = False
        self.reviewing = job.req.get("op") == ":review"
        self.builder = Builder(job) if self.job.req.get("op") in (":builder", ":builder-options") else None
        self.answer = ""
        self.streaming = ""
        self.updated = 0
        self.controls = Controls(job)
        self.early = {}
        self.calls = ToolCalls()
        self.display_scopes = {}
        self.tool_scope = time.monotonic_ns()

    async def flush(self, final=True):
        if not self.streaming:
            return
        # Preserve Markdown structure across arbitrary ACP fragments. Repaint
        # previews at most six times per second, then commit each block once.
        if not final and time.monotonic()-self.updated < .16 and len(self.streaming) < 32768:
            return
        while self.streaming:
            chunk = self.streaming[:32768]
            commit = final or len(chunk) == 32768
            packet = await asyncio.to_thread(render, chunk)
            self.job.emit("", "markdown" if commit else "preview", before=packet,
                          markdown_bytes=len(chunk.encode()))
            if not commit:
                break
            self.streaming = self.streaming[len(chunk):]
        self.updated = time.monotonic()

    def stage(self, text):
        if len(text.encode()) > 65536:
            raise ValueError("Staged file exceeds 64 KiB")
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as f:
            f.write(text.encode())
        os.replace(f.name, self.file)

    def snapshot(self):
        fd = os.open(self.file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise ValueError("Invalid staged file")
            data = f.read(65537)
            if len(data) > 65536:
                raise ValueError("Staged file exceeds 64 KiB")
            return data.decode()

    async def send(self, **payload):
        raw = json.dumps(dict(jsonrpc="2.0", **payload), ensure_ascii=False).encode()
        self.job.proc.stdin.write(raw+b"\n")
        await self.job.proc.stdin.drain()

    async def call(self, method, **params):
        self.procid += 1
        await self.send(method=method, params=params, id=self.procid)
        while True:
            raw = await self.job.proc.stdout.readline()
            if not raw:
                raise EOFError
            msg = json.loads(raw)
            if "method" in msg:
                await self.update(msg, prompting=method == "session/prompt")
            elif msg.get("id") == self.procid:
                if "error" in msg:
                    error = msg["error"]
                    code = error.get("code")
                    if code == -32000:
                        raise ValueError(self.login_hint)
                    # Cursor uses JSON-RPC Invalid Request for untrusted roots.
                    # Never print arbitrary server messages or workspace paths.
                    if code == -32600 and self.cursor_trust_hint and method in ("session/new", "session/load"):
                        data = error.get("data")
                        detail = data.get("message") if isinstance(data, dict) else ""
                        if any(isinstance(v, str) and "workspace trust required" in v.lower()
                               for v in (error.get("message"), detail)):
                            raise ValueError(self.cursor_trust_hint)
                    raise ValueError(f"{method} failed / RPC {code}")
                return msg["result"]

    async def wait_for_prompt(self, followup):
        # Only one coroutine owns stdout at a time. Drain already queued
        # frames before handing the stream back to call() for the next turn.
        while True:
            reader = asyncio.create_task(self.job.proc.stdout.read(1))
            try:
                await asyncio.wait((reader, followup), return_when=asyncio.FIRST_COMPLETED)
                if not reader.done():
                    return followup.result()
                raw = reader.result()
                if not raw:
                    raise EOFError
                # A fragmented idle frame belongs entirely to the idle period.
                try:
                    raw += await asyncio.wait_for(self.job.proc.stdout.readuntil(b"\n"), 2)
                except TimeoutError:
                    raise ValueError("Incomplete ACP message between turns")
                msg = json.loads(raw)
                if "method" in msg:
                    await self.update(msg)
            finally:
                if not reader.done():
                    reader.cancel()
                    await asyncio.gather(reader, return_exceptions=True)

    async def update(self, msg, *, prompting=False):
        p = msg.get("params", {})
        method = msg["method"]
        valid = self.sid and p.get("sessionId") == self.sid
        if "id" not in msg:
            if method == "session/update" and (self.job.req.get("op") == ":chat" or self.builder):
                data = p.get("update", {})
                kind = data.get("sessionUpdate")
                if kind in ("available_commands_update", "config_option_update"):
                    if valid:
                        self.controls.update(data)
                    elif not self.sid:
                        self.early[kind] = p
                    return
            if not valid or method != "session/update":
                return
            update = p["update"]
            kind = update.get("sessionUpdate")
            if kind == "agent_message_chunk" and update["content"]["type"] == "text":
                if self.builder:
                    if prompting:
                        self.builder.feed(update["content"]["text"])
                    return
                if self.reviewing:
                    if prompting:
                        self.answer += update["content"]["text"]
                        if len(self.answer) > 32768:
                            raise ValueError("Review response too large")
                    return
                self.streaming += update["content"]["text"]
                await self.flush(final=False)
            elif kind in ("tool_call", "tool_call_update"):
                await self.flush()
                if prompting:
                    self.calls.resolve(update)
                payload = tool_event(update, self.tool_scope, self.display_scopes)
                if payload:
                    self.job.emit("", "tool", before=payload)
            return
        if valid and method == "_neoblood/worktree" and self.job.req["op"] == ":chat":
            # A provider can propose a destination, never grant itself a cwd.
            path = requested_target(p.get("path"))
            if path:
                self.job.emit(f"Worktree request / {path} / Space a w", "tree_request", before=path)
            await self.send(id=msg["id"], result={"requested": bool(path)})
        elif valid and method == "session/request_permission":
            await self.flush()
            await self.request_permission(msg["id"], p, prompting)
        elif valid and self.context and p.get("path") == str(self.file) and method == "fs/read_text_file":
            await self.send(id=msg["id"], result={"content": self.snapshot()})
        elif valid and self.context and p.get("path") == str(self.file) and method == "fs/write_text_file":
            # Stage in memory. No adapter call writes into a user's project.
            self.stage(p["content"])
            await self.send(id=msg["id"], result={})
        else:
            await self.send(id=msg["id"], error={"code": -32601, "message": "Not granted"})

    async def request_permission(self, ident, params, prompting):
        cancelled = {"outcome": "cancelled"}
        if not prompting or self.reviewing or self.builder:
            await self.send(id=ident, result={"outcome": cancelled})
            self.job.emit("! Denied / no interactive turn")
            return
        tool = params.get("toolCall")
        call = self.calls.resolve(tool) if isinstance(tool, dict) else {}
        name = describe(call)[:120]
        try:
            # ACP owns the IDs. Never remember a provider rule or change its mode.
            automatic = self.job.req.get("auto_approve") is True
            if automatic:
                if not isinstance(tool, dict) or not tool:
                    raise ValueError("missing tool request")
                option, reject = one_time_options(params)
                once = option["optionId"]
                allow = True
            else:
                once, reject, question = permission(params, call)
                allow = await self.job.ask(question)
                automatic = allow == "auto"
        except ValueError as error:
            await self.send(id=ident, result={"outcome": cancelled})
            self.job.emit(f"! Denied / {name} / {error}")
            return
        except asyncio.CancelledError:
            try:
                await asyncio.wait_for(self.send(id=ident, result={"outcome": cancelled}), .1)
            except (OSError, asyncio.TimeoutError):
                pass
            raise
        option = once if allow else reject
        outcome = {"outcome": "selected", "optionId": option} if option else cancelled
        await self.send(id=ident, result={"outcome": outcome})
        if automatic:
            self.job.emit("+ Auto-approved / " + name)
        else:
            self.job.emit(("+ Approved once / " if allow else "/ Declined / ") + name)

    async def connect(self, name, model):
        info = await self.call("initialize", protocolVersion=1,
                               clientInfo={"name": "neoblood", "version": "0.1.0"},
                               clientCapabilities={"fs": {"readTextFile": self.context,
                                                          "writeTextFile": self.context},
                                                   "_meta": {"neoblood.dev/worktree": self.job.req["op"] == ":chat"}})
        if info["protocolVersion"] != 1:
            raise ValueError("Unsupported ACP version")
        self.embedded = info.get("agentCapabilities", {}).get("promptCapabilities", {}).get("embeddedContext") is True
        self.job.emit(f"+ {name}   /   ACP v1")
        chat = self.job.req["op"] == ":chat" and not self.context
        loadable = chat and info.get("agentCapabilities", {}).get("loadSession") is True
        saved = self.job.req.get("resume") if chat else None
        opts = dict(cwd=str(self.directory), mcpServers=[])
        if saved:
            # Keep sid unset during replay. The local transcript already has
            # these turns and no replayed tool request may gain approval.
            try:
                if not loadable:
                    raise ValueError("Session loading unavailable")
                session = await self.call("session/load", sessionId=saved, **opts)
            except ValueError as error:
                self.job.emit("", "session")
                raise ValueError(f"{error} / draft kept / retry for a new session") from error
            self.sid = saved
            self.job.emit("+ Session restored")
        else:
            session = await self.call("session/new", **opts)
            self.sid = session["sessionId"]
        if not self.sid:
            raise ValueError("No session")
        if chat:
            handle = self.sid if loadable and isinstance(self.sid, str) and len(self.sid) <= 1024 else ""
            self.job.emit("", "session", before=handle)
        self.job.emit("+ Session ready")
        self.controls.configure(session.get("configOptions"), session.get("models"))
        for params in self.early.values():
            if params.get("sessionId") == self.sid:
                self.controls.update(params["update"])
        self.early.clear()
        ids = self.controls.selects.get("model", (None, None, {}))[2]
        if model:
            await self.controls.choose(self, "model", model)
        elif ids and not self.builder and self.job.req["op"] != ":chat":
            self.job.emit("/ Models")
            for identifier in list(ids)[:18]:
                self.job.emit(identifier)

    async def prompt(self, text, attachments=()):
        # Keep the ACP ID intact for permissions. A provider can reuse the
        # same ID in a later turn without replacing earlier display cards.
        self.tool_scope = time.monotonic_ns()
        before = self.job.req["source"]
        if self.context:
            text += f"\n\nSelected snapshot: {self.file}\n{before}"
        try:
            stop = await self.call("session/prompt", sessionId=self.sid,
                                   prompt=prompt_blocks(text, attachments, self.embedded))
        except asyncio.CancelledError:
            try:
                await asyncio.wait_for(self.send(method="session/cancel", params={"sessionId": self.sid}), .025)
            except (OSError, asyncio.TimeoutError):
                pass
            raise
        finally:
            self.calls.pending.clear()
        await self.flush()
        if stop.get("stopReason") != "end_turn":
            raise ValueError("Turn incomplete / changes discarded")
        if self.context:
            after = self.snapshot().replace("\r\n", "\n")
            if after != before:
                # Trim matching complete lines, preserving exact UTF-8 boundaries.
                a, b = before.splitlines(True), after.splitlines(True)
                first = 0
                while first < min(len(a), len(b)) and a[first] == b[first]:
                    first += 1
                while min(len(a), len(b)) > first and a[-1] == b[-1]:
                    a.pop()
                    b.pop()
                self.job.propose(len("".join(a[:first]).encode()), "".join(a[first:]), "".join(b[first:]))
        self.job.emit("/ "+stop["stopReason"])


async def agent(job, inspection=None):
    r = job.req
    if inspection:
        target, text = inspection
    elif r["op"] == ":opencode":
        target, text = "opencode", r["arg"]
    else:
        target, _, text = r["arg"].partition(" ")
    name, _, model = (target or "opencode").partition("@")
    args = job.argv("agents", name, PRESETS.get(name))
    with tempfile.TemporaryDirectory(prefix="nb-acp-") as directory:
        scratch = Path(directory).resolve()
        env = client_env()
        assigned = r["op"] == ":chat" and r.get("project") is True
        if assigned:
            # Native history can belong to an ordinary directory. Check its
            # confirmed identity again at send time, even after a rename.
            origin = r.get("origin")
            if origin:
                from worktrees import identity
                if not r.get("resume") or origin != identity(Path.cwd()):
                    raise ValueError("Conversation folder changed / reopen history")
            elif not (Path.cwd() / ".git").exists():
                raise ValueError("Assigned worktree is no longer available")
            directory = str(Path.cwd())
            env["PWD"] = directory
            job.emit(f"/ Assigned worktree / {directory}")
        session = Session(job, directory)
        if name == "cursor":
            # Calling authenticate(cursor_login) can open a browser, even for :acp.
            session.login_hint = "Run cursor-agent login in a terminal, then reconnect"
            session.cursor_trust_hint = "Cursor workspace trust required / open Cursor CLI in this checkout to review"
            if session.directory == scratch:
                session.cursor_trust_hint = "Cursor workspace trust required / check agents.cursor in tools.json"
            if args == PRESETS["cursor"]:
                env["PWD"] = str(session.directory)
                await check_cursor(job, args[0], directory, env)
                # A new, private cwd has no previous Cursor trust decision.
                # Never add this flag to a project or a user-supplied command.
                # argv returns the preset itself only when no entry overrides it.
                if session.directory == scratch and args is PRESETS["cursor"]:
                    args = [*args, "--trust"]
        if inspection:
            session.reviewing = True
        elif session.reviewing:
            text = review_prompt(r["source"], text)
        session.context = not session.reviewing and not session.builder and text.startswith("@buffer ")
        if session.context:
            if assigned:
                raise ValueError("Snapshot commands require an isolated session")
            text = text[len("@buffer "):]
            session.stage(r["source"])
        if session.builder and r["op"] == ":builder":
            session.builder.available = await harnesses(job)
        await job.start(args, cwd=directory, env=env)
        await asyncio.wait_for(session.connect(name, model), 60)
        if session.builder:
            await configure_designer(session, session.builder)
            if r["op"] == ":builder-options":
                return
            await session.prompt(session.builder.prompt(text))
            confirmed_settings(session.controls, session.builder.config)
            source = session.builder.source()
            await job.stop()
            job.proc = None
            if source:
                await draft(job, source)
            return
        if session.reviewing:
            await asyncio.wait_for(session.prompt(text), 120)
            if inspection:
                return session.answer
            notes = parse_notes(session.answer, r["source"])
            job.emit(f"{len(notes)} line notes", "notes", before=json.dumps(notes, ensure_ascii=False))
            return
        attachments = r.get("attachments", [])
        while True:
            if text:
                labels = "".join("  @" + a["name"] for a in attachments)
                job.emit("> " + text + labels, "prompt")
                await session.prompt(text, attachments)
                attachments = []
            # A snapshot grants access for a single turn only.
            if r["op"] != ":chat" or session.context:
                return
            job.followup = asyncio.get_running_loop().create_future()
            job.emit("", "ready")
            # Editing a file between turns is normal. Keep the same process
            # and session until cancellation, shutdown, or the peer exits.
            try:
                follow = await session.wait_for_prompt(job.followup)
            finally:
                job.followup = None
            if follow["op"] == ":say":
                text = follow["arg"]
                attachments = follow.get("attachments", [])
            else:
                text = ""
                try:
                    await asyncio.wait_for(session.controls.choose(session, follow["op"][1:], follow["arg"]), 30)
                except ValueError as exc:
                    job.emit(str(exc), "control_error")
