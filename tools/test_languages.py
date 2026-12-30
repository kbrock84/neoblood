"""Exercise the real language tools on disposable documents through the adapter."""
import asyncio
import json
import os
import signal
from pathlib import Path
from tempfile import TemporaryDirectory

EDITOR = Path(__file__).resolve().parents[1] / "neoblood"


async def request(path, source, op, home, at=0):
    env = dict(os.environ, HOME=str(home))
    proc = await asyncio.create_subprocess_exec(
        EDITOR, "--adapter-job", env=env, start_new_session=True,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=1 << 20)
    try:
        frame = dict(id=1, op=op, path=path, source=source, arg="", rev=1, at=at)
        proc.stdin.write(json.dumps(frame).encode() + b"\n")
        await proc.stdin.drain()
        replies = [json.loads(line) async for line in proc.stdout]
        code = await proc.wait()
        assert code == 0 and replies[-1]["tag"] == "done", replies
        return [r["text"] for r in replies[:-1]]
    finally:
        proc.stdin.close()
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.wait()


async def test(ext, source, op=":symbols", expected="pulse"):
    path = "demo." + ext
    Path(path).write_text(source)
    with TemporaryDirectory() as home:
        # Use the demo tools and ignore the user's server overrides.
        base = Path(".local/share/neoblood/languages-v1")
        (home / base).parent.mkdir(parents=True)
        (home / base).symlink_to(Path.home() / base)
        lines = await asyncio.wait_for(request(path, source, op, home), 25)
        print(ext, lines[:4], flush=True)
        return any(expected.lower() in s.lower() for s in lines[1:])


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
        asyncio.run(run())
