"""Exercise installs, cancellation, repair and refusal against a local Git fixture."""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from main import Job
import library
import update


class Probe(Job):
    def __init__(self, scope="editor", approve=True):
        super().__init__(dict(op=":update", arg=scope), None)
        self.approve = approve
        self.events = []

    def emit(self, text, tag="log", *args):
        self.events.append((tag, text))

    async def ask(self, text):
        return self.approve


async def check(root):
    repo = root / "source"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                                        *args], cwd=repo, text=True).strip()

    def commit(recipe):
        (repo / "Makefile").write_text("full:\n\t" + recipe + "\n")
        git("add", ".")
        git("commit", "-qm", "fixture")

    git("init", "-qb", "main")
    (repo / "extensions").mkdir()
    (repo / "extensions/catalog.json").write_text("{}")
    (repo / "adapters").mkdir()
    (repo / "adapters/main.py").touch()
    (repo / "test-bin").write_text("#!/bin/sh\necho neoblood fixture\n")
    (repo / "test-bin").chmod(0o755)
    commit("mkdir -p tools .blood/bin; for file in tools/neoblood neoblood .blood/bin/blood "
           ".blood/bin/braki .blood/bin/drip; do cp test-bin $$file; done")
    link = update.launcher()
    await update.update_editor(Probe(approve=False))
    assert not link.exists() and not library.data().exists()
    link.parent.mkdir(parents=True)
    link.write_text("personal")
    for kind in ("file", "symlink"):
        if kind == "symlink":
            link.unlink()
            link.symlink_to(repo / "test-bin")
        try:
            await update.update_editor(Probe())
        except ValueError:
            pass
        else:
            raise AssertionError(f"overwrote a {kind}")
        assert link.is_symlink() if kind == "symlink" else link.read_text() == "personal"
    link.unlink()
    link.symlink_to(update.ROOT / "tools/neoblood")
    previous = link.readlink()
    with patch.object(update, "REMOTE", repo.as_uri()):
        job = Probe("all")
        await job.run()
        assert job.events[-1][0] == "done" and ("log", "Managed extensions up to date") in job.events, job.events
        first = link.readlink()
        assert first != previous and first.is_file() and previous.is_file()
        await update.update_editor(Probe())
        assert link.readlink() == first
        (first.parent.parent / ".blood/bin/braki").unlink()
        await update.update_editor(Probe())
        working = link.readlink()
        assert working != first and working.is_file()
        commit("exit 2")
        failed = Probe()
        await failed.run()
        assert failed.events[-1][0] == "error" and link.readlink() == working
        commit("touch $(HOME)/building && sleep 40")
        cancel = Probe()
        task = asyncio.create_task(cancel.run())
        async with asyncio.timeout(15):
            while not (Path.home() / "building").exists():
                if task.done():
                    raise AssertionError(cancel.events)
                await asyncio.sleep(.02)
        task.cancel()
        await asyncio.wait_for(task, 4)
        assert cancel.events[-1][0] == "cancelled" and link.readlink() == working
        assert len(list((library.data() / "editors").iterdir())) == 2


if __name__ == "__main__":
    with TemporaryDirectory(dir="/tmp") as tmp, patch.dict(os.environ, HOME=tmp):
        asyncio.run(check(Path(tmp)))
    print("Update approval, launcher conflicts, install, repeat, repair, failed build and cancellation passed.")
