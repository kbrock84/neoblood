"""Drive source and rendered documents through tmux and the native Kitty presenter."""
import base64
import os
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import tm, send, expect, repo
from graphics_pty import session, wait_for, frames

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


def test_pixels(root):
    with session(args=[root / "icon.svg"], HOME=str(root), RENDER_CELL="8x16") as fd:
        frame, raw = next(frames(wait_for(fd, b"a=T,")))
        assert int(frame["s"]) == 108 * 8 and int(frame["v"]) == 25 * 16
        assert b"\xff\x11\x22" in raw
        os.write(fd, b"\r")
        wait_for(fd, b"a=d,")
        os.write(fd, b" fp")
        wait_for(fd, b"a=T,")


with TemporaryDirectory(prefix="nb-media-") as tmp:
    editor.root = Path(tmp)
    test_viewer(editor.root)
    test_pixels(editor.root)
print("File and finder previews, Markdown, edits, read-only raster and Kitty cleanup passed.")
