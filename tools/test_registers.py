"""Yank and put across real buffers. Capture OSC 52 inside a private PTY."""
from base64 import b64encode
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from graphics_pty import read, session, wait_for


def send(keys):
    os.write(fd, keys.encode())


def written(path, text):
    end = time.monotonic() + 5
    while path.read_text() != text:
        assert time.monotonic() < end, (path.name, path.read_text(), text)
        read(fd, .04)


def copied(text):
    packet = b"\x1b]52;c;" + b64encode(text.encode()) + b"\x07"
    wait_for(fd, packet)


with TemporaryDirectory(prefix="nb-yank-") as folder:
    root = Path(folder)
    first, second = root / ".zshrc", root / ".bashrc"
    first.write_text("export PATH=local\ncafé\n")
    second.write_text("end\n")
    with session(args=[first], HOME=folder, NEOBLOOD_GRAPHICS="0", quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"NORMAL")
        send('"ayy:e ~/.bashrc\rP:w\r')
        data = wait_for(fd, b"Saved")
        assert b"\x1b]52;" not in data
        assert second.read_text() == "export PATH=local\nend\n"
        send("jyiw:other\rP:w\r")
        written(first, "endexport PATH=local\ncafé\n")
        send('gg0"ap:w\r')
        written(first, "endexport PATH=local\nexport PATH=local\ncafé\n")
        send("gg2j0v3l y")
        copied("café")
        send("gg y")
        copied("endexport PATH=local\n")
        send(":other\rP:w\r")
        written(second, "export PATH=local\nendexport PATH=local\nend\n")

    first.write_text("ab12cd\nef34gh\n")
    second.write_text("XY\nZZ\n")
    with session(args=[first], HOME=folder, NEOBLOOD_GRAPHICS="0", quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"NORMAL")
        send("2l\x16jl y")
        copied("12\n34")
        send(":vsplit ~/.bashrc\rp:w\r")
        written(second, "X12Y\nZ34Z\n")

    first.write_text("export PATH=local\n")
    second.write_text("end\n")
    with session(args=[first], HOME=folder, NEOBLOOD_GRAPHICS="0", quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"NORMAL")
        send("gcc:w\r")
        written(first, "# export PATH=local\n")
        send("yy:vsplit ~/.bashrc\rP:w\r")
        written(second, "# export PATH=local\nend\n")
        send(":files ~\r")
        wait_for(fd, b".zshrc")
        send("qG0yiw:q\r:e!\r0p:w\r")
        written(first, "#end export PATH=local\n")

print("Cross-buffer registers, Unicode selection and clipboard packets passed")
