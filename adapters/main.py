"""Optional stdio worker. The editor alone owns buffers, focus and approval."""
import asyncio
import json
import os
from pathlib import Path
import signal
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from library import browse, manage
from update import update_editor
import worktrees
import history
import pulls
from discover import discover
from workflow import plan, workflow
from parallel import parallel
from builder import draft
from builder_settings import workflow_choices
from providers import agent, available_providers
from review import git_diff
from language import check, extension, git_status

HANDLERS = {name: check for name in (":lsp", ":symbols", ":hover", ":definition", ":folds")}
HANDLERS.update({":braki": discover, ":find": discover, ":grep": discover, ":chat": agent, ":plan": plan, ":flow": workflow, ":opencode": agent, ":acp": agent, ":extension": extension, ":git": git_status})
HANDLERS.update({":parallel": parallel, ":builder": agent, ":builder-options": agent,
                 ":builder-harnesses": workflow_choices, ":run-draft": draft})
HANDLERS.update({":worktrees": worktrees.browse, ":worktree": worktrees.add, ":worktree-remove": worktrees.remove})
HANDLERS.update({":library": browse, ":install": manage, ":update": manage, ":uninstall": manage})
LIMIT = 4 << 20
INTERACTIVE = (":chat", ":acp", ":opencode")


def configured(group):
    path = Path.home() / ".config/neoblood/tools.json"
    config = json.loads(path.read_text()) if path.exists() else {}
    return config.get(group, {})


async def providers(job):
    for name in available_providers(configured("agents")):
        job.emit(name, "provider")


async def conversations(job):
    clients = set(available_providers(configured("agents")))
    await history.browse(job, clients)


HANDLERS.update({":providers": providers, ":diff": git_diff, ":review": agent})
HANDLERS.update({":pr": pulls.handle, ":history": conversations, ":transcript": conversations})


def argv(group, name, default=None, fallback_key=None):
    entries = configured(group)
    items = entries.get(name, entries.get(fallback_key, default))
    if not isinstance(items, list) or not items or not all(isinstance(x, str) and x for x in items):
        raise ValueError(f"Configure {group}.{name} in ~/.config/neoblood/tools.json")
    return items


class Job:
    def __init__(self, req, writer):
        self.writer = writer
        self.sent = 0
        self.req = req
        self.proc = None
        self.answer = None
        self.followup = None
        self.task = None

    def emit(self, text, tag="log", at=0, before="", after="", *, markdown_bytes=None):
        # Bound individual messages and never forward terminal control codes.
        # A permission is a decision about the complete input, never a log excerpt.
        source = str(text) if tag == "ask" else str(text)[:2048]
        clean = "".join(c for c in source if c.isprintable() or c == "\n")
        packet = json.dumps(dict(id=self.req["id"], text=clean, tag=tag, at=at,
                                 before=before, after=after), ensure_ascii=False).encode() + b"\n"
        # Cap the encoded frame, including JSON escaping, before it can
        # interrupt unrelated sessions on the same adapter connection.
        if len(packet) > 524288:
            raise ValueError("Response exceeds 512 KiB")
        # A user-initiated follow-up starts a fresh output allowance.
        # Count the reply itself, not repeated styling metadata per cell.
        # Wire frames and the writer backlog still have their own limits.
        if tag == "prompt" and self.req["op"] == ":chat":
            self.sent = 0
        # Interactive asks are replaced in-place, never appended to the transcript.
        if tag in ("preview", "controls") or (tag == "ask" and self.req["op"] in INTERACTIVE):
            if self.writer.transport.get_write_buffer_size() > LIMIT:
                raise ValueError("Task output limit")
        elif tag == "markdown" and markdown_bytes is not None:
            self.sent += markdown_bytes
        else:
            self.sent += len(packet)
        if tag in ("patch", "log", "prompt", "ask", "markdown", "tool") and (self.sent > 524288 or
                self.writer.transport.get_write_buffer_size() > LIMIT):
            raise ValueError("Task output limit")
        self.writer.write(packet)

    def propose(self, at, before, after):
        data = self.req["source"].encode()
        if type(at) is not int or not 0 <= at <= len(data) or not data[at:].startswith(before.encode()):
            raise ValueError("Proposal does not match snapshot")
        data[:at].decode()
        if not isinstance(after, str) or any(
            (ord(c) < 32 and c not in "\t\n") or 127 <= ord(c) <= 159 for c in after
        ):
            raise ValueError("Unsupported text in proposal")
        if len(before.encode()) + len(after.encode()) > 32768:
            raise ValueError("Patch exceeds review limit")
        self.emit(f"/ Proposed at byte {at}", "patch", at, before, after)

    async def ask(self, message):
        self.answer = asyncio.get_running_loop().create_future()
        try:
            self.emit(message, "ask")
            if self.req["op"] in INTERACTIVE:
                return await self.answer
            return await asyncio.wait_for(self.answer, 90)
        finally:
            self.answer = None

    def set_approval(self, mode):
        if self.req["op"] not in INTERACTIVE or mode not in ("on", "off"):
            return
        self.req["auto_approve"] = mode == "on"
        if mode == "on" and self.answer and not self.answer.done():
            # The request already passed one_time_options before reaching ask().
            self.answer.set_result("auto")
            self.emit("", "answered")

    async def start(self, args, **kwargs):
        # A persistent worker may predate make. Resolve our bundle on each
        # launch, independently of the caller's PATH and the demo's cwd.
        if args[0] == "braki" and os.environ.get("NEOBLOOD_SYSTEM_TOOLS") != "1":
            tools = Path(__file__).resolve().parents[1] / ".blood/bin"
            binary = tools / "braki"
            if binary.is_file():
                if not os.access(binary, os.X_OK):
                    raise ValueError("Bundled Braki is not executable / check .blood/bin/braki")
                args = [str(binary), *args[1:]]
                env = kwargs.get("env", os.environ)
                path = env.get("PATH", os.defpath)
                if os.pathsep not in str(tools) and path.split(os.pathsep, 1)[0] != str(tools):
                    kwargs["env"] = dict(env, PATH=str(tools) + os.pathsep + path)
        settings = dict(stdin=-1, stdout=-1, stderr=-3, limit=LIMIT, start_new_session=True)
        self.proc = await asyncio.create_subprocess_exec(*args, **(settings | kwargs))
        return self.proc

    def failure(self, error):
        # Keep exception text (which can contain prompts or environment data)
        # private. Identify the worker runtime and the last adapter call site.
        location = ""
        trace = error.__traceback__
        while trace:
            path = Path(trace.tb_frame.f_code.co_filename)
            if path.parent == Path(__file__).parent:
                location = f" / {path.name}:{trace.tb_lineno}"
            trace = trace.tb_next
        return f"Adapter failed / {type(error).__name__}{location} / Python {sys.version.split()[0]}"

    async def run(self):
        try:
            op = self.req["op"]
            # Interactive ACP has a connection timeout. The user owns the turn lifetime.
            timeout = None if op in INTERACTIVE else 900 if op in (":pr", ":parallel", ":run-draft", ":install", ":update") else 120
            handler = HANDLERS[op]
            if op == ":update" and self.req["arg"].strip() in ("editor", "all"):
                handler = update_editor
            await asyncio.wait_for(handler(self), timeout)
            self.emit("+ Finished", "done")
        except asyncio.CancelledError:
            self.emit("Cancelled", "cancelled")
        except asyncio.TimeoutError:
            self.emit("! Timed out", "error")
        except FileNotFoundError as e:
            if e.filename == "braki" and os.environ.get("NEOBLOOD_SYSTEM_TOOLS") != "1":
                self.emit("! Braki missing / run make in this Neoblood checkout", "error")
            else:
                self.emit(f"! Not installed: {e.filename}", "error")
        except (EOFError, BrokenPipeError, ConnectionError, asyncio.IncompleteReadError):
            self.emit("! Peer disconnected", "error")
        except ValueError as e:
            self.emit(f"! {e}", "error")
        except Exception as e:
            self.emit("! " + self.failure(e), "error")
        finally:
            await self.stop()

    async def stop(self):
        # A launcher may exit before the helpers in its session.
        if self.proc:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await self.proc.wait()


async def main():
    jobs = {}
    reader, writer = await asyncio.open_connection(sock=socket.socket(fileno=0), limit=LIMIT)
    loop = asyncio.get_running_loop()

    owner = asyncio.current_task()
    loop.add_signal_handler(signal.SIGTERM, owner.cancel)
    try:
        while line := await reader.readline():
            request = json.loads(line)
            n, op = request["id"], request["op"]
            if op in (":say", ":model", ":effort"):
                job = jobs.get(n)
                if job and job.followup and not job.followup.done():
                    job.followup.set_result(request)
            elif op == ":autoapprove":
                job = jobs.get(n)
                if job:
                    job.set_approval(request.get("arg"))
            elif op in (":cancel", ":yes", ":no"):
                job = jobs.get(n)
                if job and op == ":cancel":
                    job.task.cancel()
                elif job and job.answer and not job.answer.done():
                    job.answer.set_result(op == ":yes")
            elif n not in jobs and op in HANDLERS:
                job = jobs[n] = Job(request, writer)
                job.argv = argv
                job.task = asyncio.create_task(job.run())
                def finished(task, n=n, job=job):
                    jobs.pop(n, None)
                    if task.cancelled():
                        job.emit("Cancelled", "cancelled")
                job.task.add_done_callback(finished)
    finally:
        for job in list(jobs.values()):
            job.task.cancel()
        await asyncio.gather(*(j.task for j in jobs.values()), return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
