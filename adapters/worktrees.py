"""Flat, local-first worktree discovery. Git owns worktree membership."""
import asyncio
import fcntl
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
import threading

SKIP = {".git", ".blood", ".neoblood-recovery", "node_modules", ".venv", "__pycache__", ".cache",
        "target", "vendor", ".next", ".npm", ".cargo", ".rustup", ".local", "Library"}
LIMIT = 512
SCAN_LOCK = threading.Lock()


def store():
    folder = Path.home() / ".local/share/neoblood"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "worktrees.db"
    db = sqlite3.connect(path, timeout=3)
    path.chmod(0o600)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS trees (
        path TEXT PRIMARY KEY, identity TEXT, branch TEXT, state TEXT, stamp INTEGER,
        seen INTEGER, pinned INTEGER DEFAULT 0)""")
    db.execute("""CREATE TABLE IF NOT EXISTS scans (
        base TEXT PRIMARY KEY, seen INTEGER, limited INTEGER, paths TEXT)""")
    return db


def git_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run_git(root, *args, timeout=4):
    return subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                           "-c", "core.hooksPath=/dev/null", *args], cwd=root, env=git_env(),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout)


def git(root, *args):
    try:
        result = run_git(root, *args)
        if not result.returncode:
            return result.stdout.decode(errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def identity(path):
    stat = Path(path).stat()
    return f"{stat.st_dev}:{stat.st_ino}"


def usable(path):
    return path.is_absolute() and len(os.fsencode(path)) < 4096 and str(path).isprintable()


def scan(root):
    # No symlink traversal or repo-supplied config commands during discovery.
    pending, found, visited = [root], set(), 0
    while pending and visited < 30000 and len(found) < LIMIT:
        folder = pending.pop()
        visited += 1
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.name == ".git" and not entry.is_symlink() and usable(folder):
                        found.add(folder)
                    elif entry.name not in SKIP and entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
        except OSError:
            continue
    return found, bool(pending)


def inspect(path):
    try:
        key = identity(path)
        if path.is_symlink() or not (path / ".git").exists():
            return
        result = git(path, "status", "--porcelain=v2", "--branch", "-z", "-unormal", "--no-renames",
                     "--ignore-submodules=all")
        if not result.startswith("# branch.oid "):
            return
        fields = result.rstrip("\0").split("\0")
        oid = fields[0].split()[-1]
        branch, counts, dirty, conflict = "", "", 0, 0
        stamp = int(git(path, "log", "-1", "--format=%ct").strip() or 0)
        for field in fields[1:]:
            if field.startswith("# branch.head "):
                branch = field[14:]
            elif field.startswith("# branch.ab "):
                counts = " ".join(v for v in field.split()[2:] if v not in ("+0", "-0"))
            elif field and not field.startswith("#"):
                dirty += 1
                conflict += field.startswith("u ")
                if dirty <= 128:
                    filename = field.split(" ", {"?": 1, "1": 8, "u": 10}.get(field[0], 1))[-1]
                    try:
                        stamp = max(stamp, int((path / filename).lstat().st_mtime))
                    except OSError:
                        pass
        if branch == "(detached)":
            branch = "@" + oid[:8]
        if not branch.isprintable() or identity(path) != key:
            return
        state = f"{conflict} conflict" if conflict else f"{dirty} changed" if dirty else "clean"
        return (str(path), key, branch, (state + " " + counts).strip(), stamp, int(time.time()))
    except (OSError, ValueError):
        return


def related(path):
    if not (path / ".git").exists():
        return set()
    result = git(path, "worktree", "list", "--porcelain", "-z")
    return {Path(v[9:]) for v in result.split("\0") if v.startswith("worktree ") and usable(Path(v[9:]))}


def age(stamp):
    if not stamp:
        return "new"
    elapsed = max(0, int(time.time()) - stamp)
    for scale, unit in ((86400, "d"), (3600, "h"), (60, "m")):
        if elapsed >= scale:
            return f"{elapsed//scale}{unit} ago"
    return "now"


def listing(params):
    # Cancelled picker requests may still have a scan running in a thread.
    with SCAN_LOCK:
        return _listing(params)


def _listing(params):
    base = Path(params["base"]).expanduser().resolve(strict=True)
    global_view, refresh = params["global_view"], params["refresh"]
    db = store()
    try:
        pin = params.get("pin")
        if pin:
            with db:
                db.execute("UPDATE trees SET pinned = 1-pinned WHERE path = ?", (pin,))
        cached = {Path(r["path"]): r for r in db.execute("SELECT * FROM trees ORDER BY pinned DESC,stamp DESC LIMIT 4096")}
        previous = db.execute("SELECT * FROM scans WHERE base=?", (str(base),)).fetchone()
        reuse = previous and not refresh and 0 <= time.time()-previous["seen"] < 20
        if reuse:
            found, limited = set(map(Path, json.loads(previous["paths"]))), bool(previous["limited"])
        else:
            found, limited = scan(base)
        here = Path.cwd()
        # Git also knows siblings outside the scan root. Discover them once
        # per repository, including when launched in a linked checkout.
        extras = set()
        if not reuse:
            for path in sorted(found):
                if path not in extras:
                    extras.update(related(path))
            # A linked checkout can live in a normally skipped folder.
            # Preserve exactly the membership we returned on the cold scan.
            found.update(p for p in extras if p.is_relative_to(base))
            with db:
                db.execute("INSERT OR REPLACE INTO scans VALUES (?,?,?,?)",
                           (str(base), int(time.time()), limited, json.dumps(list(map(str, found)))))
        candidates = found | extras | ({p for p in cached} if global_view else set())
        pinned = {p for p, row in cached.items() if row["pinned"]}
        selected = sorted(candidates, key=lambda p: (p != here, p not in pinned, p not in found, str(p)))
        limited |= len(selected) > LIMIT
        paths = selected[:LIMIT]
        need = [p for p in paths if refresh or p not in cached or time.time()-cached[p]["seen"] > 20]
        with ThreadPoolExecutor(max_workers=6) as pool:
            rows = [r for r in pool.map(inspect, need) if r]
        with db:
            db.executemany("""INSERT INTO trees(path,identity,branch,state,stamp,seen) VALUES(?,?,?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET identity=excluded.identity,branch=excluded.branch,
                state=excluded.state,stamp=excluded.stamp,seen=excluded.seen""", rows)
        valid = (set(paths)-set(need)) | {Path(r[0]) for r in rows}
        output = []
        for row in db.execute("SELECT * FROM trees ORDER BY pinned DESC,stamp DESC,path"):
            path = Path(row["path"])
            if path not in valid or (not global_view and not path.is_relative_to(base)):
                continue
            try:
                if not (path / ".git").exists() or identity(path) != row["identity"]:
                    continue
            except OSError:
                continue
            title = str(path.relative_to(base)) if path.is_relative_to(base) and path != base else str(path)
            output.append((title, str(path), row["branch"], row["state"], age(row["stamp"]),
                           row["identity"], bool(row["pinned"]), path == here))
        return output, limited
    finally:
        db.close()


async def browse(job):
    params = json.loads(job.req["arg"])
    rows, limited = await asyncio.to_thread(listing, params)
    for title, path, branch, state, when, key, pin, current in rows:
        job.emit(title, "tree", int(pin) + 2*int(current), path, "\n".join((branch, state, when, key)))
    if limited:
        job.emit("Scan limit reached / choose a smaller root with :worktrees PATH")


async def add(job):
    branch, _, relative = job.req["arg"].strip().partition(" ")
    if not branch or branch.startswith("-") or not relative or not relative.isprintable():
        raise ValueError("Use :worktree add BRANCH RELATIVE-PATH")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts or path.exists() or path.is_symlink():
        raise ValueError("Choose an unused path under the current workspace")
    if not path.parent.is_dir() or path.parent.resolve() != Path.cwd() / path.parent:
        raise ValueError("Choose an existing parent directory without symlinks")
    if not (Path.cwd() / ".git").exists():
        raise ValueError("Switch to a Git worktree first")
    if not await job.ask(f"Create {branch} at {relative} from HEAD?"):
        job.emit("No changes")
        return
    if path.exists() or path.is_symlink() or path.parent.resolve() != Path.cwd() / path.parent:
        raise ValueError("Destination changed since approval")
    proc = await job.start(["git", "-c", "core.hooksPath=/dev/null", "worktree", "add", "-b", branch,
                            "--", str(path.absolute()), "HEAD"], env=git_env(), stderr=subprocess.STDOUT)
    text, _ = await proc.communicate()
    if proc.returncode:
        raise ValueError(text.decode(errors="replace")[:220])
    db = store()
    try:
        with db:
            db.execute("DELETE FROM scans")
    finally:
        db.close()
    job.emit(f"Created {relative} / Space p w")


def requested_target(path):
    """Only suggest an already discovered worktree with its original identity."""
    if not isinstance(path, str) or not usable(Path(path)):
        return
    db = store()
    try:
        row = db.execute("SELECT identity FROM trees WHERE path = ?", (path,)).fetchone()
        if row and identity(path) == row[0] and (Path(path) / ".git").exists():
            return path
    except OSError:
        return
    finally:
        db.close()


def removal_root(path, branch):
    # Match an exact registered path. Git also accepts ambiguous suffixes.
    records = git(path, "worktree", "list", "--porcelain", "-z").split("\0\0")
    here = "worktree " + str(path)
    if records[0].split("\0")[0] == here:
        raise ValueError("Main checkout / only linked worktrees can be removed")
    root = Path(records[0].split("\0")[0].removeprefix("worktree "))
    if not usable(root) or root.resolve(strict=True) != root:
        raise ValueError("Cannot verify main checkout")
    # Verify membership from the main repository as well as the target.
    for record in git(root, "worktree", "list", "--porcelain", "-z").split("\0\0")[1:]:
        fields = record.split("\0")
        if fields[0] != here:
            continue
        if any(field.startswith(("locked", "prunable")) for field in fields):
            raise ValueError("Locked or stale worktree / check Git")
        if "detached" in fields and branch == "@" + fields[1][5:13]:
            if not git(root, "for-each-ref", "--count=1", "--contains=" + fields[1][5:],
                       "refs/heads", "refs/remotes", "refs/tags"):
                raise ValueError("Detached commit / create a branch first")
        elif "branch refs/heads/" + branch not in fields:
            raise ValueError("Branch changed / Ctrl-R refresh")
        return root
    raise ValueError("Worktree changed / Ctrl-R refresh")


def selected_worktree(params):
    path, key = Path(params["path"]), params["identity"]
    if not usable(path) or str(path) != params["path"] or path.resolve(strict=True) != path or identity(path) != key:
        raise ValueError("Worktree changed / Ctrl-R refresh")
    for raw in [Path.cwd(), *params["open_paths"]]:
        opened = Path(raw).resolve()
        # On case-insensitive volumes the same directory can have multiple
        # spellings. Compare the containing directory by file identity too.
        prefix = Path(*opened.parts[:len(path.parts)])
        if opened.is_relative_to(path) or prefix.exists() and prefix.samefile(path):
            raise ValueError("Close the workspace or its buffers first / Space po")
    if not (path / ".git").is_file() or (path / ".git").is_symlink():
        raise ValueError("Only linked worktrees can be removed")
    return path


def raise_scan_error(error):
    raise error


def remove_linked(path, key, branch):
    root = removal_root(path, branch)
    # Standard worktree remove silently discards ignored files. Also refuse
    # index flags which can hide local edits from a normal status check.
    status = run_git(path, "status", "--porcelain", "-z", "--ignored=matching",
                     "--untracked-files=normal", "--ignore-submodules=none", timeout=12)
    if status.returncode or status.stdout:
        raise ValueError("Check Git status / changes, untracked or ignored files")
    index = run_git(path, "ls-files", "-v", "-z", timeout=12)
    if index.returncode or any(row and not row.startswith(b"H ") for row in index.stdout.split(b"\0")):
        raise ValueError("Index hides files / check Git before removal")
    # Git can report clean when a tracked subdirectory has its own .git.
    for folder, dirs, files in os.walk(path, onerror=raise_scan_error):
        if folder != str(path) and (".git" in dirs or ".git" in files):
            raise ValueError("Contains a nested checkout / move it first")
    if root != removal_root(path, branch) or path.resolve(strict=True) != path or identity(path) != key:
        raise ValueError("Worktree changed / Ctrl-R refresh")
    result = run_git(root, "worktree", "remove", "--", str(path), timeout=60)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").split("\n")[0][:220] or "Git refused removal")


def remove_discovered(params):
    # A cancelled browse can still be scanning. Never queue an approved
    # removal behind a long scan after the picker request has timed out.
    if not SCAN_LOCK.acquire(blocking=False):
        raise ValueError("Discovery still running / try again shortly")
    try:
        db = store()
        try:
            target = (params["path"], params["identity"], params["branch"])
            match = "WHERE path=? AND identity=? AND branch=?"
            if not db.execute("SELECT 1 FROM trees " + match, target).fetchone():
                raise ValueError("Selection changed / Ctrl-R refresh")
            path = selected_worktree(params)
            # Match the nonblocking lock used by other Neoblood windows.
            sessions = Path.home() / ".local/share/neoblood/sessions"
            sessions.mkdir(mode=0o700, exist_ok=True)
            lock = sessions / (params["identity"] + ".lock")
            flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(lock, flags, 0o600), "r+") as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise ValueError("Open in another workspace / close it first") from None
                remove_linked(path, params["identity"], params["branch"])
            with db:
                db.execute("DELETE FROM trees " + match, target)
                db.execute("DELETE FROM scans")
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError("Cannot verify worktree / Ctrl-R refresh") from error
        finally:
            db.close()
    finally:
        SCAN_LOCK.release()


async def remove(job):
    await asyncio.to_thread(remove_discovered, json.loads(job.req["arg"]))


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--known" and requested_target(sys.argv[2]):
        print("known")
