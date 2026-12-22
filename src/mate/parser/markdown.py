r"""Parse a Markdown source string into a :class:`ParsedDocument`.

An optional leading YAML front matter block, fenced by ``---`` lines, carries
the presentation's config (see :class:`~mate.parser.ir.FrontMatter`). Slide
syntax: a ``#`` (h1) heading opens a new slide and is its title; a ``##`` (h2)
heading that is the slide's first block is its subtitle. Every other construct
becomes a body block. Supported v1 content: paragraphs with inline
bold/italic/code, ``||`` reveal markers (escapable as ``\||``), hard line
breaks (a trailing backslash or two trailing spaces before a newline),
Typst-style ``$...$`` and ``$$...$$`` math, bullet and ordered lists (a nested
list follows its item's text), in-body headings, fenced code blocks
(``python mate`` runs as Python, ``markdown table`` holds a table,
``markdown <name>`` is a directive body, anything else is displayed code), pipe
tables (a row of ``|`` separated cells followed by a ``|---|`` delimiter row),
and blockquotes that call a presentation method, one ``> method name : args``
(or no-arg ``> method name``) call per line.
Math spans are carved out before emphasis parsing so their ``*``/``_`` are not
consumed as markup. Text in angle brackets is literal text: no HTML and no
autolinks. Unsupported constructs raise at parse time.
"""

from __future__ import annotations

import ast
import re

import yaml
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.dollarmath import dollarmath_plugin

from .ir import (
    Block,
    Bold,
    BulletList,
    Code,
    CodeBlock,
    FencedBlock,
    FrontMatter,
    Heading,
    Inline,
    Italic,
    LineBreak,
    ListItem,
    Math,
    MathBlock,
    MethodCall,
    OrderedList,
    Paragraph,
    ParsedDocument,
    ParsedSlide,
    Pause,
    PythonBlock,
    TableBlock,
    TextRun,
)
from ..core.directive import Directive

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?", re.DOTALL)

# The line under a pipe table's header row: pipes, dashes and colons only.
_TABLE_DELIMITER_RE = re.compile(r"\|[|:\s-]*-[|:\s-]*")

# The fence a pipe table written in the body is read through.
_TABLE_FENCE = "```markdown table"


def _tokenize(text: str) -> SyntaxTreeNode:
    r"""Tokenize Markdown ``text`` into a :class:`SyntaxTreeNode` tree.

    The ``text_join`` rule is disabled: backslash-escaped characters and HTML
    entities then reach the fold as separate ``text_special`` nodes, keeping
    an escaped ``\||`` distinguishable from a literal ``||`` reveal marker.
    The ``html_block``, ``html_inline`` and ``autolink`` rules are disabled:
    text in angle brackets (a tag, a comment, a URL or an email address) is
    literal text.
    """
    md = MarkdownIt("commonmark").use(dollarmath_plugin)
    md.disable(["text_join", "html_block", "html_inline", "autolink"])
    return SyntaxTreeNode(md.parse(text))


def parse_markdown(source: str) -> ParsedDocument:
    """Parse ``source`` into a :class:`ParsedDocument` stream of directives and slides."""
    frontmatter, body = _split_frontmatter(source)
    first_line = source.count("\n", 0, len(source) - len(body)) + 1
    body, lines = _separate_math_blocks(body, first_line)
    body, lines = _fence_pipe_tables(body, lines)
    tree = _tokenize(body)

    doc = ParsedDocument(frontmatter=frontmatter)
    current: ParsedSlide | None = None
    pending_directive: Directive | None = None

    for node in tree.children:
        if _directive_marker(node):
            pending_directive = Directive(lines[node.map[0]])
            # The directive enters the stream at its marker position; a trailing
            # blockquote mutates this same object in place with its props.
            doc.items.append(pending_directive)
            continue
        # A blockquote right after a marker carries the directive's properties.
        if pending_directive is not None and node.type == "blockquote":
            _apply_directive_props(pending_directive, node)
            pending_directive = None
            continue
        pending_directive = None

        if node.type == "heading" and node.tag == "h1":
            current = ParsedSlide(lines[node.map[0]], title=_inlines_of(node))
            doc.items.append(current)
            continue

        if current is None:
            raise ValueError(
                "Markdown must open with a '# ' heading: "
                f"found a {node.type!r} block before the first slide title"
            )

        if (
            node.type == "heading"
            and node.tag == "h2"
            and not current.blocks
            and current.subtitle is None
        ):
            current.subtitle = _inlines_of(node)
            continue

        if node.type == "blockquote":
            current.blocks.extend(_fold_blockquote(node, lines))
        else:
            current.blocks.append(_fold_block(node, lines))

    return doc


def _directive_marker(node: SyntaxTreeNode) -> bool:
    """Return whether ``node`` is a ``#>`` directive marker.

    A directive marker is a single-line paragraph whose only text is ``#>``,
    opening an off-slide directive whose properties come from the blockquote
    right below it. Such a line is not a valid ATX heading; the tokenizer
    yields it as a paragraph. Text after ``#>`` on the same line raises
    :class:`ValueError`: a directive carries no positional argument, only
    ``key: value`` properties.
    """
    if node.type != "paragraph" or not node.children:
        return False
    text = node.children[0].content
    if "\n" in text or not text.lstrip().startswith("#>"):
        return False
    if text.strip() != "#>":
        raise ValueError(
            f"a '#>' directive marker takes no text; put properties on the "
            f"'>' lines below it, got {text.strip()!r}"
        )
    return True


def _apply_directive_props(directive: Directive, node: SyntaxTreeNode) -> None:
    """Collect the ``key: value`` lines of a marker's blockquote into ``directive``.

    Each non-blank line is ``key: value``; the value is read as a Python literal
    (``True``, ``42``, ``(1, 0)``, a quoted string, ...) when it parses as one,
    as a list when it is one written without quotes (``[Ana Perez, Bo Li]``,
    see :func:`_unquoted_list`), otherwise kept as the raw string. The result
    is stored in :attr:`Directive.props` under ``key``. Keys are not validated
    here: the consuming template decides which are meaningful. A malformed
    line, an empty value or an empty list item raises :class:`ValueError`.
    """
    for line in _blockquote_lines(node, "'key: value' directive property"):
        key, sep, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if not sep or not key:
            raise ValueError(f"directive property must be 'key: value', got {line!r}")
        if not value:
            raise ValueError(f"directive property {key!r} has an empty value")
        try:
            directive.props[key] = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            items = _unquoted_list(value)
            if items is None:
                directive.props[key] = value
            elif "" in items:
                raise ValueError(
                    f"directive property {key!r} has an empty item in its "
                    f"list: {value!r}"
                ) from None
            else:
                directive.props[key] = [_literal_or_text(item) for item in items]


def _literal_or_text(text: str) -> object:
    """Return ``text`` read as a Python literal, or ``text`` itself when it
    is none."""
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


def _unquoted_list(value: str) -> list[str] | None:
    """Return the items of ``value`` when it is a bracketed list, else ``None``.

    A list opens with a ``[`` that the ``]`` ending the value closes
    (``[draft] notes`` and ``[a] and [b]`` are text). Its items are cut at
    each comma and stripped; a comma inside a nested ``[...]`` or inside an
    item written whole in quotes (``["Perez, Ana", Bo Li]``) belongs to the
    item. A comma before the closing bracket adds no item.
    """
    if not (value.startswith("[") and value.endswith("]")):
        return None
    items: list[str] = []
    start = 1
    depth = 0
    quote = None
    for index in range(1, len(value) - 1):
        char = value[index]
        if quote is not None:
            if char == quote and value[index - 1] != "\\":
                quote = None
        elif char in "\"'" and not value[start:index].strip():
            quote = char
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth < 0:
                return None
        elif char == "," and depth == 0:
            items.append(value[start:index].strip())
            start = index + 1
    if depth or quote is not None:
        return None
    last = value[start:-1].strip()
    if last:
        items.append(last)
    return items


def _split_frontmatter(source: str) -> tuple[FrontMatter, str]:
    """Peel an optional leading ``---`` YAML block off ``source``.

    Returns the parsed :class:`FrontMatter` (empty when absent) and the
    remaining Markdown body. A block that is not valid YAML raises
    :class:`ValueError` carrying the YAML error.
    """
    match = _FRONTMATTER_RE.match(source)
    if match is None:
        return FrontMatter(), source
    try:
        # The leading newline aligns YAML's line numbers with the deck file's.
        data = yaml.safe_load("\n" + match.group(1)) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"the front matter is not valid YAML: {error}") from None
    return _build_frontmatter(data), source[match.end() :]


def _separate_math_blocks(source: str, first_line: int) -> tuple[str, list[int]]:
    """Surround a lone ``$$`` delimiter line with blank lines so the display
    equation parses as its own block. Lines inside fenced code blocks (```` ``` ````
    or ``~~~``) are left untouched.

    Returns the text and, for each of its lines, the line of the deck file it
    comes from, ``first_line`` being the one ``source`` opens on.
    """
    out: list[str] = []
    lines: list[int] = []
    in_code = False
    in_math = False
    for number, line in enumerate(source.split("\n"), first_line):
        stripped = line.strip()
        if not in_math and (stripped.startswith("```") or stripped.startswith("~~~")):
            in_code = not in_code
        elif not in_code and stripped == "$$":
            if not in_math and out and out[-1].strip() != "":
                out.append("")
                lines.append(number)
            in_math = not in_math
            if not in_math:
                out += [line, ""]
                lines += [number, number]
                continue
        out.append(line)
        lines.append(number)
    return "\n".join(out), lines


def _fence_pipe_tables(source: str, lines: list[int]) -> tuple[str, list[int]]:
    """Enclose every pipe table of ``source`` in a ``markdown table`` fence.

    A table opens on a line starting with ``|`` followed by a delimiter line
    (``|``, ``-`` and ``:`` only) and runs over every following line starting
    with ``|``, a ``||`` reveal line included. The fence takes the indentation
    of the header row, which keeps a table inside the list item it is written
    in. Lines inside a fenced code block or a ``$$`` block are left untouched.

    ``lines`` holds the deck line of each line of ``source``; returns the text
    and the same mapping for its lines.
    """
    rows = source.split("\n")
    out: list[str] = []
    out_lines: list[int] = []
    in_code = False
    in_math = False
    index = 0
    while index < len(rows):
        row = rows[index]
        stripped = row.strip()
        if not in_math and (stripped.startswith("```") or stripped.startswith("~~~")):
            in_code = not in_code
        elif not in_code and stripped == "$$":
            in_math = not in_math
        elif (
            not in_code
            and not in_math
            and stripped.startswith("|")
            and stripped != "||"
            and index + 1 < len(rows)
            and _TABLE_DELIMITER_RE.fullmatch(rows[index + 1].strip())
        ):
            end = index + 2
            while end < len(rows) and rows[end].lstrip().startswith("|"):
                end += 1
            indent = row[: len(row) - len(row.lstrip())]
            out += [f"{indent}{_TABLE_FENCE}", *rows[index:end], f"{indent}```"]
            out_lines += [lines[index], *lines[index:end], lines[end - 1]]
            index = end
            continue
        out.append(row)
        out_lines.append(lines[index])
        index += 1
    return "\n".join(out), out_lines


def _build_frontmatter(data: dict) -> FrontMatter:
    """Validate the raw YAML mapping and fold it into a :class:`FrontMatter`."""
    if not isinstance(data, dict):
        raise ValueError("Front matter must be a YAML mapping")
    unknown = set(data) - {"templates", "config", "colors", "fonts", "font_paths"}
    if unknown:
        raise ValueError(
            f"Unknown front matter section(s): {sorted(unknown, key=str)}. "
            "Allowed: templates, config, colors, fonts, font_paths."
        )
    colors = _frontmatter_section(
        data,
        "colors",
        dict,
        "a mapping of color names to hex strings",
        'colors: {red: "#C95E61"}',
    )
    for name, value in colors.items():
        if not isinstance(value, str):
            raise ValueError(
                f"Color {name!r} must be a quoted hex string "
                f'(e.g. "{name}": "#E69875"), got {value!r}'
            )
    return FrontMatter(
        templates=_frontmatter_section(
            data, "templates", list, "a list of template names", "templates: [simple]"
        ),
        config=_frontmatter_section(
            data,
            "config",
            dict,
            "a mapping of config keys to values",
            "config: {title.fontsize: 15}",
        ),
        colors=colors,
        fonts=_frontmatter_section(
            data, "fonts", list, "a list of font families", "fonts: [Young Serif]"
        ),
        font_paths=_frontmatter_section(
            data,
            "font_paths",
            list,
            "a list of font directories",
            "font_paths: [../my_fonts]",
        ),
    )


def _frontmatter_section(
    data: dict, name: str, kind: type, description: str, example: str
) -> list | dict:
    """Return front matter section ``name`` of ``data``, empty when absent.

    The section is a ``kind`` (a list or a mapping) whose entries, or whose
    keys, are strings; any other value raises :class:`ValueError` quoting it
    with ``description`` and the ``example`` line to write instead.
    """
    value = data.get(name)
    if value is None:
        return kind()
    if not isinstance(value, kind) or not all(isinstance(e, str) for e in value):
        raise ValueError(
            f"front matter {name!r} must be {description}, got {value!r}: "
            f"write it as {example!r}"
        )
    return value


def _fold_block(node: SyntaxTreeNode, lines: list[int]) -> Block:
    """Fold a block node; ``lines`` holds the deck line of each line of the
    text it was tokenized from."""
    line = lines[node.map[0]]
    match node.type:
        case "paragraph":
            return Paragraph(_inlines_of(node), line)
        case "heading":
            return Heading(int(node.tag[1:]), _inlines_of(node), line)
        case "bullet_list":
            return BulletList([_fold_list_item(c, lines) for c in node.children], line)
        case "ordered_list":
            start = int(node.attrs.get("start", 1))
            return OrderedList(
                start, [_fold_list_item(c, lines) for c in node.children], line
            )
        case "math_block":
            return MathBlock(node.content.strip(), line)
        case "fence":
            lang, _, rest = node.info.partition(" ")
            name, _, args = rest.partition(":")
            if lang.strip() == "python" and name.strip() == "mate":
                return PythonBlock(node.content, line)
            if lang.strip() == "markdown" and name.strip() == "table":
                return TableBlock(args.strip(), node.content, line)
            if lang.strip() == "markdown":
                return FencedBlock(
                    name.strip().replace(" ", "_"),
                    args.strip(),
                    _fold_body(node.content, line + 1),
                    line,
                )
            language, _, options = node.info.partition(":")
            return CodeBlock(language.strip(), options.strip(), node.content, line)
    raise _unsupported(node.type)


def _fold_body(text: str, first_line: int) -> list[Block]:
    """Parse a Markdown ``text`` body (no slide title) into a list of blocks,
    ``first_line`` being the line of the deck file it opens on."""
    text, lines = _separate_math_blocks(text, first_line)
    text, lines = _fence_pipe_tables(text, lines)
    blocks: list[Block] = []
    for node in _tokenize(text).children:
        if node.type == "blockquote":
            blocks.extend(_fold_blockquote(node, lines))
        else:
            blocks.append(_fold_block(node, lines))
    return blocks


def _fold_blockquote(node: SyntaxTreeNode, lines: list[int]) -> list[MethodCall]:
    """Fold a blockquote into one :class:`MethodCall` per line.

    Each line is ``method name : args``, or just ``method name`` for a call
    with no arguments. The name (before ``:``, or the whole line) is stripped
    and its inner spaces become underscores; the argument text (after ``:``)
    is kept verbatim apart from stripping, and is empty when the line has no
    ``:``.
    """
    _blockquote_lines(node, "'method name : args' command")
    calls: list[MethodCall] = []
    for paragraph in node.children:
        text_lines = paragraph.children[0].content.split("\n")
        for number, line in enumerate(text_lines, paragraph.map[0]):
            if not line.strip():
                continue
            name_part, _, args_part = line.partition(":")
            calls.append(
                MethodCall(
                    name_part.strip().replace(" ", "_"), args_part.strip(), lines[number]
                )
            )
    return calls


def _blockquote_lines(node: SyntaxTreeNode, line_form: str) -> list[str]:
    """Return the non-blank text lines of blockquote ``node``.

    Each line is expected to be ``line_form``. An empty blockquote, or one
    holding another construct (a list, a nested blockquote, a fence), raises
    :class:`ValueError` quoting its first line and naming ``line_form``.
    """
    construct = next((c for c in node.children if c.type != "paragraph"), None)
    if not node.children or construct is not None:
        line = ">" if construct is None else f"> {_opening_line(construct)}"
        raise ValueError(
            f"a '>' line must be a {line_form}, got {line!r}: write one "
            f"{line_form} per '>' line"
        )
    return [
        line
        for paragraph in node.children
        for line in paragraph.children[0].content.split("\n")
        if line.strip()
    ]


def _fold_list_item(node: SyntaxTreeNode, lines: list[int]) -> ListItem:
    """Fold a list item into a :class:`ListItem` whose first block is its text.

    An item whose first block is not a text paragraph raises
    :class:`ValueError` quoting the item's first line: an empty item (``-``),
    an item opening with a command, a fence or a ``$$`` block, and an item
    opening with a list (``- 1. x``, ``- - x``), whose message also gives the
    item with its inner marker escaped, which keeps that marker as text.
    """
    first = node.children[0] if node.children else None
    if first is None or first.type != "paragraph":
        line = _opening_line(node)
        marker = f"{node.info}{node.markup}"
        if first is None:
            raise ValueError(
                f"a list item cannot be empty, got {line!r}: write the item's "
                f"text after {marker!r}, or remove the item"
            )
        if first.type in ("bullet_list", "ordered_list"):
            inner = first.children[0]
            text = _opening_line(inner.children[0]) if inner.children else ""
            escaped = f"{marker} {inner.info}\\{inner.markup} {text}".rstrip()
            raise ValueError(
                f"a list item cannot open with a nested list, got {line!r}: write "
                f"the item's text before the inner marker, or write '{escaped}' "
                "to keep the marker as text"
            )
        raise ValueError(
            f"a list item must open with its text, got {line!r}: write the "
            f"item's text after {marker!r} and indent {_opening_line(first)!r} "
            "under it"
        )
    blocks: list[Block] = []
    for child in node.children:
        if child.type == "blockquote":
            blocks.extend(_fold_blockquote(child, lines))
        else:
            blocks.append(_fold_block(child, lines))
    return ListItem(blocks)


def _opening_line(node: SyntaxTreeNode) -> str:
    """Rebuild the first source line of block ``node`` from its tokens.

    A list item or a blockquote is its marker followed by the opening line of
    its first block; a list is the opening line of its first item.
    """
    match node.type:
        case "paragraph" | "heading":
            text = node.children[0].content.split("\n")[0] if node.children else ""
            return f"{node.markup} {text}".strip()
        case "fence":
            return f"{node.markup}{node.info}"
        case "list_item" | "blockquote":
            first = _opening_line(node.children[0]) if node.children else ""
            return f"{node.info}{node.markup} {first}".rstrip()
        case "bullet_list" | "ordered_list":
            return _opening_line(node.children[0])
    return node.markup or node.content.split("\n")[0]


def _inlines_of(node: SyntaxTreeNode) -> list[Inline]:
    """Fold the inline content of a ``heading`` or ``paragraph`` node.

    Such nodes wrap their content in a single ``inline`` child; an empty heading
    or paragraph has no child and yields an empty list.
    """
    if not node.children:
        return []
    return _fold_inlines(node.children[0].children)


def _fold_inlines(nodes: list[SyntaxTreeNode]) -> list[Inline]:
    out: list[Inline] = []
    for n in nodes:
        match n.type:
            case "text":
                if n.content:  # the tokenizer emits empty text nodes at span boundaries
                    out.extend(_split_pause_markers(n.content))
            case "text_special":
                # A backslash-escaped character or an HTML entity, resolved to
                # its literal character(s). Kept out of the ``||`` split so an
                # escaped ``\||`` never opens a reveal step.
                out.append(TextRun(n.content))
            case "strong":
                out.append(Bold(_fold_inlines(n.children)))
            case "em":
                out.append(Italic(_fold_inlines(n.children)))
            case "code_inline":
                out.append(Code(n.content))
            case "math_inline":
                out.append(Math(n.content.strip()))
            case "softbreak":
                out.append(TextRun(" "))
            case "hardbreak":
                out.append(LineBreak())
            case _:
                raise _unsupported(n.type)
    return out


def _split_pause_markers(text: str) -> list[Inline]:
    r"""Split ``text`` on ``||`` reveal markers into ``TextRun``/``Pause`` runs.

    Only plain text carries markers: an escaped ``\||`` reaches the fold as a
    separate ``text_special`` node and is never split.
    """
    out: list[Inline] = []
    for k, part in enumerate(text.split("||")):
        if k:
            out.append(Pause())
        if part:
            out.append(TextRun(part))
    return out


def _unsupported(node_type: str) -> ValueError:
    return ValueError(f"Markdown construct {node_type!r} is not supported")
