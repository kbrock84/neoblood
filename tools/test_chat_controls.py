"""Offline editor exercise for wrapped drafts, chat zoom and per-session approvals."""
import json
import os
from pathlib import Path
from shlex import quote
import sys
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from graphics_pty import session, wait_for
from peer import read, reply, sid, update

draft = "FIRST " + "review this patch with care " * 4 + "last 🩸"
provider_names = ("claude", "cursor", "custom")


def provider(name):
    def ask(n, title, choice, expected, *, permanent=False):
        options = [dict(kind="reject_once", optionId="no", name="No"),
                   dict(kind="allow_always", optionId="save", name="Always")]
        if not permanent:
            options.append(dict(kind="allow_once", optionId=choice, name="Yes"))
        reply(id=n, method="session/request_permission", params=dict(
            sessionId=sid, options=options, toolCall=dict(toolCallId=str(n), title=title,
            kind="execute", rawInput={"command": "echo smoke"})))
        result = read()
        assert result["id"] == n
        answer = {"outcome": "selected", "optionId": expected} if expected else {"outcome": "cancelled"}
        assert result["result"]["outcome"] == answer

    reply(id=read()["id"], result={"protocolVersion": 1})
    reply(id=read()["id"], result={"sessionId": sid})
    while True:
        msg = read()
        assert msg["method"] == "session/prompt"
        text = msg["params"]["prompt"][0]["text"]
        if name == "claude" and text == draft:
            ask(10, "Bash", "allow-once", "allow-once")
            ask(11, "Plan", "exit-plan-default", "exit-plan-default")
            ask(12, "Remember", "", None, permanent=True)
            update("draft arrived unchanged")
        elif text == "turn off":
            ask(13, "Manual", "once", "no")
            update("manual refusal received")
        elif text == "enable":
            ask(14, "First", "custom-14", "custom-14")
            ask(15, "Next", "custom-15", "custom-15")
            update("both approved")
        elif text == "scroll":
            lines = [f"message {i:02}" for i in range(30)]
            lines.append("A" * 50 + "NEOBLOOD")
            update("\n\n".join(lines))
        else:
            raise AssertionError((name, text))
        reply(id=msg["id"], result={"stopReason": "end_turn"})


def exercise(root):
    editor.root = root
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    clients = {n: [sys.executable, str(Path(__file__).resolve()), n] for n in provider_names}
    (cfg / "tools.json").write_text(json.dumps({"agents": clients}))
    (root / "note.md").write_text("editor stays put\n")
    # CSI-u reports Shift separately. Both encodings should open a draft,
    # leaving lowercase Space a g available to the all-workspace picker.
    for shortcut in (b" aG", b" a\x1b[103;2u"):
        with session(args=[root / "note.md"], HOME=str(root), NEOBLOOD_GRAPHICS="0",
                     quit_keys=b"\x1b\x08:qa!\r") as fd:
            wait_for(fd, b"editor stays put")
            os.write(fd, shortcut)
            wait_for(fd, b"ACP agy")
    tm("new-session", "-d", "-x", "114", "-y", "26",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} note.md; echo CLOSED; sleep 2")
    try:
        expect("NORMAL")
        send("C-l")
        expect("ACP PROVIDERS", "Claude Code")
        send("claude", "Enter")
        frame = expect("ACP claude", "INSERT", "Ctrl-G expand")
        assert len(frame.splitlines()) - next(i for i,s in enumerate(frame.splitlines()) if "CHAT " in s) - 3 >= 5
        send(draft)
        expect("FIRST", "last 🩸", "editor stays put")
        send("C-g")
        expect("Ctrl-G restore", "FIRST", "last 🩸", absent="editor stays put")
        tm("resize-window", "-x", "65", "-y", "20")
        expect("Ctrl-G restore", "FIRST", "last 🩸")
        tm("resize-window", "-x", "114", "-y", "26")
        send("Escape")
        expect("Enter send")
        send("Space", "az")
        expect("editor stays put", "FIRST", "last 🩸")
        send("Space", "ay")
        expect("AUTO ON", "Enter send")
        send("Enter")
        expect("Auto-approved / Bash", "Auto-approved / Plan", "provider offered no one-time",
               "draft arrived unchanged", "ready", absent="Allow once?")
        send(":autoapprove off", "Enter")
        expect("Auto-approve OFF", absent="AUTO ON")
        send("iturn off", "Escape")
        expect("Enter send")
        send("Enter")
        expect("Allow once?", "Manual")
        send("C-h", ":no", "Enter")
        expect("manual refusal received", "ready")
        for name in ("cursor", "custom"):
            send(f":chat {name} enable", "Enter")
            expect("Allow once?", "First", absent="AUTO ON")
            send(":autoapprove on", "Enter")
            expect("AUTO ON", "both approved", "Auto-approved / First", "Auto-approved / Next", "ready", absent="Allow once?")
            send(":cancel", "Enter")
            expect("Cancelled", absent="AUTO ON")
            send("C-l")
            expect("INSERT", "draft", absent="AUTO ON")
            send("C-h")
        send(":chat custom scroll", "Enter")
        expect("message 29", "ready")
        # The dock wraps this word after NEO. A failed review cannot turn
        # Enter into a send, and zoom must preserve the matched byte.
        send("C-l", "keep", "Escape")
        expect("Enter send", "keep", "ANEO", "BLOOD", absent="ANEOBLOOD")
        send("k", "C-l", "Enter")
        expect("HISTORY", "keep", absent="> keep")
        send("/NEOBLOOD", "Enter")
        expect("HISTORY", "/NEOBLOOD")
        send("C-g")
        expect("HISTORY", "Ctrl-G restore", "ANEOBLOOD")
        send("v7ly")
        expect("Yanked")
        send("Escape")
        expect("Enter send")
        send("p")
        expect("keepNEOBLOOD")
        send("0D", "C-g", "C-h")
        expect("reply in this session")
        send("Space", "az")
        expect("Ctrl-G restore", "message 29")
        # Plain text keeps the blank lines that Markdown folds between paragraphs.
        send("PageUp")
        expect("Ctrl-G restore", "message ", absent="message 29")
        send("PageDown")
        expect("message 29")
        send(*(["PageUp"] * 5))
        expect("message 00", absent="message 29")
        send(*(["PageDown"] * 5))
        expect("HISTORY", "message 29", absent="message 00")
        # Paging to the end stays read-only until an explicit return.
        send("Enter")
        expect("HISTORY", "message 29")
        send("i")
        expect("INSERT")
        send("many", "Enter", "lines", "Enter", "in", "Enter", "a", "Enter", "single", "Enter", "draft", "Enter", "seventh")
        screen = expect("many", "seventh", "Ctrl-G restore")
        assert " 7  seventh" in screen
        tm("resize-window", "-x", "36", "-y", "10")
        expect("seventh")
        tm("resize-window", "-x", "114", "-y", "26")
        expect("many", "seventh")
        send("C-h")
        expect("editor stays put", absent="Ctrl-G restore")
        assert (root / "note.md").read_text() == "editor stays put\n"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        provider(sys.argv[1])
    else:
        with TemporaryDirectory() as home:
            exercise(Path(home))
        print("Chat zoom, soft wrap, scrolling and offline ACP approval switches passed")
