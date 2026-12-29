"""Exercise the same installation paths without network or real user settings."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import library
import language
from main import argv


class Probe:
    def __init__(self, op, arg):
        self.req = dict(op=op, arg=arg)
        self.events = []

    async def ask(self, msg):
        return True

    def emit(self, *args):
        self.events.append(args)


async def go_installer():
    module = "golang.org/x/tools/gopls"
    pinned = "v" + library.catalog()["go"]["version"]
    alt = "v0.23.0"
    missing = library.CommandError("go", b"reading " + b"x" * 150 + b": 404 Not Found")
    commands = []

    async def execute(job, args, cwd, *, env=None):
        commands.append(args)
        if args[0] == "go":
            assert env["GOWORK"] == "off" and env["GOPROXY"] == "https://proxy.invalid"
        if args[1] == "mod":
            if args[-1] == module + "@" + pinned:
                raise missing
            assert args == ["go", "mod", "download", module + "@" + alt]
        elif args[1] == "list":
            assert args[-1] == module + "@latest" and "-m" in args
            return alt
        elif args[1] == "install":
            assert args == ["go", "install", module + "@" + alt]
            assert env["GOBIN"] == str(cwd)
            (cwd / "gopls").touch(mode=0o755)
        else:
            assert args == [str(cwd / "gopls"), "version"]
            return f"{module} {alt}"

    with patch.dict(os.environ, GOPROXY="https://proxy.invalid"), patch.object(library, "run", execute):
        job = Probe(":install", "go")
        job.ask = AsyncMock(side_effect=[True, False])
        await library.manage(job)
        assert alt in job.ask.await_args.args[0] and len(commands) == 2
        assert library.current("go") is None
        job.ask = AsyncMock(side_effect=[True, True])
        await library.manage(job)
        active = library.current("go")
        assert library.version(active) == alt[1:]
        assert language.preset("go") == [str(active / "gopls")]
        job = Probe(":update", "go")
        job.ask = AsyncMock(side_effect=[True])
        await library.manage(job)
        assert "Keeping gopls" in job.events[-1][0] and library.current("go") == active

    for failure in (library.CommandError("go", b"verifying module checksum: 404 Not Found"), library.CommandError("go", b"403 Forbidden")):
        with patch.object(library, "run", side_effect=failure) as run:
            try:
                await library.manage(Probe(":update", "go"))
            except library.CommandError as error:
                assert error is failure
            else:
                raise AssertionError("unexpected fallback")
            assert run.await_count == 1

    with patch.object(library, "run", side_effect=["", "", f"{module} {alt}"]) as run:
        try:
            await library.manage(Probe(":update", "go"))
        except ValueError as error:
            assert "Unexpected gopls version" in str(error)
        else:
            raise AssertionError("wrong gopls activated")
        assert run.await_args_list[0].args[1] == ["go", "mod", "download", module + "@" + pinned]
        assert run.await_args_list[1].args[1] == ["go", "install", module + "@" + pinned]
    assert library.current("go") == active


async def check():
    # Existing command-line presets still work in an older installation.
    with patch.object(library, "catalog", side_effect=FileNotFoundError):
        assert library.server("typescript") is None
    for name in ("../other", "/tmp", "foo bar", "node@latest"):
        try:
            await library.manage(Probe(":install", name))
        except ValueError:
            continue
        raise AssertionError(name)
    with library.exclusive():
        try:
            with library.exclusive():
                raise AssertionError("duplicate manager")
        except ValueError:
            pass

    def fake(name, version):
        stage = library.package(name) / (version + "-cache")
        stage.mkdir(parents=True)
        library.activate(stage.parent / "current", stage.name)
        return stage

    ts = fake("typescript", library.catalog()["typescript"]["version"])
    assert library.needs_update(ts, library.catalog()["typescript"])
    for ext in ("ts", "js", "jsx", "tsx"):
        assert library.server(language.LANGUAGE[ext]) == ts
    cfg = Path.home() / ".config/neoblood/tools.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text('{"servers":{"go":["my-gopls"]}}')
    old = fake("go", "0.0.1")
    assert argv("servers", "go", language.preset("go")) == ["my-gopls"]

    # A failed replacement leaves the previous version selected and does
    # not prevent unrelated upgrades from being tried.
    attempted = []

    async def replace(job, root, name, item):
        attempted.append(name)
        if name == "go":
            raise OSError("missing go")

    with patch.object(library, "install", replace):
        try:
            await library.manage(Probe(":update", "extensions"))
        except ValueError as error:
            assert "go" in str(error)
        else:
            raise AssertionError("failure was not reported")
    assert attempted == ["go", "typescript"] and library.current("go") == old

    with patch.object(library, "run", side_effect=OSError("failed build")):
        try:
            await library.manage(Probe(":update", "go"))
        except OSError:
            pass
        else:
            raise AssertionError("accepted failed build")
    assert library.current("go") == old
    assert sorted(p.name for p in old.parent.iterdir()) == [old.name, "current"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
        asyncio.run(check())
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
        asyncio.run(go_installer())
    print("Library overrides, isolation, repair, failed updates, Go resolution and locks passed.")
