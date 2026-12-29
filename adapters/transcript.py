"""Parse provider content into inert styled text. No HTML, ANSI or link actions."""
from collections import deque
from functools import lru_cache
import json
import re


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
    rows = [line("◆ "+(language or "code"), "head", "fence")]
    try:
        from pygments.token import Comment, Keyword, Literal, Name, Operator, String
    except ImportError:
        # Let the editor use its native source highlighter.
        rows.extend(line(s, block="source:"+language) for s in source.splitlines())
        return rows
    rows.append(line(block="code"))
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


def start_cell(row, align):
    # Boundaries are explicit even for empty cells. Text-only history exports
    # keep a readable separator without exposing the formatting metadata.
    row["parts"].append(dict(text=" | " if row["parts"] else "", tone="cell:"+align))


class Rows(deque):
    """Retain one transcript window, including the header of a clipped table."""

    def append(self, row):
        if len(self) == 192:
            # Keep the first row while it still labels surviving cells.
            del self[1 if self[0]["block"] == "table_head" and self[1]["block"] == "table" else 0]
        super().append(row)

    def extend(self, rows):
        for row in rows:
            self.append(row)


def markdown(source):
    rows, lists, tones = Rows(), [], []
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
            rows.append(line(block="table"))
            cell = True
        elif kind in ("th_open", "td_open"):
            if kind == "th_open":
                rows[-1]["block"] = "table_head"
            align = (t.attrGet("style") or "").removeprefix("text-align:")
            start_cell(rows[-1], align or "left")
        elif kind == "tr_close":
            cell = False
        elif kind == "inline":
            if not cell:
                rows.append(line("│ "*quote + ("▸ " if heading else prefix), "rose"))
                prefix = ""
            base = "head" if heading or rows[-1]["block"] == "table_head" else "dim" if quote else ""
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
                    add(rows[-1], clean(item.content).replace("\n", " "), tone)
    return rows


def render(source):
    # A single long fence or highly fragmented message must not interrupt the session.
    source = clean(source)
    try:
        try:
            rows = markdown(source)
        except ImportError:
            rows = basic_markdown(source)
        # Large tables can reach the wire limit before the row limit.
        # Accumulate the newest rows within it, preserving their column labels.
        data = json.dumps(list(rows), separators=(",", ":"), ensure_ascii=False)
        if len(data.encode()) > 190000 and rows and rows[0]["block"] == "table_head":
            head = rows.popleft()
            tail, size = [], 0
            for row in reversed(rows):
                size += len(json.dumps(row, ensure_ascii=False).encode())+1
                if size > 180000:
                    break
                tail.append(row)
            if tail and tail[-1]["block"] == "table":
                data = json.dumps([head, *reversed(tail)], separators=(",", ":"), ensure_ascii=False)
        if len(data.encode()) <= 190000:
            return data
    except Exception:
        # Unsupported grammars degrade to plain text.
        pass
    return json.dumps([line(s) for s in source.split("\n")[-192:]], ensure_ascii=False)


def tool_event(update, scope):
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
    return json.dumps(dict(id=f"{scope}:{ident}", title=title, state=status, detail=clean("\n".join(details))[:2048]),
                      ensure_ascii=False)


# System Python on macOS generally has neither Markdown-It nor Pygments.
# Keep the common chat blocks available without installing packages at runtime.
_INLINE = re.compile(r"`([^`]+)`|\*\*([^*]+)\*\*|~~([^~]+)~~|\*([^*]+)\*")


def basic_inline(row, text, base=""):
    start = 0
    for match in _INLINE.finditer(text):
        add(row, text[start:match.start()], base)
        add(row, match.group(match.lastindex), ("", "green", "bold", "strike", "em")[match.lastindex])
        start = match.end()
    add(row, text[start:], base)


def split_cells(text):
    cells = re.split(r"(?<!\\)\|", text.strip())
    if not cells[0]:
        cells.pop(0)
    if cells and not cells[-1]:
        cells.pop()
    return [s.strip().replace(r"\|", "|") for s in cells]


def basic_markdown(source):
    rows = Rows()
    lines = source.splitlines()
    i = 0
    while i < len(lines):
        text = lines[i]
        i += 1
        if not text.strip():
            continue
        fence = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)", text)
        if fence:
            marker, info = fence.groups()
            language = (info.split() or [""])[0][:48].lower()
            start = i
            while i < len(lines) and not (lines[i].strip().startswith(marker) and
                                          not lines[i].strip().strip(marker[0])):
                i += 1
            rows.extend(code_lines("\n".join(lines[start:i]), language))
            i += 1
            continue
        if "|" in text and i < len(lines) and "-" in lines[i]:
            header, separators = split_cells(text), split_cells(lines[i])
            if (0 < len(header) == len(separators) <= 32 and
                    all(re.fullmatch(r":?-+:?", cell) for cell in separators)):
                align = [("center" if c.startswith(":") else "right") if c.endswith(":")
                         else "left" for c in separators]
                cells = header
                i += 1
                end = i
                while end < len(lines) and "|" in lines[end]:
                    end += 1
                i = max(i, end-191)
                while True:
                    row = line(block="table_head" if cells is header else "table")
                    for j, side in enumerate(align):
                        start_cell(row, side)
                        if j < len(cells):
                            basic_inline(row, cells[j], "head" if cells is header else "")
                    rows.append(row)
                    if i == end:
                        break
                    cells = split_cells(lines[i])
                    i += 1
                continue
        marker = re.match(r"^ {0,3}(#{1,6}|>|[-+*])\s+", text)
        prefix, base = "", ""
        if marker:
            token = marker[1]
            text = text[marker.end():]
            if token.startswith("#"):
                prefix, base = "▸ ", "head"
            elif token == ">":
                prefix, base = "│ ", "dim"
            else:
                prefix = "• "
        row = line(prefix, "rose")
        basic_inline(row, text, base)
        rows.append(row)
    return rows
