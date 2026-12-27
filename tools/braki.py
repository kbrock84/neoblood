"""Check native Braki editing and preview colors and optionally the companion server."""
import json
import sys
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import tm, send, expect, repo


def check_colors():
    ansi = tm("capture-pane", "-ep")
    assert "\x1b[38;2;154;217;188mbuild" in ansi
    assert "\x1b[38;2;255;181;117m:ok" in ansi
    assert "\x1b[38;2;178;159;162m// local" in ansi


def run(root):
    (root / "edit.braki").write_text('build = run("Build", "make") // local\n{build:ok} > [Done]\n')
    server = Path(".local/share/neoblood/languages-v1/bin/braki")
    private = root / server
    private.parent.mkdir(parents=True)
    live = "--live" in sys.argv
    if live:
        if (Path.home() / server).is_file():
            private.symlink_to(Path.home() / server)
    else:
        # Simulate a legacy CLI that interprets "lsp" as an input file.
        (root / "lsp").write_text("[sample]")
        # Exercise the override too. Keep this relative to the workspace.
        config = root / ".config/neoblood/tools.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"servers": {"braki": ["./legacy", "lsp"]}}))
        private = root / "legacy"
        private.write_text('#!/bin/sh\nif test -f "$1"; then touch "$1.svg"; fi\n')
        private.chmod(0o755)
    tm("new-session", "-d", "-x", "116", "-y", "26",
       f"HOME={quote(str(root))} COLORTERM=truecolor {quote(str(repo / 'neoblood'))} edit.braki; sleep 2")
    try:
        expect("NORMAL", "build = run")
        check_colors()
        send("gcc")
        expect("// build = run", "Applied")
        send("u")
        expect("Unchanged", absent="// build")
        send("C-p", "edit")
        expect("FIND FILES", "edit.braki", "build = run")
        check_colors()
        send("Escape")
        expect("NORMAL", absent="FIND FILES")
        send("Space", "fg", "Done")
        expect("GREP", "edit.braki:2", "build = run")
        check_colors()
        # A floating picker leaves the source buffer visible above GREP.
        # Match the colored preview token, excluding the plain result detail.
        picker = tm("capture-pane", "-ep").split("GREP", 1)[1]
        matched = next(line for line in picker.splitlines() if "\x1b[38;2;255;181;117m:ok" in line)
        background = matched.split(":ok")[0].rsplit("\x1b[48;2;", 1)[-1].split("m")[0]
        assert background == "36;10;17", matched
        send("Escape")
        expect("NORMAL", absent="GREP")
        send("Space", "cs")
        if live:
            expect("UTF-16", "L1   build", "Finished")
            send("ggi{", "Escape")
            expect("Modified")
            send("Space", "cd")
            expect("! L1", "diagnostic", "Finished")
            assert (root / "edit.braki").read_text().startswith("build")
        else:
            expect("supports 'braki lsp'")
            assert not (root / "lsp.svg").exists()
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        editor.root = Path(tmp)
        run(editor.root)
    print("Braki highlighting, comments, undo and file picker passed.")
