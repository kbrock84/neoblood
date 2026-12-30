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
    text = f'provider {name} {ctx["start"]}-{ctx["end"]} {ctx["argument"]}'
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
print("capability dispatch ok")
