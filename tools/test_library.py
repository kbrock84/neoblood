"""Exercise the same installation paths without network or real user settings."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import library
import standalone
import language
from main import argv


for name in [".zshrc", ".bashrc", ".basic", ".profile", ".envrc", ".env.local", "script.zsh"]:
    assert language.language_for(Path("home") / name) == "shellscript"
assert language.language_for(Path(".gitconfig")) != "blood"
assert language.language_for(Path(".babelrc")) == "json"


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

    # An approved proxy fallback may be ahead of the bundled pin. Repair
    # exactly that release for both individual and bulk updates.
    alt = "v0.25.0"
    newer = active.parent / "0.25.0-previous"
    library.activate(active.parent / "current", newer.name)
    with patch.dict(os.environ, GOPROXY="https://proxy.invalid"), patch.object(library, "run", execute):
        for name in ("go", "extensions"):
            commands.clear()
            job = Probe(":update", name)
            job.ask = AsyncMock(return_value=True)
            await library.manage(job)
            if name == "go":
                assert alt[1:] in job.ask.await_args.args[0]
            assert commands[0][-1] == module + "@" + alt
            current = library.current("go")
            assert library.version(current) == alt[1:] and not library.needs_update(current, library.catalog()["go"])
            (current / "gopls").unlink()


async def language_packs():
    items = library.catalog()
    for ext, lang in {"rb": "ruby", "gemspec": "ruby", "exs": "elixir", "heex": "heex",
                      "kts": "kotlin", "vue": "vue", "svelte": "svelte"}.items():
        assert language.LANGUAGE[ext] == lang
    for name in ("kotlin", "elixir"):
        item = items[name]
        for os_name, arch in (("darwin", "arm64"), ("linux", "x86_64")):
            url, digest = standalone.artifact(item, os_name, arch)
            assert item["version"] in url and len(bytes.fromhex(digest)) == 32
        if name == "kotlin":
            assert url.endswith(".tar.gz")
            assert standalone.artifact(item, "darwin", "arm64")[0].endswith("-aarch64.sit")

    async def fake_run(job, args, cwd):
        if args[0] == "curl":
            (cwd / "download").write_bytes(b"not the signed-off artifact")
        elif args[0] == "gem":
            assert args[1:3] == ["install", "ruby-lsp"] and args[-1] == str(cwd / "bin")
            (cwd / "bin").mkdir()
            (cwd / "bin/ruby-lsp").touch(mode=0o755)
        else:
            raise AssertionError(args)

    with patch.object(library, "run", fake_run):
        # Failing to remove the link staging directory must never invalidate
        # a successful swap, including on the macOS system Python.
        with patch("os.rmdir", side_effect=OSError("busy")) as cleanup:
            await library.manage(Probe(":install", "ruby"))
            cleanup.assert_called()
        active = library.current("ruby")
        assert (active / "bin/ruby-lsp").is_file()
        args = language.preset("ruby")
        assert args[-1] == str(active / "bin/ruby-lsp") and f"GEM_PATH={active}:" in args[1]
        old = library.package("elixir") / "0.0.1-test"
        old.mkdir(parents=True)
        library.activate(old.parent / "current", old.name)
        try:
            await library.manage(Probe(":update", "elixir"))
        except ValueError as error:
            assert "checksum" in str(error)
        else:
            raise AssertionError("corrupt binary accepted")
        assert library.current("elixir") == old and language.preset("heex")[0] == str(old / "expert")
    with patch.object(library, "install", AsyncMock()) as install:
        await library.manage(Probe(":install", "css"))
        assert install.await_args.args[2:] == ("json", items["json"])
    for name, files in {"json": [], "vue": ["typescript/lib/tsserver.js", "@vue/typescript-plugin/package.json"],
                        "svelte": []}.items():
        stage = library.package(name) / "0.0.1-test"
        (stage / "bin").mkdir(parents=True)
        (stage / "bin/node").touch(mode=0o755)
        library.activate(stage.parent / "current", stage.name)
        for lang in items[name]["languages"]:
            server = stage / "node_modules/.bin" / library.NODE_SERVERS[lang]
            server.parent.mkdir(parents=True, exist_ok=True)
            server.touch()
            assert language.preset(lang)[1:] == [str(server), "--stdio"]
        for file in files:
            assert not library.healthy(stage, items[name])
            path = stage / "node_modules" / file
            path.parent.mkdir(parents=True)
            path.touch()
        assert library.healthy(stage, items[name])
    job = Probe(":uninstall", "scss")
    job.ask = AsyncMock(return_value=False)
    await library.manage(job)
    assert "JSON" in job.ask.await_args.args[0] and "CSS" in job.ask.await_args.args[0]
    assert library.current("json") == library.server("css")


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
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
        asyncio.run(language_packs())
    print("Library overrides, isolation, repair, language packs, failed updates and locks passed.")
