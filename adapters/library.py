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

import standalone

ROOT = Path(__file__).resolve().parents[1]
GOPLS = "golang.org/x/tools/gopls"


NODE_SERVERS = {
    "typescript": "typescript-language-server", "typescriptreact": "typescript-language-server",
    "javascript": "typescript-language-server", "javascriptreact": "typescript-language-server",
    "python": "pyright-langserver", "shellscript": "bash-language-server",
    "html": "vscode-html-language-server", "css": "vscode-css-language-server",
    "scss": "vscode-css-language-server", "less": "vscode-css-language-server",
    "json": "vscode-json-language-server", "jsonc": "vscode-json-language-server",
    "yaml": "yaml-language-server", "vue": "vue-language-server", "svelte": "svelteserver",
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
    if item["source"] == "expert":
        return os.access(path / "expert", os.X_OK)
    if item["source"] == "kotlin-lsp":
        server = path / "kotlin-server"
        return os.access(server / "bin/intellij-server", os.X_OK) and any(
            os.access(server / runtime, os.X_OK) for runtime in ("jbr/bin/java", "jbr/Contents/Home/bin/java"))
    if item["source"] == "ruby-lsp":
        return os.access(path / "bin/ruby-lsp", os.X_OK)
    if item["source"] == "@vue/language-server":
        if not all((path / "node_modules" / file).is_file() for file in
                   ("typescript/lib/tsserver.js", "@vue/typescript-plugin/package.json")):
            return False
    return os.access(path / "bin/node", os.X_OK) and all(
        lang in NODE_SERVERS and (path / "node_modules/.bin" / NODE_SERVERS[lang]).is_file()
        for lang in item["languages"])


def desired_version(path, item):
    # A user-approved Go proxy fallback can be newer than the bundled pin.
    old = version(path)
    if old and item["source"] == "gopls" and newer(old, item["version"]):
        return old
    return item["version"]


def needs_update(path, item):
    old = version(path)
    release = desired_version(path, item)
    return newer(release, old) or (old == release and not healthy(path, item))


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
    folder = tempfile.mkdtemp(dir=link.parent)
    try:
        pending = Path(folder) / "new"
        pending.symlink_to(target)
        pending.replace(link)
    finally:
        # After the swap, raising here would discard the now-active release.
        shutil.rmtree(folder, ignore_errors=True)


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


class CommandError(ValueError):
    def __init__(self, command, output):
        self.tail = output.decode(errors="replace").strip()
        reason = self.tail.splitlines()[-1][:140] if self.tail else "check dependencies"
        super().__init__(f"{Path(command).name} failed / {reason}")


async def run(job, args, cwd, *, env=None):
    async with process(job, args, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
                       stderr=asyncio.subprocess.STDOUT) as proc:
        last = b""
        while chunk := await proc.stdout.read(4096):
            last = (last + chunk)[-1024:]
        await proc.wait()
    if proc.returncode:
        raise CommandError(args[0], last)
    return last.decode(errors="replace").strip()


async def gopls_release(job, folder, release):
    # A proxy can serve x/tools at this tag but lack the nested gopls module.
    # Resolve the module itself so Go can try the remaining configured sources.
    env = dict(os.environ, GOWORK="off")
    try:
        await run(job, ["go", "mod", "download", f"{GOPLS}@v{release}"], folder, env=env)
        return release
    except CommandError as error:
        detail = error.tail.lower()
        missing = ("404 not found", "410 gone", "unknown revision", "no such file or directory", "not found:")
        if "verifying" in detail or "checksum" in detail or not any(reason in detail for reason in missing):
            raise

    hint = f"gopls v{release} unavailable / check go env GOPROXY or install gopls on PATH"
    try:
        tag = await run(job, ["go", "list", "-m", "-f", "{{.Version}}", GOPLS+"@latest"], folder, env=env)
    except ValueError:
        raise ValueError(hint) from None
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag) or tag == "v"+release:
        raise ValueError(hint)
    active = current("go")
    old = version(active)
    if old and not newer(tag[1:], old):
        if os.access(active / "gopls", os.X_OK):
            job.emit(f"Keeping gopls v{old} / no newer release available from your Go source")
            return None
        if old != tag[1:]:
            raise ValueError(hint)
    if not await job.ask(f"gopls v{release} unavailable. Install {tag} from your Go source instead?"):
        job.emit("Go installation declined / no changes")
        return None
    await run(job, ["go", "mod", "download", GOPLS+"@"+tag], folder, env=env)
    return tag[1:]


async def install(job, root, name, item):
    folder = package(name)
    folder.mkdir(parents=True, exist_ok=True)
    release, source = desired_version(current(name), item), item["source"]
    if source == "gopls":
        job.emit(f"Resolving gopls v{release}")
        release = await gopls_release(job, folder, release)
        if not release:
            return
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
            await run(job, ["go", "install", f"{GOPLS}@v{release}"], stage,
                      env=dict(os.environ, GOBIN=str(stage), GOWORK="off"))
            reported = await run(job, [str(stage / "gopls"), "version"], stage)
            if reported.splitlines()[:1] != [f"{GOPLS} v{release}"]:
                raise ValueError("Unexpected gopls version / previous installation kept")
        elif source in ("expert", "kotlin-lsp"):
            await standalone.install_binary(job, stage, item, run)
        elif source == "ruby-lsp":
            await run(job, ["gem", "install", "ruby-lsp", "--version", release, "--no-document",
                            "--install-dir", str(stage), "--bindir", str(stage / "bin")], stage)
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
    name = next((key for key, item in items.items() if name in item.get("aliases", ())), name)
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
    origin = {"blood": "bundled Blood", "gopls": "Go modules", "ruby-lsp": "RubyGems",
              "expert": "Expert on GitHub", "kotlin-lsp": "JetBrains"}.get(source, "npm")
    if item.get("aliases"):
        origin += " / " + item["title"]
    label = version(old) if op == ":uninstall" else desired_version(old, item)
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
