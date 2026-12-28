"""Compare terminal pixels with a real Neoblood Kitty graph. No workflow is run."""
import fcntl
import os
import re
import struct
import termios
import tty
from tempfile import TemporaryDirectory

from graphics_pty import ROOT, frames, read, session, wait_for


def reports():
    saved = termios.tcgetattr(0)
    try:
        tty.setcbreak(0, termios.TCSANOW)
        os.write(1, b"\x1b[16t\x1b[14t")
        data = read(0, .35)
    finally:
        termios.tcsetattr(0, termios.TCSANOW, saved)
    return {m[1]: m[0] for m in re.finditer(rb"\x1b\[([64]);\d{1,5};\d{1,5}t", data)}


def cell(reply, cols=1, rows=1):
    if not reply:
        return 0, 0
    height, width = map(int, reply[4:-1].split(b";"))
    return width / cols, height / rows


def capture(size, replies):
    # Replay the same PTY size, and only relay a geometry response if requested.
    with TemporaryDirectory() as home, session(
        args=("--demo",), quit_keys=b"eq", winsize=size, HOME=home,
        TERM=os.getenv("TERM", "xterm-ghostty"), TERM_PROGRAM=os.getenv("TERM_PROGRAM", ""),
        NEOBLOOD_GRAPHICS="1", NEOBLOOD_MOTION="0", RENDER_CELL=os.getenv("RENDER_CELL", "")
    ) as fd:
        wait_for(fd, b"\x1b8")
        os.write(fd, b" af")
        data = wait_for(fd, b"\x1b8")
        if b"\x1b[16t" in data and replies:
            os.write(fd, replies.get(b"6") or replies[b"4"])
            data += read(fd, .6)
        packets = [info for info, _ in frames(data) if info["f"] == "24"]
        if not packets:
            raise SystemExit("No graph image. Check the window size and run make.")
        return packets[-1], b"Equal" in data.split(b"\x1b_G", 1)[0]


def main():
    if not os.isatty(0) or not os.isatty(1):
        raise SystemExit("Run directly in the terminal displaying the graph.")
    if not (ROOT / "neoblood").is_file():
        raise SystemExit("Build the editor with make first.")
    size = fcntl.ioctl(0, termios.TIOCGWINSZ, bytes(8))
    rows, cols, width, height = struct.unpack("HHHH", size)
    if cols < 108 or rows < 28:
        raise SystemExit(f"Window is {cols}x{rows}. Enlarge to at least 108x28 and retry.")
    replies = reports()
    measured = width / cols, height / rows
    direct = cell(replies.get(b"6"))
    area = cell(replies.get(b"4"), cols, rows)
    print("Terminal", os.getenv("TERM_PROGRAM", "?"), os.getenv("TERM_PROGRAM_VERSION", "?"),
          os.getenv("TERM", "?"), "RENDER_CELL", os.getenv("RENDER_CELL") or "auto")
    print(f"Grid {cols}x{rows}  PTY {width}x{height} px")
    for label, (x, y) in [("PTY", measured), ("CSI 16t", direct), ("CSI 14t", area)]:
        print(f"{label} cell {x:.2f}x{y:.2f} px" if x and y else f"{label} size unavailable")
    info, native = capture(size, replies)
    w, h, c, r = (int(info[k]) for k in ("s", "v", "c", "r"))
    print(f"Graph {w}x{h} px in {c}x{r} cells  labels", "terminal" if native else "bitmap")
    x, y = next((p for p in (direct, measured, area) if min(p) > 0), (0, 0))
    if x and y:
        print(f"Target {x*c:.0f}x{y*r:.0f} px  display/source {x*c/w:.3f}x {y*r/h:.3f}x")
    else:
        print("Cannot establish display scale without terminal measurements.")


if __name__ == "__main__":
    main()
