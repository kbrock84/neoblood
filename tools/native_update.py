"""Run the real update worker against a disposable, local copy of main."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

EDITOR = Path(__file__).resolve().parents[1] / "neoblood"


def run(home, expected="done", approve=True, cancel=False, scope="all"):
    def frame(op):
        return json.dumps(dict(id=1, op=op, arg=scope, rev=0, at=0, path="", source="")) + "\n"

    env = dict(os.environ, HOME=str(home), BLOOD="must-not-leak", BGREP="/example/search", BDIFF="/example/diff")
    proc = subprocess.Popen([EDITOR, "--adapter-job"], cwd=home, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True, start_new_session=True)
    messages = []
    try:
        proc.stdin.write(frame(":update"))
        proc.stdin.flush()
        for line in proc.stdout:
            reply = json.loads(line)
            messages.append(reply["text"])
            if reply["tag"] == "ask":
                assert "Build and switch Neoblood" in reply["text"], messages
                assert ("managed extensions" in reply["text"]) == (scope.strip() == "all"), messages
                proc.stdin.write(frame(":yes" if approve else ":no"))
                proc.stdin.flush()
            if cancel and reply["text"].startswith("Building"):
                for _ in range(200):
                    if (home / "building").exists():
                        break
                    time.sleep(0.02)
                assert (home / "building").exists()
                proc.stdin.write(frame(":cancel"))
                proc.stdin.flush()
        assert messages, "The updater stopped without a reply"
        assert reply["tag"] == expected, messages
    finally:
        # A cancelled make can leave its recipe alive. Release the fixture
        # directly without signalling a finished process group on macOS.
        (home / "building").unlink(missing_ok=True)
        try:
            status = proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
    assert status == (0 if expected == "done" else 1), messages
    return messages


def check(home):
    repo = home / "source"
    repo.mkdir()
    # Rewrite only in this worker's private HOME. The production URL stays fixed.
    (home / ".gitconfig").write_text(
        '[url "' + repo.as_uri() + '"]\n\tinsteadOf = https://github.com/kbrock84/neoblood.git\n')

    def git(*args):
        subprocess.check_call(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", *args],
                              cwd=repo, env=dict(os.environ, HOME=str(home)))

    def commit(recipe):
        (repo / "Makefile").write_text('full:\n\ttest -z "$$BLOOD" && test "$$BGREP" = /example/search && test "$$BDIFF" = /example/diff\n\t' + recipe + "\n")
        git("add", ".")
        git("commit", "-qm", "fixture")

    git("init", "-qb", "main")
    (repo / "extensions").mkdir()
    (repo / "extensions/catalog.json").write_text(json.dumps({
        "stats": {"title": "New stats", "version": "2.0.0", "source": "blood"}}))
    (repo / "extensions/stats.blood").write_text("from new release")
    (repo / "test-bin").write_text("""#!/bin/sh
if [ "$1" = run ]; then
    read -r frame
    echo '{"revision":1,"kind":"message","text":"ok"}'
else
    echo neoblood fixture
fi
""")
    (repo / "test-bin").chmod(0o755)
    commit("mkdir -p tools .blood/bin; for file in tools/neoblood neoblood .blood/bin/blood "
           ".blood/bin/braki .blood/bin/bgrep .blood/bin/bdiff .blood/bin/drip; do cp test-bin $$file; done")
    link = home / ".local/bin/neoblood"
    assert "No changes" in run(home, approve=False)
    assert not link.exists() and not (home / ".local/share/neoblood").exists()
    link.parent.mkdir(parents=True)
    link.write_text("personal")
    run(home, "error")
    assert link.read_text() == "personal"
    link.unlink()
    link.symlink_to(repo / "test-bin")
    run(home, "error")
    assert link.resolve() == repo / "test-bin"
    link.unlink()
    source_launcher = EDITOR.parent / "tools/neoblood"
    link.symlink_to(source_launcher)
    stats = home / ".local/share/neoblood/extensions/stats"
    (stats / "1.0.0-old").mkdir(parents=True)
    (stats / "1.0.0-old/main.blood").touch()
    (stats / "current").symlink_to("1.0.0-old")
    run(home, scope=" editor ")
    assert link.resolve(strict=True) != source_launcher and source_launcher.is_file()
    assert (stats / "current").readlink() == Path("1.0.0-old")
    assert any("Installed stats 2.0.0" in s for s in run(home, scope=" all "))
    assert (stats / "current/main.blood").read_text() == "from new release"
    first = link.resolve(strict=True)
    repeated = run(home)
    assert any("already active" in s for s in repeated)
    assert "Managed extensions up to date" in repeated
    assert link.resolve() == first
    (first.parent.parent / ".blood/bin/braki").unlink()
    run(home)
    working = link.resolve(strict=True)
    assert first != working
    # The Blood search worker is part of a complete local install.
    (working.parent.parent / ".blood/bin/bgrep").unlink()
    run(home)
    assert link.resolve(strict=True) != working
    working = link.resolve()
    assert (working.parent.parent / ".blood/bin/bgrep").is_file()
    commit("exit 2")
    run(home, "error")
    assert link.resolve() == working
    commit('touch "$(HOME)/building"; while test -f "$(HOME)/building"; do sleep 0.1; done')
    run(home, "cancelled", cancel=True)
    assert link.resolve() == working
    assert len(list((home / ".local/share/neoblood/editors").iterdir())) == 3


if __name__ == "__main__":
    signal.alarm(50)
    with tempfile.TemporaryDirectory() as d:
        check(Path(d).resolve())
    print("Native update decline, conflicts, install, repeat, repair, build failure and cancellation passed.")
