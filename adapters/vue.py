"""Forward Vue Language Tools requests to its matching TypeScript plugin."""
import asyncio
from contextlib import asynccontextmanager, suppress
import json


@asynccontextmanager
async def typescript(node, package, path, source, read_frame):
    modules = package / "node_modules"
    process = await asyncio.create_subprocess_exec(
        node, str(modules / "typescript/lib/tsserver.js"), "--disableAutomaticTypingAcquisition",
        "--globalPlugins", "@vue/typescript-plugin", "--pluginProbeLocations", str(package),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    sequence = 0

    async def request(command, args):
        nonlocal sequence
        sequence += 1
        packet = dict(seq=sequence, type="request", command=command, arguments=args)
        process.stdin.write(json.dumps(packet).encode() + b"\n")
        await process.stdin.drain()
        while True:
            msg = await read_frame(process.stdout)
            if msg.get("type") == "response" and msg.get("request_seq") == sequence:
                return msg.get("body")

    try:
        await request("configure", {"extraFileExtensions": [
            {"extension": ".vue", "isMixedContent": True, "scriptKind": 7}]})
        await request("open", {"file": path.as_posix(), "fileContent": source, "scriptKindName": "Deferred"})
        yield request
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
        await process.communicate()
