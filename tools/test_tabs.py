"""Exercise the tab strip and editor shortcuts through a real terminal."""
import os
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from graphics_pty import session, wait_for


def active(number, *text):
    marker = f"▸{number} "
    # A changed line can paint before the standalone Escape is decoded.
    # Wait for Normal mode so the next letter cannot become an Alt chord.
    top = expect("NORMAL", marker, *text).splitlines()[0]
    assert marker in top, top
    return top


with TemporaryDirectory(prefix="nb-tabs-") as folder:
    root = editor.root = Path(folder)
    for name, text in [("one.txt", "first"), ("a/main.c", "second"), ("b/main.c", "third"),
                       (".zshrc", "fourth"), ("long-猫-名前-where-is-it.yaml", "fifth")]:
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(f"{text}\nline two\nline three\n")
    tm("new-session", "-d", "-x", "118", "-y", "26",
       f"HOME={quote(folder)} {quote(str(repo / 'neoblood'))} one.txt; echo CLOSED; sleep 2")
    try:
        expect("NORMAL", "first", absent=" TABS")
        send("L")
        expect("3:1")
        send("H", ":e a/main.c", "Enter", ":e b/main.c", "Enter", ":e .zshrc", "Enter")
        labels = ["one.txt", "a/main.c", "b/main.c", ".zshrc"]
        for key, number, body in [("", 4, "fourth"), ("H", 3, "third"), ("H", 2, "second"),
                                  ("L", 3, "third"), ("gt", 4, "fourth"), ("L", 1, "first"),
                                  ("H", 4, "fourth"), ("gT", 3, "third")]:
            if key:
                send(key)
            row = active(number, body, "4 TABS")
            assert sorted(labels, key=row.index) == labels, row
        send("jAHLR")
        expect("INSERT", "line twoHLR")
        send("Escape")
        active(3, "+b/main.c", "line twoHLR")
        send("L")
        active(4, "+b/main.c", "fourth")
        send("H")
        active(3, "2:", "line twoHLR")
        send("u", "1L")
        active(3, "3:1", "Unchanged")
        send("1H")
        active(3, "1:1")
        send(":q", "Enter")
        active(3, "3 TABS", "fourth")
        send("H")
        active(2, "second")
        send(":e one.txt", "Enter", ":other", "Enter", "L")
        active(3, "fourth")
        send(":vs long-猫-名前-where-is-it.yaml", "Enter")
        active(4, "EDIT   /", "VIEW   /", "fifth")
        send("L")
        active(1, "EDIT   /   one.txt", "VIEW   /   .zshrc")
        tm("resize-window", "-x", "36", "-y", "12")
        expect("first", absent="VIEW   /")
        send("H")
        assert "yaml" in active(4, "fifth")
        send("L")
        active(1, "first")
        tm("resize-window", "-x", "118", "-y", "26")
        active(1, "VIEW   /", "EDIT   /")
        send(":only", "Enter", ":map H 0", "Enter", "$H")
        active(1, "1:1", "Normal mapping set")
        send(":qa!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")

    # Terminals using CSI-u send a Shift modifier and the unshifted code.
    # Distinct first letters force a repaint of the entire word.
    (root / "one.txt").write_text("ALPHA\n")
    (root / ".zshrc").write_text("ZULU\n")
    with session(args=[root / "one.txt"], HOME=folder, NEOBLOOD_GRAPHICS="0", quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"ALPHA")
        os.write(fd, b":e ~/.zshrc\r")
        wait_for(fd, b"ZULU")
        os.write(fd, b"\x1b[104;2u")
        wait_for(fd, b"ALPHA")
        os.write(fd, b"\x1b[108;2u")
        wait_for(fd, b"ZULU")
        os.write(fd, b"i\x1b[104;2u\x1b[108;2u")
        wait_for(fd, b"HLZULU")
        os.write(fd, b"\x1b")
        wait_for(fd, b"NORMAL")

print("Tab order, wraparound, closing, duplicate names, splits and Vim motions passed.")
