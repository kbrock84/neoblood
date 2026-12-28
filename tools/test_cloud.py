"""Drive cloud handoffs in the real terminal without accounts or network access."""
import json
from pathlib import Path
import re
import shutil
from shlex import quote
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory

import extensions
from extensions import expect, repo, send, tm


def command(text):
    tm("send-keys", "-l", text)
    send("Enter")


def exercise(root):
    tools = root / "bin"
    tools.mkdir()
    git = shutil.which("git")
    base = root / "project"
    base.mkdir()

    def local(*args):
        return check_output([git, *args], cwd=base, text=True).strip()

    local("init", "-b", "feature")
    (base / "note").write_text("committed")
    local("add", "note")
    local("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "test")
    sha = local("rev-parse", "HEAD")
    local("remote", "add", "origin", "https://github.com/example/repo.git")
    (base / "note").write_text("private edits")
    (base / "private").write_text("local only")
    config = root / ".config/neoblood"
    config.mkdir(parents=True)
    (config / "tools.json").write_text(json.dumps({
        "agents": {"codex": [sys.executable, "-c", "raise SystemExit(1)"]}}))
    record = root / "call"
    remote = root / "remote"
    local("clone", "--quiet", "--local", str(base), str(remote))
    for name in ("git", "claude", "grok", "codex"):
        binary = tools / name
        binary.write_text(f"""#!{sys.executable}
import json, os, sys
from pathlib import Path
name, args = Path(sys.argv[0]).name, sys.argv[1:]
if name == "git":
    if args[0] == "clone":
        assert args[-2] == "https://github.com/example/repo.git"
        args[-2] = {remote.as_uri()!r}
    os.execv({git!r}, ["git", *args])
if "--help" in args:
    print("--cloud --env --skip-git-repo-check send list" if not Path({str(root / 'old')!r}).exists() else "old")
else:
    assert not Path("private").exists()
    data = sys.stdin.read() if args[-1] == "-" else ""
    text = Path("note").read_text() if Path("note").exists() else ""
    with open({str(record)!r}, "a") as out:
        print(json.dumps([name, args, text, data]), file=out)
    print("client returned")
""")
        binary.chmod(0o755)

    def close():
        expect("Exit ")
        send(":q", "Enter")
        expect("private edits", absent="[Cloud")

    def confirm():
        view = expect("to send or Enter")
        code = re.search(r"Type (\d+) to send", view)[1]
        command(code)

    def calls():
        return [json.loads(line) for line in record.read_text().splitlines()]

    tm("new-session", "-d", "-x", "108", "-y", "38",
       f"cd {quote(str(base))} && HOME={quote(str(root))} PATH={quote(str(tools))}:$PATH "
       f"{quote(str(repo / 'neoblood'))} note; sleep 3")
    try:
        expect("NORMAL", "private edits")
        send("Space", "ad")
        expect("CLOUD AGENTS", "Codex Cloud", "Claude Code", "Grok Build", "Sign in")
        send("Escape")
        expect("NORMAL", absent="CLOUD AGENTS")
        command(":cloud grok")
        expect(sha, "Task >")
        command("Please test this.")
        expect("temporary branch", "to send")
        send("Enter")
        expect("Cancelled")
        close()
        assert not record.exists()
        command(":cloud claude")
        expect("Task >")
        task = 'Inspect "render"; echo $(pwd) | cat'
        command(task)
        confirm()
        expect("client returned")
        assert calls() == [["claude", ["--cloud", task], "committed", ""]]
        close()
        command(":cloud grok")
        expect("Task >")
        command(task)
        confirm()
        expect("client returned")
        assert calls()[-1] == ["grok", ["cloud", "send", "-m", task], "committed", ""]
        close()
        command(":cloud")
        send("codex", "Enter")
        expect("environment ID")
        command("env-test")
        expect("Task >")
        command(task)
        confirm()
        expect("client returned")
        assert calls()[-1] == ["codex", ["exec", "--cloud", "--env", "env-test",
                                        "--skip-git-repo-check", "-"], "", task]
        close()
        command(":cloud grok list")
        expect("client returned")
        assert calls()[-1] == ["grok", ["cloud", "list", "--format", "text"], "", ""]
        close()
        command(":cloud claude login")
        expect("client returned")
        assert calls()[-1] == ["claude", ["auth", "login"], "", ""]
        close()
        command(":cloud grok")
        expect("Task >")
        command("Do not run")
        expect("to send")
        local("switch", "--quiet", "-c", "changed")
        confirm()
        expect("Workspace changed")
        close()
        local("switch", "--quiet", "feature")
        local("-C", str(remote), "-c", "user.name=Test", "-c", "user.email=test@example.org",
              "commit", "--quiet", "--allow-empty", "-m", "moved")
        command(":cloud claude")
        expect("Task >")
        command("Remote advanced")
        confirm()
        expect("Remote revision differs")
        close()
        (root / "old").touch()
        command(":cloud codex")
        expect("Update codex")
        close()
        local("remote", "set-url", "origin", "https://embedded-token@github.com/example/repo")
        (root / "old").unlink()
        command(":cloud claude")
        expect("without embedded credentials", absent="embedded-token")
        close()
        send("C-l")
        expect("ACP PROVIDERS", "Codex")
        send("codex", "Enter")
        expect("INSERT")
        send("local draft only", "Escape")
        expect("local draft only", "NORMAL")
        send("Space", "ad")
        expect("CLOUD AGENTS")
        send("Escape")
        expect("local draft only", "NORMAL", absent="CLOUD AGENTS")
        assert len(calls()) == 5
        assert (base / "note").read_text() == "private edits"
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nb-cloud-test-") as directory:
        extensions.root = Path(directory)
        exercise(extensions.root)
        print("Cloud login, handoff, cancellation, revision and isolation checks passed")
