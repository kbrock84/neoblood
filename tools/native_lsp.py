"""Check the editor's actual LSP wire protocol offline, with unsaved text."""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def receive():
    while True:
        line = sys.stdin.buffer.readline()
        if line == b"\r\n":
            return json.loads(sys.stdin.buffer.read(size))
        assert line
        if line.startswith(b"Content-Length: "):
            size = int(line.split(b":")[1])


def send(**packet):
    body = json.dumps(dict(jsonrpc="2.0", **packet), ensure_ascii=False).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    sys.stdout.buffer.flush()


def server():
    if sys.argv[1] == "go" and os.access("/usr/local/go/bin/go", os.X_OK):
        assert "/usr/local/go/bin" in os.environ["PATH"].split(os.pathsep)
    init = receive()
    assert init["method"] == "initialize"
    folders = init["params"]["workspaceFolders"]
    assert folders[0]["uri"] == Path.cwd().as_uri()
    send(id=1, result=dict(capabilities=dict(
        diagnosticProvider={}, hoverProvider=True, definitionProvider=True, foldingRangeProvider=True)))
    assert receive()["method"] == "initialized"
    doc = receive()["params"]["textDocument"]
    assert doc["text"] == "x\nü🩸y" + "🩸" * 30000
    assert doc["uri"] == Path("a #ü." + sys.argv[1]).resolve().as_uri()
    query = receive()
    send(id="roots", method="workspace/workspaceFolders", params={})
    assert receive()["result"] == folders
    send(id="config", method="workspace/configuration", params=dict(items=[{}, {}]))
    assert receive()["result"] == [None, None]
    span = dict(start=dict(line=9, character=0))
    send(method="textDocument/publishDiagnostics", params=dict(
        uri=doc["uri"], version=0, diagnostics=[dict(range=span, message="stale")]))
    if "position" in query["params"]:
        assert query["params"]["position"] == dict(line=1, character=3)
    results = dict(hover=dict(contents=["hello", dict(value="world")]),
                   definition=[dict(targetUri=doc["uri"], targetRange=span)],
                   diagnostic=dict(items=[dict(range=span, message="new")]),
                   foldingRange=[dict(startLine=0, endLine=5)])
    send(id=2, result=results[query["method"].split("/")[-1]])
    assert receive()["method"] == "shutdown"
    send(id=3, result=None)
    assert receive()["method"] == "exit"


async def test(home):
    from test_languages import request
    # Simulate an editor launched before its shell added the Go SDK to PATH.
    (home / "python3").symlink_to(sys.executable)
    os.environ["PATH"] = str(home)
    version = home / ".local/share/neoblood/extensions/go/0.24.0-test"
    version.mkdir(parents=True)
    (version.parent / "current").symlink_to(version.name)
    tool = version / "gopls"
    tool.write_text("#!/usr/bin/env python3\nimport sys\nsys.argv.append('go')\n" + Path(__file__).read_text())
    tool.chmod(0o700)
    cfg = home / ".config/neoblood/tools.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"servers": {"yml": [sys.executable, str(Path(__file__).resolve()), "yml"]}}))
    for op, ext, expected in [
            (":hover", "go", ["hello\nworld"]),
            (":lsp", "go", ["! L10   new", "1 diagnostic"]),
            (":definition", "yml", ["L10   " + Path("a #ü.yml").resolve().as_uri()]),
            (":folds", "yml", ["L1 .. 6"])]:
        replies = await request("a #ü." + ext, "x\nü🩸y" + "🩸" * 30000, op, home, at=8)
        assert replies[1:] == expected, replies


if len(sys.argv) > 1:
    server()
else:
    with TemporaryDirectory() as d:
        os.chdir(d)
        asyncio.run(asyncio.wait_for(test(Path(d)), 20))
    print("Native LSP snapshots, configuration, UTF-16, diagnostics, hover, definitions and folds passed.")
