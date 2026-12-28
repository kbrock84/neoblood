"""Install a tested build beside the running editor. Never pull in a user's tree."""
import asyncio
import os
from pathlib import Path
import re
import shutil
import tempfile

from library import ROOT, activate, catalog, data, exclusive, run, update_extensions

REMOTE = "https://github.com/kbrock84/neoblood.git"


def launcher():
    return Path.home() / ".local/bin/neoblood"


def destination():
    link = launcher()
    if not link.is_symlink():
        if link.exists():
            raise ValueError("Existing ~/.local/bin/neoblood is not a launcher")
        return None
    target = link.resolve()
    releases = (data() / "editors").resolve()
    managed = (target.parent.parent.parent == releases and target.parts[-2:] == ("tools", "neoblood")
               and re.fullmatch("[a-f0-9]{12}-[a-z0-9_]+", target.parent.parent.name))
    if target != ROOT / "tools/neoblood" and not managed:
        raise ValueError("Launcher belongs to another installation / kept it unchanged")
    return target


def build_env():
    # The adapter normally prepends the running checkout's private tools.
    # Never make a new installation depend on that copy or on the open project.
    paths = [p for p in os.get_exec_path() if os.path.isabs(p) and
             Path(p).resolve() != (ROOT / ".blood/bin").resolve()]
    keep = {"HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "LC_ALL", "XDG_CACHE_HOME",
            "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "SSL_CERT_FILE", "SSH_AUTH_SOCK",
            "DEVELOPER_DIR", "SDKROOT"}
    env = {k: v for k, v in os.environ.items() if k in keep}
    env.update(PATH=os.pathsep.join(paths), GIT_TERMINAL_PROMPT="0")
    return env


async def verify(job, folder):
    for name in ("tools/neoblood", "neoblood", ".blood/bin/blood", ".blood/bin/braki", ".blood/bin/drip"):
        if not (folder / name).is_file() or not os.access(folder / name, os.X_OK):
            raise ValueError(f"Incomplete build / {name} missing")
    if not (folder / "adapters/main.py").is_file():
        raise ValueError("Missing editor adapters")
    catalog(folder)
    await run(job, ["./.blood/bin/blood", "--version"], folder)
    await run(job, ["./.blood/bin/braki", "--version"], folder)
    version = await run(job, ["./tools/neoblood", "--version"], folder)
    if not version.startswith("neoblood "):
        raise ValueError("New launcher failed the startup check")


async def build(job, releases, rev, previous):
    # Build at the final location. Blood records absolute toolchain paths.
    folder = Path(tempfile.mkdtemp(dir=releases, prefix=rev[:12]+"-"))
    try:
        job.emit(f"Downloading Neoblood {rev[:12]}")
        await run(job, ["git", "clone", "--quiet", "--depth=1", "--single-branch", "--branch", "main",
                        "--no-tags", REMOTE, str(folder)], releases, env=build_env())
        if await run(job, ["git", "rev-parse", "HEAD"], folder, env=build_env()) != rev:
            raise ValueError("Upstream changed / retry :update")
        job.emit("Building Neoblood, Braki and Drip")
        await run(job, ["make", "full"], folder, env=build_env())
        job.emit("Checking the new launcher and tools")
        await verify(job, folder)
        if destination() != previous:
            raise ValueError("Launcher changed during build / retry :update")
        link = launcher()
        link.parent.mkdir(parents=True, exist_ok=True)
        target = folder / "tools/neoblood"
        if previous is None:
            link.symlink_to(target)
        else:
            activate(link, target)
    except BaseException:
        await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)
        raise
    return folder


async def update_editor(job):
    both = job.req["arg"].strip() == "all"
    previous = destination()
    scope = " and managed extensions" if both else ""
    job.emit("Source: github.com/kbrock84/neoblood main")
    job.emit("Switch ~/.local/bin/neoblood. Leave the source checkout unchanged.")
    if not await job.ask(f"Build and switch Neoblood{scope} from GitHub main?"):
        job.emit("No changes")
        return
    with exclusive():
        if destination() != previous:
            raise ValueError("Launcher changed / retry :update")
        releases = (data() / "editors").resolve()
        releases.mkdir(exist_ok=True)
        job.emit("Checking main")
        remote = await run(job, ["git", "ls-remote", "--exit-code", REMOTE, "refs/heads/main"],
                           releases, env=build_env())
        rev = remote.partition("\t")[0]
        if not re.fullmatch("[a-f0-9]{40}", rev):
            raise ValueError("Could not identify main")
        folder = previous.parent.parent if previous else None
        if folder and folder.parent == releases and folder.name.startswith(rev[:12]+"-"):
            try:
                await verify(job, folder)
            except (OSError, ValueError):
                job.emit("Incomplete installation / rebuilding")
            else:
                job.emit(f"Neoblood {rev[:12]} already active")
                if both:
                    await update_extensions(job, folder)
                return
        folder = await build(job, releases, rev, previous)
        job.emit(f"Installed {rev[:12]} / reopen with ~/.local/bin/neoblood")
        if both:
            await update_extensions(job, folder)
