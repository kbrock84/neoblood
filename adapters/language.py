"""Short-lived language and extension processes use immutable snapshots."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import library
import vue


TYPES = {
    "c": "c h", "cpp": "cc cpp cxx hpp hh hxx", "markdown": "md markdown mdx",
    "typescript": "ts mts cts", "typescriptreact": "tsx", "javascript": "js mjs cjs",
    "javascriptreact": "jsx", "python": "py pyw pyi", "shellscript": "sh bash zsh ksh",
    "json": "json", "jsonc": "jsonc", "yaml": "yaml yml", "html": "html htm",
    "css": "css", "scss": "scss", "less": "less", "vue": "vue", "svelte": "svelte",
    "ruby": "rb rbw rake gemspec ru", "elixir": "ex exs", "heex": "heex", "kotlin": "kt kts",
}
LANGUAGE = {ext: lang for lang, extensions in TYPES.items() for ext in extensions.split()}


SHELL_STARTUP = {
    ".bashrc", ".bash_profile", ".bash_login", ".bash_logout", ".bash_aliases",
    ".bash_completion", ".basic", "bashrc", "bash.bashrc", ".zshrc", ".zshenv",
    ".zprofile", ".zlogin", ".zlogout", ".zsh_aliases", "zshrc", "zshenv",
    "zprofile", "zlogin", "zlogout", ".profile", "profile", ".shrc", ".kshrc",
    ".envrc", ".aliases", ".xinitrc", ".xsession",
}


def language_for(path):
    name = path.name.lower()
    if name in SHELL_STARTUP or name == ".env" or name.startswith(".env."):
        return "shellscript"
    if name in {".eslintrc", ".prettierrc", ".babelrc", ".swcrc"}:
        return "json"
    if path.name in ("Gemfile", "Rakefile", "Guardfile"):
        return "ruby"
    ext = path.suffix.lstrip(".").lower() or (name[1:] if name.startswith(".") else "blood")
    return LANGUAGE.get(ext, ext)


def preset(lang):
    root = Path.home() / ".local/share/neoblood/languages-v1"
    if lang == "blood":
        return ["blood", "lsp"]
    if lang == "braki":
        private = root / "bin/braki"
        return [str(private) if private.is_file() else "braki", "lsp"]
    if lang in ("c", "cpp"):
        return [str(root / "bin/clangd"), "--background-index=false", "--enable-config=false"]
    if lang == "markdown":
        return ["/usr/bin/env", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1", str(root / "bin/marksman"), "server"]
    managed = library.server(lang)
    if lang == "ruby":
        if not managed:
            return ["ruby-lsp"]
        gems = str(managed) + os.pathsep + os.environ.get("GEM_PATH", "")
        path = str(managed / "bin") + os.pathsep + os.environ.get("PATH", os.defpath)
        return ["/usr/bin/env", "GEM_PATH=" + gems, "PATH=" + path, str(managed / "bin/ruby-lsp")]
    if lang in ("elixir", "heex"):
        return [str(managed / "expert") if managed else "expert", "--stdio"]
    if lang == "kotlin":
        return [str(managed / "kotlin-server/bin/intellij-server") if managed else "kotlin-lsp", "--stdio"]
    root = managed or root
    if lang == "go":
        return [str(root / "gopls")] if (root / "gopls").is_file() else ["gopls"]
    if lang in library.NODE_SERVERS and (root / "bin/node").is_file():
        return [str(root / "bin/node"), str(root / "node_modules/.bin" / library.NODE_SERVERS[lang]),
                "start" if lang == "shellscript" else "--stdio"]


def position(source, at):
    prefix = source.encode()[:at].decode()
    return {"line": prefix.count("\n"),
            "character": len(prefix.rsplit("\n", 1)[-1].encode("utf-16-le")) // 2}


async def read_lsp(stream):
    size = None
    for _ in range(32):
        header = await stream.readline()
        if not header:
            raise EOFError
        if header == b"\r\n":
            break
        if header.lower().startswith(b"content-length:"):
            size = int(header.split(b":", 1)[1])
    if not size or not 0 < size <= 4 << 20:
        raise ValueError("Invalid LSP frame")
    return json.loads(await stream.readexactly(size))


async def check(job):
    r = job.req
    path = Path(r["path"] or "untitled.blood").resolve(strict=False)
    lang = language_for(path)
    default = preset(lang)
    args = job.argv("servers", lang, default, path.suffix.lstrip("."))
    if lang == "vue" and args == default and (package := library.server(lang)):
        async with vue.typescript(args[0], package, path, r["source"], read_lsp) as query:
            return await session(job, path, lang, args, ts=query)
    # Older Braki CLIs render a project file named "lsp" to lsp.svg.
    if lang == "braki" and args[1:] == ["lsp"]:
        if "/" in args[0]:
            args = [str(Path(args[0]).absolute()), "lsp"]
        with tempfile.TemporaryDirectory(prefix="nb-braki-") as cwd:
            return await session(job, path, lang, args, cwd)
    return await session(job, path, lang, args)


async def session(job, path, lang, args, cwd=None, ts=None):
    r = job.req
    root = Path.cwd() if path.is_relative_to(Path.cwd()) else path.parent
    p = await job.start(args, cwd=cwd)
    uri = path.as_uri()

    async def send(**kw):
        body = json.dumps(dict(jsonrpc="2.0", **kw), ensure_ascii=False).encode()
        p.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
        await p.stdin.drain()

    folders = [{"uri": root.as_uri(), "name": root.name}]

    def diagnostics(items, include_count=True):
        for d in items[:40]:
            job.emit(f"! L{1+d['range']['start']['line']}   {d['message']}")
        if include_count:
            job.emit("1 diagnostic" if len(items) == 1 else f"{len(items)} diagnostics")

    async def result(number):
        while True:
            msg = await read_lsp(p.stdout)
            if "method" in msg and "id" in msg:
                if msg["method"] == "workspace/configuration":
                    await send(id=msg["id"], result=[None] * len(msg["params"]["items"]))
                elif msg["method"] == "workspace/workspaceFolders":
                    await send(id=msg["id"], result=folders)
                else:
                    await send(id=msg["id"], error={"code": -32601, "message": "Unsupported"})
            elif msg.get("method") == "tsserver/request" and lang == "vue":
                seq, command, args = msg["params"][0]
                body = await ts(command, args) if ts and command.startswith("_vue:") else None
                await send(method="tsserver/response", params=[[seq, body]])
            elif msg.get("method") == "textDocument/publishDiagnostics":
                params = msg["params"]
                if params["uri"] != uri or params.get("version") not in (None, 1):
                    continue
                if number is None or r["op"] != ":lsp":
                    diagnostics(params["diagnostics"], number is None)
                if number is None:
                    return
            elif number is not None and msg.get("id") == number:
                if "error" in msg:
                    raise ValueError("Language server rejected request")
                return msg["result"]

    # Bash LS defers analysis until its asynchronous configuration round
    # trip finishes. A one-shot request can arrive before that happens.
    workspace = {"configuration": lang != "shellscript", "workspaceFolders": True, "diagnostics": {}}
    try:
        await send(id=1, method="initialize", params=dict(processId=None, rootUri=root.as_uri(),
                   workspaceFolders=folders, capabilities={"general": {"positionEncodings": ["utf-16"]},
                   "workspace": workspace, "textDocument": {
                       "diagnostic": {},
                       "publishDiagnostics": {}, "hover": {}, "definition": {}, "documentSymbol": {},
                       "foldingRange": {}}}))
        caps = (await result(1))["capabilities"]
    except (EOFError, ConnectionError, asyncio.IncompleteReadError) as exc:
        if lang == "braki":
            raise ValueError("Check that your Braki build supports 'braki lsp'") from exc
        raise
    if caps.get("positionEncoding", "utf-16") != "utf-16":
        raise ValueError("Server did not negotiate UTF-16")
    job.emit(f"+ {lang}   /   UTF-16   /   rev {r['rev']}")
    await send(method="initialized", params={})
    await send(method="textDocument/didOpen", params={"textDocument": dict(
        uri=uri, version=1, languageId=lang, text=r["source"])})
    if r["op"] == ":lsp" and caps.get("diagnosticProvider") not in (None, False):
        await send(id=2, method="textDocument/diagnostic", params={"textDocument": {"uri": uri}})
        diagnostics((await result(2))["items"])
    elif r["op"] == ":lsp":
        try:
            await asyncio.wait_for(result(None), 5)
        except asyncio.TimeoutError:
            job.emit("No diagnostic publication within 5s")
    else:
        name = {":hover": "hover", ":definition": "definition", ":symbols": "documentSymbol",
                ":folds": "foldingRange"}[r["op"]]
        if caps.get(name+"Provider") in (None, False):
            raise ValueError(f"{name} unsupported by this server")
        params = {"textDocument": {"uri": uri}}
        if name in ("hover", "definition"):
            params["position"] = position(r["source"], r["at"])
        await send(id=2, method="textDocument/"+name, params=params)
        items = await result(2)
        for item in (items if isinstance(items, list) else [items])[:64]:
            if name == "hover":
                contents = (item or {}).get("contents")
                parts = contents if isinstance(contents, list) else [contents]
                text = "\n".join(part.get("value", "") if isinstance(part, dict) else part or ""
                                 for part in parts)
                job.emit(text.strip() or "No documentation here", "hover")
            elif not item:
                job.emit("No result")
            elif "startLine" in item:
                job.emit(f"L{item['startLine']+1} .. {item['endLine']+1}")
            else:
                loc = item.get("location", item)
                span = loc.get("range", loc.get("targetRange"))
                job.emit(f"L{span['start']['line']+1}   " +
                         str(item.get("name") or loc.get("uri") or loc.get("targetUri")))
    # Give a healthy server time to flush its state. Job.run reaps a hung child.
    async def shutdown():
        await send(id=3, method="shutdown", params=None)
        await result(3)
        await send(method="exit", params=None)
        p.stdin.close()
        await p.wait()

    try:
        await asyncio.wait_for(shutdown(), 2)
    except (asyncio.TimeoutError, EOFError, ConnectionError):
        job.emit("Language server ended without a clean shutdown")


EXTENSION_SECONDS = 12


async def extension(job):
    r = job.req
    name = r["arg"] or "guard"
    program = Path(__file__).resolve().parents[1] / "examples/guard.blood"
    args = job.argv("extensions", name, ["blood", "run", str(program)] if name == "guard" else library.command(name))
    with tempfile.TemporaryDirectory(prefix="nb-extension-") as cwd:
        proc = await job.start(args, cwd=cwd)
        frame = dict(command=name, text=r["source"], revision=r["rev"], cursor=r["at"],
                     capabilities=["message", "propose"])

        async def request():
            proc.stdin.write(json.dumps(frame, ensure_ascii=False).encode()+b"\n")
            await proc.stdin.drain()
            proc.stdin.close()
            return await proc.stdout.readline()

        line = await asyncio.wait_for(request(), EXTENSION_SECONDS)
        if not line:
            raise ValueError("Extension did not return a response")
        reply = json.loads(line)
        if type(reply.get("revision")) is not int or reply["revision"] != r["rev"]:
            raise ValueError("Stale extension")
        if reply["kind"] == "message":
            job.emit(reply["text"])
        elif reply["kind"] == "propose":
            job.propose(reply["at"], reply["before"], reply["after"])
        else:
            raise ValueError("Undeclared extension capability")


async def git_status(job):
    proc = await job.start(["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
                            "status", "--short", "--untracked-files=normal"])
    count = 0
    while line := await proc.stdout.readline():
        count += 1
        if count <= 80:
            job.emit(line.decode(errors="replace").rstrip())
    if await proc.wait():
        raise ValueError("Cannot read Git status")
    job.emit(f"{count} changes")
