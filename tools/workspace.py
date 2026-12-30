"""Drive the native file viewer without touching a real project."""
from pathlib import Path
from shlex import quote
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

binary = Path(__file__).resolve().parents[1] / "neoblood"


def tm(*args):
    return check_output(["tmux", "-S", str(root / "sock"), "-f", "/dev/null", *args],
                        cwd=root, text=True, timeout=5)


def send(*args):
    tm("send-keys", *args)


def expect(*parts):
    end = monotonic() + 5
    while monotonic() < end:
        grid = tm("capture-pane", "-p")
        if all(s in grid for s in parts):
            return grid
        sleep(.04)
    raise AssertionError((parts, grid))


with TemporaryDirectory(prefix="nb-project-") as tmp:
    root = Path(tmp)
    (root / "app").write_text("alpha")
    (root / "code.blood").write_text("namespace samples")
    (root / "raw").write_bytes(b"\x00\xff\xfe")
    (root / "loop").symlink_to(root)
    (root / "edge").write_text("x" * 8191 + "界")
    (root / "big").write_bytes(b"x" * 1048577)
    (root / ".secret").touch()
    for n in range(1400):
        (root / f"entry{n}").touch()
    tm("new-session", "-d", "-x", "124", "-y", "28",
       f"export HOME={quote(tmp)}; {quote(str(binary))} app && echo CLOSED; sleep 5")
    try:
        expect("NORMAL")
        folder = root / "nested"
        folder.mkdir()
        (folder / "sample").write_text("original text")
        send(":files", "Enter", "/nested", "Enter", "Enter")
        expect("FILES", "original text")
        folder.rename(root / "renamed")
        folder.symlink_to(root / "renamed")
        send("Enter")
        expect("FILES", "Directory changed")
        send("h", "Escape")
        expect("NORMAL")
        send("ilive ", "Escape")
        expect("NORMAL", "live alpha")
        send("Space","e")
        expect("FILES", "PREVIEW", "app")
        for name, info in (("raw", "00 ff fe"), ("loop", "Symlink"), ("big", "large"), ("edge","text  /  8194 B")):
            send("/" + name)
            expect(info)
            send("Escape")
            expect("PREVIEW", "app")
        expect(".secret")
        send(".")
        expect("PREVIEW", "app")
        send("/.secret")
        expect("No matches")
        send("Escape")
        expect("PREVIEW", "app")
        send(".")
        expect(".secret")
        send("/cdb", "Enter", "v")
        expect("VIEW", "live alpha", "namespace samples")
        tm("resize-window", "-x", "65", "-y", "17")
        expect("namespace samples", "2 TABS")
        tm("resize-window", "-x", "124", "-y", "28")
        expect("VIEW", "live alpha")
        tm("resize-window", "-x", "30", "-y", "8")
        expect("Resize")
        send("q")
        tm("resize-window", "-x", "124", "-y", "28")
        expect("VIEW", "live alpha")
        send(":other", "Enter")
        expect("Modified")
        send("C-s")
        expect("Saved")
        assert (root / "app").read_text() == "live alpha"
        send("u")
        expect("Modified")
        send(":only", "Enter", "Space", "e", "aloop/outside", "Enter", "y")
        expect("Refused")
        assert not (root / "outside").exists()
        send("aextra", "Enter")
        expect("confirm", "extra")
        assert not (root / "extra").exists()
        send("y")
        expect("create  /  extra")
        assert (root / "extra").exists()
        send("/extra", "Enter", "mapp", "Enter", "y")
        expect("Refused")
        assert (root / "app").read_text() == "live alpha"
        send("D")
        expect("confirm", ".trash-extra")
        send("y")
        expect("trash  /  .trash-extra")
        assert (root / ".trash-extra").exists()
        send("Escape")
        expect("alpha", "+app")
        (root / "app").rename(root / "away")
        send(":w", "Enter")
        expect("missing")
        send(":q!", "Enter", "q")
        expect("CLOSED")
        assert (root / "away").read_text() == "live alpha"
    finally:
        tm("kill-server")
print("Viewer, binary and large previews, collisions, external rename and split tabs passed.")
