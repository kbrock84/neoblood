"""Parse provider content into inert styled text. No HTML, ANSI or link actions."""
from functools import lru_cache
import json


def clean(text):
    return "".join(c for c in text.expandtabs(4) if c.isprintable() or c == "\n")


def line(text="", tone="", block=""):
    return dict(block=block, parts=[dict(text=text, tone=tone)] if text else [])


def add(row, text, tone):
    if not text:
        return
    parts = row["parts"]
    if parts and parts[-1]["tone"] == tone:
        parts[-1]["text"] += text
    else:
        parts.append(dict(text=text, tone=tone))


@lru_cache(maxsize=32)
def lexer(language):
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound
    if language in ("blood", "blood-lang", "braki"):
        from pygments.lexer import RegexLexer, words
        from pygments.token import Comment, Keyword, Name, Number, Operator, String, Text
        keywords = ("diagram run gpt grok claude down right grid round dark light".split()
                    if language == "braki" else
                    ("pub priv fn let mut move return needs fails fail try catch enum struct test match "
                     "if else loop for in while break continue defer service extern impl namespace "
                     "type const true false as is").split())

        class ProjectLexer(RegexLexer):
            tokens = {"root": [
                (r"//[^\n]*", Comment.Single),
                (r'"(?:[^"\\\n]|\\.)*"', String),
                (r"'(?:[^'\\\n]|\\.)*'", String),
                (words(keywords, prefix=r"\b", suffix=r"\b"), Keyword),
                (r"\b(?:str|bool|[uif](?:8|16|32|64))\b", Keyword.Type),
                (r"\b(?:0x[0-9a-fA-F]+|\d+(?:\.\d+)?)", Number),
                (r"[A-Za-z_]\w*(?=\s*\()", Name.Function),
                (r"[A-Z]\w*", Name.Class),
                (r"[-+*/=>?!:|&<]+", Operator),
                (r"\w+|\s+|.", Text)
            ]}
        return ProjectLexer(stripnl=False, ensurenl=False)
    try:
        return get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return None


def code_lines(source, language):
    from pygments.token import Comment, Keyword, Literal, Name, Operator, String
    rows = [line("◆ "+(language or "code"), "head", "fence"), line(block="code")]
    parser = lexer(language)
    tokens = parser.get_tokens(source) if parser else [(None, source)]
    colors = [(Comment, "dim"), (Keyword, "key"), (String, "green"), (Literal, "gold"),
              (Name.Function, "blue"), (Name.Builtin, "blue"), (Name.Class, "gold"),
              (Name.Decorator, "rose"), (Operator, "rose")]
    for token, value in tokens:
        tone = next((tone for category, tone in colors if token in category), "") if token else ""
        for i, part in enumerate(value.split("\n")):
            if i:
                rows.append(line(block="code"))
            add(rows[-1], part, tone)
    if not rows[-1]["parts"]:
        rows.pop()
    return rows


@lru_cache(maxsize=1)
def parser():
    from markdown_it import MarkdownIt
    return MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])


def markdown(source):
    rows, lists, tones = [], [], []
    quote = 0
    prefix = ""
    heading = False
    cell = False
    for t in parser().parse(source):
        kind = t.type
        if kind in ("fence", "code_block"):
            language = (t.info.strip().split() or [""])[0][:48].lower()
            rows.extend(code_lines(t.content, language))
        elif kind == "hr":
            rows.append(line("─"*22, "dim"))
        elif kind == "blockquote_open":
            quote += 1
        elif kind == "blockquote_close":
            quote -= 1
        elif kind == "heading_open":
            heading = True
        elif kind == "heading_close":
            heading = False
        elif kind == "bullet_list_open":
            lists.append(None)
        elif kind == "ordered_list_open":
            lists.append(t.attrGet("start") or 1)
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
        elif kind == "list_item_open":
            prefix = "  "*(len(lists)-1) + ("• " if lists[-1] is None else f"{lists[-1]}. ")
            if lists[-1] is not None:
                lists[-1] += 1
        elif kind == "tr_open":
            rows.append(line())
            cell = True
        elif kind == "tr_close":
            cell = False
        elif kind == "inline":
            if not cell:
                rows.append(line("│ "*quote + ("▸ " if heading else prefix), "rose"))
                prefix = ""
            elif rows[-1]["parts"]:
                add(rows[-1], "  │  ", "dim")
            base = "head" if heading else "dim" if quote else ""
            link = ""
            for item in t.children:
                if item.type in ("softbreak", "hardbreak"):
                    rows.append(line("│ "*quote, "dim"))
                elif item.type.endswith("_open"):
                    if item.type == "link_open":
                        link = clean(item.attrGet("href") or "")
                    tones.append({"em_open": "em", "strong_open": "bold", "link_open": "blue",
                                  "s_open": "strike"}.get(item.type, base))
                elif item.type.endswith("_close") and tones:
                    tones.pop()
                    if item.type == "link_close" and link:
                        if not rows[-1]["parts"] or rows[-1]["parts"][-1]["text"] != link:
                            add(rows[-1], " ("+link+")", "dim")
                        link = ""
                else:
                    tone = "green" if item.type == "code_inline" else tones[-1] if tones else base
                    add(rows[-1], clean(item.content), tone)
    return rows


def render(source):
    # A single long fence or highly fragmented message must not interrupt the session.
    source = clean(source)
    try:
        rows = markdown(source)[-192:]
        data = json.dumps(rows, separators=(",", ":"), ensure_ascii=False)
        if len(data.encode()) <= 190000:
            return data
    except Exception:
        # Missing optional packages and unsupported grammars degrade to plain text.
        pass
    return json.dumps([line(s) for s in source.split("\n")[-192:]], ensure_ascii=False)


def tool_event(update):
    ident = update.get("toolCallId")
    if not isinstance(ident, str) or not ident or len(ident) > 256 or not ident.isprintable():
        return None
    status = update.get("status", "")
    if status not in ("pending", "in_progress", "completed", "failed"):
        status = ""
    title = clean(str(update.get("title") or "")[:200]).replace("\n", " ")
    details = []
    for loc in (update.get("locations") or [])[:6]:
        if isinstance(loc, dict) and loc.get("path"):
            details.append(str(loc["path"])[:240])
    for block in (update.get("content") or [])[:8]:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "content":
            value = block.get("content", {})
            if isinstance(value, dict) and value.get("type") == "text":
                details.append(str(value.get("text", ""))[:2048])
        elif block.get("type") == "diff":
            details.append("Diff  " + str(block.get("path", ""))[:200])
        elif block.get("type") == "terminal":
            details.append("Terminal  " + str(block.get("terminalId", ""))[:120])
    return json.dumps(dict(id=ident, title=title, state=status, detail=clean("\n".join(details))[:2048]),
                      ensure_ascii=False)
