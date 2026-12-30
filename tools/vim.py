"""Small differential traces against the user's clean Neovim executable."""
from pathlib import Path
from tempfile import TemporaryDirectory
from shlex import quote
from subprocess import run
import extensions as editor
from extensions import expect, send, tm, repo


def compare(root, trace, *, ends_in_insert=False, first_line="  alpha beta.alpha alpha"):
    seed = first_line + "\nnext line\nthird line\nfourth\nfifth\nsixth\n"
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
    (local / "link.txt").write_text("other.c:2\n")
    (local / "other.c").write_text("int a;\nint b;\n")
    for jump, cursor in [("gf", "1:1"), ("gF", "2:1")]:
        tm("new-session", "-d", "-x", "115", "-y", "25",
           f"export HOME={quote(tmp)}; {quote(str(repo / 'neoblood'))} src/link.txt; echo CLOSED; sleep 2")
        try:
            expect("NORMAL", "other.c:2")
            if jump == "gF":
                send("C-w", "v")
                expect("VIEW   /", "EDIT   /")
            send(jump)
            expect("int b;", cursor)
            if jump == "gF":
                # The pane controls can replace the tab count in a split.
                expect("VIEW   /", "link.txt", "other.c:2", "EDIT   /", "src/other.c")
                send("C-w", "w")
                expect("EDIT   /   src/link.txt", "VIEW   /   src/other.c")
            else:
                expect("2 TABS")
        finally:
            tm("kill-server")
    for trace in ["4ljjx", "$jjx"]:
        compare(editor.root,trace,first_line="longest\nx\nanother")
    compare(editor.root, "$Fajx", first_line="abcde\n12345")
    compare(editor.root, "ljx", first_line="界ab\n12345")
    compare(editor.root, "ljx", first_line="\tab\n0123456789")
    compare(editor.root, "3|x", first_line="界abcd")
    compare(editor.root, "02dwPrZ", first_line="ABCone two three")
    for trace in ["yyjviwp", "yyjwviwP", "yyjv$p", "yiwjv$P", "yiwjv2lpp", "yiwjVp", "yyjVp", "v$yj0p"]:
        compare(editor.root, trace, first_line="new line")
    for trace in ["2fax", "fa;x", "$Fax", "t.x", "df.", "dt.", "Wx", "WD", "Vjd",
                  "dj", "jYp", "jdG", "2dG", "1dG", "dj.", "^ldTax", "$bdW", "999^x"]:
        compare(editor.root, trace)
    for trace in ["dw", "wdw", "2dw", "2dd.", "2x.", "2df..", "d2f..", "wd2w", "wex", "wwbx"]:
        compare(editor.root, trace, first_line="obj.method(a, b).c.d.e.f.g")
    for trace in ["Inew", "^cwnew", "^s!", "wCword"]:
        compare(editor.root, trace, ends_in_insert=True)
    blocks = '  start\nx y z\n\n\n  foo() {\n  y();\n}\n   \nlast\n\n{\n  nest(a, (b))\n}\n'
    for trace in ["}jja!", "2}ja!", "G{ka!", "d}", "2Gld}", "5G%x", "6G[{x", "6G]}x",
                  "5G]]x", "5G][x", "12G[[x", "12G%rX", "12G0d%", "12G0gex", "dgg", "4|x",
                  "+x", "4+x", "2G-x", "Gx", "5Gg_x", "2G4_x", "45%0x", "V}d"]:
        compare(editor.root, trace, first_line=blocks, ends_in_insert=trace.endswith("!"))
    for trace in ["*x", "*#x", "2*x", "g*x", "g#x", "wviwd"]:
        compare(editor.root,trace,first_line="alpha one alpha_two alpha alpha")
    for trace in ["f(da(", "f(di(", "f(vi(d", "f[di]", 'f"di"', "f{da}", "f(di)"]:
        compare(editor.root,trace,first_line='call(one, (nested)) [index] "abc" { return 1; }')
    compare(editor.root, "f(di(", first_line='f(")", ok)')
    for trace in ["dip", "yydip", "dap", "vipd", "d}", "}jkd{", "2}kdd", "d2}"]:
        compare(editor.root,trace,first_line="first\nsecond\n\nthird\nfourth\n\nfifth")
print("Vim character, word, operator and visual-line traces passed.")
