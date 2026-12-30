"""Confirm pane focus against real edits, independent cursors and resizes."""
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import extensions as editor
from extensions import expect, send, tm, repo


def divider(col=0, row=0, role="VIEW"):
    # Wait for the new frame, even when only the divider moved.
    end = monotonic() + 4
    while monotonic() < end:
        grid = tm("capture-pane", "-p").splitlines()
        caption = 1 if not row and grid and " TABS" in grid[0] else row
        if len(grid) > caption and grid[caption][col+1:].startswith(role + "   /"):
            return
        sleep(.04)
    raise AssertionError((col, row, role, grid))


def resize(root):
    (root / "many.c").write_text("line\n" * 100)
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} many.c")
    try:
        expect("NORMAL")
        send("C-w", "v", "8", "C-w", ">")
        divider(col=68)
        send("C-w", "+")
        expect("changes width")
        send("C-w", "l", "C-w", ">")
        expect("Pane resized")
        divider(col=67, role="EDIT")
        send("999", "C-w", "<")
        divider(col=82, role="EDIT")
        send("C-w", "=", "10", "C-w", ">")
        divider(col=50, role="EDIT")
        send(":e other.c", "Enter")
        expect("EDIT   /   other.c")
        divider(col=50, role="EDIT")
        tm("resize-window", "-x", "60")
        expect("NORMAL", absent="VIEW   /")
        send("C-w", ">")
        expect("Terminal too small")
        tm("resize-window", "-x", "144")
        divider(col=60, role="EDIT")
        expect("EDIT   /   other.c", "2 TABS")
        tm("resize-window", "-x", "121")
        send("C-w", "=")
        divider(col=61, role="EDIT")
        tm("resize-window", "-x", "76")
        divider(col=38, role="EDIT")
        send("C-w", "<")
        expect("Minimum pane size")
        send("C-w", "h", "C-w", "o", "C-w", "s", "3", "C-w", "+")
        divider(row=15)
        send("C-d")
        expect("7:1")  # 13 text rows after the tab strip and pane caption
        send("C-w", "j")
        divider(row=15, role="EDIT")
        expect("1:1")
        send("C-f")
        expect("8:1")
        send("999", "C-w", "-")
        divider(row=18, role="EDIT")
        send("C-w", "=")
        divider(row=12, role="EDIT")
        send("C-w", "o", "gg", ":tasks", "Enter")
        expect("TASKS", "1:1")
        send("C-f")
        expect("10:1")
        send(":tasks", "Enter", "gg", ":focus", "Enter", "C-w", "v")
        divider(col=38)
        tm("resize-window", "-x", "60")
        expect("NORMAL", absent="VIEW   /")
        send("C-f")
        expect("18:1")
    finally:
        tm("kill-server")


def leader(root):
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} first.c")
    try:
        expect("NORMAL")
        send("Space", "w")
        expect("Focus right", "Grow width", "Cycle panes")
        send("v", "8", "Space", "w>")
        divider(col=68)
        send("Space", "wl")
        divider(col=68, role="EDIT")
        send("Space", "wh", "Space", "w=")
        divider(col=60)
        send("6", "Space", "w", "Escape")
        expect("NORMAL", absent="SPACE")
        send("Space", "w<")
        divider(col=59)
        send("Space", "wo", "Space", "ws", "3", "Space", "w+")
        divider(row=15)
        send("Space", "wj", "Space", "w-")
        divider(row=16, role="EDIT")
        send("Space", "wk")
        divider(row=16)
        send("Space", "wn")
        divider(row=16, role="EDIT")
        send("Space", "wc")
        expect("Window closed", absent="VIEW   /")
        send("Space", "at", "Space", "wl")
        expect("Esc edit")
        send("Space", "wh")
        expect("NORMAL", absent="Esc edit")
        send("Space", "wn")
        expect("Esc edit")
        send("Space", "at", "Space", "at")
        expect("NORMAL", "TASKS", absent="Esc edit")
    finally:
        tm("kill-server")


def run(root):
    first, second = root / "first.c", root / "other.c"
    first.write_text("alpha\nbeta\ngamma\n")
    second.write_text("delta\nepsilon\n")
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} first.c; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("iunsaved", "Escape")
        expect("NORMAL", "unsavedalpha")
        send("C-w", "v", ":q!", "Enter")
        expect("Window closed", "unsavedalpha", absent="VIEW   /")
        send("u")
        expect("Unchanged", absent="unsaved")
        send(":vs other.c", "Enter")
        panes = expect("EDIT   /   other.c", "VIEW   /   first.c")
        send("Space")
        expect("SPACE", "Key guide", "delta", "alpha")
        send("?")
        expect("KEY GUIDE", "delta", "alpha")
        send("Escape")
        assert expect("delta", "alpha", absent="KEY GUIDE") == panes
        send("C-w")
        expect("h j k l move")
        send("l", "Aleft", "Escape")
        expect("NORMAL", "alphaleft", "EDIT   /   +first.c")
        send("C-w", "h", "Aright", "Escape")
        expect("NORMAL", "deltaright", "EDIT   /   +other.c")
        send(":w", "Enter", "C-w", "w", ":w", "Enter")
        expect("Saved", "EDIT   /   first.c")
        assert first.read_text() == "alphaleft\nbeta\ngamma\n"
        assert second.read_text() == "deltaright\nepsilon\n"
        send("C-w", "o", ":vs first.c", "Enter")
        grid = expect("VIEW   /   first.c", "EDIT   /   first.c", "2 TABS")
        assert "other.c" in grid.splitlines()[0] and "other.c" not in grid.splitlines()[1]
        send("ggv", "C-w", "w")
        expect("NORMAL", absent="VISUAL")
        send("C-w", "o", "gg", "C-w", "s", "j")
        expect("EDIT   /   first.c", "VIEW   /   first.c", "2:1")
        send("C-w", "j", "Ashared", "Escape")
        grid = expect("NORMAL", "alphaleftshared")
        assert grid.count("alphaleftshared") == 2
        send("C-w", "k")
        expect("2:1")
        send("u")
        expect("alphaleft", absent="shared")
        send("C-w", "c", "C-w", "v")
        expect("EDIT   /", "VIEW   /")
        tm("resize-window", "-x", "50", "-y", "14")
        expect("NORMAL", absent="VIEW   /")
        tm("resize-window", "-x", "132", "-y", "28")
        expect("EDIT   /", "VIEW   /")
        send("gg", "C-w", "w", "2G", "C-w", "w", ":e other.c", "Enter")
        expect("EDIT   /   other.c", "VIEW   /   first.c")
        send(":wq", "Enter")
        expect("NORMAL", "first.c", "2:1", absent="VIEW   /")
        send(":only", "Enter", ":tasks", "Enter", "C-w", "l")
        expect("TASKS", "Esc edit")
        send("ix", "C-w", "h")
        expect("NORMAL", absent="Esc edit")
        send(":tasks", "Enter", ":q", "Enter", ":q", "Enter")
        expect("CLOSED")
        assert first.read_text() == "alphaleft\nbeta\ngamma\n"
    finally:
        tm("kill-server")


with TemporaryDirectory(prefix="nb-windows-") as tmp:
    editor.root = Path(tmp)
    run(editor.root)
    leader(editor.root)
    resize(editor.root)
    (editor.root / "third.c").write_text("third\n")
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"HOME={quote(tmp)} {quote(str(repo / 'neoblood'))} first.c; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Space", "fb")
        expect("BUFFERS", "first.c")
        send("C-v")
        expect("EDIT   /   first.c", "VIEW   /   first.c")
        send("C-w", "o", ":e other.c", "Enter", "j", ":vs third.c", "Enter")
        expect("EDIT   /   third.c", "VIEW   /   other.c")
        send(":bn", "Enter")
        expect("EDIT   /   first.c", "VIEW   /   other.c")
        send(":b#", "Enter")
        expect("EDIT   /   third.c", "VIEW   /   other.c")
        send(":bp", "Enter")
        expect("EDIT   /   other.c", "VIEW   /   other.c")
        send("gg", ":b#", "Enter")
        expect("EDIT   /   third.c", "VIEW   /   other.c")
        send("C-w", "l")
        expect("EDIT   /   other.c", "2:1")
    finally:
        tm("kill-server")
print("Window switching, shared undo, independent files, resize and dock focus passed.")
