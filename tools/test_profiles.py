"""Select real tools in a live editor and verify the child saw the same profile."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from shlex import quote
import extensions as ui
from extensions import tm, expect, send, repo
from graphics_pty import session, wait_for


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

    # Both commands are delivered before the next worker poll. The queued
    # request must use the profile that was active at its own Enter.
    probe = [sys.executable, "-c", "import json,sys; print(json.dumps(dict("
             "revision=json.load(sys.stdin)['revision'],kind='message',text=sys.argv[1])))"]
    settings["extensions"] = {"probe": [*probe, "user probe"]}
    settings["profiles"]["speed"]["extensions"] = {"probe": [*probe, "speed probe"]}
    settings["servers"] = {"markdown": ["/bin/sh"]}
    settings["profiles"]["speed"]["servers"] = {"md": ["/bin/ls"]}
    config.write_text(json.dumps(settings))
    with session(134, 34, args=(str(root / "notes.md"),), HOME=str(root), NEOBLOOD_HISTORY="0",
                 NEOBLOOD_GRAPHICS="0", quit_keys=b":qa!\r") as fd:
        wait_for(fd, b"NORMAL")
        os.write(fd, b":profile speed\r")
        wait_for(fd, b"Profile speed")
        os.write(fd, b":extension probe\r:profile -\r")
        wait_for(fd, b"speed probe")
        os.write(fd, b":extension probe\r")
        wait_for(fd, b"user probe")

    tree = root / ("deep-" + "a" * 145) / "repo"
    tree.mkdir(parents=True)
    (tree / "link.go").symlink_to(root / "notes.md")

    def inspect(path):
        req = dict(id=1, op=":inspect-tools", path=path, arg="", source="", at=0, rev=0)
        out = subprocess.check_output([repo / "neoblood", "--adapter-job"], cwd=tree, text=True,
                                      input=json.dumps(req) + "\n", timeout=5,
                                      env=dict(os.environ, HOME=str(root), NEOBLOOD_TOOL_PROFILE="speed"))
        return {r["text"]: (r["before"], r["after"]) for r in map(json.loads, out.splitlines())}

    tools = inspect("link.go")
    assert tools["Workspace"] == ("active", str(tree))
    assert tools["servers.markdown"] == ("session", "/bin/ls")
    # A working Node runtime alone does not imply the server is installed.
    base = root / ".local/share/neoblood/languages-v1"
    (base / "bin").mkdir(parents=True)
    (base / "bin/node").symlink_to("/bin/sh")
    script = base / "node_modules/.bin/typescript-language-server"
    assert inspect("hello.ts")["servers.typescript"] == ("default", f"missing / {script}")
    script.parent.mkdir(parents=True)
    script.touch()
    assert inspect("hello.ts")["servers.typescript"] == ("default", str(script))
print("tool profiles ok")
