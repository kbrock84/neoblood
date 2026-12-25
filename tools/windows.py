"""Confirm pane focus against real edits, independent cursors and resizes."""
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory
import extensions as editor
from extensions import expect, send, tm, repo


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
        expect("VIEW   /   first.c", "EDIT   /   first.c", absent="other.c")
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
