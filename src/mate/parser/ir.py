"""Tokenized representation of a parsed Markdown document.

A :class:`ParsedDocument` holds a :class:`FrontMatter` config block and an
ordered stream of :class:`Directive` markers and :class:`ParsedSlide`s; each
slide holds its title and subtitle as inline tokens plus a list of body blocks.
Blocks and inlines are dataclasses so the later element-mapping step consumes a
typed tree rather than a backend-specific token stream.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..core.directive import Directive

# --- Inline tokens ----------------------------------------------------------


@dataclass
class TextRun:
    text: str


@dataclass
class Bold:
    children: list[Inline]


@dataclass
class Italic:
    children: list[Inline]


@dataclass
class Code:
    """Inline code span. ``text`` is the raw span content."""

    text: str


@dataclass
class Math:
    """``$...$`` (inline) or ``$$...$$`` (display) math.

    ``raw`` is the Typst-syntax body, kept verbatim; ``display`` selects block
    vs inline rendering. Surrounding whitespace is trimmed; the markdown
    delimiter alone decides inline vs display.
    """

    raw: str
    display: bool = False


@dataclass
class LineBreak:
    """An explicit hard line break within a paragraph (Markdown's trailing
    backslash or two trailing spaces before a newline)."""


@dataclass
class Pause:
    r"""A ``||`` reveal marker: content after it appears on a later reveal step.

    Written as a literal ``||`` in running text; ``\||`` escapes it, yielding
    the two pipe characters with no reveal step.
    """


Inline = TextRun | Bold | Italic | Code | Math | LineBreak | Pause


# --- Block tokens -----------------------------------------------------------
#
# Every block carries ``line``: the line of the deck file it opens on, counted
# from 1.


@dataclass
class Paragraph:
    inlines: list[Inline]
    line: int


@dataclass
class Heading:
    """In-body heading. The ``#``/``##`` that open a slide's title and subtitle
    are consumed by the parser and never appear as a ``Heading``."""

    level: int
    inlines: list[Inline]
    line: int


@dataclass
class ListItem:
    blocks: list[Block]


@dataclass
class BulletList:
    items: list[ListItem]
    line: int


@dataclass
class OrderedList:
    start: int
    items: list[ListItem]
    line: int


@dataclass
class MathBlock:
    """Display ``$$...$$`` math. ``raw`` is the Typst-syntax body, kept verbatim
    (surrounding whitespace trimmed)."""

    raw: str
    line: int


@dataclass
class MethodCall:
    """A blockquote call to a presentation method.

    Written as one blockquote line, ``> method name : args`` (or just
    ``> method name`` with no arguments). ``name`` is the text before ``:``
    stripped and with its inner spaces turned into underscores; ``args`` is
    the verbatim text after ``:``, stripped, and empty for a no-argument call.
    ``args`` is spliced into a ``name(args)`` expression and evaluated when the
    slide is rendered.
    """

    name: str
    args: str
    line: int


@dataclass
class FencedBlock:
    """A ``markdown <name> : args`` fenced block with a parsed body.

    ``name`` selects the directive (e.g. ``fragment``, ``overwrite``), dispatched
    to the matching ``add_<name>`` method with ``blocks`` and the verbatim
    ``args`` from the fence info string.
    """

    name: str
    args: str
    blocks: list[Block]
    line: int


@dataclass
class PythonBlock:
    """A ``python mate`` fenced block: its ``source`` is run as Python in the
    deck's shared namespace when the slide is built. Its first line of code
    is line ``line + 1`` of the deck file."""

    source: str
    line: int


@dataclass
class CodeBlock:
    """A fenced code block, rendered as a :class:`~mate.elements.code.Code`.

    ``language`` is the fence info string's language (empty for a bare
    fence); ``options`` is the verbatim property text after the info
    string's ``:``, empty when absent; ``source`` is the fence body, kept
    verbatim.
    """

    language: str
    options: str
    source: str
    line: int


@dataclass
class TableBlock:
    """A table, rendered as a :class:`~mate.elements.table.Table`.

    Written as a Markdown pipe table in the slide body, or as the body of a
    ``markdown table : options`` fence. ``options`` is the verbatim property
    text after the fence info string's ``:``, empty for a table with no
    fence; ``source`` is the text of the table's lines, kept verbatim.
    """

    options: str
    source: str
    line: int


Block = (
    Paragraph
    | Heading
    | BulletList
    | OrderedList
    | MathBlock
    | MethodCall
    | FencedBlock
    | PythonBlock
    | CodeBlock
    | TableBlock
)


# --- Document ---------------------------------------------------------------


@dataclass
class ParsedSlide:
    """A slide: ``line`` is the line of the deck file its title opens on,
    counted from 1."""

    line: int
    title: list[Inline] | None = None
    subtitle: list[Inline] | None = None
    blocks: list[Block] = field(default_factory=list)


@dataclass
class FrontMatter:
    """A document's leading YAML config block.

    ``templates`` names the template files to inherit (see
    ``config.templates``); ``config`` maps dotted config keys to override
    values; ``colors`` maps palette names to hex strings; ``fonts`` lists
    bundled font families to load (see ``config.fonts``); ``font_paths`` lists
    extra font directories (see ``config.font_paths``).
    """

    templates: list[str] = field(default_factory=list)
    config: dict[str, object] = field(default_factory=dict)
    colors: dict[str, str] = field(default_factory=dict)
    fonts: list[str] = field(default_factory=list)
    font_paths: list[str] = field(default_factory=list)


@dataclass
class ParsedDocument:
    """A parsed document as an ordered stream of directives and slides.

    ``items`` interleaves :class:`Directive` markers with :class:`ParsedSlide`s
    in source order; a directive fires at the point it appears, whether or not
    any slide follows it.
    """

    items: list[Directive | ParsedSlide] = field(default_factory=list)
    frontmatter: FrontMatter = field(default_factory=FrontMatter)

    @property
    def slides(self) -> list[ParsedSlide]:
        """The document's content slides in order, directive markers excluded."""
        return [item for item in self.items if isinstance(item, ParsedSlide)]
