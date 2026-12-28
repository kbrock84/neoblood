"""Build a Windows-mounted source tree in a temporary Linux checkout."""
from pathlib import Path
from shutil import copy2, copytree
from subprocess import run
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="neoblood-", dir="/tmp") as build:
    for name in ("package.blood", "package.lock", "Makefile", "linux.c", "channel.c", "pty.c"):
        copy2(root / name, build)
    copytree(root / "src", Path(build) / "src")
    run(["make", "check", "build"], cwd=build, check=True)
    copy2(Path(build) / "neoblood", root / "neoblood")
