"""Exercise the real Ctrl-V input and compare saved bytes with clean Neovim."""
from pathlib import Path
from shlex import quote
from subprocess import run
from tempfile import TemporaryDirectory
import extensions as editor
from extensions import expect, repo, send, tm


def open_editor(seed, width=108):
    (editor.root / "actual").write_text(seed)
    tm("new-session", "-d", "-x", str(width), "-y", "18",
       f"HOME={quote(str(editor.root))} {quote(str(repo / 'neoblood'))} actual; echo CLOSED; sleep 2")
    expect("NORMAL")


def compare(seed, trace):
    expected = editor.root / "expected"
    expected.write_text(seed)
    keys = trace.replace("<V>", "\x16").replace("<Esc>", "\x1b")
    run(["nvim", "--clean", "--headless", "-n", "-i", "NONE", expected,
         "+normal! gg0" + keys, "+silent wq!"], capture_output=True, check=True, timeout=6)
    open_editor(seed)
    try:
        for i, text in enumerate(trace.split("<Esc>")):
            if i:
                send("Escape")
                expect("NORMAL")
            if text:
                tm("send-keys", "-H", *(f"{b:02x}" for b in text.replace("<V>", "\x16").encode()))
        expect("NORMAL", "Modified")
        send(":wq", "Enter")
        expect("CLOSED")
        actual = (editor.root / "actual").read_bytes()
        assert actual == expected.read_bytes(), (trace, actual, expected.read_bytes())
    except Exception:
        print("Failed Visual Block trace", repr(trace))
        raise
    finally:
        tm("kill-server")


def preview():
    seed = "let name = 0\nlet code = 1\nlet type = 2\n"
    open_editor(seed)
    try:
        send("w", "C-v", "2j3l")
        expect("VISUAL BLOCK", "3 rows", "4 cols", "I insert", "A append", "c change")
        send("C-g")
        expect("BLOCK KEYS", "o/O swap corners", "gv reselect")
        send("Escape")
        expect("VISUAL BLOCK", absent="BLOCK KEYS")
        send("c", "datax", "BSpace")
        expect("BLOCK CHANGE", "Esc apply", "Ctrl-C cancel", "data = 0", "data = 2")
        assert (editor.root / "actual").read_text() == seed
        send("C-c")
        expect("NORMAL", "name = 0", "type = 2")
        send("gv")
        expect("VISUAL BLOCK", "4 cols")
        send("r")
        expect("Type one character")
        send("-")
        expect("NORMAL", "---- = 0", "---- = 2")
        send("u")
        expect("name = 0", "type = 2", "Unchanged")
        send("C-r")
        expect("---- = 0", "---- = 2")
        send("gv", "I", "pre")
        expect("pre---- = 1", "BLOCK INSERT")
        send("Escape")
        expect("NORMAL", "pre---- = 2")
        send("u")
        expect("---- = 0", absent="pre----")
        send("u")
        expect("Unchanged")
        send("gg0", "C-v", "2j", "C-v")
        expect("NORMAL")
        send("d")
        expect("d delete", "w word")
        send("Escape")
        expect("NORMAL", absent="d delete")
        send("v")
        expect("VISUAL", "c change")
        send("V")
        expect("VISUAL LINE", "d cut")
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nb-block-") as tmp:
        editor.root = Path(tmp)
        preview()
        traces = [
            "<V>jI##<Esc>2j.", "<V>jlAX<Esc>2j.", "l<V>jlcQ<Esc>2j.",
            "l<V>jlry", "l<V>jlU", "<V>jl~", "l<V>jld2j.",
            "<V>jly2jP", "<V>jly2j2p", "<V>jlyG$p", "l<V>jlohd",
            "l<V>jlOd", "G$<V>2khd", "l<V>jD", "l<V>jCz<Esc>",
        ]
        for trace in traces:
            compare("abcd\nefgh\nijkl\nmnop\n", trace)
        for trace in ("ll<V>2jI//<Esc>", "ll<V>2jA;<Esc>", "ll<V>2jcXX<Esc>",
                      "ll<V>2j$A;<Esc>", "ll<V>2j$d"):
            compare("abcdef\nx\n123456\n", trace)
        for trace in ("l<V>2jd", "l<V>2jlrx", "l<V>2jlcZ<Esc>", "l<V>2jlA!<Esc>"):
            compare("abcdef\n\tEND\n123456\n", trace)
        compare("aébc\na界bc\nae\u0301bc\n", "l<V>2jld")
        for trace in ("4l<V>jrX", "4l<V>jgU", "4l<V>j2I@<Esc>", '4l<V>j"ad',
                      "4l<V>j$d", "4l<V>2j$yG0P", "4l<V>jOd", "4l<V>j<Esc>gvrX",
                      "4l<V>j$<Esc>gvd", "4l<V>j<Esc>gvjd", "G4l<V>k<Esc>gvkrX"):
            compare("abcdef\nx\n123456\n", trace)
        for trace in ("<V>jly2j<V>p", "<V>2jly2j<V>jP", "<V>ly2j<V>jp",
                      "yyl<V>2jp", "yyl<V>2jP", "2yyjl<V>2j2p", "vljyl<V>2jp",
                      "<V>jly2jvjp", "<V>jly2jlvjP", "<V>jly2jV2p", "<V>jly2jv$2p"):
            compare("abcd\nefgh\nijkl\nmnop\n", trace)
    print("Visual block UI, cancel, reselect, undo and 47 clean Neovim traces passed.")
