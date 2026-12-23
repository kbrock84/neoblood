"""Exercise file editing in a real terminal, entirely inside a temporary directory."""
from contextlib import contextmanager
from pathlib import Path
from shlex import quote
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from time import monotonic, sleep

binary = Path(__file__).resolve().parents[1] / "neoblood"


def tmux(*args):
    return check_output(["tmux", "-S", str(root / "socket"), "-f", "/dev/null", *args],
                        cwd=root, text=True, timeout=5)


def expect(*parts, absent=()):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        screen = tmux("capture-pane", "-p")
        if all(s in screen for s in parts) and not any(s in screen for s in absent):
            return
        sleep(0.04)
    raise AssertionError((parts, absent, screen))


def send(*keys):
    tmux("send-keys", *keys)


@contextmanager
def editing(path, *, limit_writes=False):
    # Fail the write to the sibling temp file without modifying the original.
    limit = "trap '' XFSZ; ulimit -f 1; " if limit_writes else ""
    cmd = f"{limit}{quote(str(binary))} {quote(path.name)} && echo FINISHED; sleep 10"
    tmux("new-session", "-d", "-x", "120", "-y", "26", cmd)
    try:
        expect("NORMAL", path.name, absent=("ACP", "BRAKI"))
        yield
        expect("FINISHED")
    finally:
        tmux("kill-server")


with TemporaryDirectory(prefix="nb-files-", dir="/tmp") as tmp:
    root = Path(tmp)
    file = root / "notes here.txt"
    with editing(file):
        expect("New file")
        assert not file.exists()
        send("ihello", "Enter", "there", "Escape")
        expect("NORMAL", "hello", "there", "Modified")
        send("q")
        expect("Unsaved")
        send("C-c")
        expect("Unsaved")
        send(":w", "Enter")
        expect("Saved")
        assert file.read_bytes() == b"hello\nthere"
        send("i!", "Escape")
        expect("NORMAL", "Modified")
        send("u")
        expect("Unchanged")
        send(":q", "Enter")
    assert file.read_bytes() == b"hello\nthere"

    original = "\ufeff界e\u0301\tend\r\nnext\r\n".encode()
    file.write_bytes(original)
    file.chmod(0o751)
    with editing(file):
        send("lx")
        expect("Modified", "界    end")
        send("Space")
        expect("UTF-8 BOM", "CRLF", "HISTORY", absent=("replay",))
        send(":wq", "Enter")
    assert file.read_bytes() == original.replace("e\u0301".encode(), b"")
    assert file.stat().st_mode & 0o777 == 0o751

    with editing(file):
        send("iuser", "Escape")
        expect("NORMAL", "Modified")
        file.write_text("external\n")
        send(":wq", "Enter")
        expect("File changed on disk", "user")
        send(":q!", "Enter")
    assert file.read_text() == "external\n"

    file.chmod(0o444)
    with editing(file):
        send("x:wq", "Enter")
        expect("Read-only file")
        send(":q!", "Enter")
    assert file.read_text() == "external\n"
    file.chmod(0o644)

    data = b"long line\n" * 600
    file.write_bytes(data)
    with editing(file, limit_writes=True):
        send("x:wq", "Enter")
        expect("Save failed")
        send(":q!", "Enter")
    assert file.read_bytes() == data

    new = root / "new.txt"
    with editing(new):
        new.write_text("a concurrent creator")
        send("iedit", "Escape")
        expect("NORMAL", "Modified")
        send(":wq", "Enter")
        expect("name taken")
        send(":q!", "Enter")
    assert new.read_text() == "a concurrent creator"

    link = root / "link"
    link.symlink_to(file)
    for path, message in [(link, "regular file"), (root, "regular file")]:
        res = run([binary, path], capture_output=True, text=True, timeout=3)
        assert res.returncode == 1 and message in res.stderr, res
    for contents, message in [(b"\xff", "UTF-8"), (b"\0", "control"),
                              (b"x" * (1048576 + 1), "1 MiB")]:
        file.write_bytes(contents)
        res = run([binary, file], capture_output=True, text=True, timeout=3)
        assert res.returncode == 1 and message in res.stderr, res
        assert file.read_bytes() == contents

print("File creation, UTF-8 editing, permissions, write failures and conflict checks passed.")
