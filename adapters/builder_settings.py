"""Keep ACP designer choices separate from the local workflow harness catalog."""
import asyncio
import json
import re

from parallel import TOOLS

MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@/-]*")
EFFORT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


async def harnesses(job):
    """Discover choices locally, before starting the designer or sharing a request."""
    proc = await job.start(["braki", "harnesses", "--json"], stderr=asyncio.subprocess.PIPE)
    data, error = await proc.communicate()
    if proc.returncode:
        reason = error.decode(errors="replace").strip().splitlines()
        detail = reason[0][:120] if reason else "update Braki / run make"
        raise ValueError("Check braki harnesses --json / " + detail)
    try:
        rows = json.loads(data)["harnesses"]
        by_agent = {row["agent"]: row for row in rows}
        if len(rows) != len(by_agent) or not rows:
            raise ValueError
        for name, row in by_agent.items():
            if type(row["installed"]) is not bool or not isinstance(row["models"], list):
                raise ValueError
            for model in row["models"]:
                if (not MODEL.fullmatch(model["id"]) or not isinstance(model["efforts"], list)
                        or not all(EFFORT.fullmatch(value) for value in model["efforts"])):
                    raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ValueError("Invalid braki harnesses --json / update Braki and check models.json") from None
    return {name: row["models"] for name, row in by_agent.items()
            if name in TOOLS and row["installed"]}


async def configure_designer(session, builder):
    """A picker and a send use independent, short-lived ACP connections."""
    controls = session.controls
    query = builder.job.req["op"] == ":builder-options"
    for kind in ("model", "effort"):
        value = builder.config.get(kind)
        if not value:
            continue
        _, current, options = controls.selects.get(kind, (None, None, {}))
        if value not in options:
            raise ValueError(f"{kind.title()} unavailable / choose :{kind} again")
        if value != current:
            await controls.choose(session, kind, value)
    active = confirmed_settings(controls, builder.config)
    if query:
        for kind, (_, current, options) in controls.selects.items():
            for value, (title, _) in options.items():
                builder.job.emit(title, kind, int(value == current), before=value)
    else:
        builder.job.emit("", "settings", before=active.get("model", ""), after=active.get("effort", ""))


def confirmed_settings(controls, config):
    active = {k: v for k, (_, v, choices) in controls.selects.items() if isinstance(v, str) and v in choices}
    for kind in ("model", "effort"):
        if config.get(kind) and active.get(kind) != config[kind]:
            raise ValueError(f"ACP did not confirm {kind} / choose :{kind} again")
    return active


def settings_for_step(available, tool, row):
    if tool == "run":
        if "model" in row or "effort" in row:
            raise ValueError("Local commands have no model or effort")
        return []
    if tool not in available:
        raise ValueError(f"{TOOLS[tool]} missing / check braki harnesses --json")
    if "model" not in row and "effort" not in row:
        return []
    model = row.get("model")
    entry = next((m for m in available[tool] if m["id"] == model), None)
    if not entry or not MODEL.fullmatch(model):
        raise ValueError(f"Choose a catalog model for {tool} / check models.json")
    if tool == "opencode" and not ("/" in model and model.split("/", 1)[1]):
        raise ValueError("Use provider/model for OpenCode")
    settings = [f"model {model}"]
    if "effort" in row:
        effort = row["effort"]
        if not isinstance(effort, str) or not EFFORT.fullmatch(effort) or effort not in entry["efforts"]:
            raise ValueError(f"Unsupported effort for {tool} model {model} / check models.json")
        settings.append(f"effort {effort}")
    return settings


def choice(tool, options):
    setting = ", ".join(options) or "CLI defaults"
    return f"Use {tool} ({setting})."


def catalog(available):
    for tool, entries in available.items():
        yield choice(tool, [])
        for entry in entries:
            options = [f'model {entry["id"]}']
            yield choice(tool, options)
            for effort in entry["efforts"]:
                yield choice(tool, [*options, f"effort {effort}"])


async def workflow_choices(job):
    for instruction in catalog(await harnesses(job)):
        job.emit(instruction, "harness")
