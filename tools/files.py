"""Exercise file editing in a real terminal, entirely inside a temporary directory."""
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from shlex import quote
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from time import monotonic, sleep

binary = Path(__file__).resolve().parents[1] / "neoblood"
server_id = 0


def tmux(*args):
    return check_output(["tmux", "-S", str(root / f"socket-{server_id}"), "-f", "/dev/null", *args],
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
def terminal(cmd):
    # kill-server can return before the previous socket is released.
    global server_id
    server_id += 1
    tmux("new-session", "-d", "-x", "120", "-y", "26", cmd)
    try:
        yield
    finally:
        tmux("kill-server")


@contextmanager
def editing(path, *, limit_writes=False):
    # Fail the write to the sibling temp file without modifying the original.
    limit = "trap '' XFSZ; ulimit -f 1; " if limit_writes else ""
    cmd = f"export HOME={quote(str(root))}; {limit}{quote(str(binary))} {quote(str(path.relative_to(root)))} && echo FINISHED; sleep 10"
    with terminal(cmd):
        expect("NORMAL", path.name, absent=("ACP", "BRAKI"))
        yield
        expect("FINISHED")


with TemporaryDirectory(prefix="nb-files-", dir="/tmp") as tmp:
    root = Path(tmp)
    folder = root / "folder"
    folder.mkdir()
    original = folder / "first.txt"
    original.write_text("same")
    with editing(original):
        send("iuser", "Escape")
        expect("NORMAL", "Modified")
        folder.rename(root / "old")
        folder.mkdir()
        original.write_text("same")
        send(":wq", "Enter")
        expect("Directory changed")
        folder.rename(root / "other")
        folder.symlink_to(root / "other")
        send(":wq", "Enter")
        expect("Directory changed")
        assert original.read_text() == (root / "old/first.txt").read_text() == "same"
        assert list((root / ".neoblood-recovery").glob("*.buf"))
        send(":q!", "Enter")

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

    # On APFS this uses the same clone path as com.apple.provenance.
    # Use a writable test attribute. Only macOS can set provenance itself.
    tagged = root / "tagged.txt"
    tagged.write_bytes(b"long original\r\n")
    tagged.chmod(0o751)
    marker = b"tag\x00\xff"
    if sys.platform == "darwin":
        key = "dev.neoblood.fixture"
        run(["xattr", "-wx", key, marker.hex(), tagged], check=True)

        def attribute():
            return bytes.fromhex(check_output(["xattr", "-px", key, tagged], text=True))
    else:
        key = "user.neoblood.fixture"
        os.setxattr(tagged, key, marker)

        def attribute():
            return os.getxattr(tagged, key)

    with editing(tagged):
        send("ccshort", "Escape")
        expect("NORMAL", "Modified")
        send(":w", "Enter")
        expect("Saved")
        assert tagged.read_bytes() == b"short\r\n" and attribute() == marker
        assert tagged.stat().st_mode & 0o777 == 0o751
        send(":q", "Enter")
    with editing(tagged):
        send("A!", "Escape")
        expect("NORMAL", "Modified")
        send(":wqa", "Enter")
    assert tagged.read_bytes() == b"short!\r\n" and attribute() == marker

    tagged.write_bytes(b"long line\n" * 600)
    before = tagged.read_bytes()
    with editing(tagged, limit_writes=True):
        send("x:wqa", "Enter")
        expect("Save failed")
        assert tagged.read_bytes() == before and attribute() == marker
        assert not list(root.glob(".neoblood-save-*"))
        send(":qa!", "Enter")

    # An unnamed edit needs a filename. The first write binds it for future saves.
    with terminal(f"export HOME={quote(str(root))}; {quote(str(binary))} && echo FINISHED; sleep 10"):
        expect("New scratch")
        send("niwords", "Escape")
        expect("NORMAL", "words")
        send(":wqa", "Enter")
        expect("No filename")
        send(":w draft.md", "Enter")
        expect("draft.md", "Saved")
        send("A!", "Escape")
        expect("NORMAL", "Modified")
        send(":xa", "Enter")
        expect("FINISHED")
        assert (root / "draft.md").read_text() == "words!"

    # The same command covers hidden buffers, a second view and the active file.
    one, two = root / "one.md", root / "two.md"
    one.write_text("one")
    two.write_text("two")
    with editing(one):
        send("A1", "Escape")
        expect("NORMAL", "Modified")
        send(":e two.md", "Enter")
        expect("two.md", "two")
        send(":qa", "Enter")
        expect("Unsaved", "one.md")
        send("A2", "Escape")
        expect("NORMAL", "Modified")
        send(":vs", "Enter", ":wa", "Enter")
        expect("Saved all", "VIEW   /")
        assert (one.read_text(), two.read_text()) == ("one1", "two2")
        send("A!", "Escape")
        expect("NORMAL", "Modified")
        send(":wqa", "Enter")
    assert two.read_text() == "two2!"

    # A failed hidden write cannot drop a buffer or clear its recovery.
    with editing(one):
        send("A!", "Escape")
        expect("NORMAL", "Modified")
        send(":vs two.md", "Enter")
        expect("two.md", "one1!")
        one.write_text("external")
        send("A3", "Escape")
        expect("NORMAL", "Modified")
        send(":wqa", "Enter")
        expect("File changed on disk", "one.md", "one1!", "two2!3")
        assert one.read_text() == "external" and two.read_text() == "two2!3"
        assert list((root / ".neoblood-recovery").glob("*.buf"))
        one.write_text("one1")
        send(":wqall", "Enter")
    assert one.read_text() == "one1!"
    assert not list((root / ".neoblood-recovery").glob("*.buf"))

    with editing(one):
        send("A?", "Escape")
        expect("NORMAL", "Modified")
        send(":e two.md", "Enter")
        expect("two.md")
        send("A?", "Escape")
        expect("NORMAL", "Modified")
        send(":qa!", "Enter")
    assert one.read_text() == "one1!" and two.read_text() == "two2!3"
    assert not list((root / ".neoblood-recovery").glob("*.buf"))

    original = "\ufeff界e\u0301\tend\r\nnext\r\n".encode()
    file.write_bytes(original)
    file.chmod(0o751)
    with editing(file):
        send("lx")
        # The wide character uses two cells before the column-eight tab stop.
        expect("Modified", "界      end")
        send("Space", "z")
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

    # An unclean exit preserves only a private snapshot. A changed base
    # cannot be overwritten by recovering a stale edit.
    file.write_text("before")
    with terminal(f"export HOME={quote(str(root))}; exec {quote(str(binary))} {quote(file.name)}"):
        expect("Ready")
        send("iours", "Escape")
        expect("oursbefore")
    file.write_text("theirs")
    with editing(file):
        expect("Interrupted edit")
        send(":wq", "Enter")
        expect("Use :recover")
        send(":recover", "Enter")
        expect("oursbefore", "Disk changed")
        send(":w", "Enter")
        expect("Disk changed")
        send(":w rescued", "Enter")
        expect("Wrote copy")
        send(":e!", "Enter")
        expect("theirs", absent=("oursbefore",))
        send("q")
    assert file.read_text() == "theirs" and (root / "rescued").read_text() == "oursbefore"

    twin = root / "twin"
    twin.hardlink_to(file)
    with editing(file):
        send("x:w", "Enter")
        expect("Metadata at risk")
        send(":q!", "Enter")
    assert twin.samefile(file)

    for trace in ("2dw", "wdiw", "vld", "2lrz", "wbye", "iabc<Esc>u"):
        file = root / "trace.txt"
        file.write_text("one two three")
        reference = run(["nvim", "--clean", "-i", "NONE", "-n", "--headless",
                         str(file),
                         f'+silent execute "normal! {trace.replace("<Esc>", chr(92)+"<Esc>")}"',
                         "+lua io.stdout:write(vim.api.nvim_get_current_line())", "+qa!"],
                        text=True, capture_output=True, check=True, timeout=5)
        with editing(file):
            if "<Esc>" in trace:
                send("iabc", "Escape")
                expect("NORMAL", "abcone")
                send("u")
            else:
                send(trace)
            send(":wq", "Enter")
        assert file.read_text() == reference.stdout.strip("\n"), (trace, file.read_text(), reference.stdout)

print("Files, extended attributes, recovery, write failures and multi-buffer commands passed.")
