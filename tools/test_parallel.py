"""Real Braki process and terminal. The agent executables are local fixtures."""
from pathlib import Path
from shlex import quote
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import os

repo = Path(__file__).resolve().parents[1]


def tm(*args):
    return check_output(["tmux", "-S", str(tmp / "sock"), "-f", "/dev/null", *args],
                        cwd=tmp, text=True, timeout=5)


def send(*keys):
    tm("send-keys", *keys)


def expect(*parts):
    end = monotonic() + 15
    while monotonic() < end:
        screen = tm("capture-pane", "-p")
        if all(s in screen for s in parts):
            return screen
        sleep(.05)
    raise AssertionError((parts, screen))


def studio_workflow():
    # No approval is implied by a Studio launch. The filename stays one argument.
    graph = tmp / "studio check.braki"
    graph.write_text('run("Check", "echo studio-ready")\n')
    editor = quote(str(repo / "neoblood"))
    name = quote(graph.name)
    tm("new-session", "-d", "-x", "136", "-y", "34",
       f'export HOME="$PWD"; {editor} --workflow {name}; {editor} --workflow-tui {name}')
    expect("Start project workflow", graph.name)
    send("y", "Enter")
    expect("echo studio-ready", "Allow once")
    send("d")
    expect("Declined")
    send("e", ":q", "Enter")
    expect("REVIEW", "echo studio-ready")
    send("n")
    expect("q close")
    send("q")
    expect("NORMAL", graph.name)


def saved_workflow():
    graph = tmp / "job.braki"
    graph.write_text('run("Old", "echo old")\n')
    (tmp / "alias.braki").hardlink_to(graph)
    (tmp / "other.txt").write_text("parked\n")
    tm("new-session", "-d", "-x", "136", "-y", "34",
       f'export HOME="$PWD"; {quote(str(repo / "neoblood"))} job.braki')
    expect("NORMAL")
    send("A", "unsaved", "Escape")
    expect("unsaved", "NORMAL")
    send(":parallel ./job.braki", "Enter")
    expect("Save this workflow first", "unsaved")
    send("Space", "af", "w")
    expect("No attached runs", "Save this workflow first")
    send("e", ":e other.txt", "Enter")
    expect("parked")
    send(":parallel alias.braki", "Enter")
    expect("Save this workflow first", "parked")
    send(":other", "Enter", "u", "Space", "af", "w")
    expect("Start project workflow", "R-1 / job.braki")
    send("e", ":parallel ./job.braki", "Enter")
    expect("Run already active")
    send("Space", "af")
    expect("Start project workflow", "R-1 / job.braki")
    send("d")
    expect("Declined")


def editable_workflow():
    project = tmp / "project"
    project.mkdir()
    workflow = project / "edit.braki"
    source = (repo / "examples/opencode-edit.braki").read_text()
    workflow.write_text(source.replace(")(can edit)", ")(can edit, model localdev/tiny)"))
    (project / "README.md").write_text("initial")
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "start"]):
        check_output(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args], cwd=project)
    (project / "README.md").write_text("uncommitted")
    opencode = tmp / "opencode"
    opencode.write_text("""#!/usr/bin/env python3
import sys, os, json
from pathlib import Path
if sys.argv[1] == '--version':
    print('opencode v2.6.7')
    sys.exit()
mode = sys.argv[sys.argv.index('--agent')+1]
rules = json.loads(os.environ['OPENCODE_CONFIG_CONTENT'])['agents'][mode]['permissions']
assert any(r['action']=='edit' and r['effect']=='allow' for r in rules) == (mode=='build')
note = Path('README.md')
if mode == 'build':
    assert note.read_text() == 'initial'
    assert sys.argv[sys.argv.index('--model')+1] == 'localdev/tiny'
    note.write_text('edited')
else:
    assert mode == 'plan' and note.read_text() == 'edited'
print(json.dumps({'type':'step_start'}))
print(json.dumps({'type':'text','part':{'type':'text','text':'OK'}}))
print(json.dumps({'type':'step_finish','part':{'reason':'stop'}}))
""")
    opencode.chmod(0o755)
    tm("new-session", "-d", "-x", "136", "-y", "34",
       f'export HOME="$PWD" BRAKI_HOME="$PWD/notes" PATH="$PWD:$PATH"; '
       f'cd project && {quote(str(repo / "neoblood"))} --workflow edit.braki')
    expect("Start project workflow", "separate Git worktree")
    send("y", "Enter")
    expect("opencode@localdev/tiny", "can edit the Git worktree", "Allow once")
    send("p")
    expect("PERMISSION", "opencode@localdev/tiny", "y + Enter")
    send("y")
    expect("Enter confirm")
    send("Enter")
    expect("opencode@default", "read only", "Allow once")
    send("y", "Enter")
    expect("Run once in Git worktree?", "git diff -- README.md")
    send("y", "Enter")
    expect("3/3 done", "changes are on the branch braki/")
    assert (project / "README.md").read_text() == "uncommitted"
    [candidate] = (tmp / "notes/runs").glob("*/copy/README.md")
    assert candidate.read_text() == "edited"


def run():
    home = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    # No credentials or real provider on the search path before these fixtures.
    for name in ["codex", "claude", "grok"]:
        tool = tmp / name
        tool.write_text("""#!/bin/sh
if [ "$1" = "--version" ]; then exit 0; fi
touch "started-$(basename "$0")"
if [ "$(basename "$0")" = codex ]; then
  echo '{"type":"item.completed","item":{"type":"agent_message","text":"Codex reply"}}'
else
  echo '{"type":"result","result":"Review passed","is_error":false}'
fi
""")
        tool.chmod(0o755)
    # Use the same agent prompts as the project example in a disposable folder.
    text = (repo / "examples/parallel-review.braki").read_text()
    (tmp / "review.braki").write_text(text.replace("git status --short", "echo scope").replace("git diff --check", "echo checked"))
    tm("new-session", "-d", "-x", "136", "-y", "34",
       f'export HOME="$PWD" BLOOD_HOME={quote(str(home))} PATH="$PWD:$PATH"; '
       f'{quote(str(repo / "neoblood"))} --demo; echo CLOSED; sleep 2')
    expect("NORMAL")
    send("Space", "a", "f")
    expect("No attached runs")
    send("r")
    expect("Snapshot", "Allow once")
    send("d")
    expect("Declined")
    send("r")
    expect("Allow once")
    send("x")
    expect("Cancelled")
    send("r")
    expect("Snapshot", "Allow once")
    send("y")
    expect("Enter confirm once")
    send("yy")
    expect("Enter confirm once", "temporary demo copy")
    send("Enter")
    expect("9/10 done", "blood test", "Allow once")
    send("t")
    expect("4 Standard", "5 Verify")
    tm("resize-window", "-x", "36", "-y", "10")
    expect("Allow once", "5 Verify")
    tm("resize-window", "-x", "136", "-y", "34")
    send("g")
    expect("02 / x3", "04 / x4")
    send("y", "Enter")
    expect("10/10 done", "Patch ready")
    send("h", "j")
    expect("Narrow / done")
    send("e")
    expect("PATCH", ":accept")
    send(":accept", "Enter")
    expect("Applied", "std.num.min")
    send("u")
    expect("cols - gutter")
    send(":parallel review.braki", "Enter")
    expect("Start project workflow")
    for phrase in ["echo scope", "gpt@", "claude@", "grok@"]:
        assert not list(tmp.glob("started-*"))
        send("y", "Enter")
        screen = expect(phrase, "Allow once")
        if phrase == "grok@":
            assert screen.count("▌waiting") == 1 and screen.count("approved") == 2, screen
        send("yy")
        expect(phrase, "Enter confirm once")
    send("Enter")
    expect("echo checked", "4/5 done")
    assert len(list(tmp.glob("started-*"))) == 3
    send("y", "Enter")
    expect("5/5 done")
    send("e", ":parallel review.braki", "Enter")
    expect("Start project workflow")
    send("y", "Enter")
    expect("echo scope")
    send("y", "Enter")
    expect("gpt@")
    tm("resize-window", "-x", "36", "-y", "10")
    expect("Review full request")
    send("y")
    tm("resize-window", "-x", "136", "-y", "34")
    expect("gpt@", "Allow once")
    send("d")
    expect("Declined")
    # Verify teardown while a real command is running, including editor exit.
    (tmp / "slow.braki").write_text('run("Slow", "python3 wait.py")')
    (tmp / "wait.py").write_text("import os,time,pathlib; pathlib.Path('pid').write_text(str(os.getpid())); time.sleep(15)")
    for ending in [False, True]:
        send("e", ":parallel slow.braki", "Enter")
        expect("Start project workflow")
        send("y", "Enter")
        expect("python3 wait.py")
        send("y", "Enter")
        for _ in range(100):
            if (tmp / "pid").exists() and (tmp / "pid").stat().st_size:
                break
            sleep(.025)
        pid = int((tmp / "pid").read_text())
        (tmp / "pid").unlink()
        if ending:
            send("e", "q")
            expect("CLOSED")
        else:
            send("x")
            expect("Cancelled")
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            sleep(.02)
        else:
            raise AssertionError("workflow child survived shutdown")



with TemporaryDirectory(prefix="nb-agents-") as folder:
    tmp = Path(folder)
    try:
        studio_workflow()
    finally:
        tm("kill-server")
    try:
        saved_workflow()
    finally:
        tm("kill-server")
    try:
        editable_workflow()
    finally:
        tm("kill-server")
    try:
        run()
    finally:
        tm("kill-server")
print("Parallel workspace checks passed")
