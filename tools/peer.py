"""Disposable ACP peer. No credentials, network, or shell."""
import json
import os
from pathlib import Path
import sys

sid = "local"


def reply(**msg):
    wire = (json.dumps(dict(jsonrpc="2.0", **msg)) + "\n").encode()
    for i in range(0, len(wire), 5):
        os.write(1, wire[i:i+5])


def update(text, session=sid):
    reply(method="session/update", params=dict(sessionId=session, update=dict(
        sessionUpdate="agent_message_chunk", content=dict(type="text", text=text))))


def read():
    return json.loads(sys.stdin.readline())


def main():
    msg = read()
    assert msg["method"] == "initialize"
    reply(id=msg["id"], result=dict(protocolVersion=1, agentCapabilities={}))
    msg = read()
    assert msg["method"] == "session/new" and msg["params"]["cwd"] == str(Path.cwd())
    reply(id=msg["id"], result=dict(sessionId=sid, configOptions=[
        dict(id="model", category="model", type="select", options=[dict(value="small")])]))
    msg = read()
    if msg["method"] == "session/set_config_option":
        assert msg["params"]["value"] == "small"
        reply(id=msg["id"], result={"configOptions": []})
        msg = read()
    assert msg["method"] == "session/prompt"
    text = msg["params"]["prompt"][0]["text"]
    if text == "first\ncafé":
        assert not Path("buffer.txt").exists()
        update("exact multiline received")
        reply(id=msg["id"], result={"stopReason": "end_turn"})
        read()
        return
    if text.startswith("Review this numbered buffer."):
        assert "2 |     return cols - 2;" in text
        assert not Path("buffer.txt").exists()
        update("invalid notes", "other")
        update('[{"line":1,"end":2,"text":"Check the input"},')
        update('{"line":2,"text":"Clamp the result"},')
        update(json.dumps({"line": 2, "text": "Check bounds " * 22 + "last word"}) + "]")
        reply(id=msg["id"], result={"stopReason": "end_turn"})
        return
    if text == "first":
        update("one")
        reply(id=msg["id"], result={"stopReason": "end_turn"})
        again = read()
        assert again["method"] == "session/prompt" and again["params"]["sessionId"] == sid
        assert again["params"]["prompt"][0]["text"] == "second"
        update("two turns")
        reply(id=again["id"], result={"stopReason": "end_turn"})
        read()
        return
    if text == "disconnect":
        return
    update("foreign text", "other")
    update("review ")
    update("ready")
    update("")
    if text == "stall":
        update(" / waiting")
        assert read()["method"] == "session/cancel"
        return
    assert ("buffer.txt" in text) == text.startswith("edit")
    reply(id=51, method="session/request_permission", params=dict(sessionId=sid,
          toolCall=dict(title="Inspect sample"), options=[dict(kind="allow_always", optionId="always"),
                                                         dict(kind="allow_once", optionId="once")]))
    answer = read()["result"]["outcome"]
    if answer["outcome"] == "selected":
        assert answer["optionId"] == "once"
        update(" / allowed")
        if text.startswith("edit"):
            target = Path.cwd() / "buffer.txt"
            source = target.read_text()
            reply(id=52, method="fs/write_text_file", params=dict(sessionId=sid, path=str(target),
                  content=source.replace("cols - gutter", "cols - 1")))
            assert "result" in read()
            reply(id=53, method="fs/read_text_file", params=dict(sessionId=sid, path=str(target)))
            assert "cols - 1" in read()["result"]["content"]
    else:
        update(" / denied")
    reply(id=msg["id"], result={"stopReason": "end_turn"})


if __name__ == "__main__":
    main()
