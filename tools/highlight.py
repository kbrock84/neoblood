"""Check C, Markdown and shell colors in the editor and both kinds of preview."""
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import tm, send, expect, repo


def colors(name):
    expect(f"int {name}(", f"{name.upper()}_MAX")
    ansi = tm("capture-pane", "-ep")
    for rgb, token in [
        ("255;94;105", "static"),
        ("154;217;188", "int"),
        ("255;207;160", name),
        ("255;151;107", f"{name.upper()}_MAX"),
        ("231;142;152", "+"),
        ("182;215;207", "count"),
    ]:
        assert f"\x1b[38;2;{rgb}m{token}" in ansi, (token, ansi)


def markdown():
    expect("# Pulse", "**Check**", "calc")
    ansi = tm("capture-pane", "-ep")
    for rgb, token in [("255;94;105", "# Pulse"), ("255;94;105", "**Check**"),
                       ("154;217;188", "int"), ("255;207;160", "calc")]:
        assert f"\x1b[38;2;{rgb}m{token}" in ansi, (token, ansi)


def shell():
    expect("export SHELL_THEME")
    ansi = tm("capture-pane", "-ep")
    assert "\x1b[38;2;255;94;105mexport" in ansi
    assert '\x1b[38;2;255;181;117m"night"' in ansi


def run(root):
    for path, name in [("api.h", "limit"), ("main.c", "total")]:
        (root / path).write_text(
            f"#define {name.upper()}_MAX 10\n"
            f"static int {name}(Item it) {{\n"
            f"    return it.count + {name.upper()}_MAX;\n}}\n")
    tm("new-session", "-d", "-x", "116", "-y", "26",
       f"HOME={quote(str(root))} COLORTERM=truecolor {quote(str(repo / 'neoblood'))} main.c; sleep 2")
    try:
        expect("NORMAL")
        colors("total")
        send("Space", "e")
        expect("FILES", "PREVIEW")
        send("/api.h", "Enter")
        colors("limit")
        send("Enter")
        expect("NORMAL", "api.h", absent="PREVIEW")
        colors("limit")
        send("C-p", "main.c")
        expect("FIND FILES")
        colors("total")
        send("Escape")
        expect("NORMAL", absent="FIND FILES")
        send("Space", "fg", "it.count + TOTAL_MAX")
        expect("GREP", "main.c:3")
        colors("total")
        line = next(row for row in tm("capture-pane", "-ep").splitlines()
                    if "return" in row and "TOTAL_MAX" in row and "main.c" not in row)
        assert "\x1b[48;2;36;10;17m" in line.split("return")[0], line
        send("Escape")
        expect("NORMAL", absent="GREP")
        (root / "00-notes.MD").write_text(
            "\n# Pulse\n\nA **Check** and `x`\n```c\nstatic int calc(int x) { return x; }\n```\n")
        send("C-p", "00-notes")
        expect("FIND FILES", "▍ Pulse", "int calc", absent="**Check**")
        send("C-r")
        markdown()
        send("Enter")
        expect("NORMAL", "00-notes.MD", absent="FIND FILES")
        markdown()
        send("Space", "e")
        expect("FILES", "PREVIEW")
        send("/00-notes", "Enter")
        expect("▍ Pulse", "int calc", absent="**Check**")
        send("P")
        markdown()
        send("q")
        expect("NORMAL", absent="PREVIEW")
        (root / ".zshrc").write_text('\n# startup\nexport SHELL_THEME="night"\n')
        send("C-p", ".zshrc")
        expect("FIND FILES", ".zshrc")
        shell()
        send("Enter")
        expect("NORMAL", ".zshrc", absent="FIND FILES")
        shell()
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        editor.root = Path(tmp)
        run(editor.root)
    print("C, header, Markdown and shell syntax in the editor, file viewer and picker passed.")
