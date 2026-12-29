"""Read-only github.com transport. Translate host identity and anchors at this boundary."""
import json
import os
import re


async def read(job, *args):
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_HOST="github.com", GH_PAGER="cat")
    proc = await job.start(["gh", *args], env=env)
    data = bytearray()
    while block := await proc.stdout.read(65536):
        data.extend(block)
        if len(data) > 32 << 20:
            raise ValueError("GitHub response over 32 MiB / narrow the review")
    result = await proc.wait()
    job.proc = None
    if result:
        raise ValueError("GitHub read failed / check PR, repository and gh auth status")
    return json.loads(data)


async def pages(job, path):
    result = await read(job, "api", "--method", "GET", "--paginate", "--slurp", path + "?per_page=100")
    return [row for page in result for row in page]


def author(row):
    return (row.get("user") or {}).get("login") or "deleted user"


async def resolve(job, query):
    match = re.fullmatch(r"(?:(?:https://github\.com/)?([\w.-]+/[\w.-]+)(?:/pull/|#))?#?([1-9]\d{0,11})/?", query, re.ASCII)
    if not match and query != "list":
        raise ValueError("Use :pr NUMBER, OWNER/REPO#NUMBER or a GitHub PR URL")
    repo = match[1] if match else ""
    if not repo:
        repo = (await read(job, "repo", "view", "--json", "nameWithOwner"))["nameWithOwner"]
    if not re.fullmatch(r"[A-Za-z0-9_-][\w.-]*/[\w.-]+", repo, re.ASCII) or repo.split("/")[1] in (".", ".."):
        raise ValueError("Invalid repository name")
    return repo.lower(), (match[2] if match else "")


async def listing(job, repo):
    rows = await pages(job, f"repos/{repo}/pulls")
    return [dict(title=pr["title"], detail=f'#{pr["number"]}   @{author(pr)}',
                 key=f'{repo}#{pr["number"]}', body=pr.get("body") or "No description")
            for pr in rows]


def comment(row, kind):
    inline = kind == "inline"
    outdated = inline and row.get("line") is None and row.get("subject_type") != "file"
    label = kind if kind != "review" else row["state"].lower()
    if row.get("in_reply_to_id"):
        label = "reply"
    return dict(key=f'{kind}-{row["id"]}', title=f"@{author(row)}  /  {label}",
                body=row.get("body") or "", path=row.get("path") or "",
                side=row.get("side") or "RIGHT", line=row.get("line") or row.get("original_line") or 0,
                outdated=outdated, when=row.get("submitted_at") or row.get("created_at") or "",
                previous=(row.get("diff_hunk") or "")[-16000:] if outdated else "")


async def load(job, repo, number):
    path = f"repos/{repo}/pulls/{number}"
    pr = await read(job, "api", path)
    files = await pages(job, path + "/files")
    if len(files) != pr["changed_files"]:
        raise ValueError("Incomplete file list / GitHub serves at most 3000 files")
    comments = []
    for kind, endpoint in (("discussion", f"repos/{repo}/issues/{number}/comments"),
                           ("review", path + "/reviews"), ("inline", path + "/comments")):
        for row in await pages(job, endpoint):
            if kind == "review" and not row.get("body") and row["state"] == "COMMENTED":
                continue  # Empty container for inline notes, not another message.
            comments.append(comment(row, kind))
    end = await read(job, "api", path)
    if any(pr[k]["sha"] != end[k]["sha"] for k in ("head", "base")):
        raise ValueError("PR changed while reading / refresh")
    return dict(key=f"{repo}#{number}", title=pr["title"], head=pr["head"]["sha"],
                files=[dict(path=f["filename"], patch=f.get("patch") or "", status=f["status"],
                            added=f["additions"], removed=f["deletions"]) for f in files],
                comments=sorted(comments, key=lambda c: c["when"]))
