"""Offline installer and language checks through the compiled Blood worker."""
import fcntl
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
from unittest.mock import patch

from adapter_contract import EDITOR, worker


def fixture_server():
    """Return the language ID the editor actually sent, including Vue's TS bridge."""
    def receive():
        line = sys.stdin.buffer.readline()
        assert line.startswith(b"Content-Length: ") and sys.stdin.buffer.readline() == b"\r\n"
        return json.loads(sys.stdin.buffer.read(int(line.split(b":")[1])))

    def send(**value):
        body = json.dumps(value).encode()
        sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        sys.stdout.buffer.flush()

    if any(arg.endswith("/tsserver.js") for arg in sys.argv):
        for line in sys.stdin:
            command = json.loads(line)
            send(type="response", request_seq=command["seq"], body=dict(command=command["command"]))
        return
    assert receive()["method"] == "initialize"
    send(id=1, result=dict(capabilities=dict(hoverProvider=True)))
    assert receive()["method"] == "initialized"
    language = receive()["params"]["textDocument"]["languageId"]
    assert receive()["method"] == "textDocument/hover"
    if language == "ruby":
        assert "/extensions/ruby/" in os.environ["GEM_PATH"]
    if language == "vue":
        send(method="tsserver/request", params=[[7, "_vue:test", {}]])
        assert receive()["params"] == [[7, {"command": "_vue:test"}]]
    send(id=2, result=dict(contents=language))
    assert receive()["method"] == "shutdown"
    send(id=3, result=None)
    assert receive()["method"] == "exit"


def stub(name, script):
    file = Path.home() / "bin" / name
    file.write_text("#!/bin/sh\nset -eu\n" + script)
    file.chmod(0o755)


def check_go(packages):
    stub("go", r"""
test "$GOWORK" = off
test "$GOPROXY" = https://proxy.invalid
echo "$*" >> "$HOME/commands"
case "$1" in
  mod)
    case "$3" in
      golang.org/x/tools/gopls@v0.0.1|golang.org/x/tools/gopls@v99.0.0) exit 0 ;;
    esac
    test "$FAIL" = none && exit 0
    echo "$FAIL" >&2; exit 1 ;;
  list) test "$2" = -m; echo v0.0.1 ;;
  install)
    test "$GOBIN" = "$PWD"
    printf '#!/bin/sh\necho golang.org/x/tools/gopls %s\n' "${2##*@}" > "$GOBIN/gopls"
    if test "$FAIL" = none; then printf '#!/bin/sh\necho incorrect\n' > "$GOBIN/gopls"; fi
    chmod +x "$GOBIN/gopls" ;;
  *) exit 1 ;;
esac
""")
    current = packages / "go/current"
    commands = Path.home() / "commands"
    with patch.dict(os.environ, GOPROXY="https://proxy.invalid", FAIL="404 Not Found"):
        rows = worker(":install", "go", answers=[True, False])
        assert any("v0.0.1" in r["text"] for r in rows if r["tag"] == "ask")
        assert len(commands.read_text().splitlines()) == 2 and not current.is_symlink()
        worker(":install", "go", answers=[True, True])
        previous = current.resolve(strict=True)
        assert previous.name.startswith("0.0.1-")
        rows = worker(":update", "go", answers=[True])
        assert any("Keeping current gopls" in r["text"] for r in rows)
        for failure in ("verifying module checksum: 404 Not Found", "403 Forbidden"):
            os.environ["FAIL"] = failure
            commands.write_text("")
            worker(":update", "go", answers=[True], expected="error")
            assert len(commands.read_text().splitlines()) == 1
        os.environ["FAIL"] = "none"
        rows = worker(":update", "go", answers=[True], expected="error")
        assert "Unexpected gopls version" in rows[-1]["text"]
        assert current.resolve(strict=True) == previous
        # A proxy-approved newer release must be repaired at its own version.
        os.environ["FAIL"] = "404 Not Found"
        current.unlink()
        current.symlink_to("99.0.0-cache")
        for scope in ("go", "extensions"):
            commands.write_text("")
            worker(":update", scope, answers=[True])
            assert commands.read_text().splitlines()[0].endswith("gopls@v99.0.0")
            assert current.resolve(strict=True).name.startswith("99.0.0-")
            (current / "gopls").unlink()


def check_packs(packages):
    catalog = json.loads((EDITOR.parent / "extensions/catalog.json").read_text())
    for name in ("../other", "/tmp", "foo bar", "node@latest"):
        worker(":install", name, expected="error")
    packages.mkdir(parents=True, exist_ok=True)
    with (packages.parent / "updates.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = worker(":install", "ruby", answers=[True], expected="error")
        assert "Another installation" in rows[-1]["text"]

    stub("curl", 'printf "%s\\n" "$@" > "$HOME/url"; echo corrupt > download')
    for name in ("kotlin", "elixir"):
        item = catalog[name]
        for host in ("darwin_arm64", "linux_amd64"):
            assert len(bytes.fromhex(item["sha256"][host])) == 32
        prev = packages / name / "0.0.1-cache"
        prev.mkdir(parents=True)
        link = prev.parent / "current"
        link.symlink_to(prev.name)
        rows = worker(":update", name, expected="error", answers=[True])
        assert "checksum mismatch" in rows[-1]["text"], rows
        url = (Path.home() / "url").read_text().splitlines()[-1]
        assert item["version"] in url and url.startswith("https://")
        if name == "kotlin":
            assert url.endswith(".sit" if sys.platform == "darwin" else ".tar.gz")
        assert link.resolve() == prev and sorted(prev.parent.iterdir()) == [prev, link]
    stub("gem", r"""
test "$1 $2" = "install ruby-lsp"
test "$7" = "$PWD" && test "$9" = "$PWD/bin"
mkdir bin
printf '#!/bin/sh\nexec "$FIXTURE_PYTHON" "$FIXTURE" --lsp\n' > bin/ruby-lsp
chmod +x bin/ruby-lsp
""")
    worker(":install", "ruby", answers=[True])
    assert (packages / "ruby/current/bin/ruby-lsp").is_file()

    # An incomplete Vue installation first lacks both TS files, then just the plugin.
    active = packages / "vue" / (catalog["vue"]["version"] + "-cache")
    (active / "bin").mkdir(parents=True)
    (active.parent / "current").symlink_to(active.name)
    node = active / "bin/node"
    node.write_text('#!/bin/sh\nexec "$FIXTURE_PYTHON" "$FIXTURE" --lsp "$@"\n')
    node.chmod(0o755)
    modules = active / "node_modules"
    (modules / ".bin").mkdir(parents=True)
    (modules / ".bin/vue-language-server").touch()
    for extra in ("typescript/lib/tsserver.js", "@vue/typescript-plugin/package.json"):
        rows = worker(":install", "vue", answers=[False])
        assert "Repair vue" in rows[0]["text"], rows
        file = modules / extra
        file.parent.mkdir(parents=True)
        file.touch()
    for spec in catalog["vue"]["extra"]:
        package, version = spec.rsplit("@", 1)
        (modules / package / "package.json").write_text(json.dumps({"version":version}))
    worker(":install", "vue")

    command = [sys.executable, str(Path(__file__).resolve()), "--lsp"]
    config = Path.home() / ".config/neoblood/tools.json"
    config.parent.mkdir(parents=True)
    cases = {"a.go": "go", "a.ts": "typescript", "a.js": "javascript",
             "a.jsx": "javascriptreact", "a.tsx": "typescriptreact", "a.exs": "elixir",
             "a.heex": "heex", "a.kts": "kotlin", "a.svelte": "svelte", ".babelrc": "json"}
    for name in (".zshrc", ".bashrc", ".basic", ".profile", ".envrc", ".env.local", "a.zsh"):
        cases[name] = "shellscript"
    config.write_text(json.dumps({"servers": {lang: command for lang in cases.values()}}))
    cases.update({"a.rb": "ruby", "a.gemspec": "ruby", "a.vue": "vue"})
    for name, language in cases.items():
        rows = worker(":hover", path=name)
        assert any(r["tag"] == "hover" and r["text"] == language for r in rows), (name, rows)


if __name__ == "__main__":
    if "--lsp" in sys.argv:
        fixture_server()
    else:
        signal.alarm(60)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, HOME=str(Path(tmp).resolve()), PATH=f"{Path(tmp).resolve()}/bin:/usr/bin:/bin",
                FIXTURE_PYTHON=sys.executable, FIXTURE=str(Path(__file__).resolve())):
            (Path.home() / "bin").mkdir()
            packs = Path.home() / ".local/share/neoblood/extensions"
            check_go(packs)
            check_packs(packs)
        print("Native gopls fallback, pack integrity, language overrides, Vue bridge and locks passed.")
