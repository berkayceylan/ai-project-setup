"""Recognize headings and literal examples in project Markdown records."""

import re
from typing import NamedTuple, Optional


HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|[0-9]{1,9}[.)])(?= |$)")
# Match complete backtick runs of equal length before considering an HTML opener.
INLINE_TOKEN = re.compile(r"\\.|(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|<!--", re.DOTALL)
THEMATIC_BREAK = re.compile(r"^ {0,3}(?:(?:\* *){3,}|(?:- *){3,}|(?:_ *){3,})$")
ARCHIVE = re.compile(
    r"(?:(?:previous|past|old)\s+)?(?:(?:project|release|revision|version)\s+)?"
    r"(?:(?:archived|historical)\b|(?:archives?|history|change\s*log)"
    r"(?=$|\s*(?:[:(—–-]|v?\d)|\s+(?:of|notes|entries|records)\b))",
    re.IGNORECASE,
)


class RecordLine(NamedTuple):
    text: str
    policy: str
    heading: Optional[re.Match]
    example: bool = False


def archive_heading(label):
    # A feature can mention history or an archive in its title.
    return ARCHIVE.match(label.rstrip("# \t").strip(" *_`\t"))


def archive_lines(lines, is_archive=archive_heading):
    """Associate lines with an explicit archive tree, counting its start once."""
    archive_level = None
    for line in lines:
        starts_archive = False
        if line.heading and (archive_level is None or len(line.heading[1]) <= archive_level):
            starts_archive = bool(is_archive(line.heading[2]))
            archive_level = len(line.heading[1]) if starts_archive else None
        yield line, archive_level is not None, starts_archive


def inline_prose(text, comment):
    """Mask comments and multiline code in policy, keeping literal display text."""
    visible, policy = [], []
    pos = 0
    while True:
        if comment:
            end = text.find("-->", pos)
            newlines = "\n" * text.count("\n", pos, end if end >= 0 else len(text))
            visible.append(newlines)
            policy.append(newlines)
            if end < 0:
                return "".join(visible), "".join(policy), True
            pos = end + 3
        for token in INLINE_TOKEN.finditer(text, pos):
            if token[0] == "<!--":
                visible.append(text[pos:token.start()])
                policy.append(text[pos:token.start()])
                pos = token.end()
                comment = True
                break
            if token[1] and "\n" in token[0]:
                visible.append(text[pos:token.end()])
                policy.append(text[pos:token.start()] + re.sub(r"[^\n]", " ", token[0]))
                pos = token.end()
        else:
            visible.append(text[pos:])
            policy.append(text[pos:])
            return "".join(visible), "".join(policy), False


def fence_start(line):
    marker = FENCE.match(line)
    if marker and (marker[1][0] == "~" or "`" not in marker[2]):
        return marker[1]
    return None


def list_content(line, item):
    """Get the content column after a marker and its padding."""
    end = item.end()
    padding = len(line[end:]) - len(line[end:].lstrip(" "))
    return end + (padding if 1 <= padding <= 4 else 1)


def scan_lines(content):
    """Keep code opaque and classify each source line before it is selected."""
    paragraph = []
    list_indents = []
    indented = None
    blanks = []
    fence = None
    comment = False

    def prose(rows):
        nonlocal comment
        if not rows:
            return
        visible, policy, comment = inline_prose("\n".join(line for line, _, _ in rows), comment)
        for (original, base, is_heading), shown, declaration in zip(rows, visible.split("\n"), policy.split("\n")):
            # Keep same-line prefixes, and normalize list continuation indentation for policy checks.
            if base:
                leading = original[:len(original) - len(original.lstrip(" \t"))]
                declaration = declaration.expandtabs(4)[min(base, len(leading.expandtabs(4))):]
            heading = HEADING.match(shown) if is_heading else None
            yield RecordLine(shown, declaration, heading)
        rows.clear()

    for raw in content.splitlines():
        expanded = raw.expandtabs(4)
        indent = len(expanded) - len(expanded.lstrip(" "))
        if not expanded.strip(" "):
            yield from prose(paragraph)
            if fence:
                yield RecordLine(raw, "", None, True)
            elif indented is not None:
                blanks.append(raw)
            else:
                yield RecordLine(raw if not comment else "", "", None)
            continue
        if fence:
            marker, base = fence
            if indent >= base:
                closing = FENCE.match(expanded[base:])
                if closing and closing[1].startswith(marker) and not closing[2].strip():
                    fence = None
                yield RecordLine(raw, "", None, True)
                continue
            fence = None
        if indented is not None:
            if indent >= indented + 4:
                for blank in blanks:
                    yield RecordLine(blank, "", None, True)
                blanks.clear()
                yield RecordLine(raw, "", None, True)
                continue
            for blank in blanks:
                yield RecordLine(blank, "", None)
            blanks.clear()
            indented = None

        base = next((column for column in reversed(list_indents) if column <= indent), 0)
        line = expanded[base:]
        heading = HEADING.match(line)
        opening = fence_start(line)
        rule = THEMATIC_BREAK.match(line)
        item = LIST_ITEM.match(line) if not rule else None
        boundary = bool(heading or opening or item or rule)
        if boundary:
            yield from prose(paragraph)
        if comment:
            yield from prose([(raw, base, False)])
            continue

        if boundary or not paragraph:
            while list_indents and list_indents[-1] > indent:
                list_indents.pop()
        if item:
            column = base + list_content(line, item)
            list_indents.append(column)
            opening = fence_start(expanded[column:])
            if not opening and indent < column and expanded[column:column + 4] == "    ":
                indented = column
                yield RecordLine(raw, "", None, True)
                continue
        if opening:
            fence = opening, list_indents[-1] if item else base
            yield RecordLine(raw, "", None, True)
        elif not paragraph and indent >= base + 4:
            indented = base
            yield RecordLine(raw, "", None, True)
        else:
            paragraph.append((raw, base, bool(heading and base == 0)))
            if heading or rule:
                yield from prose(paragraph)
    yield from prose(paragraph)
    for blank in blanks:
        yield RecordLine(blank, "", None)
