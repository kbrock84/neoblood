"""Read local Cursor desktop conversations without starting the IDE."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.parse import unquote, urlsplit

LIMIT = 8 << 20
INVALID = (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, RecursionError)


def database(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("No Cursor database")
    # Only join an existing WAL. Never create sidecar files for a closed IDE.
    wal = all(Path(str(path) + suffix).is_file() for suffix in ("-wal", "-shm"))
    uri = path.as_uri() + ("?mode=ro" if wal else "?mode=ro&immutable=1")
    db = sqlite3.connect(uri, uri=True, timeout=.1)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, LIMIT + 4096)
    return closing(db)


def workspace_index(root):
    for file in root.glob("workspaceStorage/*/workspace.json"):
        try:
            if file.parent.is_symlink() or file.is_symlink() or not file.is_file() or file.stat().st_size > 65536:
                continue
            uri = urlsplit(json.loads(file.read_bytes()).get("folder", ""))
            if uri.scheme not in ("file", "vscode-remote"):
                continue
            path = unquote(uri.path)
            if path.startswith("/") and path[2:3] == ":":
                path = path[1:]
            with database(file.with_name("state.vscdb")) as db:
                row = db.execute("SELECT value FROM ItemTable WHERE key='composer.composerData'").fetchone()
                if row and row[0]:
                    for item in json.loads(row[0]).get("allComposers", []):
                        if isinstance(item.get("composerId"), str):
                            yield item["composerId"], (path, item)
        except (*INVALID, KeyError):
            continue


def listing(root):
    file = root / "globalStorage/state.vscdb"
    if not file.is_file():
        return
    index = dict(workspace_index(root))
    try:
        with database(file) as db:
            for key, data in db.execute("SELECT key,value FROM cursorDiskKV WHERE key GLOB 'composerData:*' "
                                        "AND length(value) BETWEEN 1 AND ? ORDER BY rowid DESC LIMIT 512", (LIMIT,)):
                try:
                    item = json.loads(data)
                    if not any(item.get(k) for k in ("fullConversationHeadersOnly", "conversation", "conversationMap")):
                        continue
                    folder, meta = index.get(key.split(":", 1)[1], ("", {}))
                    title = item.get("name") or meta.get("name") or "Cursor chat"
                    stamp = item.get("lastUpdatedAt") or meta.get("lastUpdatedAt") or item.get("createdAt", 0)
                    yield file, key, folder, title, float(stamp) / 1000
                except INVALID:
                    continue
    except INVALID:
        return


def transcript(file, key):
    with database(file) as db:
        row = db.execute("SELECT value FROM cursorDiskKV WHERE key=?", (key,)).fetchone()
        if not row or not row[0]:
            return
        item = json.loads(row[0])
        mapping = item.get("conversationMap") or {}
        messages = item.get("fullConversationHeadersOnly") or item.get("conversation") or list(mapping.values())
        for header in messages[-512:]:
            bubble = header.get("bubbleId")
            record = mapping.get(bubble) or header
            if bubble and not record.get("text"):
                name = "bubbleId:" + key.split(":", 1)[1] + ":" + bubble
                row = db.execute("SELECT value FROM cursorDiskKV WHERE key=?", (name,)).fetchone()
                if not row or not row[0]:
                    continue
                record = json.loads(row[0])
            role = {1: "User", 2: "Assistant"}.get(record.get("type", header.get("type")))
            if role and isinstance(record.get("text"), str):
                yield role, record["text"]
