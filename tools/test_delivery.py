"""Offline end-to-end tests. Use real Braki, temporary Git, fake GitHub and fake Codex."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FLOW = "workflows/deliver.braki"
TOOL = "tools/delivery.py"

# Both stand-ins share this file. Nothing in the fixture can call a real provider.
def fixture():
    state = Path(os.environ["FIXTURE"])
    case = os.environ["CASE"]
    if Path(sys.argv[0]).name == "gh":
        if sys.argv[1:3] == ["pr", "create"]:
            assert "--draft" in sys.argv and "neoblood-ticket:42" in " ".join(sys.argv)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            body = sys.argv[sys.argv.index("--body") + 1]
            assert f"/{head}/docs/diagrams/architecture.braki.svg" in body
            assert f"/tree/{head}/docs/diagrams" in body
            (state / "draft").touch()
            return
        assert sys.argv[1] == "api"
        path = sys.argv[2].removeprefix("repos/kbrock84/neoblood/")
        with (state / "github").open("a") as log:
            print(sys.argv[2:], file=log)
        m = dict(number=7, state="open", title="Editor")
        issue = dict(number=42, state="open", title="Example", body="Run $(false)",
                     milestone=m, updated_at="v1", assignees=[], html_url="https://example.test/42")
        if path.startswith("pulls?"):
            result = [dict(body="<!-- neoblood-ticket:21 -->")]
        elif path.startswith("git/ref/heads/"):
            sha = subprocess.check_output(["git", "rev-parse", "HEAD^"], text=True).strip()
            result = {"object": {"sha": sha}}
        elif path.startswith("milestones?"):
            result = []
        elif path == "milestones":
            result = m
        elif path == "issues":
            assert "milestone=7" in sys.argv
            result = issue
        elif path.startswith("issues?milestone=7&"):
            result = [dict(issue, number=11, pull_request={}), dict(issue, number=12, assignees=["taken"]),
                      dict(issue, number=13, milestone=None), dict(issue, number=21), issue]
        else:
            assert path == "issues/42"
            if (case == "outside" or (case == "moved" and Path("feature").exists())
                    or (case == "replanned" and (state / "planned").exists())):
                issue["milestone"] = dict(m, number=9)
            result = issue
        print(json.dumps(result))
        return
    if "--version" in sys.argv:
        print("codex fixture")
        return
    assert "exec" in sys.argv
    prompt = sys.stdin.read()
    if "--output-schema" in sys.argv:
        assert "Example" in prompt and "Run $(false)" in prompt and "read-only" in sys.argv
        assert "42" in prompt
        answer = "hold" if case == "unclear" else "ready"
        (state / "planned").touch()
        text = json.dumps({"answer": answer, "result": "Acceptance plan"})
    elif "workspace-write" in sys.argv:
        assert "Acceptance plan" in prompt
        if case == "repair" and Path("feature").exists():
            assert "Fix focus" in prompt
        with Path("feature").open("a") as out:
            out.write("edit\n")
        text = "Minimal change"
    else:
        assert "read-only" in sys.argv and "feature" in prompt and "Acceptance plan" in prompt
        n = len(Path("feature").read_text().splitlines())
        role = next(r for r in ("Adversarial", "Architecture", "Performance", "UX") if f"{r} review." in prompt)
        (state / f"ready-{n}-{role}").touch()
        # All four subprocesses must actually overlap before any can finish.
        import time
        start = time.monotonic()
        while len(list(state.glob(f"ready-{n}-*"))) < 4:
            assert time.monotonic() - start < 5, "reviewers did not overlap"
            time.sleep(0.025)
        text = "PASS\nChecked feature and acceptance"
        if role == "UX" and (case == "cap" or case == "repair" and n == 1):
            text = "CHANGES\nFix focus"
        if role == "Performance" and case == "malformed":
            text = "probably fine"
    print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": text}}))


def test(case, rounds, status):
    with TemporaryDirectory(prefix="nb-delivery-") as tmp:
        root = Path(tmp)
        repo = root / "repo"
        repo.mkdir()
        for path in (FLOW, TOOL):
            (repo / path).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / path, repo / path)
        for name in ("gh", "codex"):
            script = root / name
            script.write_text("#!/usr/bin/env python3\n" + Path(__file__).read_text())
            script.chmod(0o700)
        (repo / "Makefile").write_text("ci:\n\t@test \"$$CASE\" != fail\n")
        env = dict(os.environ, PATH=f"{root}:/usr/bin:/bin", HOME=tmp, GIT_ALLOW_PROTOCOL="file",
                   BRAKI_HOME=str(root / "runs"), FIXTURE=tmp, CASE=case)
        def call(*args, **kwargs):
            return subprocess.run(args, cwd=repo, env=env, text=True, capture_output=True,
                                  timeout=30, **kwargs)

        call("git", "init", "-q", check=True)
        call("git", "add", ".", check=True)
        call("git", "-c", "user.name=Tester", "-c", "user.email=test@example.test",
             "commit", "-qm", "fixture", check=True)
        if case == "clean":
            call("python3", TOOL, "add", "--title", "Title", "--body", "Makefile",
                 "--milestone", "Editor", check=True)
            assert "milestone=7" in (root / "github").read_text()
        ticket = "next" if case == "clean" else "42"
        cmd = [shutil.which("braki"), "run", FLOW, "--agent", "gpt", "--yes",
               "--set", "milestone=7", "--set", f"ticket={ticket}"]
        for op in ("select", "scope", "check", "gate 1", "gate 2", "gate 3", "handoff"):
            cmd += ["--allow", f"python3 {TOOL} {op}"]
        result = call(*cmd)
        output = result.stdout + result.stderr
        assert (result.returncode == 0) == (case != "outside"), output[-2400:]
        assert not (repo / "feature").exists()
        assert len(list(root.glob("ready-*"))) == 4 * rounds, output[-2000:]
        if rounds:
            report, = (repo / ".git").rglob("neoblood-review.md")
            output = report.read_text()
            assert output.count("## Round ") == rounds and "Acceptance plan" in output
        assert status in output, output[-1500:]
        assert not (root / "draft").exists()
        if case in ("clean", "repair", "cap"):
            copy, = (root / "runs").rglob("copy")
            repo = copy
            call("git", "init", "-q", "--bare", str(root / "remote"), check=True)
            call("git", "config", f"url.{root}/remote.insteadOf",
                 "https://github.com/kbrock84/neoblood.git", check=True)
            if case == "repair":
                (repo / "feature").write_text("unreviewed edit\n")
            call("git", "-c", "user.name=Tester", "-c", "user.email=test@example.test",
                 "commit", "-qam", "candidate", check=True)
            publish = call("python3", TOOL, "draft", "--base", "parent")
            assert (publish.returncode == 0) == (case == "clean"), publish
            assert (root / "draft").exists() == (case == "clean")
        print(f"{case} passed ({rounds} rounds)")


if __name__ == "__main__":
    if Path(sys.argv[0]).name in ("gh", "codex"):
        fixture()
    else:
        test("clean", 1, "READY")
        test("repair", 2, "READY")
        test("cap", 3, "HOLD")
        test("malformed", 3, "HOLD")
        test("fail", 3, "HOLD")
        test("moved", 1, "HOLD")
        test("unclear", 0, "HOLD")
        test("replanned", 0, "HOLD")
        test("outside", 0, "No eligible")
