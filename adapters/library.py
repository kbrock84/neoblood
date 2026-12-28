"""Curated packages. Browsing is local. Only approved jobs install code."""
import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
import signal
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]


NODE_SERVERS = {
    "typescript": "typescript-language-server", "typescriptreact": "typescript-language-server",
    "javascript": "typescript-language-server", "javascriptreact": "typescript-language-server",
    "python": "pyright-langserver", "shellscript": "bash-language-server",
    "html": "vscode-html-language-server", "css": "vscode-css-language-server",
    "scss": "vscode-css-language-server", "less": "vscode-css-language-server",
    "json": "vscode-json-language-server", "jsonc": "vscode-json-language-server",
    "yaml": "yaml-language-server",
}


def data():
    return Path.home() / ".local/share/neoblood"


def catalog(root=ROOT):
    items = json.loads((root / "extensions/catalog.json").read_text())
    for name, item in items.items():
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,35}", name) or not re.fullmatch(r"\d+\.\d+\.\d+", item["version"]):
            raise ValueError("Invalid catalog entry")
    return items


def package(name):
    return data() / "extensions" / name


def current(name):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,35}", name):
        return None
    link = package(name) / "current"
    if link.is_symlink():
        target = link.readlink()
        if not re.fullmatch(r"\d+\.\d+\.\d+-[a-z0-9_]+", str(target)):
            raise ValueError(f"Unexpected installation link for {name}")
        path = link.parent / target
        if path.is_symlink():
            raise ValueError(f"Unexpected package directory for {name}")
        return path


def version(path):
    return path.name.split("-", 1)[0] if path else ""


def command(name):
    path = current(name)
    if path and (path / "main.blood").is_file():
        return ["blood", "run", str(path / "main.blood")]


def server(language):
    try:
        items = catalog()
    except FileNotFoundError:
        return None  # Legacy installations ship adapters without the catalog.
    for name, item in items.items():
        if language in item.get("languages", ()):
            return current(name)


def healthy(path, item):
    if item["source"] == "blood":
        return (path / "main.blood").is_file()
    if item["source"] == "gopls":
        return os.access(path / "gopls", os.X_OK)
    return os.access(path / "bin/node", os.X_OK) and all(
        lang in NODE_SERVERS and (path / "node_modules/.bin" / NODE_SERVERS[lang]).is_file()
        for lang in item["languages"])


def needs_update(path, item):
    old = version(path)
    return newer(item["version"], old) or (old == item["version"] and not healthy(path, item))


async def browse(job):
    for name, item in catalog().items():
        path = current(name)
        old = version(path)
        new = item["version"]
        status = f"Installed {old}" if old else f"Install {new}"
        if old and newer(new, old):
            status = f"Update {old} > {new}"
        elif old and not healthy(path, item):
            status = f"Repair {old}"
        source = item["source"]
        detail = "Blood command" if source == "blood" else "Language server"
        hint = f"{name}  /  {detail}  /  {source}"
        job.emit(item["title"], "package", int(bool(old)) + 2*int(source == "blood"), name, status + "\n" + hint)


def newer(new, old):
    return tuple(map(int, new.split("."))) > tuple(map(int, old.split(".")))


@contextmanager
def exclusive():
    root = data()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "updates.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another installation is running") from None
        yield


def activate(link, target):
    # Rename in the same directory only after the replacement works.
    with tempfile.TemporaryDirectory(dir=link.parent, ignore_cleanup_errors=True) as folder:
        pending = Path(folder) / "new"
        pending.symlink_to(target)
        pending.replace(link)


@asynccontextmanager
async def process(job, args, **kwargs):
    proc = await job.start(args, **kwargs)
    try:
        yield proc
    except BaseException:
        # Stop the entire build before the staging directory is cleaned up.
        with suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        await proc.communicate()
        job.proc = None
        raise


async def run(job, args, cwd, *, env=None):
    async with process(job, args, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
                       stderr=asyncio.subprocess.STDOUT) as proc:
        last = b""
        while chunk := await proc.stdout.read(4096):
            last = (last + chunk)[-1024:]
        await proc.wait()
    if proc.returncode:
        tail = last.decode(errors="replace").strip().splitlines()
        raise ValueError(f"{Path(args[0]).name} failed / " + (tail[-1][:140] if tail else "check dependencies"))
    return last.decode(errors="replace").strip()


async def install(job, root, name, item):
    folder = package(name)
    folder.mkdir(parents=True, exist_ok=True)
    release, source = item["version"], item["source"]
    job.emit(f"Installing {name} {release}")
    stage = Path(tempfile.mkdtemp(prefix=release+"-", dir=folder))
    try:
        if source == "blood":
            shutil.copyfile(root / f"extensions/{name}.blood", stage / "main.blood")
            probe = dict(command=name, revision=1, cursor=0, text="", capabilities=["message", "propose"])
            args = [str(root / ".blood/bin/blood"), "run", str(stage / "main.blood")]
            async with process(job, args, cwd=stage) as proc:
                out, _ = await proc.communicate(json.dumps(probe).encode()+b"\n")
            if proc.returncode or json.loads(out).get("revision") != 1:
                raise ValueError(f"Could not start {name} with Blood")
        elif source == "gopls":
            await run(job, ["go", "install", "golang.org/x/tools/gopls@v"+release], stage,
                      env=dict(os.environ, GOBIN=str(stage), GOWORK="off"))
            await run(job, [str(stage / "gopls"), "version"], stage)
        else:
            node = shutil.which("node")
            if not node or int((await run(job, [node, "--version"], stage)).lstrip("v").split(".")[0]) < 22:
                raise ValueError("Install Node.js 22+ and npm first")
            await run(job, ["npm", "install", "--prefix", str(stage), "--ignore-scripts", "--no-audit",
                            "--no-fund", "--save-exact", source+"@"+release, *item.get("extra", [])], stage)
            (stage / "bin").mkdir()
            (stage / "bin/node").symlink_to(Path(node).resolve())
        if not healthy(stage, item):
            raise ValueError(f"Incomplete installation of {name}")
        activate(folder / "current", stage.name)
    except BaseException:
        await asyncio.to_thread(shutil.rmtree, stage, ignore_errors=True)
        raise
    job.emit("", "library_changed")
    job.emit(f"Installed {name} {release} / " + (f":extension {name}" if source == "blood" else ":symbols or :lsp"))


async def update_extensions(job, root=ROOT):
    updates = []
    for name, item in catalog(root).items():
        path = current(name)
        if path and needs_update(path, item):
            updates.append((name, item))
    if not updates:
        job.emit("Managed extensions up to date")
    failed = []
    for name, item in updates:
        try:
            await install(job, root, name, item)
        except (ValueError, OSError) as error:
            job.emit(f"! {name} / {error}")
            failed.append(name)
    if failed:
        raise ValueError("Could not update " + ", ".join(failed))


async def manage(job):
    op = job.req["op"]
    name = job.req["arg"].strip()
    if op == ":update" and name == "extensions":
        if await job.ask("Update all managed extensions from the bundled catalog?"):
            with exclusive():
                await update_extensions(job)
        return
    items = catalog()
    if name not in items:
        raise ValueError("Choose a package with :library")
    item = items[name]
    old = current(name)
    if op != ":install" and not old:
        raise ValueError(f"Use :install {name} first")
    if op != ":uninstall" and old and not needs_update(old, item):
        job.emit(f"{name} {version(old)} already installed")
        return
    action = "Remove" if op == ":uninstall" else "Update" if old else "Install"
    source = item["source"]
    origin = "bundled Blood" if source == "blood" else "Go modules" if source == "gopls" else "npm"
    label = version(old) if op == ":uninstall" else item["version"]
    if not await job.ask(f"{action} {name} {label} ({origin})?"):
        job.emit("No changes")
        return
    with exclusive():
        if current(name) != old:
            raise ValueError("Installation changed / reopen :library")
        if op == ":uninstall":
            (package(name) / "current").unlink()
            job.emit("", "library_changed")
            job.emit(f"Removed {name} / files cached")
        else:
            await install(job, ROOT, name, item)
