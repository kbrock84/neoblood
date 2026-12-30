"""Exercise the native PTY through the editor, with an isolated outer terminal."""
import os
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory
from time import sleep

import extensions
from extensions import expect, repo, send, tm


def normal():
    send("C-\\", "C-n")
    expect("NORMAL", "scrollback")


def run(command):
    tm("send-keys", "-l", command)
    send("Enter")


def check(root):
    (root / "note.txt").write_text("original file\n")
    tm("new-session", "-d", "-x", "94", "-y", "20",
       f"HOME={quote(str(root))} SHELL=/bin/sh PS1='SHELL$ ' "
       f"{quote(str(repo / 'neoblood'))} note.txt; echo CLOSED; sleep 5")
    try:
        expect("NORMAL", "original file")
        run(":term")
        expect("TERMINAL", "SHELL$", "original file")
        run("stty size")
        expect("8 94")
        tm("resize-window", "-x", "110", "-y", "28")
        expect("TERMINAL")
        run("stty size")
        expect("12 110")
        run("echo $$ > shell.pid; kept=alive; sleep 30")
        sleep(.2)
        send("C-c")
        run("echo shell-$kept")
        expect("shell-alive")
        tm("set-buffer", "echo pasted-$kept")
        tm("paste-buffer", "-p")
        send("Enter")
        expect("pasted-alive")
        run("sleep 1; echo background-$kept")
        normal()
        send("Space", "wk")
        expect("EDIT   /   note.txt", "background-alive")
        send("A", " edited", "Escape")
        expect("NORMAL", "original file edited")
        send("Space", "wj")
        expect("NORMAL", "scrollback", "background-alive")
        send("i")
        expect("TERMINAL")
        normal()
        send("Space", "bt")
        expect("original file edited", "[Terminal", absent="scrollback")
        run(":qa")
        expect("Terminal running")
        send("Space", "bt")
        expect("TERMINAL")
        run("echo restored-$kept")
        expect("restored-alive")
        normal()
        run(":q")
        expect("original file edited", "[Terminal", absent="scrollback")
        send("Space", "fbterminal")
        expect("BUFFERS", "[Terminal", "Running")
        send("Enter")
        expect("scrollback", "restored-alive")
        run(":bd!")
        expect("original file edited", absent="[Terminal")
        pid = int((root / "shell.pid").read_text())
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError("Deleted terminal still running")
        run(":vert term stty size; seq 1 2500; exit 7")
        expect("Exit 7", "2500", "original file edited")
        send("gg")
        expect("1454", "1477")  # 1024 saved rows plus 24 visible, including trailing newline
        send("yy")
        expect("Yanked")
        run(":w copy.txt")
        expect("Terminal is read-only")
        assert not (root / "copy.txt").exists()
        run(":q")
        expect("original file edited", absent="[Terminal")
        send("p")
        expect("1454", "original file edited")
        send("u")
        expect("original file edited", absent="1454")
        run(":vert terminal stty size")
        expect("24 55", "Exit 0")
        run(":q")
        run(":qa!")
        expect("CLOSED")
        assert (root / "note.txt").read_text() == "original file\n"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nb-term-") as tmp:
        extensions.root = Path(tmp)
        check(extensions.root)
        print("Terminal buffers, input routing, splits, background output, history and shutdown passed")
