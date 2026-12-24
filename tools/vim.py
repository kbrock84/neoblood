"""Small differential traces against the user's clean Neovim executable."""
from pathlib import Path
from tempfile import TemporaryDirectory
from shlex import quote
from subprocess import run
import extensions as editor
from extensions import expect, send, tm, repo


def compare(root, trace, *, ends_in_insert=False):
    seed = "  alpha beta.alpha alpha\nnext line\nthird line\nfourth\nfifth\nsixth\n"
    expected = root / "expected"
    actual = root / "actual"
    expected.write_text(seed)
    actual.write_text(seed)
    run(["nvim", "--clean", "-n", "-i", "NONE", "--headless", expected,
         "+normal! 0" + trace, "+wq!"], timeout=6, check=True, capture_output=True)
    tm("new-session", "-d", "-x", "115", "-y", "25",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} actual; echo CLOSED; sleep 2")
    try:
        expect("NORMAL")
        send(trace)
        if ends_in_insert:
            # Wait for both mode transitions. A redundant Escape in normal
            # mode could combine with the following colon as an Alt chord.
            expect("INSERT")
            send("Escape")
        expect("NORMAL", "Modified")
        send(":wq", "Enter")
        expect("CLOSED")
        assert actual.read_bytes() == expected.read_bytes(), (trace, actual.read_text(), expected.read_text())
    finally:
        tm("kill-server")


with TemporaryDirectory(prefix="nb-vim-") as tmp:
    editor.root = Path(tmp)
    local = editor.root / "src"
    local.mkdir()
    (local / "local.c").write_text("int x;\n")
    tm("new-session", "-d", "-x", "130", "-y", "28",
       f"HOME={quote(tmp)} CDPATH=/usr {quote(str(repo / 'tools/neoblood'))} src; echo CLOSED; sleep 3")
    try:
        expect("FILES", "local.c")
        send("Enter")
        expect("NORMAL", "int x;")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")
    for trace in ["2fax", "fa;x", "$Fax", "t.x", "df.", "dt.", "Wx", "WD", "Vjd",
                  "dj", "jYp", "jdG", "2dG", "1dG", "dj.", "^ldTax", "$bdW", "999^x"]:
        compare(editor.root, trace)
    for trace in ["Inew", "^cwnew", "^s!", "wCword"]:
        compare(editor.root, trace, ends_in_insert=True)
print("Vim character, word, operator and visual-line traces passed.")
