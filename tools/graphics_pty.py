"""Check real terminal packets in a PTY. No GPU, emulator or agent required."""
import base64
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
from select import select
import struct
import subprocess
import termios
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]


def resize(fd, cols, rows, cell_w=0, cell_h=0):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, cols * cell_w, rows * cell_h))


def read(fd, seconds):
    buf = bytearray()
    until = time.monotonic() + seconds
    while select([fd], [], [], max(0, until - time.monotonic()))[0]:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        buf.extend(chunk)
    # A time slice can end inside the first base64 chunk. Finish the editor's
    # save-cursor / restore-cursor envelope before handing it to frames().
    deadline = time.monotonic() + 5
    start = buf.rfind(b"\x1b7")
    while start >= 0 and buf.find(b"\x1b8", start) < 0:
        left = deadline - time.monotonic()
        if left <= 0 or not select([fd], [], [], left)[0]:
            raise AssertionError("incomplete graphics packet")
        chunk = os.read(fd, 65536)
        if not chunk:
            raise AssertionError("EOF inside graphics packet")
        last = len(buf) - 1
        buf.extend(chunk)
        start = max(last, buf.rfind(b"\x1b7", last))
    return bytes(buf)


def frames(data):
    """Join Kitty chunks and validate the decoded frame size and encoding."""
    parts = []
    for header, chunk in re.findall(rb"\x1b_G([^;\\\x1b]+);([a-zA-Z0-9+/=]*)\x1b\\", data):
        attrs = dict(field.split("=") for field in header.decode().split(","))
        if not parts:
            assert attrs.get("a") == "T", ("orphan graphics continuation", header)
            first = attrs
        parts.append(chunk)
        if attrs["m"] == "0":
            raw = zlib.decompress(base64.b64decode(b"".join(parts), validate=True))
            assert len(raw) == int(first["s"]) * int(first["v"]) * int(first["f"]) // 8
            yield first, raw
            parts.clear()
    assert not parts, "incomplete frame"


@contextmanager
def session(cols=108, rows=28, args=(), quit_keys=b"q", winsize=None, **env):
    master, slave = os.openpty()
    if winsize is None:
        resize(slave, cols, rows)
    else:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, winsize)
    cfg = dict(os.environ, RENDER_CELL="", RENDER_DISPLAY_CELL="", TERM="xterm-kitty", TERM_PROGRAM="kitty", NO_COLOR="",
               COLORTERM="truecolor", NEOBLOOD_GRAPHICS="auto", NEOBLOOD_MOTION="1")
    for key in ("TMUX", "STY", "ZELLIJ", "SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "MOSH_CONNECTION",
                "BLOOD_TERM_GLYPHS", "OPENTUI_GLYPHS"):
        cfg.pop(key, None)
    cfg.update(env)
    proc = subprocess.Popen([ROOT / "neoblood", *args], stdin=slave, stdout=slave, stderr=slave, env=cfg)
    try:
        yield master
        os.write(master, quit_keys)
        wait_for(master, b"\x1b[?1049l")
        assert proc.wait(timeout=3) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        os.close(master)
        os.close(slave)


def wait_for(fd, marker, count=1):
    data = b""
    end = time.monotonic() + 5
    while data.count(marker) < count:
        assert time.monotonic() < end, (marker, data[-100:])
        data += read(fd, 0.04)
    return data
