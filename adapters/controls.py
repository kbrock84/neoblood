"""Normalize the current ACP session's advertised choices. Never infer model IDs."""
import json


def label(value, default=""):
    if not isinstance(value, str):
        return default
    return "".join(c if c.isprintable() else " " for c in value[:144]).strip() or default


def key(value):
    return isinstance(value, str) and 0 < len(value) <= 256 and value.isprintable()


class Controls:
    def __init__(self, job):
        self.job = job
        self.selects = {}
        self.skills = []
        self.last = None
        self.legacy = None

    def configure(self, options, models=None):
        if models is not None:
            self.legacy = models
        models = self.legacy
        self.selects.clear()
        for option in options or []:
            if not isinstance(option, dict) or option.get("type") != "select" or not key(option.get("id")):
                continue
            category = option.get("category") or option["id"]
            if category == "model":
                kind = "model"
            elif category in ("thought_level", "reasoning_effort", "effort", "reasoning-effort"):
                kind = "effort"
            else:
                continue
            rows = {}
            for group in option.get("options") or []:
                if not isinstance(group, dict):
                    continue
                section = label(group.get("name")) if "options" in group else ""
                for item in group.get("options", [group]):
                    if isinstance(item, dict) and key(item.get("value")):
                        value = item["value"]
                        rows[value] = (label(item.get("name"), value), section or label(item.get("description")))
            if rows and kind not in self.selects:
                self.selects[kind] = option["id"], option.get("currentValue"), rows
        if "model" not in self.selects and models:
            rows = {m["modelId"]: (label(m.get("name"), m["modelId"]), "")
                    for m in models.get("availableModels", []) if isinstance(m, dict) and key(m.get("modelId"))}
            if rows:
                self.selects["model"] = None, models.get("currentModelId"), rows
        self.publish()

    def update(self, data):
        if data.get("sessionUpdate") == "config_option_update":
            self.configure(data.get("configOptions"))
        elif data.get("sessionUpdate") == "available_commands_update":
            self.skills = []
            for cmd in data.get("availableCommands") or []:
                if not isinstance(cmd, dict) or not key(cmd.get("name")):
                    continue
                name = cmd["name"].removeprefix("/")
                if name and not any(c.isspace() for c in name):
                    self.skills.append(dict(kind="skill", value=name, title="/"+name,
                                            detail=label(cmd.get("description")), active=False))
            self.publish()

    def publish(self):
        if self.job.req.get("op") != ":chat":
            return
        rows = []
        for kind, (_, current, values) in self.selects.items():
            for value, (title, detail) in values.items():
                rows.append(dict(kind=kind, value=value, title=title, detail=detail, active=value == current))
        packet = json.dumps(rows+self.skills, ensure_ascii=False, separators=(",", ":"))
        if packet != self.last:
            self.job.emit("", "controls", before=packet)
            self.last = packet

    async def choose(self, session, kind, value):
        config, _, values = self.selects.get(kind, (None, None, {}))
        if value not in values:
            raise ValueError(f"{kind.title()} not advertised")
        if config is None:
            await session.call("session/set_model", sessionId=session.sid, modelId=value)
            self.legacy["currentModelId"] = value
            self.selects[kind] = None, value, values
            self.publish()
        else:
            result = await session.call("session/set_config_option", sessionId=session.sid,
                                        configId=config, value=value)
            # The response replaces the whole list. Changing model can change effort.
            self.configure(result["configOptions"])
        self.job.emit("+ "+kind.title()+"  "+value)
