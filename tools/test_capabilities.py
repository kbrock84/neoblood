"""Replace commands without changing their leader or direct keybindings."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from shlex import quote

if __name__ == "__main__" and sys.argv[1:]:
    frame = json.load(sys.stdin)
    ctx = frame["context"]
    name = ctx["capability"]
    mode = "line" if ctx["linewise"] else "char" if ctx["selection"] else "cursor"
    text = f'provider {name or frame["command"]} {ctx["start"]}-{ctx["end"]} {ctx["argument"]} / {mode}'
    print(json.dumps(dict(revision=frame["revision"],kind="message",text=text)))
    raise SystemExit

import extensions as ui
from extensions import tm, send, expect, repo

with TemporaryDirectory() as tmp:
    root = ui.root = Path(tmp)
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    (root / "x.py").write_text("abc\ndef\n")
    config = cfg / "extensions.json"
    config.write_text(json.dumps({"extensions":[dict(name="sample", title="Sample", keys="")],
                                  "providers":{k:"sample" for k in ("hover","find","comment","definition","diff")}}))
    (cfg / "tools.json").write_text(json.dumps(dict(extensions={"sample":[sys.executable,str(Path(__file__).resolve()),"extension"]})))
    tm("new-session", "-d", "-x", "144", "-y", "34",
       f"HOME={quote(tmp)} {quote(str(repo / 'neoblood'))} x.py; sleep 5")
    try:
        expect("NORMAL")
        send("3K")
        expect("provider hover 0-0")
        send("j")
        expect("2:1")
        send("gg")
        expect("1:1")
        for key, name in [("K","hover"),("C-p","find"),("gd","definition"),("gcc","comment")]:
            send(key)
            expect(f"provider {name} 0-0")
        send("Vjgc")
        expect("provider comment 0-8")
        send("Escape")
        expect("NORMAL")
        send("Space","gv")
        expect("provider diff", "split")
        send(":provide hover builtin","Enter")
        expect("hover / builtin")
        send(":capabilities","Enter","hover")
        expect("CAPABILITIES","builtin")
        send("Enter","sample","Enter")
        expect("hover / sample")
        config.write_text('{"providers":{"yes":"sample"}}')
        send(":reload","Enter")
        expect("Invalid extensions.json")
        send("K")
        expect("provider hover")
        send(":provide comment builtin","Enter","gcc")
        expect("# def")
    finally:
        tm("kill-server")

    # Exact IDs outrank fuzzy or exact matches on another row's title.
    # An extension called builtin is still callable directly.
    names = ["sample", "git", "builtin"]
    config.write_text(json.dumps({
        "extensions": [dict(name=name, title=f"Custom {name}", keys="") for name in names],
        "providers": {"find":"git", "files":"sample", "comment":"sample", "trim":"sample"},
    }))
    (cfg / "tools.json").write_text(json.dumps({"extensions": {
        name:[sys.executable, str(Path(__file__).resolve()), "extension"] for name in names
    }}))
    (root / "x.py").write_text("abc\ndëf\n")
    tm("new-session", "-d", "-x", "144", "-y", "34",
       f"HOME={quote(tmp)} {quote(str(repo / 'neoblood'))} x.py; sleep 5")
    try:
        expect("NORMAL")
        send("Vj:comment", "Enter")
        expect("provider comment 0-9", "/ line")
        send("0vll:trim", "Enter")
        expect("provider trim 4-8", "/ char")
        send("0vl:extension builtin", "Enter")
        expect("provider builtin 4-7", "/ char")
        send("ggVj:s/abc/xyz/", "Enter")
        expect("xyz", "1 substitution")
        send(":capabilities", "Enter", "git", "Enter")
        expect("PROVIDER / git", "Use built-in git", absent="Custom builtin")
        send("git", "Enter")
        expect("git / git")
        send(":git", "Enter")
        expect("provider git")
    finally:
        tm("kill-server")

    tm("new-session", "-d", "-x", "144", "-y", "34",
       f"HOME={quote(tmp)} {quote(str(repo / 'neoblood'))}; sleep 5")
    try:
        expect("Browse files")
        send("f")
        expect("provider files", absent="FILES  //")
    finally:
        tm("kill-server")
print("capability dispatch ok")
