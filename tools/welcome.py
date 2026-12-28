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
from tempfile import TemporaryDirectory
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]


def resize(fd, cols, rows, cell_w=0, cell_h=0):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, cols * cell_w, rows * cell_h))


def read(fd, seconds):
    buf = bytearray()
    until = time.monotonic() + seconds
    while select([fd], [], [], max(0, until - time.monotonic()))[0]:
        buf.extend(os.read(fd, 65536))
    return bytes(buf)


def frames(data):
    """Join Kitty chunks and validate the decoded frame size and encoding."""
    parts = []
    for header, chunk in re.findall(rb"\x1b_G([^;\\\x1b]+);([a-zA-Z0-9+/=]*)\x1b\\", data):
        attrs = dict(field.split("=") for field in header.decode().split(","))
        if not parts:
            first = attrs
        parts.append(chunk)
        if attrs["m"] == "0":
            raw = zlib.decompress(base64.b64decode(b"".join(parts), validate=True))
            assert len(raw) == int(first["s"]) * int(first["v"]) * int(first["f"]) // 8
            yield first, raw
            parts.clear()
    assert not parts, "incomplete frame"


@contextmanager
def session(cols=108, rows=28, args=(), quit_keys=b"q", **env):
    master, slave = os.openpty()
    resize(slave, cols, rows)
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


def entry_frame(fd, title):
    # A slow initial paint can put the first idle pose inside the old
    # 180 ms window. A pending splash frame can also arrive before the title.
    data = wait_for(fd, title).split(title, 1)[1]
    if b"f=24," not in data:
        data += wait_for(fd, b"f=24,")
    if b"\x1b8" not in data.split(b"f=24,", 1)[1]:
        data += wait_for(fd, b"\x1b8")
    return [a for a, _ in frames(data) if a["f"] == "24"]


with session() as fd:
    data = wait_for(fd, b"f=24,")
    # Flood input while the drop is splitting. Input wakes cannot set the frame rate.
    for _ in range(36):
        os.write(fd, b"j")
        data += read(fd, 0.008)
    # Full frames at startup, after the split, and once the drips settle.
    remaining = 3 - data.count(b"f=24,")
    if remaining > 0:
        data += wait_for(fd, b"f=24,", remaining)
    data += read(fd, 0.12)
    images = list(frames(data))
    # At most one initial frame, 19 fast intervals, then 58 slow intervals.
    assert 3 <= len(images) <= 78
    # Check the lowest opaque row in the underline overlays as the drops grow.
    depths = [raw[3::4].rfind(b"\xff") // int(meta["s"]) for meta, raw in images
              if meta["f"] == "32" and meta["r"] == "5"]
    assert depths and depths[-1] > depths[0] + 25, depths
    assert images[0][0]["s"] == "960" and images[-1][0]["v"] == "320"
    assert images[0][1] != images[-1][1] and images[-1][0]["f"] == "24"
    assert not read(fd, 0.15), "writes after animation"
    os.write(fd, b"d")
    data = wait_for(fd, b"f=24,") + read(fd, 0.06)
    assert b"a=d,d=I" in data and b":tasks" in data
    (flow, _), = frames(data)
    assert flow["r"] == "4"
    os.write(fd, b"j")
    assert b"_G" not in wait_for(fd, b"6:")  # editing does not resend artwork
    resize(fd, 80, 24)
    assert b"80x24" in wait_for(fd, b"a=d,d=I")
    resize(fd, 148, 25)
    wait_for(fd, b"f=24,")
    os.write(fd, b" z")
    wait_for(fd, b"a=d,d=I")


with session() as fd:
    wait_for(fd, b"r=5,", 10)
    os.write(fd, b"n")
    data = wait_for(fd, b"Scratch only")
    assert b"a=d,d=I" in data and not read(fd, 0.16), "animation continued in editor"


# Noctty's CSI 16 t response is height first. A 40x4 placement should map
# one-to-one to pixels even when winsize only reports columns and rows.
with session(132, 27, args=("--demo",)) as fd:
    data = wait_for(fd, b"\x1b8")
    assert b"\x1b[16t" in data
    (flow, _), = frames(data)
    assert (flow["s"], flow["v"]) == ("800", "160")
    os.write(fd, b"\x1b[6;999;999t")
    assert not read(fd, 0.08), "unbounded cell size"
    os.write(fd, b"\x1b[6;29")
    time.sleep(0.055)  # A WSL read can split the reply past the Escape timeout.
    os.write(fd, b";13tj")
    data = wait_for(fd, b"\x1b8")
    assert b"6:" in data and b"a=d,d=I" in data
    (flow, rgb), = frames(data)
    assert (flow["s"], flow["v"]) == ("520", "116")
    # The Inspect disc is round, and the arrow shaft occupies three solid rows.
    red = bytes.fromhex("ff263b")
    disc = [(x, y) for y in range(116) for x in range(66)
            if rgb[(y*520+x)*3:(y*520+x+1)*3] == red]
    xs, ys = zip(*disc)
    assert max(xs) - min(xs) == max(ys) - min(ys)
    assert rgb[100*3::520*3].count(255) == 3
    resize(fd, 132, 27, 11, 23)
    data = wait_for(fd, b"\x1b8")
    (flow, _), = frames(data)
    assert (flow["s"], flow["v"]) == ("440", "92") and b"\x1b[16t" not in data


with session(132, 27, args=("--demo",), RENDER_CELL="13x29", RENDER_DISPLAY_CELL="14x32") as fd:
    data = wait_for(fd, b"\x1b8")
    (flow, manual), = frames(data)
    assert b"\x1b[16t" not in data and manual == rgb


with session(NEOBLOOD_MOTION="0") as fd:
    data = wait_for(fd, b"f=24,") + read(fd, 0.32)
    assert [rgb for _, rgb in frames(data)] == [images[-1][1]], "reduced motion must show the final mark"


with session(80, 24, NEOBLOOD_GRAPHICS="0") as fd:
    data = wait_for(fd, b"Key guide")
    assert b"_G" not in data and "▀".encode() in data
    assert "▀".encode() in read(fd, 0.75), "missing half-block animation"


# Captured from Windows Terminal over WSL. Resolve both queries even when
# the environment lacks WT_SESSION and the responses span separate reads.
sixel = b'\x1bP0;1;0q"1;1;'
da1 = b"\x1b[?61;4;6;7;14;21;22;23;24;28;32;42;52c"
win = dict(TERM="xterm-256color", TERM_PROGRAM="", WT_SESSION="", NEOBLOOD_MOTION="0")
# At 121 columns the graph is 36 cells wide. The terminal must always
# receive 360x80, even when the visible cells are taller than its virtual ones.
def preview_packet(fd, report):
    os.write(fd, report)
    packet = wait_for(fd, b"\x1b\\\x1b8").split(sixel, 1)[1]
    assert packet.startswith(b"360;80#")
    return packet.split(b"\x1b\\", 1)[0]


with TemporaryDirectory() as folder:
    profile = Path(folder) / ".config/neoblood/sixel-display-cell"
    profile.parent.mkdir(parents=True)
    preview = dict(win, HOME=folder, args=("--demo",))
    with session(121, 34, **preview) as fd:
        wait_for(fd, b"\x1b[14t")
        original = preview_packet(fd, da1 + b"\x1b[6;20;10t")
        # A fresh PTY measurement and the virtual reply can disagree.
        resize(fd, 121, 34, 14, 32)
        wait_for(fd, b"\x1b[14t")
        measured = preview_packet(fd, b"\x1b[6;20;10t")
        assert original != measured
    profile.write_text("14x32\n")
    with session(121, 34, **preview) as fd:
        wait_for(fd, b"\x1b[14t")
        os.write(fd, da1 + b"\x1b[4;680;")
        time.sleep(.05)
        assert preview_packet(fd, b"1210t") == measured
        assert not read(fd, .12), "static preview repainted"
    with session(121, 34, RENDER_DISPLAY_CELL="10x20", **preview) as fd:
        wait_for(fd, b"\x1b[14t")
        assert preview_packet(fd, da1 + b"\x1b[6;20;10t") == original


with session(100, 24, quit_keys=b":q!\r", **win) as fd:
    data = wait_for(fd, b"Tutor")
    assert b"\x1b[c" in data and b"\x1b[16t" in data and sixel not in data
    os.write(fd, da1[:8])
    time.sleep(.05)
    os.write(fd, da1[8:] + b"\x1b[6;20;")
    time.sleep(.05)
    os.write(fd, b"10t")
    splash = wait_for(fd, b"\x1b\\\x1b8")
    assert sixel + b"900;300#" in splash and b"\x1b_G" not in splash
    os.write(fd, b"t")
    board_packet = wait_for(fd, b"\x1b\\\x1b8")
    assert sixel + b"600;360#" in board_packet and b"\x1b_G" not in board_packet
    os.write(fd, b"?")
    hidden = wait_for(fd, b"Gold first")
    assert sixel not in hidden
    os.write(fd, b"\x1b")
    assert sixel + b"600;360#" in wait_for(fd, b"\x1b\\\x1b8")
    os.write(fd, b":set")
    assert sixel not in wait_for(fd, b"set")
    os.write(fd, b"\x1b")
    read(fd, .1)
    resize(fd, 111, 28, 14, 28)
    assert sixel + b"840;504#" in wait_for(fd, b"\x1b\\\x1b8")
    resize(fd, 128, 40)
    assert sixel not in wait_for(fd, b"\x1b[16t")
    os.write(fd, b"\x1b[6;20;10t")
    assert sixel + b"900;540#" in wait_for(fd, b"\x1b\\\x1b8")
    resize(fd, 50, 15)
    assert sixel not in read(fd, .24)

with session(100, 24, NEOBLOOD_GRAPHICS="sixel", RENDER_CELL="10x20", **win) as fd:
    data = wait_for(fd, b"\x1b\\\x1b8")
    assert sixel + b"900;300#" in data and b"\x1b[16t" not in data

with session(100, 24, **win) as fd:
    wait_for(fd, b"Tutor")
    os.write(fd, b"\x1b[6;20;10t\x1b[?6c?")
    assert sixel not in wait_for(fd, b"Back to start")


with session(NO_COLOR="1") as fd:
    data = wait_for(fd, b"Key guide")
    assert b"_G" not in data and "▀".encode() not in data


for motion in ("0", "1"):
    with session(100, 24, quit_keys=b":q!\r", NEOBLOOD_MOTION=motion) as fd:
        wait_for(fd, b"Tutor")
        os.write(fd, b"t")
        board = entry_frame(fd, b"Vesper Bat")
        assert board and board[0]["i"] == "2200"
        assert len(board) == 1 and board[0]["c"] == "60" and board[0]["r"] == "18"
        if motion == "1":
            poses = [a for a, _ in frames(read(fd, 1.6))]
            assert poses and all(a["f"] == "32" for a in poses)
        os.write(fd, b"l")
        crops = list(frames(read(fd, .55)))
        # Interpolating sparse alpha over the retained sprite leaks its outline.
        assert all(raw[3::4] == b"\xff" * (len(raw)//4) for _, raw in crops)
        steps = [a for a, _ in crops]
        assert steps and all(a["f"] == "32" and int(a["c"]) < 60 for a in steps)
        assert (len(steps) > 1) == (motion == "1")
        idle = read(fd, .65)
        assert bool(list(frames(idle))) == (motion == "1")
        os.write(fd, b"4lx")
        impact = read(fd, .62)
        assert len(list(frames(impact))) >= (2 if motion == "1" else 1)
        assert not read(fd, .16)
        os.write(fd, b"?")
        hidden = wait_for(fd, b"Gold first") + read(fd, .15)
        assert b"a=d,d=I,i=220" in hidden
        os.write(fd, b"\x1b")
        restored = wait_for(fd, b"i=2200,p=1") + read(fd, .14)
        assert any(a["f"] == "24" and a["c"] == "60" for a, _ in frames(restored))
        resize(fd, 50, 15)
        wait_for(fd, b"a=d,d=I,i=220")
        resize(fd, 128, 40)
        wait_for(fd, b"c=90,r=27,i=2200")
        read(fd, .2)


with session(100, 26, quit_keys=b":q!\r") as fd:
    wait_for(fd, b"Tutor")
    os.write(fd, b":Practice\r")
    assert len(entry_frame(fd, b"FIRST CUT")) == 1
    os.write(fd, b"j")
    slash = wait_for(fd, b"Lowercase L") + read(fd, .43)
    assert len(list(frames(slash))) >= 2
    os.write(fd, b" ")
    wait_for(fd, b"Key guide")
    os.write(fd, b"\x1b")
    restored = wait_for(fd, b"Move right") + read(fd, .32)
    assert len(list(frames(restored))) == 1


with session(NO_COLOR="1", quit_keys=b":q!\r") as fd:
    wait_for(fd, b"Tutor")
    os.write(fd, b":Practice\r")
    wait_for(fd, b"FIRST CUT")
    os.write(fd, b"jjjA learner")
    wait_for(fd, b"learner")
    os.write(fd, b"\x1b")
    wait_for(fd, b"NORMAL")


with session(36, 10, quit_keys=b":q!\r") as fd:
    data = wait_for(fd, b"Key guide")
    assert b"NEOBLOOD" in data and b"New scratch" in data and b"_G" not in data
    os.write(fd, b"?")
    wait_for(fd, b"Back to start")
    os.write(fd, b"\x1b")
    wait_for(fd, b"Key guide")
    os.write(fd, b"n")
    data = wait_for(fd, b"Scratch only")
    assert b":tasks" not in data
    os.write(fd, b"ihello")
    wait_for(fd, b"hello")
    resize(fd, 30, 8)
    wait_for(fd, b"Resize")
    os.write(fd, b"q")
    assert not read(fd, 0.12)
    resize(fd, 80, 24)
    wait_for(fd, b"hello")
    os.write(fd, b"\x1b")
    wait_for(fd, b"NORMAL")
    os.write(fd, b"q")
    wait_for(fd, b"Unsaved!")


# On Windows Terminal, the graphic and its native labels must agree on the
# viewport, including after a resize. The preview has no queued jobs.
with session(121, 44, args=("--demo",), quit_keys=b"eq", **win) as fd:
    wait_for(fd, b"\x1b[16t")
    os.write(fd, da1 + b"\x1b[6;20;10t")
    wait_for(fd, b"\x1b8")
    os.write(fd, b" af")
    for cols, rows in ((121, 44), (108, 28)):
        if cols == 108:
            resize(fd, cols, rows)
            wait_for(fd, b"\x1b[16t")
            os.write(fd, b"\x1b[6;20;10t")
        data = wait_for(fd, b"\x1b8")
        header = sixel + f"{cols*10};{(rows-11)*20}#".encode()
        assert data.count(header) == 1
        labels = data.split(header)[1].split(b"\x1b\\", 1)[1].split(b"\x1b8")[0]
        assert all(word in labels for word in (b"Snapshot", b"Underflow", b"80 columns", b"blood test"))
        assert b"queued" not in labels and "▀".encode() not in labels
        for row, col in re.findall(rb"\x1b\[(\d+);(\d+)H", labels):
            assert 9 <= int(row) <= rows - 3 and 1 <= int(col) <= cols
        assert not read(fd, .12), "idle SIXEL graph should not repaint"


# The full-screen demo preview is the same graph layer as an attached run.
# Its bounds leave room for shortcuts. A resize must retire the whole image.
with session(108, 28, args=("--demo",), quit_keys=b"eq", RENDER_CELL="11x23") as fd:
    wait_for(fd, b"\x1b8")
    os.write(fd, b" af")
    data = wait_for(fd, b"\x1b8")
    assert b"Demo preview" in data and b"\x1b[9;1H" in data
    (info, image), = frames(data)
    assert (info["s"], info["v"], info["r"]) == ("1188", "391", "17")
    assert bytes.fromhex("f4e9d7") in image
    assert not read(fd, .12), "idle preview should not repaint"
    resize(fd, 107, 28)
    data = wait_for(fd, b"a=d,d=I")
    assert b"Snapshot" in data and b"f=24," not in data
    resize(fd, 132, 36)
    data = wait_for(fd, b"\x1b8")
    (info, _), = frames(data)
    assert (info["s"], info["v"]) == ("1452", "575")

print("Welcome, workflow graph, patches, cleanup, reduced motion, text fallback and scratch passed.")
