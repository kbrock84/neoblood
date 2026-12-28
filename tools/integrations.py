"""Exercise real editor commands and real child processes in temporary workspaces."""
import json
import os
from pathlib import Path
from shlex import quote
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

repo = Path(__file__).resolve().parents[1]
server_id = 0
sys.path.insert(0, str(repo / "adapters"))
from language import position

assert position("x\n😀z", 6) == {"line": 1, "character": 2}


def tm(*args):
    return check_output(["tmux", "-S", str(root / f"sock-{server_id}"), "-f", "/dev/null", *args],
                        cwd=root, text=True, timeout=5)


def send(*args):
    tm("send-keys", *args)


def command(cmd):
    send(cmd, "Enter")


def expect(*parts, timeout=15, absent=""):
    end = monotonic() + timeout
    while monotonic() < end:
        grid = tm("capture-pane", "-p")
        if all(s in grid for s in parts) and (not absent or absent not in grid):
            return grid
        sleep(.05)
    raise AssertionError((parts, grid))


def start(args):
    # kill-server can return before tmux releases its socket.
    global server_id
    server_id += 1
    tools = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    tm("new-session", "-d", "-x", "132", "-y", "28",
       f"export HOME={quote(str(root))} BLOOD_HOME={quote(str(tools))}; "
       f"{quote(str(repo / 'neoblood'))} {args}; echo CLOSED; sleep 5")
    expect("NORMAL")


with TemporaryDirectory(prefix="nb-bridge-") as tmp:
    root = Path(tmp)
    (root / ".config/neoblood").mkdir(parents=True)
    (root / ".config/neoblood/tools.json").write_text(json.dumps({
        "extensions": {"delay": [sys.executable, "-c", "import time; time.sleep(20)"]}}))
    start("--demo")
    try:
        send("C-w","v","y")
        expect("Use :only", "VIEW")
        command(":only")
        expect("width guard")
        command(":extension")
        expect("PATCH", ":accept", "std.num.min", "Finished")
        send("x")
        expect("STALE", "NORMAL")
        command(":accept")
        expect("Stale / wrong")
        command(":reject")
        send("u")
        command(":extension")
        expect("PATCH", "Finished", "2 / 2")
        command(":accept")
        expect("Applied / u undo")
        send("u")
        command(":extension delay")
        expect("running")
        send("ilive", "Escape")
        expect("live    cols", "NORMAL", timeout=2)
        command(":cancel")
        expect("cancelled")
        command(":restart")
        expect("Stopped adapters")
        command(":extension")
        expect("No unchecked gutter")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")

    (root / "src").mkdir()
    (root / "package.blood").write_text('Package { name: "probe", entry: "probe.main", toolchain: "0.0.22" }\n')
    source = root / "src/main.blood"
    source.write_text("namespace probe\n\npub fn main() -> u8 { broken }\n")
    start("src/main.blood")
    try:
        send("C-w", "v", "3G", "2w", "K")
        expect("HOVER", "No documentation here", "VIEW   /", "EDIT   /")
        send("Escape")
        expect("Ctrl-W h j k l", "3:8", absent="HOVER")
        send("Space", "ch")
        expect("HOVER")
        send("Escape")
        expect("Ctrl-W h j k l", "3:8", absent="HOVER")
        send("C-w", "o", "gg", "A", "//local")
        expect("INSERT", "//local")
        send("Escape")
        expect("NORMAL")
        send("u")
        command(":lsp")
        expect("UTF-16", "unbound_name", "diagnostic")
        send("i//pending", "Escape")
        expect("STALE", "NORMAL")
        command(":restart")
        command(":symbols")
        expect("UTF-16", "Finished", "2 / 2")
        command(":hover")
        expect("HOVER", "No documentation here", "2 / 2", ":symbols")
        send("Escape")
        expect(":symbols", absent="HOVER")
        send(":q!", "Enter")
        expect("CLOSED")
        assert "pending" not in source.read_text()
    finally:
        tm("kill-server")

    config = root / ".config/neoblood/tools.json"
    peer = [sys.executable, str(repo / "tools/peer.py")]
    missing = [str(root / "missing-agent")]
    config.write_text(json.dumps({"agents": {"opencode": peer, "codex": peer,
        "my-agent": peer, "cursor": peer, "claude": [], "broken-agent": missing, "disabled-agent": False}}))
    start("--demo")
    try:
        # A cold focus only discovers clients. Neither startup nor choice sends a prompt.
        send("L", "i", "LocalL", "C-l")
        grid = expect("ACP PROVIDERS", "OpenCode", "Codex", "Cursor Agent", "my-agent", "Enter chat")
        assert "broken-agent" not in grid and "disabled-agent" not in grid
        send("C-h")
        expect("INSERT", "LocalL", "Esc normal")
        send("Escape")
        expect("LocalL", "NORMAL")
        send("C-l")
        expect("ACP PROVIDERS", "my-agent")
        send("my-agent", "Enter")
        expect("ACP my-agent  /  draft", "INSERT")
        send("C-h")
        expect("Ctrl-L resume draft")
        command(":cancel")
        expect("cancelled")
        send("C-l")
        expect("ACP PROVIDERS", "OpenCode")
        send("Enter", "firztx", "BSpace", "C-h")
        expect("Ctrl-L resume draft", "NORMAL")
        send("C-l")
        assert "firztx" not in expect("firzt", "Enter newline", "INSERT")
        send("Enter")
        expect("CHAT", "INSERT", "Enter newline", "firzt", "draft")
        tm("set-buffer", "café")
        tm("paste-buffer", "-p")
        expect("café")
        send("Escape")
        expect("Enter send", "NORMAL")
        send("gg0lllrs")
        expect("first", "café")
        send("u")
        expect("firzt")
        send("C-r")
        expect("first")
        command(":w")
        expect("Use Ctrl-H to run commands", "draft", "first")
        command(":q")
        expect("Ctrl-L resume draft")
        # Switching providers must never carry over or submit another draft.
        send("Space", "a", "c")
        expect("ACP codex", "reply in this session")
        send("C-l", "first", "Escape")
        assert "café" not in expect("Enter send", "first")
        send("Enter")
        expect("ACP codex  /  ready", "> first", "  one")
        send("i", "second", "Escape")
        expect("Enter send", "second")
        send("Enter")
        expect("two turns", "> second", "ready")
        send("Enter")
        expect("Empty message")
        send("Space", "a", "j")
        expect("OPEN CHATS", "+draft", "opencode", "codex", absent="my-agent")
        send("Escape")
        expect("Enter send", "two turns", absent="OPEN CHATS")
        send("C-h")
        send("Space", "a", "j")
        expect("OPEN CHATS", "+draft", "opencode", "codex", absent="my-agent")
        send("open", "Enter")
        expect("first", "café", "INSERT")
        send("Escape")
        expect("Enter send")
        send("/caf")
        expect("Enter search", "/caf")
        send("Enter")
        expect("Enter send", "draft", "café")
        send("v", "Enter")
        expect("VISUAL", "draft")
        send("Escape")
        expect("Enter send", "draft")
        send("Enter")
        expect("exact multiline received", "ACP opencode  /  ready", "LocalL")
        send("C-h")
        command(":chat codex stall")
        expect("> stall", "review", "running")
        tm("resize-window", "-x", "36", "-y", "10")
        send("C-l", "keep me", "Escape")
        expect("CHAT", "Enter send", "keep me")
        send("Enter")
        expect("Wait for ready", "keep me")
        send("C-h")
        command(":cancel")
        tm("resize-window", "-x", "132", "-y", "28")
        expect("cancelled", "LocalL", "Ctrl-L pick ACP")
        send("C-l")
        expect("ACP PROVIDERS", "Codex", "Enter chat")
        send("codex", "Enter")
        expect("ACP codex  /  draft", "keep me", "INSERT")
        send("Escape")
        expect("Enter send")
        send("Space", "a", "j")
        expect("OPEN CHATS", "+draft")
        send("codex", "Enter")
        expect("ACP codex  /  ready", "two turns", "INSERT", absent="keep me")
        send("C-h")
        send(":q!", "Enter")
        expect("CLOSED")
    finally:
        tm("kill-server")

    # A client may disappear after selection. Recheck the list and recover only
    # when the original provider is selected again.
    enabled = json.dumps({"agents": {"opencode": peer, "codex": False, "claude": [], "cursor": False}})
    config.write_text(enabled)
    start("--demo")
    try:
        send("C-l")
        expect("ACP PROVIDERS", "OpenCode", "Enter chat")
        send("Enter", "recover me", "Escape")
        expect("Enter send", "draft")
        config.write_text(json.dumps({"agents": {"opencode": missing, "codex": False, "claude": [], "cursor": False}}))
        send("Enter")
        expect("Not installed", "error", "recover me")
        send("C-h")
        expect("Ctrl-L pick ACP")
        send("C-l")
        expect("ACP PROVIDERS", "No ACP clients")
        send("Escape")
        expect("Ctrl-L pick ACP", "NORMAL", absent="ACP PROVIDERS")
        config.write_text(enabled)
        send("C-l")
        expect("ACP PROVIDERS", "OpenCode", "Enter chat")
        send("Enter")
        expect("draft", "INSERT", "recover me")
        send("C-h")
        expect("Ctrl-L resume draft")
        command(":q")
        expect("Unsent chat", ":q! discard")
        send("q")
        expect("Unsent chat")
        command(":map L y")
        expect("Normal mapping set")
        send("L")
        expect("Use :only to review demo")
        command(":map L i")
        expect("Normal mapping set")
        send("L", "my mapping")
        assert "CHAT" not in expect("INSERT", "my mapping")
        send("Escape")
        expect("NORMAL")
        command(":q!")
        expect("CLOSED")
    finally:
        tm("kill-server")

    config.write_text(json.dumps({"agents": dict.fromkeys(("peer", "codex", "claude", "cursor"), peer)}))
    start("--demo")
    try:
        send("C-g")
        expect(":chat opencode")
        send("Escape")
        expect("q quit")
        # Shortcuts must respect explicit provider overrides. No real model calls.
        send("Space", "a", "c")
        expect("ACP codex", "reply in this session")
        send("Space", "a", "l")
        expect("ACP claude", "reply in this session")
        send("C-g", "first", "Enter")
        expect("ACP claude  /  ready", "> first", "  one", "/ end_turn")
        command(":next")
        assert "> first" not in expect("ACP codex", "reply in this session")
        send("C-g", "first", "Enter")
        expect("ACP codex  /  ready", "> first", "  one", "/ end_turn")
        send("C-g", "second", "Enter")
        expect("two turns", "> second", "ready")
        command(":cancel")
        expect("cancelled")
        command(":next")
        expect("ACP claude", "reply in this session")
        command(":cancel")
        expect("ACP claude", "cancelled")
        send("Space", "a", "u")
        expect("ACP cursor", "reply in this session")
        command(":cancel")
        expect("ACP cursor", "cancelled")
        command(":acp peer@small check")
        assert "foreign text" not in expect("review ready", "Allow once?")
        command(":no")
        expect("denied", "Finished")
        command(":acp peer@small @buffer edit")
        expect("Allow once?")
        command(":yes")
        expect("PATCH", "cols - 1", "Finished")
        command(":accept")
        expect("Applied / u undo", "cols - 1")
        send("u")
        command(":acp peer stall")
        expect("review", "running")
        command(":cancel")
        expect("cancelled")
        command(":acp peer disconnect")
        expect("disconnected")
        send("q")
        expect("CLOSED")
    finally:
        tm("kill-server")

print("ACP fragmentation, model selection, isolation, permissions, patch, cancellation and disconnect passed.")
print("Live Blood extension, stale edit, cancellation, restart and Blood LSP passed.")
