"""One review snapshot per workspace worker. Remote operations are reads only."""
import asyncio
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import uuid

import change_graph
import github_review as host
from review import parse_diff


active = None


def clean(text):
    return "".join(c if c.isprintable() or c == "\n" else " " for c in text)


def digest(note):
    return hashlib.sha256(json.dumps(note, sort_keys=True).encode()).hexdigest()


def local(pr, op, req):
    directory = Path.home() / ".local/share/neoblood/reviews"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError("Use a private ~/.local/share/neoblood/reviews directory")
    key = pr["key"]
    with closing(sqlite3.connect(directory / "notes.db", timeout=1)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS hidden (pr, id, PRIMARY KEY(pr,id))")
        db.execute("CREATE TABLE IF NOT EXISTS drafts (pr, head, note)")
        if op == "toggle":
            target = next((c for c in pr["comments"] if c["key"] == req["body"]), None)
            if not target:
                raise ValueError("Comment changed / refresh")
            item = (key, digest(target))
            if not db.execute("DELETE FROM hidden WHERE pr=? AND id=?", item).rowcount:
                db.execute("INSERT INTO hidden VALUES (?,?)", item)
        elif op == "note":
            text = req["body"].strip()
            if not text or len(text.encode()) > 4096:
                raise ValueError("Write a local note up to 4 KiB")
            note = dict(key=uuid.uuid4().hex, title="You  /  local draft", body=text,
                        path=req["path"], side=req["side"], line=req["line"])
            db.execute("INSERT INTO drafts VALUES (?,?,?)", (key, pr["head"], json.dumps(note)))
        hidden = {r[0] for r in db.execute("SELECT id FROM hidden WHERE pr=?", (key,))}
        drafts = [json.loads(r[0]) for r in db.execute(
            "SELECT note FROM drafts WHERE pr=? AND head=? ORDER BY rowid", (key, pr["head"]))]
    return hidden, drafts


def entry(kind, *, title, key, detail="", body="", path="", line=0, side="RIGHT", links=(),
          added=0, removed=0, outdated=False, **unused):
    return json.dumps(dict(kind=kind, title=clean(title).replace("\n", " "), key=key,
                           detail=clean(detail), body=clean(body), path=clean(path), line=line,
                           side=side, links=links, added=added, removed=removed, outdated=outdated),
                      ensure_ascii=False)


def areas(files):
    groups = {}
    for f in files:
        groups.setdefault(f["path"].rpartition("/")[0] or ".", []).append(f)
    for path, members in groups.items():
        members.sort(key=lambda f: f["added"] + f["removed"], reverse=True)
        outgoing = sorted({hop["path"].rpartition("/")[0] or "." for f in members
                           for hop in f["links"] if hop["label"].startswith("uses ")} - {path})
        lines = ["Possible dependencies  →  " + ", ".join(outgoing[:32])] if outgoing else []
        # Bound the graph window per card. Every file stays available under Map.
        for start in range(0, len(members), 64):
            part = members[start:start+64]
            links = [change_graph.hop(f, 0, "RIGHT", f'+{f["added"]} -{f["removed"]}') for f in part]
            body = lines + [f'+{f["added"]} -{f["removed"]}   {f["path"]}' for f in part]
            yield entry("Areas", key=path, title="Repository root" if path=="." else path, detail=f"{start+1}–{start+len(part)} of {len(members)} files",
                        added=sum(f["added"] for f in members), removed=sum(f["removed"] for f in members),
                        body="\n".join(body), links=links)


def rows(pr, hidden, drafts):
    yield from areas(pr["files"])
    for f in pr["files"]:
        path = f["path"]
        names = "\n".join(f["symbols"][:40])
        if f["links"]:
            names = f'{len(f["links"])} possible links\n' + names
        if f["patch"]:
            sample = "\n".join(line[:180] for line in f["patch"][:4000].splitlines()[:12])
            names = (names + "\n\n" + sample).lstrip()
        else:
            names = "Patch unavailable / binary or omitted"
        yield entry("Map", key=path, path=path, title=path.split("/")[-1], body=names,
                    detail=f["status"], links=f["links"][:128], added=f["added"], removed=f["removed"])
    for c in pr["comments"]:
        kind = "Hidden" if digest(c) in hidden else "Inbox"
        previous = ("\n\nOriginal hunk\n" + c["previous"]) if c["previous"] else ""
        yield entry(kind, detail=c["when"][:10], **(c | {"body": c["body"] + previous}))
    for c in drafts:
        yield entry("Drafts", **c)
    for c in pr.get("tour", []):
        yield entry("Tour", **c)


async def publish(job, title, key, head, status, items):
    job.emit(title, "pr_begin", before=key, after=head)
    for item in items:
        job.emit("", "pr_item", before=item)
        if job.writer.transport.get_write_buffer_size() > 131072:
            await job.writer.drain()
    job.emit(status, "pr_end")


def patch(job, pr, req):
    f = next((f for f in pr["files"] if f["path"] == req["path"]), None)
    if not f or not f["patch"]:
        raise ValueError("No patch at this location")
    lines = parse_diff(clean(f["patch"]))
    data = json.dumps(lines, ensure_ascii=False)
    if len(data.encode()) > 360000:
        raise ValueError("Patch exceeds the local diff viewer limit")
    if req["line"] and not any(r["kind"] != "hunk" and
            r["a" if req["side"] == "LEFT" else "b"] == req["line"] for r in lines):
        raise ValueError("Line outside this patch / no jump performed")
    job.emit(f["path"], "pr_diff", before=data, after=req["side"], at=req["line"])


async def handle(job):
    global active
    op = job.req["arg"]
    req = json.loads(job.req["source"])
    if op == "load":
        repo, number = await host.resolve(job, req["body"])
        if not number:
            pulls = await host.listing(job, repo)
            await publish(job, repo, "list", "", "GitHub", (entry("Open", **p) for p in pulls))
            active = None
            return
        pr = await host.load(job, repo, number)
        pr["map"] = await change_graph.explain(job, pr["files"])
    else:
        pr = active
        if not pr or pr["key"] != req["ref"] or pr["head"] != req["head"]:
            raise ValueError("Review expired / refresh")
        if op == "diff":
            patch(job, pr, req)
            return
        if op == "agent":
            pr["tour"] = await change_graph.walkthrough(job, pr, req["body"])
        elif op not in ("note", "toggle"):
            raise ValueError("Unknown review action")
    hidden, drafts = await asyncio.to_thread(local, pr, op, req)
    await publish(job, pr["title"], pr["key"], pr["head"], pr["map"], rows(pr, hidden, drafts))
    active = pr
