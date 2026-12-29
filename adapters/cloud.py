"""Interactive handoffs only. The provider CLI owns sign-in and the remote job."""
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import termios
from tempfile import TemporaryDirectory


NAMES = {"codex": "Codex Cloud", "claude": "Claude Code", "grok": "Grok Build"}
LOGIN = {"codex": ["login"], "claude": ["auth", "login"], "grok": ["login"]}
HELP = {"codex": (["exec"], {"--cloud", "--env", "--skip-git-repo-check"}),
        "claude": ([], {"--cloud"}), "grok": (["cloud"], {"send", "list"})}


def git(*args, cwd=None):
    p = subprocess.run(["git", *args], cwd=cwd, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=120)
    if p.returncode:
        raise ValueError("Check your GitHub origin, branch and Git access. No task sent.")
    return p.stdout.decode("utf-8", "replace").rstrip("\n")


def target():
    # Never forward arbitrary repository transports, local paths or URL credentials.
    origin = git("remote", "get-url", "origin")
    if not re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                        r"[\w.-]+/[\w.-]+", origin, re.ASCII):
        raise ValueError("Use a github.com origin without embedded credentials.")
    branch = git("branch", "--show-current")
    if not branch or not branch.isprintable() or branch.startswith("-"):
        raise ValueError("Use a named branch.")
    sha = git("rev-parse", "--verify", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise ValueError("Cannot identify the current revision.")
    return origin, branch, sha


def checkout(folder, approved):
    if target() != approved:
        raise ValueError("Workspace changed. Review again.")
    origin, branch, sha = approved
    print("Checking the pushed branch...")
    # Never invoke a bundling/pushing client in the user's working tree.
    git("clone", "--depth=1", "--no-tags", "--single-branch", "--branch", branch,
        "--", origin, str(folder), cwd=folder.parent)
    if (git("rev-parse", "HEAD", cwd=folder) != sha or
            git("branch", "--show-current", cwd=folder) != branch):
        raise ValueError("Remote revision differs. Sync your branch and try again.")


def check_client(client, name, cwd):
    args, flags = HELP[name]
    p = subprocess.run([client, *args, "--help"], cwd=cwd, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=15)
    if p.returncode or not flags.issubset(p.stdout.decode(errors="replace").split()):
        raise ValueError(f"Update {name} for cloud support.")


def handoff(action, temp):
    name = action.partition(" ")[0]
    if name not in NAMES:
        raise ValueError("Unknown cloud provider")
    client = shutil.which(name)
    if not client:
        raise ValueError(f"Install {name} on PATH, then run :cloud")
    print(f"\033[1;31mNEOBLOOD  /  {NAMES[name]}\033[0m")
    if action == name + " login":
        return subprocess.call([client, *LOGIN[name]], cwd=temp)
    check_client(client, name, temp)
    if action == "grok list":
        return subprocess.call([client, "cloud", "list", "--format", "text"], cwd=temp)
    if action != name:
        raise ValueError("Unknown cloud action")
    folder = temp
    if name == "codex":
        env = input("Published Codex environment ID > ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,159}", env):
            raise ValueError("Choose a published environment on Codex Cloud.")
        print(f"Environment  {env}  /  uses its configured repositories")
    else:
        approved = target()
        print("Origin  %s\nBranch  %s\nHEAD    %s" % approved)
        print("Fresh GitHub clone. Local edits stay here.")
    prompt = input("Task > ").strip()
    if not prompt or prompt.startswith("-") or not prompt.isprintable() or len(prompt.encode()) > 3000:
        raise ValueError("Enter one short task without leading flags or control characters.")
    if name == "claude" and re.match(r"(?:cse_|session_|(?:https?://)?claude\.ai/code/)", prompt):
        raise ValueError("Describe a new task instead of a session ID or URL.")
    print(f"\033[1m{NAMES[name]}\033[0m  /  {prompt}")
    print("Uses the CLI account. May cost money, edit code, push a branch or open a PR.")
    if name == "claude":
        print("Claude may upload the fresh clone.")
    if name == "grok":
        print("Grok may push a temporary branch to origin.")
    print("Closing this terminal may leave the cloud job running.")
    # Discard queued terminal input and vary the confirmation per task.
    termios.tcflush(sys.stdin, termios.TCIFLUSH)
    code = str(1000 + secrets.randbelow(9000))
    if input(f"Type {code} to send or Enter to cancel > ").strip() != code:
        print("Cancelled. No task sent.")
        return 0
    if name == "codex":
        args = ["exec", "--cloud", "--env", env, "--skip-git-repo-check", "-"]
    else:
        folder = temp / "repo"
        checkout(folder, approved)
        args = ["--cloud", prompt] if name == "claude" else ["cloud", "send", "-m", prompt]
    print("Handing off to the provider. Check there before retrying.")
    return subprocess.run([client, *args], cwd=folder, env=dict(os.environ, PWD=str(folder)),
                          input=prompt.encode() if name == "codex" else None).returncode


def main(action):
    # Ignore project-relative executables and inherited Git directory overrides.
    os.environ["PATH"] = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p)) or os.defpath
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        os.environ.pop(key, None)
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    try:
        with TemporaryDirectory(prefix="nb-cloud-") as temp:
            return handoff(action, Path(temp))
    except (EOFError, KeyboardInterrupt):
        print("\nInterrupted. Check the provider before retrying.")
    except (OSError, subprocess.TimeoutExpired):
        print("Could not run Git or the provider. Check the provider before retrying.")
    except ValueError as e:
        print(e)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
