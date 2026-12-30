"""Black-box native worker tests with an offline package registry and a private HOME."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile

repo = Path(__file__).resolve().parents[1]
signal.alarm(60)


def packet(op, arg="", source="one two"):
    return json.dumps(dict(id=7, op=op, arg=arg, at=0, rev=1, source=source, path=""), ensure_ascii=False) + "\n"


def run(op, arg="", answer=":yes", before=None, source="one two", path=None):
    env = dict(os.environ, HOME=str(home), PATH=path or f"{tools}:/usr/bin:/bin")
    with subprocess.Popen([repo / "neoblood", "--adapter-job"], env=env, cwd=home,
                          stdin=-1, stdout=-1, text=True, start_new_session=True) as worker:
        worker.stdin.write(packet(op, arg, source))
        worker.stdin.flush()
        replies = []
        try:
            while True:
                # Read complete frames from the text wrapper, including buffered data.
                line = worker.stdout.readline()
                assert line, (op, arg, replies)
                r = json.loads(line)
                replies.append(r)
                assert r["id"] == 7
                if r["tag"] == "ask":
                    if before:
                        before()
                    worker.stdin.write(packet(answer))
                    worker.stdin.flush()
                if r["tag"] in ("done", "error", "cancelled"):
                    assert (worker.wait(timeout=5) == 0) == (r["tag"] == "done")
                    return replies
        finally:
            if worker.poll() is None:
                worker.kill()


def stub(name, script):
    file = tools / name
    file.write_text("#!/bin/sh\nset -eu\n" + script)
    file.chmod(0o755)


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    tools = home / "bin"
    tools.mkdir()
    packages = home / ".local/share/neoblood/extensions"
    stub("node", 'echo v24.0.0')
    stub("npm", r"""
test "$1" = install
test "$2" = --prefix
cd "$3"
test "$4" = --ignore-scripts
mkdir -p node_modules/.bin
case "$8" in
  yaml-language-server@*) names=yaml-language-server; id=yaml ;;
  vscode-langservers-extracted@*) names='vscode-json-language-server vscode-css-language-server vscode-html-language-server'; id=json ;;
  svelte-language-server@*)
    names=svelteserver; id=svelte
    shift 8
    for spec in "$@"; do
        mkdir -p "node_modules/${spec%@*}"
        printf '{"version":"%s"}' "${spec##*@}" >"node_modules/${spec%@*}/package.json"
    done ;;
  pyright@*) echo 'fake npm error' >&2; exit 2 ;;
  *) echo "unexpected package $8"; exit 3 ;;
esac
echo "$id" >> "$HOME/attempted"
touch "$HOME/$id"
# Both installers must be running before either is allowed to finish.
for i in $(seq 1 100); do
    if test -f "$HOME/yaml" && test -f "$HOME/json"; then break; fi
    sleep .05
done
test -f "$HOME/yaml" && test -f "$HOME/json" || exit 1
for f in $names; do touch "node_modules/.bin/$f"; done
""")
    rows = run(":library")
    assert [r["tag"] for r in rows].count("package") == len(json.loads((repo / "extensions/catalog.json").read_text()))
    assert run(":install", "yaml missing")[-1]["tag"] == "error"
    assert run(":install", "yaml css", ":no")[-1]["tag"] == "done"
    assert not packages.exists()
    rows = run(":install", "yaml css scss json python")
    asks = [r["text"] for r in rows if r["tag"] == "ask"]
    assert len(asks) == 1 and asks[0].count("Install json") == 1
    assert rows[-1]["tag"] == "error" and "Installed 2/3 / failed python" in rows[-1]["text"], rows
    assert sorted((home / "attempted").read_text().splitlines()) == ["json", "yaml"]
    assert not list((packages / "python").iterdir())
    assert run(":install", "yaml css")[0]["tag"] == "log"
    assert all(r["tag"] != "ask" for r in run(":update", "extensions"))
    assert run(":install", "svelte")[-1]["tag"] == "done"
    extra = packages / "svelte/current/node_modules/svelte/package.json"
    expected = extra.read_text()
    extra.write_text('{"version":"0.0.0"}')
    repair = run(":update", "extensions")
    assert repair[-1]["tag"] == "done" and extra.read_text() == expected, repair
    assert all(r["tag"] != "ask" for r in run(":update", "extensions"))
    active = packages / "json/current"
    assert active.is_symlink()
    (active / "bin/node").unlink()
    previous = active.resolve()
    stub("npm", "exit 42")
    assert run(":install", "css")[-1]["tag"] == "error"
    assert active.resolve() == previous and previous.is_dir()
    assert run(":uninstall", "scss")[-1]["tag"] == "done" and not active.is_symlink()
    assert run(":uninstall", "yaml", before=lambda: (packages / "yaml/current").unlink())[-1]["tag"] == "error"

    # An editor started without the Go profile entry must still find the SDK.
    def inspected_go():
        rows = run(":inspect-tools", path=str(tools))
        return next(r["after"] for r in rows if r["text"] == "commands.go")

    sdk = Path("/usr/local/go/bin/go")
    assert inspected_go() == (str(sdk) if sdk.is_file() and os.access(sdk, os.X_OK) else "missing / go")
    config = home / ".config/neoblood"
    config.mkdir(parents=True)
    settings = config / "tools.json"
    settings.write_text(json.dumps({"commands": {"go": [str(tools / "missing go")]}}))
    rows = run(":install", "go")
    assert rows[-1]["tag"] == "error" and "commands.go" in rows[-1]["text"], rows
    settings.unlink()

    stub("go", r"""
test "$GOWORK" = off
case "$1" in
    mod) case "$3" in *@v0.25.1) exit 0;; *) echo '404 Not Found' >&2; exit 1;; esac ;;
    list) echo v0.25.1 ;;
    install)
        echo '#!/bin/sh' > "$GOBIN/gopls"
        echo 'echo golang.org/x/tools/gopls v0.25.1' >> "$GOBIN/gopls"
        chmod +x "$GOBIN/gopls" ;;
esac
""")
    assert inspected_go() == str(tools / "go")
    rows = run(":install", "go")
    assert rows[-1]["tag"] == "done" and sum(r["tag"] == "ask" for r in rows) == 2, rows
    assert run(":install", "go")[0]["tag"] == "log"
    (config / "tools.json").write_text(json.dumps({"agents": {"cursor": False}, "extensions": {"example": ["example"]}}))
    stub("example", """cat >/dev/null
echo '{"kind":"propose","revision":1,"at":1,"before":"invalid","after":"a"}'""")
    rows = run(":extension", "example")
    assert "does not match" in rows[-1]["text"], rows
    stub("example", """cat >/dev/null
echo '{"kind":"message","revision":1,"text":"hello from an external extension"}'""")
    assert run(":extension", "example")[0]["text"] == "hello from an external extension"

    # Require repeated nonblocking writes including offsets within UTF-8 scalars.
    stub("example", """python3 -c 'import json; data=json.loads(input()); print(json.dumps(dict(kind="message", revision=1, text=str(len(data["text"])))))'""")
    assert run(":extension", "example", source="XY東"*40001)[0]["text"] == "120003"

print("Native extension worker passed concurrent staging, approvals, aliases, repair, failure isolation and snapshots.")
