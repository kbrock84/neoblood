"""Small project scanner used when ripgrep isn't installed.

Write the same NUL-separated file/line records as the rg adapter. Keep
blocking directory operations out of both the editor and the RPC worker.
"""
from fnmatch import fnmatchcase
import os
import stat
import sys


def contents(fd, name, limit):
    handle = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
    with os.fdopen(handle, "rb") as stream:
        meta = os.fstat(handle)
        if stat.S_ISREG(meta.st_mode) and meta.st_size <= limit:
            return stream.read(limit + 1)
    return None


def scan(query, suffix=""):
    folded = query.casefold()
    sensitive = query != query.lower()
    stack = []
    partial = False
    seen = 0
    for parent, dirs, files, fd in os.fwalk(".", follow_symlinks=False):
        while stack and stack[-1][0] != os.path.dirname(parent):
            stack.pop()
        current = stack[-1][1] if stack else ()
        local = []
        for name in (".gitignore", ".ignore", ".rgignore"):
            if name not in files:
                continue
            try:
                data = contents(fd, name, 65536)
                if data is None:
                    raise ValueError
                for line in data.decode().splitlines():
                    pattern = line.strip().rstrip("/")
                    if pattern and not pattern.startswith(("#", "!")):
                        local.append((parent, pattern))
                        if "**/" in pattern:
                            # Match zero intervening directories as well.
                            local.append((parent, pattern.replace("**/", "")))
            except (ValueError, OSError):
                partial = True
                dirs.clear()
                files.clear()
                break
        if local:
            current = (*current, *local)
        stack.append((parent, current))

        def excluded(name):
            if name in {".git", "node_modules", ".blood", ".cache", ".venv", ".neoblood-recovery"}:
                return True
            path = os.path.join(parent, name)
            return any(fnmatchcase(path[len(base)+1:] if "/" in pattern else name,
                                   pattern.lstrip("/")) for base, pattern in current)

        dirs[:] = [name for name in dirs if not excluded(name)]
        for name in files:
            if not name.endswith(suffix) or excluded(name):
                continue
            try:
                if not stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                    continue
                path = os.path.join(parent, name).encode() + b"\0"
                seen += 1
                if seen > 50000:
                    return 4
                if not query:
                    sys.stdout.buffer.write(path)
                    continue
                data = contents(fd, name, 1 << 20)
                if not data or b"\0" in data:
                    continue
                for i, line in enumerate(data.decode().split("\n"), 1):
                    if (query in line if sensitive else folded in line.casefold()):
                        sys.stdout.buffer.write(path + f"{i}:{line[:500]}\n".encode())
            except (OSError, UnicodeError):
                continue
    return 3 if partial else 0


if __name__ == "__main__":
    sys.exit(scan(*sys.argv[1:]))
