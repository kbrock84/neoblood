"""Check real terminal packets in a PTY. No GPU, emulator or agent required."""
import os
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import time

from graphics_pty import frames, read, resize, session, wait_for


def entry_frame(fd, title):
    # A slow initial paint can put the first idle pose inside the old
    # 180 ms window. A pending splash frame can also arrive before the title.
    data = wait_for(fd, title).split(title, 1)[1]
    if b"f=24," not in data:
        data += wait_for(fd, b"f=24,")
    if b"\x1b8" not in data.split(b"f=24,", 1)[1]:
        data += wait_for(fd, b"\x1b8")
    return [a for a, _ in frames(data) if a["f"] == "24"]


with session(NEOBLOOD_HISTORY="0") as fd:
    data = wait_for(fd, b"f=24,")
    assert b"Agent workspace" in data and b"Review demo" not in data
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
    assert not read(fd, .15), "the old demo key left the welcome screen"
    os.write(fd, b"a")
    data = wait_for(fd, b"Build a workflow") + read(fd, .1)
    assert b"a=d,d=I" in data and b"AGENTS  /  BRAKI" in data
    assert b"demo" not in data.lower() and not list(frames(data))
    os.write(fd, b"\x1b")
    data = wait_for(fd, b"NORMAL")
    assert b"scratch" in data.lower() and b"viewport.blood" not in data


with session(args=("--demo",)) as fd:
    data = wait_for(fd, b"f=24,") + read(fd, 0.06)
    assert b":tasks" in data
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
    # Stall across a complete 150 ms host poll. The packet must stay buffered
    # and the trailing j must still arrive as a normal motion.
    assert not read(fd, 0.22), "partial size reply leaked into the editor"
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


def expand_runs(data):
    # The terminal encoder may use CSI REP for contiguous stencil strokes.
    return re.sub(rb"([ -~])\x1b\[(\d+)b", lambda m: m[1] * (1 + int(m[2])), data)


def ascii_only(data):
    assert data.isascii() and b"\x1b_G" not in data and b"\x1bP" not in data, data[:120]


# The large mark keeps both lobes and the eight-cell bar of the B visible.
for cols, rows in [(110, 18), (130, 32), (180, 42)]:
    with session(cols, rows, NEOBLOOD_GRAPHICS="0", NEOBLOOD_MOTION="0") as fd:
        data = wait_for(fd, b"Browse files")
        ascii_only(data)
        mark = expand_runs(data)
        assert b"%%%%%%%%" in mark and b"##########" in mark and b"Key guide" in mark

with session(72, 15, NEOBLOOD_GRAPHICS="0", NEOBLOOD_MOTION="0") as fd:
    mark = expand_runs(wait_for(fd, b"Browse files"))
    ascii_only(mark)
    assert b"%%%%%%" in mark and mark.count(b"#######") >= 2

# No pixel protocol or half blocks, including while probing an unknown terminal.
with session(80, 24, TERM="xterm-256color", TERM_PROGRAM="") as fd:
    data = wait_for(fd, b"Key guide")
    scratch = read(fd, .45)
    drips = read(fd, 4.35)
    ascii_only(data + scratch + drips)
    assert b"######" in expand_runs(data) and b"=" in scratch
    assert b"=" not in drips, "scratch continued into the slow drip phase"
    assert b"|" in drips and b"o" in drips, "missing falling beads"
    assert not read(fd, .2), "ASCII mark must stop drawing when settled"


for options in (dict(NO_COLOR="1"), dict(TMUX="/tmp/tmux-test,1,0"), dict(NEOBLOOD_GRAPHICS="0")):
    with session(80, 24, NEOBLOOD_MOTION="0", **options) as fd:
        data = wait_for(fd, b"Key guide")
        ascii_only(data)
        assert b"######" in expand_runs(data) and b"...-==//" in data
        assert not read(fd, .25), "still mark should need only one paint"


with session(80, 24, NEOBLOOD_GRAPHICS="0", quit_keys=b":q!\r") as fd:
    ascii_only(wait_for(fd, b"Key guide"))
    resize(fd, 40, 13)
    ascii_only(wait_for(fd, b"|\\| |_"))
    resize(fd, 36, 10)
    data = wait_for(fd, b"Key guide")
    ascii_only(data)
    assert b"//  N E O" in data and b"New scratch" in data
    os.write(fd, b"n")
    wait_for(fd, b"Scratch only")
    assert not read(fd, .35), "ASCII animation continued in editor"


with session(100, 24, NEOBLOOD_MOTION="0") as fd:
    wait_for(fd, b"\x1b8")
    resize(fd, 40, 13)
    data = wait_for(fd, b"a=d,d=I")
    assert b"|\\| |_" in data and b"f=24," not in data
    resize(fd, 100, 24)
    wait_for(fd, b"f=24,")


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
        # The resize paints once with PTY pixels before the terminal replies.
        # The query and this provisional image may arrive in separate reads.
        interim = wait_for(fd, b"\x1b[14t")
        if b"\x1b\\\x1b8" not in interim:
            interim += wait_for(fd, b"\x1b\\\x1b8")
        assert sixel + b"504;128#" in interim, interim[:150]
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
    lesson = wait_for(fd, b"\x1b\\\x1b8")
    assert b"MOVE AND STRIKE" in lesson and sixel + b"380;380#" in lesson
    os.write(fd, b" ")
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

# An oversized raster must fall back once. A stale SIXEL placement used to
# invalidate every text frame and spin after the second cut completed.
with session(130, 31, TERM="xterm-256color", TERM_PROGRAM="",
             NEOBLOOD_GRAPHICS="sixel", RENDER_CELL="64x128") as fd:
    data = wait_for(fd, b"Browse files") + read(fd, .25)
    ascii_only(data)
    assert data.count(b"Browse files") <= 2, "SIXEL fallback kept repainting the menu"
    assert b"######" in expand_runs(data)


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
        portrait = entry_frame(fd, b"MOVE AND STRIKE")
        assert len(portrait) == 1 and portrait[0]["i"] != "2200"
        assert not list(frames(read(fd, .35)))
        os.write(fd, b" ")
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


# The compact ASCII welcome uses the same shortcut and accepts it mid-animation.
with session(36, 10, NEOBLOOD_GRAPHICS="0", NEOBLOOD_HISTORY="0", quit_keys=b"eq") as fd:
    data = wait_for(fd, b"Key guide")
    assert b"Agent workspace" in data
    os.write(fd, b"a")
    data = wait_for(fd, b"Build a workflow")
    assert b"AGENTS  /  BRAKI" in data and b"demo" not in data.lower()
    assert not read(fd, .25), "splash kept painting over the workspace"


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

# Actual Ghostty report on Apple Silicon. The window includes an extra
# padding pixel, and the graph used to encode 7x14 instead of 17x34 per cell.
with session(args=("--demo",), quit_keys=b"eq", TERM="xterm-ghostty", TERM_PROGRAM="ghostty",
             winsize=struct.pack("HHHH", 106, 393, 6682, 3604)) as fd:
    wait_for(fd, b"\x1b8")
    os.write(fd, b" af")
    data = wait_for(fd, b"\x1b8")
    (info, raw), = frames(data)
    assert int(info["s"]) == int(info["c"]) * 17 and int(info["v"]) == int(info["r"]) * 34, info
    assert int(info["s"])*int(info["v"]) <= 4_000_000
    assert b"\x1b[43;104H" in data and bytes.fromhex("f4e9d7") in raw
    assert not read(fd, .12), "idle graph should not repaint"
    resize(fd, 108, 28, 11, 23)
    data = wait_for(fd, b"\x1b8")
    (info, _), = frames(data)
    assert (info["s"], info["v"]) == ("1188", "391") and b"a=d,d=I" in data

print("Welcome, workflow graph, patches, cleanup, reduced motion, text fallback and scratch passed.")
