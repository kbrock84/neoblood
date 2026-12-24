"""Exercise the real language tools on disposable documents through the adapter."""
import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from main import Job, argv
from language import check


class Probe(Job):
    def __init__(self, path, source, op):
        super().__init__(dict(path=path, source=source, op=op, rev=1, at=0), None)
        self.argv = lambda group, name, default, fallback_key: default
        self.lines = []

    def emit(self, text, *args):
        self.lines.append(str(text))


async def test(ext, source, op=":symbols", expected="pulse"):
    path = "demo." + ext
    Path(path).write_text(source)
    job = Probe(path, source, op)
    try:
        await asyncio.wait_for(check(job), 22)
        print(ext, job.lines[:4], flush=True)
        return any(expected.lower() in s.lower() for s in job.lines[1:])
    except Exception as exc:
        print(ext, repr(exc), flush=True)
        return False
    finally:
        if job.proc:
            if job.proc.returncode is None:
                job.proc.kill()
            await job.proc.wait()


async def run():
    samples = dict(c="int pulse(void) {return 1;}", cpp="class Pulse {};",
                   md="# Pulse\n", py="def pulse(): pass", ts="const pulse = 1;",
                   js="function pulse() {}", sh="pulse() { echo ok; }\n",
                   json='{"pulse": true}', yaml="pulse: true\n",
                   html="<main id='pulse'></main>", css=".pulse { color: black; }")
    results = [await test(ext, source) for ext, source in samples.items()]
    results.append(await test("c", "int x = missing;", ":lsp", "missing"))
    assert all(results)


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        os.chdir(d)
        home = os.environ["HOME"]
        os.environ["HOME"] = d
        config = Path(".config/neoblood/tools.json")
        config.parent.mkdir(parents=True)
        config.write_text('{"servers":{"md":["legacy"]}}')
        assert argv("servers", "markdown", ["bundled"], "md") == ["legacy"]
        os.environ["HOME"] = home
        asyncio.run(run())
