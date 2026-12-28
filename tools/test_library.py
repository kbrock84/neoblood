"""Exercise the same installation paths without network or real user settings."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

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
    print("Library overrides, isolation, repair, failed updates and locks passed.")
