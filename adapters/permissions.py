"""One decision per ACP request. Tool updates can precede the permission by ID."""
import json


class ToolCalls:
    def __init__(self):
        self.pending = {}

    def resolve(self, update):
        ident = update.get("toolCallId")
        if not isinstance(ident, str) or not ident:
            return update
        previous = self.pending.pop(ident, {})
        if update.get("sessionUpdate") == "tool_call":
            previous = {}
        # Null means unchanged. A new rawInput replaces the whole input.
        for key in ("title", "kind", "rawInput", "locations"):
            if update.get(key) is not None:
                previous[key] = update[key]
        if update.get("status") not in ("completed", "failed"):
            if len(self.pending) >= 64:
                self.pending.pop(next(iter(self.pending)))
            self.pending[ident] = previous
        return previous


def describe(call):
    for key in ("title", "kind"):
        value = call.get(key)
        if isinstance(value, str) and value.strip():
            return json.dumps(value)[1:-1]
    return "Tool"


def one_time_options(params):
    options = params.get("options")
    if not isinstance(options, list) or not all(isinstance(o, dict) for o in options):
        raise ValueError("missing permission options")
    ids = [o.get("optionId") for o in options]
    once = [o for o in options if o.get("kind") == "allow_once"]
    reject = [o for o in options if o.get("kind") == "reject_once"]
    if not once:
        raise ValueError("provider offered no one-time approval")
    if (len(once) != 1 or not all(isinstance(i, str) and i.strip() for i in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("ambiguous permission options")

    deny = reject[0]["optionId"] if len(reject) == 1 else None
    return once[0], deny


def permission(params, call):
    option, deny = one_time_options(params)
    title = describe(call)
    raw = call.get("rawInput")
    kind = call.get("kind")
    # Check the executable, then present the original input with all arguments.
    if kind == "execute":
        command = raw
        if isinstance(raw, dict):
            command = next((raw[k] for k in ("command", "cmd", "argv") if k in raw), None)
        if isinstance(command, list) and all(isinstance(item, str) for item in command):
            command = command[0] if command else None
        if not isinstance(command, str) or not command.strip():
            raise ValueError("missing command")
    if kind in ("delete", "move", "edit") and not raw:
        raise ValueError("missing tool input")
    if not raw and not (isinstance(call.get("title"), str) and call["title"].strip()):
        raise ValueError("missing tool details")
    label = option.get("name")
    parts = ["Allow once?"]
    if label and label != "Allow once":
        parts.append(json.dumps(label) + " /")
    parts.append(title)
    if kind and kind != title:
        parts.append(json.dumps(kind))
    for key in ("rawInput", "locations"):
        if call.get(key) is not None:
            parts.append(json.dumps(call[key], separators=(",", ":")))
    return option["optionId"], deny, " ".join(parts)
