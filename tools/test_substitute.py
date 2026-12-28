"""Compare real terminal key sequences and resulting files with clean Neovim."""
import json
import os
import sys
from pathlib import Path
from shlex import quote
from subprocess import run
from tempfile import TemporaryDirectory

import extensions as editor
from extensions import expect, repo, send, tm
from graphics_pty import session, wait_for

SAMPLE = "foo Foo foo\nfoo foo\nbar foo\nfoo end\n"


def reference(root, trace, seed):
    expected = root / "reference"
    expected.write_bytes(seed.encode())
    # Keep the key stream separate from Ex parsing, including quotes, pipes,
    # Unicode, confirmation answers, visual motions and literal backslashes.
    result = run(["nvim", "--clean", "-n", "-i", "NONE", "--headless", "reference",
                  "+set nomore nofixeol", "+call feedkeys($NB_KEYS, 'xt')",
                  "+call writefile([v:errmsg], 'err')", "+wq!"],
                 cwd=root, env=dict(os.environ, NB_KEYS=trace), timeout=6, capture_output=True)
    err = (root / "err").read_text().strip()
    assert not result.returncode and not err, (trace, err, result.stderr[-200:])
    return expected.read_bytes()


def compare(root, trace, seed):
    expected = reference(root, trace, seed)
    actual = root / "actual"
    actual.write_bytes(seed.encode())
    with session(args=(str(actual),), HOME=str(root), NEOBLOOD_GRAPHICS="0", quit_keys=b":wq\r") as fd:
        wait_for(fd, b"NORMAL")
        os.write(fd, trace.encode())
    assert actual.read_bytes() == expected, (trace, actual.read_bytes(), expected)


def traces():
    # Default, explicit and relative ranges, omitted delimiter, count and flags.
    for cmd in [":s/foo/new", ":%s/foo/new/g", ":%s/foo//g", ":substitute!foo!all!gi",
                ":2,3s/foo/X/g", ":2,$s/foo/x/", "j:.,.+1s/foo/x/g", "j:.-1,$s/foo/z/g",
                ":1,2s/foo/X/g 2", ":$s/foo/last/", ":s/foo/new/ 2", ":%s/notfound/x/e",
                ":%s/foo/x/gn", ":%s/FOO/x/gi", r":%s/\cFoO/x/g", r":%s/\CFoo/x/gi",
                r":%s/\<foo\>/<&>/g", r":%s/^/>> /", r":%s/$/!/", r":%s/\v(foo|bar)/\U\1/g",
                r":%s/\(foo\) \(foo\)/\2-\1/g", r":%s/f\zsoo\ze/X/g", r":%s/foo/\&-\0-\u&/g",
                r":%s/foo/\rX/", r":%s/foo\nfoo/merged/g", r":%s/\(foo\) \1/double/g",
                r":%s/f.\{-}o/x/g", r":%s#foo#a\#b#g", r":%s/fo\@=o/x/g",
                r":%s/\(fo\)\@<=o/x/g"]:
        yield cmd + "\r", SAMPLE
    for keys in ["Vj:s/foo/new/g\r", "2GkVj:s/foo/new/\r", "G2kVk:s/foo/X/g\r",
                 "v2l:s/foo/word/g\r", r"v2l:s/\%Vfoo/word/g" + "\r",
                 "/foo\r:s//word/\r", ":s/foo/X/g\rj:s\r", ":s/foo/X/g\rj:&&\r",
                 ":s/foo/X/g\rj:&\r", ":s/foo/X/g\rg&", ":s/foo/X/\r/bar\r:~\r",
                 ":s/foo/red/\rj:s/foo/~s/g\r", ":%s/foo/X/g\ru", ":%s/foo/X/g\ru\x12",
                 ":%s/foo/X/gc\rnya", ":%s/foo/X/gc\ryq", ":%s/foo/X/gc\rnl",
                 ":%s/foo/X/gc\rnna" + "u"]:
        yield keys, SAMPLE
    yield r":%s/\/tmp\/old/\/var\/new/g" + "\r", "/tmp/old /tmp/old\n"
    yield r":%s/\Vapp.v1/next/g" + "\r", "app.v1 appXv1\n"
    yield r":snomagic/a.b/literal/g" + "\r", "a.b aXb\n"
    yield r":%s/\(\w\+\), \(\w\+\)/\2 \1/" + "\r", "Baker, Alice\nGuest, Bob\n"
    yield r":%s/\d\+/\=submatch(0)+1/g" + "\r", "v2 v11\n42\n"
    yield r":%s/foo/\=printf('%02d',line('.')) . toupper(submatch(0))/g" + "\r", SAMPLE
    yield r":%s/\s\+$//" + "\r", "a   \nb\t\t\nc\n"
    yield r":%s/\_s\+/ /g" + "\r", "a  \n  b   c\n"
    yield ":%s/猫/🩸/g\r", "猫 café 猫\né猫\n"
    yield ":%s/foo/bar/g\r", "\ufefffoo\r\nfoo foo\r\n"

    yield r":/START/,/END/s/foo/X/g" + "\r", "foo\nSTART foo\nfoo foo\nEND foo\nfoo\n"
    yield r":/START/+1,/END/-1s/foo/X/" + "\r", "foo\nSTART foo\nfoo foo\nEND foo\nfoo\n"
    yield "G:?foo?s//X/g\r", SAMPLE
    yield ":/bar/s//X/\r", SAMPLE
    yield "ma2jmb:'a,'bs/foo/X/g\r", SAMPLE
    yield ":2;+1s/foo/X/g\r", SAMPLE
    yield ":s/foo/X/\rj&", SAMPLE
    yield "3:s/foo/X/g\r", SAMPLE
    yield "Vj:s/foo/a much longer text/g\r:'<,'>s/text/X/g\r", SAMPLE
    yield "Vj:s/foo/x/g\r:'<,'>s/x/X/g\r", SAMPLE
    yield "Vj:s/foo/a\\rb/g\r:'<,'>s/b/X/g\r", SAMPLE
    yield "Vj:s/foo/a much longer text/g\ru:'<,'>s/foo/X/g\r", SAMPLE
    yield r"v5l:s/\%V.*\%V/selected/g" + "\r", SAMPLE
    yield r":%s/fo\%[obar]/X/g" + "\r", "fox foo foobar\n"
    yield r":%s/foo/\u\L&/g" + "\r", SAMPLE
    yield r":%s/foo\n^foo/merged/g" + "\r", SAMPLE
    yield "/f.o\r:s//X/g\r", SAMPLE
    yield "2/foo\r:s//X/g\r", SAMPLE
    yield "/f.o\rnx", SAMPLE
    yield "G?f.o\rnx", SAMPLE
    yield r"/\d\+" + "\rnx", "a 1 b 2\nc 3\n"
    yield r":s/f.o/X/" + "\rnx", SAMPLE
    yield ":%s/\x12\x17/X/g\r", SAMPLE
    yield "/foo\r:%s/\x12//X/g\r", SAMPLE
    yield ":%s/foo/WRONG\x17right/g\r", SAMPLE
    yield "Vj:\x15%s/foo/X/g\r", SAMPLE
    yield ":2,3s/FOO/X/gic\ryna", SAMPLE
    yield ":%s/foo/X/gc\rya" + "u\x12", SAMPLE
    yield r":%s/\d\+/\=submatch(0)*10+line('.')/g" + "\r", "a 2\nb 3\n"
    yield r":s/\w\+/\=toupper(submatch(0)) . '-' . col('.')/g" + "\r", "apple tea\n"
    yield r":%s#\d\+#\=submatch(0)/2#g" + "\r", "2 4 8\n"
    yield r":%s/é/\u&/g" + "\r", "été élan\n"
    yield r":%s/\v(\w+)(\s+\1)+/\1/g" + "\r", "dog cat cat dog\n"
    yield ":%s/a/é/g\r", "a a a\nαaα\n"
    yield ":%s/foo/bar/g\r", "foo\nno final foo"


def size_limit(root):
    # This is large enough to skip preview. The first substitution would
    # exceed the file limit. The second must still see every original match.
    file = root / "large.txt"
    seed = "foo foo\n" * 110_000
    file.write_bytes(seed.encode())
    with session(args=(str(file),), HOME=str(root), NEOBLOOD_GRAPHICS="0", quit_keys=b":wq\r") as fd:
        wait_for(fd, b"NORMAL")
        os.write(fd, b":%s/foo/too-large/g\r")
        wait_for(fd, b"1 MiB limit")
        os.write(fd, b":%s/foo/X/g\r")
    assert file.read_bytes() == seed.replace("foo", "X").encode()


def interactive(root):
    editor.root = root
    cfg = root / ".config/neoblood"
    cfg.mkdir(parents=True, exist_ok=True)
    # This draft needs an executable provider entry, never a live session.
    stub = [sys.executable, "-c", "raise SystemExit(1)"]
    (cfg / "tools.json").write_text(json.dumps({"agents": {"codex": stub}}))
    file = root / "sample.txt"
    file.write_text(SAMPLE)
    tm("new-session", "-d", "-x", "96", "-y", "23",
       f"export HOME={quote(str(root))}; {quote(str(repo / 'neoblood'))} sample.txt; echo CLOSED; sleep 3")
    try:
        expect("NORMAL")
        send("Vj", ":")
        expect(":'<,'>")
        send("s/foo/BLOOD/g")
        expect("BLOOD Foo BLOOD", "BLOOD BLOOD", "bar foo")
        assert file.read_text() == SAMPLE
        send("Escape")
        expect("NORMAL", "foo Foo foo", absent="BLOOD Foo")
        send("ggvll", "Escape")
        expect("NORMAL", absent="VISUAL")
        send(r":'<,'>s/\%Vfoo/bar/g", "Enter")
        expect("bar Foo foo", "foo foo")
        send("u")
        expect("Unchanged", "foo Foo foo")
        send(":%s/foo/test/gn", "Enter")
        expect("6 matches on 4 lines", "foo Foo foo")
        send(":%s/foo/test/gc", "Enter")
        expect("1/6", "Replace with test", "l last")
        send("n")
        expect("2/6")
        send("l")
        expect("NORMAL", "foo Foo test", "foo foo")
        send("u")
        expect("foo Foo foo", "Unchanged")
        send(":%s/foo/42/gc", "Enter", "y")
        expect("2/6", "42 Foo foo")
        send("C-c")
        expect("NORMAL", "42 Foo foo", absent="Replace with")
        send("u")
        expect("foo Foo foo", "Unchanged")
        send("C-l")
        expect("ACP PROVIDERS", "Codex")
        send("Enter")
        expect("INSERT")
        send("foo foo", "Escape")
        expect("Enter send", "foo foo")
        send(":%s/foo/42/gc", "Enter")
        expect("1/2", "Replace with 42")
        send("a")
        expect("42 42", "Enter send", "foo Foo foo")
        send("C-h", ":qa!", "Enter")
        expect("CLOSED")
        assert file.read_text() == SAMPLE
    finally:
        tm("kill-server")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="nb-replace-") as tmp:
        interactive(Path(tmp))
        size_limit(Path(tmp))
        for count, (trace, seed) in enumerate(traces(), start=1):
            compare(Path(tmp), trace, seed)
        print(f"{count} Neovim substitution traces passed")
