"""Drive a real terminal in an isolated tmux server and compare one edit to Nvim."""
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from time import monotonic, sleep

root = Path(__file__).resolve().parents[1]
trace = "llxiQ"
reference = run(
    ["nvim", "--clean", "-i", "NONE", "-n", "--headless",
     "+lua vim.api.nvim_set_current_line('    cols - gutter')",
     "+lua vim.api.nvim_win_set_cursor(0, {1, 4})",
     f"+execute \"normal! {trace}\\<Esc>\"",
     "+lua io.stdout:write(vim.api.nvim_get_current_line():sub(5) .. '|' .. vim.fn.col('.'))",
     "+qa!"],
    text=True, capture_output=True, check=True, timeout=5
)
expected, col = reference.stdout.strip().split("|")
assert (expected, col) == ("coQs - gutter", "7")

with TemporaryDirectory(prefix="nb-term-", dir="/tmp") as tmp:
    def tmux(*args):
        return check_output(["tmux", "-S", tmp + "/socket", "-f", "/dev/null", *args],
                            cwd=root, text=True, timeout=5)

    def expect(*parts, absent=()):
        deadline = monotonic() + 3
        while monotonic() < deadline:
            screen = tmux("capture-pane", "-p")
            if all(s in screen for s in parts) and all(s not in screen for s in absent):
                return screen
            sleep(0.04)
        raise AssertionError((parts, screen))

    tmux("new-session", "-d", "-x", "150", "-y", "28",
         "./neoblood --demo && echo RESTORED && sleep 5")
    try:
        expect("OUTLINE", "ACP   /   :tasks", "Review pending")
        tmux("send-keys", trace, "Escape")
        expect("5:" + col, expected, "STALE")
        tmux("send-keys", "y")
        expect("Stale", expected)
        tmux("send-keys", "u", "u", "p", "y")
        expect("Applied in memory", "cols - std.num.min")
        tmux("resize-window", "-x", "80", "-y", "24")
        expect("80x24", "cols - std.num.min", "ACP", absent=("OUTLINE",))
        tmux("send-keys", "Space", "z")
        expect("NORMAL", "80x24", "cols - std.num.min", absent=(":tasks",))
        tmux("resize-window", "-x", "32", "-y", "8")
        expect("Resize to")
        tmux("send-keys", "q")
        expect("RESTORED")
    finally:
        tmux("kill-server")
print("Nvim trace, stale edit, undo, approval, resize, focus and quit passed.")
