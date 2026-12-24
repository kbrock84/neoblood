"""Play Blood Hunt in a real terminal using the normal editor bindings."""
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import tm, send, expect, repo


def play(root):
    original = root / "before.txt"
    original.write_text("untouched")
    tm("new-session", "-d", "-x", "105", "-y", "26",
       f"HOME={quote(str(root))} COLORTERM=truecolor NEOBLOOD_MOTION=0 "
       f"{quote(str(repo / 'neoblood'))} before.txt; echo CLOSED; sleep 2")
    try:
        expect("NORMAL", "untouched")
        send("iunsaved ", "Escape")
        expect("NORMAL", "unsaved untouched")
        send("0", "5", "Space", "t")
        expect("FIRST CUT", "Vesper Bat", "4 HP")
        send("l", "j")
        expect("Miss", "4 HP")
        send("R", "j")
        expect("3 HP", "Move right")
        send(":bn", "Enter")
        expect("unsaved untouched")
        send("x")
        expect("nsaved untouched", absent="unsaved untouched")
        send("u")
        expect("unsaved untouched")
        send(":Tutor", "Enter")
        expect("3 HP", "Move right")
        send("lkh")
        expect("Vesper Bat slain", "CLEAR")
        send("Enter")
        expect("Fang Hound", "ash bone Xfang")
        send("wwx")
        expect("Fang Hound slain", "ash bone fang")
        send("Enter", "A")
        expect("INSERT", "Type sun")
        send("rain", "Escape")
        expect("Miss", "1 HP")
        send("R", "Asun", "Escape")
        expect("Pale Maw slain", "light: sun")
        send("Enter", "dd")
        expect("Undo to draw", "2 HP")
        send("u")
        expect("curse", "Ctrl-R")
        send("C-r")
        expect("Grave Knight slain")
        send("Enter", "/hex", "Enter")
        expect("Find the next", "2 HP")
        send("ndd")
        expect("Hollow Eye slain")
        send("Enter", "gccjV")
        expect("VISUAL", "// summon()")
        send("R")
        expect("5 HP", "NORMAL")
        send("gccjVjd")
        expect("Choir of Teeth slain", "ward()", absent="chant()")
        send("Enter", "C-w", "v")
        expect("Ctrl-W l", "VIEW", "EDIT")
        send("C-w", "c")
        expect("Ctrl-W v", "4 HP")
        send("C-w", "v")
        expect("Ctrl-W l", "VIEW", "EDIT")
        send("C-w", "o")
        expect("Ctrl-W v", "4 HP")
        send("C-w", "v", "C-w", "l")
        expect("Ctrl-W h", "Return to the left")
        tm("resize-window", "-x", "60", "-y", "18")
        expect("RIGHT ACTIVE", "Ctrl-W h")
        send("C-w", "h")
        expect("LEFT ACTIVE", "Ctrl-W o")
        send("C-w", "o")
        tm("resize-window", "-x", "105", "-y", "26")
        expect("Mirror Wraith slain")
        send("Enter")
        expect("FINAL BOSS", "The Red King", "? hint")
        send("?")
        expect("Move onto", absent="? hint")
        send("jgccjddAsun", "Escape")
        expect("DAWN BREAKS", "seal: sun", "Hunt complete")
        send("Enter")
        expect("Vesper Bat", "4 HP")
        tm("resize-window", "-x", "36", "-y", "10")
        expect("Move down", "4 HP")
        send("jlkh")
        expect("CLEAR", "Enter")
        send(":q!", "Enter")
        expect("unsaved untouched", absent="BLOOD HUNT")
        send("Space", "t", "jlkh", "Enter", "wwx", "Enter", "Asun", "Escape")
        expect("Pale Maw slain")
        send("Enter", "ddu", "C-r", "Enter", "/hex", "Enter", "ndd", "Enter",
             "gccjVjd", "Enter", "C-w", "v")
        expect("LEFT ACTIVE")
        send(":q!", "Enter")
        expect("unsaved untouched", absent="BLOOD HUNT")
        assert original.read_text() == "untouched"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        editor.root = Path(tmp)
        play(editor.root)
    print("Eight hunts, mistakes, retry, resume, replay and original buffer passed.")
