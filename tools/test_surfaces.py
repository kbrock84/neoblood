"""Use the sample Blood extension from the native editor."""
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:]:
    frame = json.load(sys.stdin)
    if sys.argv[1].startswith("slow-"):
        import time
        time.sleep(.45)
        result = dict(revision=frame["revision"])
        if sys.argv[1] == "slow-status":
            result.update(kind="component",slot="status",text="Late status")
        else:
            result.update(kind="pane",title="Slow pane",rows=[dict(title="Ready")])
        print(json.dumps(result))
        raise SystemExit
    ctx = frame["context"]
    if ctx["capability"] == "buffers":
        rows = [dict(title=b["title"],buffer=b["id"]) for b in ctx["buffers"] if not b["active"]]
    else:
        assert Path(ctx["workspace"]).resolve() == Path.home().resolve()
        assert ctx["path"] == "test.md"
        rows = [dict(title="Open drawing",path="drawing.svg",line=2)]
    print(json.dumps(dict(revision=frame["revision"],kind="picker",title="MY NAV",rows=rows)))
    raise SystemExit
from shlex import quote
from tempfile import TemporaryDirectory

import extensions as ui
from extensions import repo, tm, send, expect

with TemporaryDirectory() as tmp:
    root = ui.root = Path(tmp)
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True)
    commands = ["outline","outline-pane","outline-view","outline-status","outline-header"]
    tool = ["blood","run",str(repo / "examples/outline.blood")]
    tools = {k:tool for k in commands}
    for key in ("nav","slow-status","slow-pane"):
        tools[key] = [sys.executable,str(Path(__file__).resolve()),key]
        commands.append(key)
    (cfg / "tools.json").write_text(json.dumps({"extensions":tools,"agents":{"codex":[sys.executable]}}))
    (cfg / "extensions.json").write_text(json.dumps({
        "extensions":[dict(name=k,title=k,keys="") for k in commands],
        "providers":{"symbols":"outline","hover":"outline-pane","buffers":"nav","find":"nav"}}))
    (root / "test.md").write_text("# Alpha\ntext\n## Beta\nmore\n## Gamma\n")
    (root / "drawing.svg").write_text('<svg width="24" height="24">\n<rect width="12" height="12"/>\n</svg>\n')
    home = Path(os.environ.get("BLOOD_HOME", Path.home() / ".blood"))
    tm("new-session", "-d", "-x", "134", "-y", "32",
       f"export HOME={quote(tmp)} BLOOD_HOME={quote(str(home))}; "
       f"{quote(str(repo / 'neoblood'))} test.md; sleep 5")
    try:
        expect("NORMAL")
        send("Space","cs")
        expect("DOCUMENT OUTLINE","Go to line 1",timeout=15)
        send("beta")
        expect("Go to line 3")
        send("Enter")
        expect("3:1", absent="DOCUMENT OUTLINE")
        send("K")
        expect("DOCUMENT OUTLINE","j/k","NORMAL",timeout=15)
        send("z")
        expect("DOCUMENT OUTLINE","zoom",absent="NORMAL")
        tm("resize-window","-x","36","-y","10")
        expect("DOCUMENT OUTLINE","3 rows")
        send("G","Enter")
        tm("resize-window","-x","134","-y","32")
        expect("5:1",absent="DOCUMENT OUTLINE")
        send(":extension outline-view","Enter")
        expect("DOCUMENT OUTLINE","3 rows",absent="NORMAL",timeout=15)
        send("/","alpha","Enter")
        expect("1:1",absent="DOCUMENT OUTLINE")
        send(":preview","Enter")
        expect("MARKDOWN")
        send("K")
        # Check both sides of the pane after the preview-to-source transition.
        frame = expect("DOCUMENT OUTLINE","j/k","NORMAL","## Beta",timeout=15)
        divider = frame.index("DOCUMENT OUTLINE")
        assert all(any("## Beta" in row[part] for row in frame.splitlines())
                   for part in (slice(divider),slice(divider,None))), frame
        send("q")
        expect("MARKDOWN",absent="DOCUMENT OUTLINE")
        send(":preview","Enter")
        expect("NORMAL",absent="MARKDOWN")
        for slot in ("status","header"):
            send(f":extension outline-{slot}","Enter")
            expect("OUTLINE   /   3 landmarks",f"Extension / {slot}",timeout=15)
        send(":surface clear","Enter")
        expect("Components cleared",absent="landmarks")
        send(":surface","Enter")
        expect("DOCUMENT OUTLINE","j/k")
        send("q")
        expect("NORMAL",absent="DOCUMENT OUTLINE")
        send(":extension outline-status","Enter")
        expect("landmarks",timeout=15)
        send("A"," live","Escape")
        expect("NORMAL","Alpha live",absent="landmarks")
        send(":surface","Enter")
        expect("No extension view for this revision")
        send("Space","cs")
        expect("DOCUMENT OUTLINE","# Alpha live",timeout=15)
        send("Escape")
        expect("NORMAL",absent="DOCUMENT OUTLINE")
        send(":surface","Enter")
        expect("DOCUMENT OUTLINE")
        send("Escape")
        expect("NORMAL",absent="DOCUMENT OUTLINE")
        send("C-p")
        expect("MY NAV","Open drawing")
        send("drawing.svg")
        expect("Open drawing")
        send("Enter")
        expect("drawing.svg","2:1","<rect",absent="IMAGE")
        send("Space","fb")
        expect("MY NAV","test.md")
        send("Enter")
        expect("Alpha live",absent="MY NAV")
        send(":extension slow-status","Enter","j")
        expect("Late status","NORMAL")
        send(":surface clear","Enter")
        expect("Components cleared",absent="Late status")
        send("C-l")
        expect("ACP PROVIDERS")
        send("codex")
        expect("ACP PROVIDERS","Codex")
        send("Enter")
        expect("ACP codex","INSERT")
        send("retain this draft","C-h")
        expect("NORMAL","ACP codex")
        send(":extension slow-pane","Enter",":extension outline-pane","Enter")
        expect("DOCUMENT OUTLINE","j/k",timeout=15)
        send("q")
        expect("ACP codex",absent="DOCUMENT OUTLINE")
        send(":extension outline-status","Enter")
        expect("landmarks","ACP codex",timeout=15)
        send("C-l")
        expect("retain this draft","ACP codex")
    finally:
        tm("kill-server")
print("Blood extension picker, pane, view, status, header and stale results passed")
