"""Build on a Linux filesystem even when the checkout is on a Windows drive."""
from pathlib import Path
from shutil import copy2
from subprocess import run
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
with TemporaryDirectory(prefix="neoblood-", dir="/tmp") as build:
    for src in [*root.glob("*.blood"), root / "package.lock"]:
        if src.is_file():
            copy2(src, build)
    for command in (
        ["pkg", "fetch"],
        ["test"],
        ["check"],
        ["lint"],
        ["build", "--release", "-o", "neoblood"],
    ):
        run(["blood", *command], cwd=build, check=True)
    copy2(Path(build) / "neoblood", root / "neoblood")
