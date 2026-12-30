"""Drive source and rendered documents through tmux and the native Kitty presenter."""
import base64
import json
import os
import sys
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import tm, send, expect, repo
from graphics_pty import session, wait_for, frames, read

SVG = '<svg width="20" height="10"><rect width="20" height="10" fill="#ff1122"/></svg>'
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4L6j0HwAFdwIy26iw8AAAAABJRU5ErkJggg==")
DOC = """# First page

**Important** words and `code`.

- [x] Run checks
- [ ] Review

| Item | State |
|------|-------|
| File | OK    |

```c
int count = 2;
```
""" + "\n\nParagraph.\n" * 44 + "\n## Last page\n"


def test_viewer(root):
    doc = root / "notes.md"
    doc.write_text(DOC)
    path = root / "icon.svg"
    path.write_text(SVG)
    image = root / "pixel.PNG"
    image.write_bytes(PNG)
    (root / "bad.png").write_bytes(b"invalid")
    (root / "link.svg").symlink_to(path)
    tm("new-session", "-d", "-x", "120", "-y", "28",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} notes.md; echo CLOSED; sleep 10")
    try:
        expect("NORMAL", "# First page", "Space fp")
        send("A", " draft", "Escape")
        expect("NORMAL", "draft")
        send("Space", "fp")
        expect("MARKDOWN", "First page draft", "╭", "State", "int count", absent="**Important**")
        send("G")
        expect("MARKDOWN", "Last page")
        send("g", "Enter")
        expect("NORMAL", "# First page draft", "Modified")
        send("u", ":preview", "Enter")
        expect("MARKDOWN", "First page", absent="draft")
        send("Escape")
        expect("NORMAL", "# First")
        send("Space", "e", "/icon", "Enter")
        expect("FILES", "P source", "▀")
        send("P")
        expect("FILES", "P preview", "<svg", absent="▀")
        send("Enter")
        expect("IMAGE", "Enter  source", "▀")
        send("Enter")
        expect("NORMAL", "<svg", absent="▀")
        send("i", "x", "Escape")
        expect("NORMAL", "x<svg")
        send("Space", "fp")
        expect("IMAGE")
        send("Enter", "u", "Space", "fp")
        expect("IMAGE", "▀")
        assert path.read_text() == SVG
        send("C-p", "pixel")
        expect("FIND FILES", "pixel.PNG", "▀")
        send("C-r")
        expect("89 50 4e 47", absent="▀")
        send("Enter")
        expect("IMAGE", "hex", "▀")
        send("Enter", "i", "x")
        expect("Read-only image", "89 50 4e 47")
        send(":w", "Enter")
        expect("Read-only image", "89 50 4e 47")
        assert image.read_bytes() == PNG
        send("Space", "e", "/link")
        expect("Symlink", absent="▀")
        send("Escape")
        expect("FILES", absent="filter  /")
        send("/bad", "Enter")
        expect("Image unavailable", absent="▀")
        send("Escape")
        expect("NORMAL")
        send(":qa!", "Enter")
        expect("CLOSED")
        assert doc.read_text() == DOC
    finally:
        tm("kill-server")


def test_live_buffers(root):
    (root / "other.txt").write_text("Plain text.\n")
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))}; echo CLOSED; sleep 3")
    try:
        expect("New scratch")
        send("n")
        expect("NORMAL")
        send("i", "# Fresh", "Enter", "Enter", "word one and word two", "Escape")
        expect("NORMAL", "word one")
        send(":w fresh.md", "Enter", "Space", "fp")
        expect("MARKDOWN", "▍ Fresh")
        send("Enter", "ggA changed", "Escape")
        expect("NORMAL", "Modified", "# Fresh changed")
        send("Space", "fp", "Space", "e", "/fresh", "Enter")
        expect("FILES", "Unsaved buffer", "▍ Fresh changed")
        send("P")
        expect("FILES", "Unsaved buffer", "# Fresh changed")
        send("q", ":vsp other.txt", "Enter")
        expect("Plain text.", "▍ Fresh changed", "NORMAL", absent="# Fresh")
        send("C-p", "fresh.md")
        expect("FIND FILES", "Unsaved buffer", "▍ Fresh changed")
        send("C-r")
        expect("FIND FILES", "# Fresh changed")
        send("Escape")
        expect("NORMAL", "▍ Fresh changed")
        send("C-w", "l")
        expect("MARKDOWN", "▍ Fresh changed")
        send(":%s/word/token/gc", "Enter")
        expect("1/2", "Replace with token", "word one and word two")
        send("y")
        expect("2/2", "token one and word two")
        send("n", ":qa!", "Enter")
        expect("CLOSED")
        assert "changed" not in (root / "fresh.md").read_text()
    finally:
        tm("kill-server")


def test_reflow(root):
    # A one-line document changes its number of visual rows on resize.
    (root / "wide.md").write_text("word " * 200000 + "\n\n## Last paragraph\n")
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} wide.md; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Space", "fp")
        expect("MARKDOWN", "j/k scroll", absent="Last paragraph")
        send("G")
        expect("Last paragraph", ":q quit")
        tm("resize-window", "-x", "60", "-y", "20")
        expect("MARKDOWN", "Last paragraph", absent=":q quit")
        send(":q", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")


def test_raster_context(root):
    config = root / ".config/neoblood"
    config.mkdir(parents=True, exist_ok=True)
    (config / "tools.json").write_text(json.dumps({"agents": {"codex": [sys.executable],
        "opencode": False, "cursor": False, "claude": False, "grok": False}}))
    tm("new-session", "-d", "-x", "120", "-y", "26",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} pixel.PNG; echo CLOSED; sleep 3")
    try:
        expect("IMAGE", "Enter  hex")
        send(":attach-file", "Enter")
        expect("Images cannot be attached as text", absent="ACP PROVIDERS")
        send("Enter")
        expect("NORMAL", "89 50")
        send(":acp codex @buffer describe", "Enter")
        expect("Images cannot be attached as text", absent="ACP codex")
        send("Enter", "C-l")
        expect("ACP PROVIDERS", "Codex")
        send("Enter")
        expect("ACP codex  /  draft", "INSERT")
        send("@", "pixel.PNG")
        expect("ATTACH FILE", "Images cannot be attached as text", absent="89 50")
        send("Enter")
        expect("ATTACH FILE", "Images cannot be attached as text", absent="Attached locally")
    finally:
        tm("kill-server")


def test_idle(root):
    # The PTY reports rows and columns but no pixel dimensions. Text must
    # never probe for cells, and failed images must not probe on each tick.
    with session(args=[root / "notes.md"], HOME=str(root), NEOBLOOD_MOTION="0") as fd:
        wait_for(fd, b"NORMAL")
        os.write(fd, b" fp")
        data = wait_for(fd, b"MARKDOWN") + read(fd, .32)
        assert b"\x1b[16t" not in data and b"\x1b[14t" not in data
    with session(args=[root / "bad.png"], HOME=str(root), NEOBLOOD_MOTION="0") as fd:
        wait_for(fd, b"Image unavailable")
        os.write(fd, b"\x1b[6;16;8t")
        assert b"\x1b[16t" not in read(fd, .32)


def test_pixels(root):
    with session(args=[root / "icon.svg"], HOME=str(root), RENDER_CELL="8x16", quit_keys=b":qa!\r") as fd:
        frame, raw = next(frames(wait_for(fd, b"a=T,")))
        assert int(frame["s"]) == 108 * 8 and int(frame["v"]) == 25 * 16
        assert b"\xff\x11\x22" in raw
        os.write(fd, b"\r")
        wait_for(fd, b"a=d,")
        os.write(fd, b" fp")
        wait_for(fd, b"a=T,")
        os.write(fd, b":vsp " + os.fsencode(root / "other.txt") + b"\r")
        frame, raw = next(frames(wait_for(fd, b"a=T,")))
        assert int(frame["c"]) == 54 and b"\xff\x11\x22" in raw
        # Moving between panes keeps the same image in its existing rectangle.
        for key in (b"\x17l", b"\x17h"):
            os.write(fd, key)
            data = read(fd, .2)
            assert b"a=d," not in data and b"a=T," not in data


with TemporaryDirectory(prefix="nb-media-") as tmp:
    editor.root = Path(tmp)
    test_viewer(editor.root)
    test_live_buffers(editor.root)
    test_reflow(editor.root)
    test_raster_context(editor.root)
    test_idle(editor.root)
    test_pixels(editor.root)
print("File and finder previews, Markdown, edits, read-only raster and Kitty cleanup passed.")
