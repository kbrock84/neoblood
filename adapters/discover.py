"""Project discovery is opt-in, cancellable and never sends file content to agents."""
import asyncio
import heapq
from pathlib import Path
import sys


def score(query, path):
    name = path.casefold()
    # Prefer a matching basename, then a contiguous hit, then a subsequence.
    if not query:
        return (0, len(name), name)
    leaf = name.rsplit("/", 1)[-1]
    if leaf.startswith(query):
        return (0, len(name), name)
    if query in name:
        return (1, len(name), name)
    pos = -1
    for char in query:
        pos = name.find(char, pos + 1)
        if pos < 0:
            return None
    return (2, pos, name)


def valid(path):
    return (path and path.isprintable() and len(path.encode()) <= 512
            and not path.startswith("/") and ".." not in path.split("/"))


async def discover(job):
    # Debounce inside the worker. Retracted requests never spawn a process.
    await asyncio.sleep(.065)
    grep = job.req["op"] == ":grep"
    workflows = job.req["op"] == ":braki"
    term = job.req["arg"]
    if grep and not term:
        return
    args = ["rg", "--no-config", "--no-require-git", "--color=never", "--null", "--hidden",
            "--glob=!.git", "--glob=!node_modules", "--glob=!.blood", "--glob=!.cache", "--glob=!.venv",
            "--glob=!.neoblood-recovery"]
    if workflows:
        args += ["--type-add=brakigraph:*.braki", "--type=brakigraph"]
    if grep:
        args += ["--fixed-strings", "--no-heading", "--with-filename", "--line-number",
                 "--max-columns=500", "--max-filesize=1M", "--smart-case", "--", term, "."]
    else:
        args += ["--files", "."]
    fallback = False
    try:
        proc = await job.start(args)
    except FileNotFoundError:
        fallback = True
        proc = await job.start([sys.executable, "-I", str(Path(__file__).with_name("scan.py")),
                                term if grep else "", ".braki" if workflows else ""])
    count = 0
    hits = []
    query = term.casefold()
    limited = False
    truncated = False
    while True:
        try:
            raw = await proc.stdout.readuntil(b"\0")
        except asyncio.IncompleteReadError:
            break
        path = raw[:-1].removeprefix(b"./").decode("utf-8", "surrogateescape")
        line = await proc.stdout.readline() if grep else b""
        count += 1
        if count > 50000:
            truncated = True
            break
        if count % 128 == 0:
            await asyncio.sleep(0)
        if not valid(path) or (workflows and not path.endswith(".braki")):
            continue
        if grep:
            number, sep, text = line.partition(b":")
            if not sep or not number.isdigit():
                continue
            job.emit(text.decode(errors="replace").strip()[:240], "hit", int(number), path)
            if count >= 120:
                limited = True
                break
        else:
            rank = score(query, path)
            if workflows and rank is not None and not query:
                rank = (not path.startswith("workflows/"), *rank)
            if rank is not None:
                hits.append((rank, path))
                if len(hits) >= 512:
                    hits = heapq.nsmallest(121, hits)
    if not limited and not truncated:
        code = await proc.wait()
        if fallback and code == 3:
            job.emit("Skipped a directory / unreadable ignore file")
        elif fallback and code == 4:
            truncated = True
        elif code != 0 and (fallback or code != 1):
            raise ValueError("Cannot search this directory")
    if not grep:
        for _, path in heapq.nsmallest(120, hits):
            job.emit("", "hit", 0, path)
    if truncated:
        job.emit("50,000 paths scanned / open a smaller folder")
    elif limited or len(hits) > 120:
        job.emit("Results limited / refine query")
