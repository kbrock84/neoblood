"""Select real tools in a live editor and verify the child saw the same profile."""
import json
import tempfile
import subprocess
from pathlib import Path
from shlex import quote
import extensions as ui
from extensions import tm, expect, send, repo


with tempfile.TemporaryDirectory() as tmp:
    root = ui.root = Path(tmp).resolve()
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    (root / "notes.md").write_text("# Notes\n")
    for name in ["personal","tree","fast","changed","untrusted"]:
        exe = root / name
        exe.write_text('#!/bin/sh\nprintf \'{"path":"%s.md"}\\n\' "' + name + '"\n')
        exe.chmod(0o755)

    def finder(name):
        return {"commands": {"finder": [str(root / name), "HIDDEN_ARGUMENT"]}}

    settings = {**finder("personal"), "worktrees": {str(root): finder("tree")},
                "profiles": {"speed": {**finder("fast"), "agents": {"codex": False}}}}
    other = root / "nested"
    subprocess.run(["git", "init", "-qb", "demo-tree", str(other)], check=True)
    settings["worktrees"][str(other)] = finder("personal")
    config = cfg / "tools.json"
    config.write_text(json.dumps(settings))
    (root / "tools.json").write_text(json.dumps(finder("untrusted")))
    tm("new-session", "-d", "-x", "140", "-y", "36",
       f"HOME={quote(str(root))} {quote(str(repo / 'neoblood'))} notes.md; sleep 5")
    try:
        expect("NORMAL")

        def check(source, name):
            send(":inspect-tools", "Enter", "finder")
            expect("TOOL INSPECTOR", source, "commands.finder", str(root / name),
                   absent="HIDDEN_ARGUMENT")
            send("Escape")
            expect("NORMAL", absent="TOOL INSPECTOR")
            send("C-p")
            expect("FIND FILES", f"{name}.md")
            send("Escape")
            expect("NORMAL", absent="FIND FILES")

        send(":inspect-tools", "Enter", "servers.markdown")
        expect("servers.markdown","missing /","marksman")
        send("Escape")
        expect("NORMAL",absent="TOOL INSPECTOR")
        check("worktree","tree")
        send(":profile speed","Enter")
        expect("Profile speed")
        check("session","fast")
        send("Space","pw")
        expect("demo-tree")
        send("demo-tree","Enter")
        expect("Worktree /")
        check("worktree","personal")
        send("Space","pp")
        expect("notes.md",absent="WORKTREES")
        check("session","fast")
        send(":profile missing","Enter")
        expect("Unknown tools.json profile")
        settings["profiles"]["speed"].update(finder("changed"))
        config.write_text(json.dumps(settings))
        check("session","changed")
        send(":profile -","Enter")
        check("worktree","tree")
        del settings["worktrees"]
        config.write_text(json.dumps(settings))
        check("user","personal")
    finally:
        tm("kill-server")
print("tool profiles ok")
