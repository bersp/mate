# Writing mate presentations

A guide for a language model authoring decks with `mate`. It assumes no
knowledge of the codebase and covers the whole authoring surface: deck syntax,
layout, reveals, design defaults, and how to extend the tool when the deck needs
something the current vocabulary does not have.

Run `mate --info deck.md` and read section 2 before writing anything: what a
deck can use (templates, config keys, colors, commands, regions, fonts) is
installation-dependent and is meant to be listed, not remembered.

## Reference sheet

The shape of a deck at a glance; the numbered sections expand every line.

````markdown
---
templates: [flow]
config:
  text.fontsize: 10
colors:
  accent: "#B5557A"
---

#>
> cover: True
> title: The title
> subtitle: What the talk is about
> author: Name Surname
> date: March 2026

# Slide title
## Subtitle, first block only

A paragraph with **bold**, inline math $x^2$ and [a span][color="accent", fontsize=9].
A whole block takes its properties at the end. [[color="dark_gray"]]

- a bullet
  - a nested bullet

1. a numbered item

$$
integral_0^oo e^(-x^2) dif x = sqrt(pi) / 2
$$

> pause

```python : title="solver.py", numbers=True
def f(x):
    return x**2
```

# A table

| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |

# A figure beside its commentary

> grid : [["text", "fig"]], hgap=0.6
> region : "text"

Text in the left cell.

> region : "fig", anchor="center"
> add image : "figures/plot.pdf", width="100%"
````

| command | arguments |
|---|---|
| `> pause` | opens a reveal step |
| `> vspace : 0.5` | height in cm |
| `> region : "name"` | `anchor=` for this slide |
| `> grid : [["a", "b"]]` | `hgap`, `vgap`, `width_ratios`, `height_ratios`, `anchors` |
| `> add image : "f.png"` | `width`/`height` in cm or `"80%"`, `region`, `floating`, `pos`, `anchor`, `id` |
| `> add video : "clip.mp4"` | as `> add image`, plus `preview`, `autoplay`, `loop`, `muted`, `controls`, `embed` |
| `> add mate figure : "f.py"` | `region`, `floating`, `pos`, `anchor`, `id` |
| `> add : Circle(0.5, pos=(0, 1))` | any element; `region=` stacks it |
| `> add text : "words"` | `region`, `align`, any `Text` keyword |
| `> modify : "id", color="red"` | any property with a setter, from this step on |
| `> animate : "id", shift=(3, 0)` | as `> modify`, played in the HTML output; `duration`, `easing`, `delay` |
| `> reveal : "id"`, `> hide : "id"` | ids, several per line |
| `> mask image : "id", x=0, y=0, width=0.5, height=1` | fractions of the image |
| `> draw layout` | debug overlay of the regions; remove before finishing |

Span properties: `color`, `opacity`, `fontsize`, `font`, `weight`, `style`,
`letter_spacing`, `stretch`, `underline`, `strike`, `align`, `text_align`,
`shift`, `rotate`, `scale`, `id`, `z_order`. Fences: a code fence with
`: options`, ```` ```markdown table : options ```` around a table,
```` ```markdown fragment : props ````, ```` ```markdown overwrite : "id" ````,
```` ```markdown alternate ```` with `> alt` between variants,
```` ```python mate ```` for Python with the presentation as `self`. `||`
inside text, math, code or a table cell splits it into reveal steps, and a line
holding only `||` between two table rows reveals the rows below it.

Math is Typst: `frac(a, b)`, `a / b`, `\/` for a literal slash, `integral_0^oo`,
`epsilon`, `->`, `"words"`, `thin`. `$$` delimiters take lines of their own, and
a dollar sign in running text is written `\$`.

Coordinates are cm from the slide centre, x right and y up; a 16 x 9 slide runs
x in [-8, 8] and y in [-4.5, 4.5], and `content` spans x [-7.3, 7.3], y
[-4.0, 2.5]. Colors are palette names; hex lives in the front matter.

```bash
mate --info deck.md                    # what this deck can name
mate deck.md --warn                    # build with every check on
mate deck.md --out build               # write the PDF in another directory
mate deck.md --png --out .mate_cache   # one PNG per page, written there
mate deck.md --html                    # one HTML file that plays the videos
mate deck.md --figure f.py             # preview a figure file under the deck's palette
```

## 1. The model

A deck is one Markdown file. `mate deck.md` writes `deck.pdf` next to it.

- Content is plain Markdown. `#` opens a slide.
- What Markdown cannot say goes through three extras: `> command` lines,
  `[span][props]` markup, and fenced blocks.
- The look (fonts, colors, background, title design, cover, code style) belongs
  to the template named in the front matter. Content carries no aesthetics:
  restyling a deck is a front-matter edit.
- Python owns every position. Coordinates are centimetres measured from the
  slide centre, x to the right and y up. The slide is 16 x 9 cm by default:
  x runs in [-8, 8] and y in [-4.5, 4.5].

### The loop

1. Run `mate --info deck.md` and read it (section 2). Templates, config keys,
   colors, commands, regions and fonts are installation-dependent.
2. Write the deck.
3. Build with the checks on: `mate deck.md --warn`. A mistake in the deck stops
   the build with one line, `deck.md:<line>: slide <n> (<title>): <message>`.
4. Render every page to an image (`mate deck.md --png --out .mate_cache`) and
   look at every one of them (section 9). `--png` writes the images in place of
   the PDF.
5. Note every defect in one pass, fix them in a single edit, render again.
6. After the last edit, build the PDF: `mate deck.md`. A deck with videos also
   gets its HTML, `mate deck.md --html`: the PDF shows each video as its
   preview image (section 9, "Videos").

Before step 2, the deck needs three things from the user: the material that goes
on the slides, where the images and figures live, and the template. The content
is theirs. Ask when any of the three is missing, and ask again whenever the deck
has a genuinely open choice (a look that departs from the template, a slide
count, a structure). One question costs less than a deck they have to rewrite.

When asking for the template, tell the user they can start with `flow` and have
a template made for the talk once the first version is done. A deck on `flow`
opens with the values that change its look, commented out, and the first version
ends with that offer (section 10, "A template for this deck").

A 25-slide deck of text and images builds in about two seconds (measurements and
the first frames of videos are cached under `.mate_cache/`, which is safe to
delete). Drawings are where the
cost shows: a page carrying a few thousand shapes adds about a second of its own,
and merging repeated shapes into fewer elements is what keeps a generated figure
quick. Build after every change, and read the
error text: mate's errors name the construct that failed and enumerate the valid
values.

## 2. List what varies, do not assume it

One command prints what this installation offers:

```bash
mate --info deck.md
```

The deck's front matter is applied first, and the listing carries, in order: the
built-in templates and the ones the deck loads, every config key with its
current value, the palette, the commands, the `#>` directive properties the
template stack acts on, the regions of the layout, the font families that
resolve, and the API names a `> add` line or a `python mate` fence can name. `mate --info` alone prints the same listing for a deck with no front
matter. The templates a deck loads show only when the deck is given: write the
front matter first and run the listing on that file.

**A name outside that listing does not exist.** A config key, a color, a
command, a region, a font family or an element invented by analogy raises at
build time. Print the listing and pick from it.

Templates written for a deck are `.py` files sitting next to the Markdown file;
a front-matter entry resolves to a sibling `<name>.py` when one exists and to a
built-in name otherwise. The listing names both kinds.

A command outside the COMMANDS block and a directive property outside the
DIRECTIVES block raise at build time, with the block's contents in the message. The keys and colors a template defines for
itself (`<template>.<key>`) sit in the listing with the rest.

`font_paths` in the front matter adds directories of font files to the set of
families that resolve (section 10).

### Reading the source

Read the installed package, not GitHub: it is the copy that builds the deck.

```bash
python -c "import mate, pathlib; print(pathlib.Path(mate.__file__).parent)"
```

| question | file |
|---|---|
| what a command does and what arguments it takes | `core/template.py` |
| every config key and its default, and the palette | `config.py` |
| an element's constructor arguments and its setters | `elements/<type>.py` |
| deck syntax: front matter, directives, blockquotes, fences | `parser/markdown.py` |
| regions, grids, anchors | `composition/layout.py` |
| worked templates | `templates/` |
| the user-facing reference | `docs/README.md` |
| this guide | `docs/llm_docs.md`, also printed by `mate --llm-docs` |

Docstrings answer most questions without opening a file:

```bash
python -c "import mate; help(mate.Text)"
python -c "from mate.core.template import PresentationTemplateBase as B; help(B.add_image)"
```

When that path sits inside a git checkout (an editable install), the repository
root also holds `ARCHITECTURE.md`, which documents the internals.

## 3. Deck anatomy

```markdown
---
templates: [flow]
config:
  text.fontsize: 10
colors:
  accent: "#B5557A"
---

#>
> cover: True
> title: The talk title
> subtitle: What the talk is about
> author: Name Surname
> date: March 2026

# First slide
## Optional subtitle

Body text.

# Second slide

More body text.
```

**Write `templates: [flow]` unless the user names another one.** A front matter
without a `templates:` entry builds on the bare base: no background, no cover
design, no title treatment. `flow` is the deck's starting look whenever the user
states no preference. Section 2 lists the alternatives, and section 10 covers
switching or writing one.

The DIRECTIVES block of `mate --info deck.md` lists the properties a `#>`
directive can carry under the loaded templates, `cover`, `title`, `subtitle`,
`author`, `date` and `logos` from the base and the rest from the templates.
Each property's description there says what it does: one records state (a
running section, a theme) for the slides after it, one builds a slide of its
own (a section divider), and some do both. A section cover is also a cover
directive (`cover: True`, `title:`) placed between the slides, and a recording
property on the same directive takes effect with it.

`logos:` takes one image path or a list of them (`logos: ["a.png", "b.png"]`)
and sets them in a row at the `cover.logos.anchor` point of the cover,
`bottom-right` by default, one of the nine anchors. `cover.logos.height` and
`cover.logos.gap` size the row, in cm.

`subtitle:`, `author:` and `date:` each take one text or a list
(`author: [Ana Pérez, Luis Gómez]`). The base cover sets one line per item;
`flow` sets the items on one line, joined by commas.

Order of the pieces:

1. **Front matter** (optional, opens the file): `templates`, `config`,
   `colors`, `font_paths`. Front-matter values override template values.
2. **Directives** (`#>` plus a blockquote of `key: value` lines): off-slide
   instructions handed to the template between slides. A value is read as a
   Python literal when it parses as one (`True`, `2026`), as a list when it
   sits in brackets (`[Ana Pérez, Luis Gómez]`, the items split at the commas;
   an item holding a comma takes quotes), and as text otherwise; the cover's
   lines are text either way. A text that opens and ends with a bracket takes
   quotes (`title: "[draft]"`). A property the template records (a
   running section, a theme) holds for every later slide until another
   directive changes it.
3. **Slides**: everything from one `#` heading to the next.

The file opens with a `#` heading or a directive. A paragraph before the
first slide raises.

`##` is the slide subtitle only when it is the first block of the slide.
Elsewhere `###` to `######` are in-body headings styled by the `h3` to `h6`
roles; a `##` that is not the subtitle also renders with `h3`.

A title is a `Text` like any other: `**bold**`, `[span][props]` and `$math$` work
inside it. A template that rewrites the title string rewrites that markup with
it, where a span raises and math comes out in the wrong case; a template changing
the case of a title passes `case="upper"` to the `Text`, which transforms the
literal words and leaves the markup alone.

## 4. Commands

A blockquote line calls a command, a method the base or a loaded template
declares for the deck:

```markdown
> name : python, arguments=here
> name
```

Spaces in the name become underscores (`> add image` calls `add_image`).
Arguments are evaluated as Python with the whole `mate` API in scope. One line
is one call; a blockquote can hold several. The COMMANDS block of
`mate --info deck.md` lists every command with a line of description, the ones
the loaded templates add last; any other name raises with that list.

### Aliases: always write the short form

| write | not |
|---|---|
| `> add` | `> add element` |
| `> vspace` | `> add vspace` |
| `> grid` | `> create grid` |
| `> region` | `> set active region` |

### The commands used while writing a deck

| command | arguments |
|---|---|
| `> pause` | none. Opens a reveal step |
| `> vspace : 0.5` | `height`, `region="active"` |
| `> region : "left"` | `name`, `anchor=None` (the anchor override lasts for this slide) |
| `> grid : [["l", "r"]]` | `template`, `region="active"`, `hgap`, `vgap`, `width_ratios`, `height_ratios`, `anchors` |
| `> add image : "f.png"` | `path`, `region`, `floating`, `width`, `height`, plus `align`, `crop`, `id`, `pos`, `anchor`, `z_order` |
| `> add video : "clip.mp4"` | `path`, `region`, `floating`, `width`, `height`, `preview`, plus `autoplay`, `loop`, `muted`, `controls`, `embed`, `align`, `id`, `pos`, `anchor`, `z_order` (section 9, "Videos") |
| `> add mate figure : "f.py"` | `path`, `region`, `floating`, `pos`, `anchor`, plus `align`, `id`, `z_order` |
| `> add : Circle(0.5, pos=(0, 1))` | `element`, `region=None` (no region means the element floats at its own `pos`) |
| `> add text : "words"` | `text`, `region`, `floating`, `align`, plus any `Text` keyword |
| `> modify : "id", color="red"` | `id` (or the element, in Python), then any property with a setter |
| `> animate : "id", shift=(3, 0)` | `id` (or the element), then the properties to interpolate or one function `(element, t)`, plus `duration`, `easing`, `delay` (section 7, "Animations") |
| `> reveal : "id", "other"` | ids to show from this step on; `> hide` takes the same and hides them, their boxes held |
| `> mask image : "id"` | `id`, `x=0`, `y=0`, `width=1`, `height=1` (fractions) |
| `> unmask image : "id"` | `id` |
| `> draw layout` | `regions=None`, `stroke_width=0.03`. Debug overlay of the region map |
| `> adjust slide count : -1` | `delta`. Moves the slide counter: this slide takes the number before it, and the deck's total follows |

`width` and `height` on an image are centimetres, or a `"<n>%"` string. The
percentage on `width` is that fraction of the region's **width** and on `height`
that fraction of its **height**; the side left free follows the file's aspect
ratio and can run past the region without a word. With neither given the image
fills the region, all of it, and anything stacked after it lands outside. A
video sizes the same way, on the aspect ratio of its preview.

## 5. Text, math, lists, code, tables

### Styling spans

Markdown's link syntax carries properties in the second bracket pair, written as
Python keywords:

```markdown
A [red word][color="red"] and [a smaller, faded one][fontsize=8, opacity=0.4].

This whole paragraph is gray. [[color="gray", fontsize=9]]
```

`[[...]]` anywhere in a block applies to the whole block. Spans nest, and they
work inside math.

| property | example |
|---|---|
| `color` | `color="red"` (palette name or hex) |
| `opacity` | `opacity=0.4` |
| `fontsize` | `fontsize=8` (points) |
| `font` | `font="Lato"` |
| `weight` | `weight="bold"` or `weight=600` |
| `style` | `style="italic"` |
| `letter_spacing` | `letter_spacing=0.15` (em) |
| `stretch` | `stretch=75` (glyph width in percent, 50 to 200; acts in a family that ships a face of that width) |
| `underline` | `underline=True` (a line under the words, in their color) |
| `strike` | `strike=True` (a line through the words, in their color) |
| `case` | `case="upper"` (transforms the words, leaves markup alone) |
| `max_width` | `max_width=11` (cm; narrows the measure of a block) |
| `align` | `align="center"` (places the block in its region) |
| `text_align` | `text_align="center"` (aligns wrapped lines inside the block) |
| `shift` | `shift=(0.1, 0.3)` (cm; a span stays in its line, drawn displaced over its neighbours, and does not break across lines) |
| `rotate` | `rotate=15` (degrees counterclockwise) |
| `scale` | `scale=1.3` |
| `id` | `id="key"` or `id=1` |
| `z_order` | `z_order=-1` |

The property name resolves to `set_<name>` on the element: any setter an
element type defines is a valid property. An unknown one raises with the
element's name in the message.

Several of these are methods on the element, not constructor arguments:
`Text("x", rotate=90)` raises, `Text("x").rotate(90)` works. The same holds for
`shift` and `scale`.

### Math is Typst, not LaTeX

`$x^2$` is inline math inside a line of text. `$$ ... $$` is display math and
takes lines of its own, delimiters included:

```markdown
The inline form $x^2 + y^2 = r^2$ sits in the running text.

$$
integral_0^oo e^(-x^2) dif x = sqrt(pi) / 2
$$
```

A display equation is centered. The `math.align` config key moves every equation
in the deck; a `[[align="left"]]` inside one moves that one:

```markdown
$$
x(t) = x_0 e^(-t / tau) [[align="left"]]
$$
```

The body is [Typst math](https://typst.app/docs/reference/math/), and LaTeX
habits fail silently or raise.

| intent | Typst |
|---|---|
| fraction | `frac(a, b)`, `a / b`, `(dif E) / (dif t)` (the parentheses group and do not print) |
| literal slash | `\/` (a bare `/` builds a fraction) |
| integral, sum | `integral_0^oo`, `sum_(i=1)^n` |
| greek, operators | `epsilon`, `partial`, `approx`, `prop`, `->`, `=>`, `oo` |
| constants | `planck.reduce` (there is no `hbar`), `hbar` raises |
| limits under an operator | `max_(p in P) sum_(s in p) d_s` |
| accents | `hat(beta)`, `overline(x)`, `dot(q)` |
| bold upright symbol | `bold(upright(x))` |
| words inside math | `"cte"`, `"Re"_lambda` |
| spacing | `thin`, `quad`, `wide`; a number before a fraction needs one: `15 thin frac(L, lambda)` |
| calligraphic | `cal(L)` |
| delimiters | `angle.l u angle.r`, `abs(x)`, `norm(x)`; `lr(...)` grows them to their content |

Macros go in the front matter, prepended to every generated document:

```yaml
config:
  typst.preamble: |
    #let vb(x) = math.bold(math.upright(x))
```

Raw Typst is allowed inside math (`#box(stroke: 0.5pt, inset: 5pt)[$ ... $]`).

An inline formula stays on one line. One wider than its line sticks out of it:
write it as display math.

Body text keeps Typst's typographic shorthands: `---` renders an em dash, `--`
an en dash, and straight quotes turn curly. A `$` opens inline math, and a
dollar sign is written `\$`. Every other character prints as itself, `~`
included; a non-breaking space is the character U+00A0, typed into the text. A
trailing backslash is a hard line break.

### Lists

Standard Markdown, bullets and numbered lists alike. Nesting picks the next
bullet symbol from `list.bullet.symbols`; a numbered item carries its number at
the body size. A list item can hold further blocks (paragraphs, images, math,
`> pause`) indented under it, and they land in the item's text column.

### Code

````markdown
```python : title="solver.py", numbers=True
def f(x):
    return x**2
```
````

The language is a Pygments lexer name; a fence with no language renders plain.
Options follow the language after a `:` and are Python keywords. The valid set
depends on the `Code` class the loaded template uses, and an unknown option
raises with the full list; try one and read the error.

Common options: `title`, `numbers`, `numbers_start`, `bg_color`, `fontsize`,
`fontweight`, `padding`, `corner_radius`, `width`, `region`,
`words={"x": {"color": "red"}}`, `theme={"keyword": {"color": "red"}}`.

The `theme` roles are `keyword`, `string`, `comment`, `number`, `function`,
`builtin` and `decorator`. An entry replaces that role's properties and the
roles left out keep the deck theme; a key that is none of the seven is ignored
without a word. That merge is the fence option's. The `code.theme` config key,
set from the front matter or a template, is the whole mapping: a value with
fewer than seven roles leaves the missing ones unstyled.

Inside a fence everything is verbatim except two constructs: `[body][props]`
spans (only when the second bracket reads as keyword properties; `a[i][j]`
stays code) and `||` reveal markers. `\||` writes a literal `||`.

Inline code is a backtick span in running text. It is set in Typst's own
monospace font and in the color of the text around it until the
`code.inline.*` config keys say otherwise (section 10, "Fonts").

### Tables

A Markdown pipe table: a header row, a delimiter row, then the body rows, every
line opening with `|`.

```markdown
| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |
| C | | 0.40 |
```

- The delimiter row aligns each column: `:--` left, `:-:` centre, `--:` right.
  A column given plain dashes takes `table.column_align`, left by default.
- A cell is text like a paragraph's: emphasis, inline code, inline math,
  `[span][props]`, and `[[props]]` for the whole cell. `\|` writes a literal
  pipe.
- An empty cell is written with a space between its pipes, `| |`.
- Every row carries as many cells as the header.
- The first row is styled as a header (bold by default). `header=False` on the
  fence, or `table.header: false`, makes it a row like the others. The
  delimiter row stays under it: with `header=False` the row above the delimiter
  is the first body row.

A column is as wide as its widest cell, and the table is as wide as its columns:
it does not stretch to the region. A table wider than the region narrows its
widest columns, whose cells wrap; the rows grow to hold them.

Options go on a `markdown table` fence around the same lines, written as Python
keywords like a code fence's:

````markdown
```markdown table : rules="grid", width="100%", stripe_color="lightest_gray"
| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |
```
````

| option | what it sets |
|---|---|
| `width` | the table's width, in cm or as `"80%"` of the region: the columns grow by equal amounts, or the widest narrow |
| `max_width` | the widest the table gets, in cm; the region's width when left out |
| `widths` | relative column widths, one number per column (`widths=[2, 1, 1]`); the table then spans `width`, or the region |
| `column_align` | `"left"`, `"center"` or `"right"` for every column, or a list with one entry per column; it wins over the delimiter row |
| `vertical_align` | `"top"`, `"center"` or `"bottom"`: where a cell shorter than its row sits |
| `rules` | `"horizontal"` (above the table, under the header, below the table), `"rows"` (those and one between every two rows), `"grid"` (a frame and every cell boundary) or `"none"` |
| `rule_color`, `outer_rule_width`, `inner_rule_width` | the color of the rules, and the cm width of the ones around the table and of the ones inside it |
| `header`, `header_font`, `header_fontweight`, `header_color`, `header_bg_color` | whether the first row is a header, and its font family, weight, text color and fill |
| `header_case` | `"upper"` or `"lower"` sets the header's words in that case, whatever the deck wrote |
| `bg_color`, `stripe_color` | a fill behind the whole table, and one behind every second body row |
| `corner_radius` | rounds the fills and the frame of a grid |
| `padding_x`, `padding_y` | the cm between a cell's text and the cell's edges |
| `font`, `fontweight`, `fontsize`, `color` | the type of the cells |
| `region`, `align`, `id`, `z_order` | as on any block |

Every option from `column_align` down to `color` has a `table.<option>` config
key that sets it for the deck. An unknown option raises with the full list.

A line holding only `||` between two rows opens a reveal step: the rows below
it arrive one step later, each with its fill and the rule above it. A `||`
inside a cell splits that cell, and the part after it arrives one step after
the cell's row. The table holds its full size from the first step.

````markdown
| Run | Ri | Regime |
|:--|--:|:--|
| A | 0.12 | overturning |
||
| B | 0.25 | marginal || (the transition) |
||
| C | 0.40 | saturated |
````

In a `python mate` fence the same table is `self.add_table(rows, rules="grid")`,
with `rows` a list of rows (`[["Run", "Ri"], ["A", 0.12], "||", ["B", 0.25]]`,
a `"||"` entry being the reveal line) or the pipe text itself, and `Table(rows)`
is the element for a drawing.

## 6. Layout

Every element is either stacked in a region or floating at a fixed position.
The region is the default: a stacked element is placed when the slide is
arranged and follows the content above it when that changes, and a floating one
keeps the coordinates it was given. Floating is for the cases where the position
is the point (a stamp in a corner, a label on a drawing), not a way to take
control of an ordinary block.

The default layout carries `title`, `footer`, `left_margin`, `right_margin`,
`content` (active by default), `full` and `full_with_margins`. A template adds
and resizes regions, and the REGIONS block of `mate --info deck.md` prints the
centre, size, anchor and gap of every one the deck has.

On a default 16 x 9 slide, `content` is 14.6 cm wide and 6.5 cm tall, spanning
x [-7.3, 7.3] and y [-4.0, 2.5], anchored `top-left` with a 0.25 cm gap. Those
are the numbers to size things against, and a template changes them.

A region stacks its content from its anchor, top to bottom, with `arrange_gap`
between elements. The nine anchors are `top-left`, `top-center`, `top-right`,
`center-left`, `center`, `center-right`, `bottom-left`, `bottom-center`,
`bottom-right`. The anchor's horizontal half also aligns every stacked block
inside the region: under `center` each paragraph and bullet is centred on its
own line, under `center-left` the stack is centred vertically and the blocks
stay left-flush. A block's own `align` overrides that for the block alone.

### Grids

```markdown
> grid : [["text", "fig"]], hgap=0.6, width_ratios=[1, 1.2]
> region : "text"

The left column.

> region : "fig", anchor="center"
> add image : "setup.png", width="100%"
```

The template is rows by columns with row 0 on top. Cells sharing a label merge
into one region. Every content command also takes `region=`: a single element
goes elsewhere without switching the active region.

```markdown
> grid : [["head", "head"], ["left", "right"]], vgap=0.3, height_ratios=[1, 3]
> add image : "a.png", region="left"
> add image : "b.png", region="right"
```

`> draw layout` overlays the region map with labelled outlines while tuning
gaps and ratios. Remove it before finishing.

### Floating

`floating=True` detaches content from the stack: it sits with its `anchor` at
`pos`. Setting `pos` or `anchor` without `floating=True` raises.

```markdown
> add image : "stamp.png", width=2, floating=True, pos=(6, 3.5), anchor="top-right"
```

A whole run of content floats the same way:

````markdown
```markdown fragment : floating=True, pos=(0, -3.4), anchor="bottom-center"
A note pinned near the bottom edge. [[color="dark_gray", fontsize=9]]
```
````

An element added with `> add` floats at its own `pos` unless a region is named.

A stacked element takes its place when the slide closes, after every
`python mate` fence and command of the slide has run. Until then its `pos` and
`get_bbox()` do not say where it lands, and a distance worked out from them is
wrong. On a stacked element, `shift(d)` moves it by `d` from its place in the
stack, and `move_to` raises. The slide title
(`self.current_slide.title_text`) is stacked too: a template that sets it at
given coordinates moves it in `on_slide_arranged`.

### Draw order

Every element of a slide is placed on its own and the whole set is sorted
together by `z_order`: higher covers lower, ties keep insertion order, and
everything starts at 0. A value set on a group cascades to every descendant that
carries none, so a `z_order` on a nested group wins over a sibling added after
it. A label coming out under an arrow drawn later is fixed by a `z_order` on the
label or on the group holding it.

## 7. Revealing content

A slide compiles to one page per reveal step, each showing everything
accumulated up to that step. Positions are computed once over the full slide;
revealing never moves what is already visible.

- `> pause` opens a step.
- `||` inside a text, an equation or a code fence splits it into pieces that
  arrive one step at a time, with the space reserved from the start. `\||`
  escapes it. In a table, a line holding only `||` reveals the rows below it
  and a `||` inside a cell splits the cell (section 5, "Tables").
- `> modify : "id", <props>` restyles or moves every element carrying that id,
  from its step onward. Several `> modify` lines on one id accumulate: each step
  shows every edit up to it. Ids are per slide; the same key is free again in
  the next slide.
- `set_hidden(True)` reserves the element's box and draws nothing. It is how a
  layer built in Python inside a figure waits for its step:
  `> reveal : "id"` brings it in with the room held from the first step and the
  rest of the drawing still, and `> hide : "id"` takes it out again. Both take
  several ids on one line and are `> modify : "id", hidden=...` under other
  names. The held box counts in the group's
  box: a region places the drawing by its full extent on every step, and a
  hidden layer off to one side leaves the visible part off-centre until it
  appears. `opacity` is a different knob: it fades everything the element
  draws, fill and stroke alike, and `opacity=0` draws nothing while the box
  stays. An image or a video is drawn at 0 or 1.
- `> mask image : "id", x=0.2, y=0.3, width=0.4, height=0.5` shows a window of a tagged
  image while the picture holds its place; `> unmask image : "id"` restores it.
  (`crop=` on `> add image` is different: it draws a different picture, and the
  layout sizes that piece alone.)

Three fences treat a run of content as one unit:

````markdown
```markdown fragment : id="block", region="side", color="gray"
Grouped content: an id for later targeting, a region, or any span property.
```

```markdown overwrite : "block"
Replaces the tagged block inside its own box; nothing around it moves.
```

```markdown alternate
> add image : "step1.png", height="70%"
> alt
> add image : "step2.png", height="70%"
```
````

A `> pause` inside an `overwrite` body reveals the body in steps, each part
holding its space from the first one.

An `alternate` reserves the height of its tallest variant; content below it
never moves. Each `> alt` opens a reveal step, a `> pause` inside a variant
reveals that variant cumulatively before the next one takes over, and a block
written after the fence lands in the last variant's step.

### Animations

**Write a deck with no animations unless the user asks for them.**

`> animate` is a `> modify` whose change plays in the HTML output. Every other
output draws the end state, exactly as `> modify` leaves it.

```markdown
> add : Circle(0.5, pos=(-5, 0), id="ball")

> pause
> animate : "ball", shift=(10, 0)
> animate : "note", opacity=0, duration=0.4, delay=0.3
```

- The properties are those of `> modify`, each interpolated from the element's
  current state: `shift`, `move_to`, `rotate`, `scale`, `opacity`, `color`,
  and any property whose value is a number or a solid colour (`width`,
  `stroke_width`, `fill_color`, ...). `hidden` and the other switches raise;
  fade with `opacity`.
- `duration` (seconds, 0.6 by default), `easing` (`"linear"`, `"ease-in"`,
  `"ease-out"`, `"ease-in-out"`, the default, or a function of `t`) and
  `delay` (seconds) time one call. The animations of one step start together
  when its page shows; `delay` staggers them and `> pause` puts the next one
  on its own click. The defaults are `animation.duration` and
  `animation.easing`.
- It plays when the viewer steps forward onto the page. Stepping back or
  jumping to the page shows the end state. An animation on a slide's first
  step plays when the slide opens, and the one on the deck's first page when
  the deck opens on it.
- In a `python mate` fence the first argument is the id or the element, and a
  function `(element, t)` replaces the properties for a motion they cannot
  describe. It receives the element as it was before the animation and `t`
  from 0 to 1, and whatever it leaves at `t=1` is the end state:

````markdown
```python mate
import math
ball = self.add_element(Circle(0.5, pos=(-5, 0)))
self.pause()
self.animate(ball, lambda el, t: el.shift((10 * t, 2 * math.sin(math.pi * t))), duration=2)
```
````

A move, a rotation, a scale or a fade costs next to nothing at build time. A
change of shape, colour, size or text draws one frame per 1/60 s of its
duration: keep those short and few. A video keeps playing while its element
moves, turns or scales, and shows its preview while one of the other changes
plays on it.

## 8. Drawings and Python

Read this section when the deck needs a drawing built in Python. A deck of text,
images and ready-made figure files needs nothing from here.

Python owns every coordinate here: a shape is an object placed by hand, in
centimetres from the slide centre. One element goes in a `> add` command, a
longer construction in a `python mate` fence, and a reusable drawing in a figure
file of its own.

```markdown
> add : Rectangle(1.7, 1.1, pos=(-1.4, -1.6), corner_radius=0.15, fill_color="accent")
> add : Arrow((3.6, -1.6), (5.6, -1.6), stroke_color="dark_gray")
```

### The elements

| element | positional arguments | notes |
|---|---|---|
| `Rectangle(w, h)` | width, height in cm | `corner_radius=` is one float or a dict keyed `"top-left"`, `"top-right"`, `"bottom-left"`, `"bottom-right"` |
| `Circle(r)` | radius | the box is `(2r, 2r)` |
| `Ellipse(w, h)` | width, height | the semi-axes are `w / 2` and `h / 2` |
| `Line(start, end)` | two points | stroke only; `stroke_width` defaults to `line.stroke_width` |
| `Polygon(points)` | three points or more | filled and closed |
| `Curve(segments)` | segments, the first a `MoveTo` | `MoveTo(p)`, `LineTo(p)`, `CubicTo(c1, c2, p)`, `QuadTo(c, p)`, `Close()` |
| `Arc(r, start, sweep)` | radius, start angle, angle turned through | an open circular arc, stroke only; degrees counterclockwise from +x, a negative sweep turning clockwise, `360` the whole circle; `circle_center=` places the circle |
| `Arrow(start, end)` | two points | `tip=` and `tail=` take `TriangleTip()`, `HookTip()` or `BarTip()`; with none given the tip is the marker `arrow.tip` names. The drawn ends stop `gap=` cm short of the points (`arrow.gap`, 0.15 by default), clear of the boxes they aim at |
| `Text("words")` | the source string | the markup of section 5 works here; `weight=`, `style=`, `letter_spacing=`, `stretch=`, `underline=True` and `strike=True` are keywords |
| `Image("f.png")` | the path | `width=` / `height=` in cm, `crop=(x, y, w, h)` in fractions of the file, `corner_radius=` as on a `Rectangle` (it clips the picture and leaves its box alone) |
| `Video("clip.mp4")` | the path | `width=` / `height=` in cm, `preview=` and the playback options of section 9 ("Videos") |
| `Group([...])` | the children | takes `anchor=` and `align=`, never `pos=` |
| `Table(rows)` | a list of rows, or the pipe text | the options of section 5 ("Tables") as keywords, `width` and `max_width` in cm; placed like a `Group` |
| `VSpace(h)`, `HSpace(w)` | the size in cm | draws nothing and holds a box |

`Rectangle`, `Circle`, `Ellipse`, `Text`, `Image` and `Video` sit at a `pos=` with an
`anchor=`, one of the nine names in section 6. `Line`, `Polygon`, `Curve`, `Arc`
and `Arrow` carry their geometry as points in the frame they are added to and
take neither: the points are the position, and `move_to` relocates one. Every
element takes `id=` and `z_order=`.

### Style

| field | values | default |
|---|---|---|
| `fill_color` | palette name, hex, or a `Gradient` | black |
| `fill_opacity` | 0 to 1 | 1 |
| `stroke_color` | palette name, hex, or a `Gradient` | black |
| `stroke_width` | cm | 0, which draws no stroke |
| `stroke_opacity` | 0 to 1 | 1 |
| `stroke_dash` | `"solid"`, `"dotted"`, `"dashed"`, `"dash-dotted"`, each with a `densely-` and a `loosely-` variant, or a list of lengths in cm | solid |
| `stroke_cap` | `"butt"`, `"round"`, `"square"` | Typst's |
| `stroke_join` | `"miter"`, `"round"`, `"bevel"` | Typst's |

The default is a solid black fill with no stroke; an outline is
`fill_opacity=0, stroke_width=0.05`. `Line` and `Arrow` fill nothing and take
the stroke fields alone. A `Curve` with no `Close()` is a line too, an `Arc`
included: it fills nothing unless given a fill, and it is stroked at
`line.stroke_width` unless given a `stroke_width`. Every field in the table is a constructor keyword;
the calls in the Placing table below are methods on the built element
(`Rectangle(3, 1, fill_color="red").rotate(15)`), and `color=` is a span
property, not a keyword (section 11).

A `Text` carries them too, and Typst paints the stroke over the glyph. A label
with a white outline behind it is two copies of the text at the same position,
the back one filled and stroked in the outline colour; the stroke leaves glyph
metrics alone and both copies measure the same.

Each field has a setter (`set_fill_color("red")`, `set_stroke_width(0.04)`) that
writes every descendant carrying the field; `propagate=False` writes the node
alone. `set_color` writes fill and stroke together. `set_opacity` is the
opacity of the whole element, multiplying `fill_opacity` and `stroke_opacity`;
it is a setter and a span or `> modify` property, not a constructor keyword.

A gradient goes anywhere a colour does. Stops are palette names or hex, each
optionally paired with a position:

```python
Gradient.linear("accent", "white", angle=45)
Gradient.radial(("white", 0), ("black", "80%"), center=(0.5, 0.5), radius=0.6)
Gradient.radial("white", "black", focal_center=(0.35, 0.35), focal_radius=0.05)
Gradient.conic("red", "blue", "red", center=(0.5, 0.5), angle=90)
```

Centres and radii are fractions of the element's box. A radial gradient shows
its first stop on the circle of `focal_radius` around `focal_center`, which lies
inside the gradient's own circle. A conic gradient sweeps around `center`,
turned by `angle`; repeating the first stop at the end closes it without a seam.

### Placing

| call | what it does |
|---|---|
| `move_to(p)` | puts the element's anchor point at `p`, the subtree following; raises on a stacked element before the slide closes |
| `shift(d)` | translates by `d`, accumulating over calls and surviving a region's `arrange` |
| `next_to(target, side, align=, gap=)` | puts this box against another element's box, or against a point |
| `set_anchor(a)` | changes which point of the box sits at `pos` |
| `rotate(angle, pivot=None)` | degrees counterclockwise, rigid over the subtree |
| `scale(factor, origin=None)` | rigid and compounding; `set_scale(factor)` is the absolute form |

`next_to` is what places a label without hand-tuned coordinates. The two
bounding boxes meet, `align` slides the element along the shared side
(`"left"`, `"center"`, `"right"` on `"top"` and `"bottom"`; `"top"`,
`"center"`, `"bottom"` on `"left"` and `"right"`), and `gap` defaults to
`arrange.gap`. The element's own anchor plays no part and is left alone.

```python
fig.add(Text("inflow").next_to(box, "left", align="top", gap=0.2))
fig.add(Text("fetch").move_to(box.center))
fig.add(Text("report").next_to(arrow.point_at(0.5), "top", gap=0.1))
```

A label inside a shape sits on the shape's `center`, free for a fixed shape. A
label on an arrow goes against a point of the shaft, `point_at(fraction)` on a
`Line` or an `Arrow` (`0` is the start, `1` the end): `next_to(arrow, side)`
measures against the arrow's whole box, which for a diagonal is the rectangle
it spans, and leaves the label far from the shaft.

The box of a span (`[word][id="w"]`) is right when the span sits on the first
line of its text. On a later line its `get_bbox()`, `center` and `next_to`
report the height of the first line: a label goes against a span of the first
line, or against the whole text.

### Measuring

| call | returns | cost |
|---|---|---|
| `get_bbox()` | `(centre_x, centre_y, width, height)` in cm | one Typst query on a cache miss |
| `get_anchor_point(anchor)` | that point of the box | the same |
| `get_width()`, `get_height()` | the extents | free on a shape, which knows its size; measured for text, images and groups |
| `center` | the box centre | free for a fixed element anchored `"center"` |
| `measure_all([...])` | nothing, and fills the caches | one pass for the whole list |

The edges come from the box: `left = x - w / 2`, `top = y + h / 2`. Measurement
is the slow half of a build and sizes are cached on disk between runs; ask for a
box when the drawing needs one, and call `measure_all` ahead of a loop that would
otherwise ask element by element.

### Ids, hiding and draw order

As on the rest of the slide (sections 6 and 7): `id="key"` on any element
registers it for `> modify`, `> reveal` and `> hide`, `set_hidden(True)` holds
the box and draws nothing, and `z_order` sorts the whole slide.

### Grouping and stacking

A `Group` is a tree node whose box is the union of its children's. It has no
body of its own, which makes its fill and stroke fields bulk setters over the
subtree, and it moves as a unit. Its setters reach every descendant carrying
the field, labels included: a tint meant for the shapes alone is set on them,
not on the group.

A `Text`'s box runs from the top of its capitals to its baseline: at 20 pt
that is about 0.5 cm. Descenders (`g`, `p`, `q`) and the accents of capitals
fall outside it, a quarter of the font size below and above. A `gap` between
two stacked texts is measured between the boxes: a rule or a shape right under
a text wants a gap of that quarter of the font size, 0.18 cm at 20 pt, before
it clears a descender.

`arrange(elements, pos, anchor, gap=0.0, width=None, direction="column")`
stacks a list from top to bottom and anchors the stack as a whole. It is what a
region runs internally, and it is available for a column built inside a
drawing. `direction="row"` lays the list left to right, the vertical
half of `anchor` aligning the elements' tops, centres or bottoms.

A region is reachable from a fence when a drawing is placed against the layout:
`self.layout.get("content")` carries `width`, `height`,
`get_anchor_point(anchor)`, and `center`, `left`, `right`, `top`, `bottom`,
each a `Vec` at the midpoint of that edge (`region.top.y` is the top edge's
height, `region.left.x` the left edge).

### Running Python in a deck

A longer construction goes in a `python mate` fence, which runs with the `mate`
API in scope and the presentation as `self`. The namespace persists across
fences in the deck. A name a fence defines is visible, from the line after the
fence on, to the arguments of a `>` command, the options of a fence and the
properties of a span (`> vspace : gap`, `[word][color=accent]`).
`> adjust slide count` is read before the deck builds and takes a number.

````markdown
```python mate
W = config.slide_width
for i, name in enumerate(["red", "green", "blue"]):
    self.add_element(Circle(0.5, pos=(-W / 3 + i * W / 3, -2.7), fill_color=name))
```
````

`self.add_element(el)` floats the element at its own `pos`;
`self.add_element(el, region="content")` stacks it in that region under the
content above it. The fence is also where an element gets a method call after
construction: a `> add` line returns no handle on what it built.

The fence runs at its position in the slide, which makes it the way to change a
setting partway through a deck:

````markdown
```python mate
config.set("text.fontsize", 8)
self.layout.get("content").set_anchor("center")
```
````

The two lines above differ in reach:

- A `config` value is read by each element as it is built: the change applies to
  the content after the fence and holds for the rest of the deck (the config is
  process-global). Write the old value back when the change is meant for one
  slide.
- A region's anchor, size or gap is read when the slide is arranged, at the end
  of the slide: the change applies to the whole slide, content above the fence
  included. A paragraph takes its wrap width from the region when it is added:
  a width set in the fence reaches the paragraphs after it. The gap between a
  paragraph's wrapped lines is the `text.line_gap` config value, apart from the
  region's gap. The anchor resets when the next
  slide opens (`set_anchor_default` makes it the deck's default instead); size
  and gap hold for the rest of the deck. Write the old value back when the
  change is meant for one slide.

### Figure files

A reusable drawing belongs in a file of its own, holding exactly one
module-level `Figure`:

```python
from mate import Figure, Rectangle, Text

fig = Figure()
box = fig.add(
    Rectangle(3.4, 1.2, fill_opacity=0, stroke_color="gray", stroke_width=0.035)
)
fig.add(Text("label").next_to(box, "top"))

if __name__ == "__main__":
    fig.write("scene.pdf")
```

`> add mate figure : "scene.py"` embeds it. It arrives as elements, not a
picture: palette names resolve against the deck and ids inside the file answer to
`> modify`. `mate deck.md --figure scene.py` runs the file as a script under
the deck's front matter, and its `write` compiles a standalone preview against
the deck's palette. A bare `python scene.py` runs it against the base palette,
where a colour a template or the front matter adds (`flow.backdrop`, a `colors:`
entry) does not resolve: a figure using one is previewed with `--figure`.

The file runs with its own directory on `sys.path`, and a drawing shared by
several slides lives in a builder module that each figure file imports:

```python
from buckets import build

fig = build(step=2)
```

An id registers when its element is constructed. A builder that holds a
module-level `Figure` of its own registers that figure's ids on every slide
that imports it; the builder exposes a function and the figure files own the
`Figure`.

A figure with hidden layers previews with the layers hidden, a page sized to
the whole drawing with one layer on it; the guard is the place to show them
all (`for el in fig.elements: el.set_hidden(False)`) before writing.

The collision check runs on that preview when the guard turns it on, naming the
labels that cross while they are being placed:

```python
from mate import config

if __name__ == "__main__":
    config.set("warn.collisions", True)
    fig.write("scene.pdf")
```

### Composing a drawing

- A group stacked in a region is placed by the region, and `set_align("center")`
  decides where it sits across the region's width.
- Derive positions from a few named constants and stack with
  `arrange(elements, pos, anchor, gap=...)`. Shared baselines and even gaps are
  most of what makes a drawing read as deliberate; eyeballed offsets read as
  noise.
- Attach the labels with `next_to` and keep written coordinates for the few
  things whose position is the point.
- Label the arrows. `writes`, `every 30 s`, `x 3` carries information; a bare
  arrow means "related somehow".
- Keep a label to a word or three and leave the explanation to the caption.
- One hue carries the meaning and the rest of the drawing stays neutral.

## 9. Putting a slide together

Patterns for the slides that come up most, and the defaults to fall back on. An
instruction from the user wins over anything here. The content is the user's:
text, images and figures come from them, and this section is about placing what
they give. Produce a figure only when asked for one.

**Leave the defaults alone until they fail.** `> grid : [["text", "fig"]]` splits
a region evenly, an image with no size fills what it is given, a region stacks
from its own anchor. Add `width_ratios`, an explicit `width`, an `anchor` or a
floating `pos` when the default comes out visibly wrong, one argument at a time.
An argument written by habit is one more value to keep in sync when the content
or the template changes.

**Show the tools the deck has.** Unless the user asks otherwise, open a deck with
a cover directive, and mark where the talk changes subject. A section cover is a
cover directive between two slides (`cover: True` and a `title:`), and it works
under every template. What else a directive can carry (a running section, a
theme switch) is template-dependent, and the DIRECTIVES block of `mate --info`
lists it. A property outside that block raises.

**House style.** One idea per slide: a title and a body that fits, split in two
before the text shrinks. `> pause` between the parts of an argument (a list of
consequences, a derivation, a before-and-after); a single figure or statement
needs no steps. A bold paragraph of its own is the lead line when the title
alone does not frame the body; `##` is the subtitle, right under the title.
Inside the running text, write plain: no color and no bold unless one word
carries the point. A plain deck is one request away from the emphasis its author
wants; a colored one has to be undone first.

**A figure gets a caption.** The image and the caption stack in the active
region, one after the other, with the caption styled down and centred under a
centred image:

```markdown
> add image : "figures/result.pdf", height="80%"

Energy spectrum against wavenumber. [[fontsize=7, color="dark_gray", align="center"]]
```

Size a figure that carries a caption on `height`. A `width` of 14.6 cm is 6.5 cm
tall only for a file wider than 2.25:1, and a plot is usually nearer 1.4:1, which
comes out 10 cm tall on a 9 cm slide. The image, the 0.25 cm gap and the caption
share the region's 6.5 cm. The file's aspect ratio comes from `pdfinfo f.pdf`
(the page size line) or, for a raster,
`python -c "from PIL import Image; print(Image.open('f.png').size)"`.

**Figure plus commentary goes in a grid**: the text gets its own column and the
figure keeps its size.

```markdown
> grid : [["text", "fig"]], hgap=0.6
> region : "text"

- What to look at first.
- What it means.

> region : "fig", anchor="center"
> add image : "figures/result.pdf"
```

Anchor a cell holding a lone figure at `"center"`, either through
`anchors={"fig": "center"}` on the grid or when switching to it.

**A run of slides that varies one thing keeps its geometry.** Consecutive slides
showing a figure at two zoom levels, or an equation gaining terms, read as one
thought when the title, the grid and the image size stay identical and only the
varying part moves. A shared title alone is not that case: two slides can carry
the same title and hold different material. `markdown alternate` collapses such a
run into a single slide; reach for it when the variants are short and the source
stays legible, and keep separate slides otherwise. Someone reads the deck file
itself, and that comes before compactness.

**A slide holding one equation or one line gets its region anchored.**
`> region : "content", anchor="center"` centres it for that slide, and
`"center-left"` centres it vertically while the text stays left-flush; with
bullets or paragraphs in the stack, `"center-left"` is the one to use. The
criterion is the stack's height against the region's, not the number of
blocks: a stack filling less than about half of `content` is centred, whatever
it is made of, and a body that fills the region keeps the `top-left` default.
The title sits in its own region and stays put, so a stack of two lines
centred in `content` still leaves a band of empty space under the title. A `> vspace` at the top of a
`top-left` region pushes the content down without balancing it.

**`> vspace` sets the separation where the region's gap is wrong.** The spacer
replaces the region's usual gap at that point, it does not add to it. Reach for
it around equations, before a closing statement, and between a figure and its
caption. A value below the region's `arrange_gap` (0.25 cm in `content`)
tightens the space at that point, which makes it the tool for a slide a few
millimetres too full. A spacer is an
element of the stack: one left at the end still counts toward the stack's
height, which shows up when the region is anchored at its centre or its
bottom.

**Sizes come from the role keys.** `text.fontsize`, `title.fontsize` and the
other role keys carry the deck's sizes, and a `fontsize=` on a span is for one
genuine exception. When most slides want smaller text, change the role key in the
front matter once instead of tuning block by block. A template's default is
set for dense slides: `flow` ships `text.fontsize: 9`, and a talk of short
bullets wants 11 or 12 in the front matter.

**Colors come from the palette by name** (`color="red"`, `color="accent"`), never
as a hex literal inside a slide. A hex belongs in the front matter `colors:`
block, under a name.

**Turn the checks on while building the deck.** Three of them, each off by
default, each naming the slide as the deck builds:

| key | what it reports |
|---|---|
| `warn.overflow` | a region holding more than it fits |
| `warn.collisions` | two drawn boxes crossing: a label over a stroke, a label over a label, a shape with an id over another. Two shapes with no text and no id are layers of a drawing and are not compared |
| `warn.widows` | a paragraph whose last line carries `warn.widow_min_words` words or fewer (2 by default); a paragraph narrower than half the slide (a grid column) is left out |

`mate deck.md --warn` turns on all three for one build, which is how to run them
while writing. The front matter is for a check left on:

```yaml
config:
  warn.overflow: true
```

The collision report compares bounding boxes, except for a line and an open
path (an `Arc`, an open arrow marker), which count by their strokes, and an
`Ellipse` or a `Circle`, which counts by its outline: a diagonal arrow reports against a
box its shaft or a wing enters, not against every box its span covers, and a
label in the corner of an ellipse's box, clear of the curve, is not reported.
Against a shape or a line, a text counts from the top of its highest glyph to
the bottom of its lowest, descenders and subscripts included. A box
holding another (a label inside a shape, the slide background) is never
reported, and everything the template's `background()` draws is left out of
the check, footer rules included. The cells, rules and fills of one table are
never reported against each other. An arrow meeting a box very obliquely can
still touch it with the far wing; `gap=` on that arrow moves it clear. The widow report reads the
prose: titles, covers, code, equations and a paragraph broken by hand are left
out. A reported widow is fixed by rewording the paragraph; where rewording
cannot move the break, a hard line break (`\` at the end of a line) before the
last words settles it. An inline formula counts as one word, and a word glued
to it (`$x$:`) is part of that word: a last line holding a word or two and a
wide formula passes the check.

**Look at the pages before handing the deck over.** The checks catch what they
name and nothing else: an image that pushes its caption off the slide, a wide
equation reaching into the margin, a long title crowding the body, a paragraph
ending in a line of a word or two or a lone formula. Render every
page to an image and open every one of them:

```bash
mate deck.md --png --out .mate_cache    # deck-1.png, deck-2.png, ... zero-padded past nine pages
```

`--out` is the directory the build writes to, the deck's own when it is left out.
`.mate_cache` is the one to give it for the images.

Reading the images is the step, not rendering them. The pages come out at
144 dpi, 907 px wide for a 16 x 9 cm slide, where a 7 pt caption stays legible;
a thumbnail is small enough to hide the defect being looked for.

Render every page at once, note every defect in one pass, fix them in a single
edit, and render once more to confirm. Chasing one defect per rebuild costs
several times as much. Every reveal step is a page someone sees: check that the
first one is not blank and the last one is not crowded.

### Videos

```markdown
> add video : "clip.mp4", width="80%"
```

`> add video` places a video the way `> add image` places an image: the same
`region`, `floating`, `pos`, `width`, `height`, `align` and `id`, `"<n>%"`
extents included, and a video with no size fills the region. `Video("clip.mp4")`
is the same element in a `python mate` fence. A video takes no `crop` and no
`> mask image`.

The video plays in the HTML output. Everywhere else, the PDF and the PNG pages
included, it is a still image, its preview: the file `preview="frame.png"`
names, or the video's first frame when none is given. The first frame needs
`ffmpeg` installed, and without it the build raises; `preview=` builds the deck
without ffmpeg. In the HTML the preview shows in the video's place until it
plays. The pages rendered with `--png` show it at its size and place, and are
reviewed like any other.

Five playback options, each a keyword on the line and a config key that sets
it for the deck:

| argument | config key | default | what it does |
|---|---|---|---|
| `autoplay` | `video.autoplay` | `True` | starts the video when its slide shows |
| `loop` | `video.loop` | `True` | restarts it at the end |
| `muted` | `video.muted` | `False` | plays it without sound |
| `controls` | `video.controls` | `True` | shows the player controls |
| `embed` | `video.embed` | `True` | stores the video inside the HTML file |

`video.align` is the default `align`, `"center"`. A deck-wide value goes in the
front matter like any other key:

```yaml
config:
  video.muted: true
```

`mate deck.md --html` writes `deck.html`, one file holding every page and the
videos themselves, which opens in a browser. `embed=False` keeps a video out of
the file and refers to it by its path relative to the HTML file: the two travel
together. It is the setting for a large video. `--html` and `--png` do not
combine.

In the browser the arrow keys, Space, PageUp and PageDown step through the
pages, Home and End jump to the first and the last, and `f` toggles full
screen. A click or a tap on the left third of the page goes back and anywhere
else forward, and a swipe does the same on a touch screen. A video keeps playing
across the reveal steps of its slide and starts over when the slide is entered
again. A video with controls takes its own clicks; one without them is clicked
through like the rest of the slide.

- A video with sound does not start by itself before the first key press or
  click in the page, a browser rule. On the first page shown it waits for one;
  a `muted=True` video starts anyway.
- Safari does not play the videos in place. Chrome and Firefox do.
- A video given both `width` and `height` at another aspect ratio is cropped to
  that box, like its preview.
- The formats are the ones the browser plays: `.mp4` (H.264) and `.webm`. A
  file whose extension does not name a video type raises when the HTML is
  written.

The defaults suit a clip that plays on its own, with sound and controls. Before
finishing a deck with videos, ask the user whether they suit each video or what
to change. Two intents cover most videos: a clip that loops by itself like a GIF
(`autoplay=True, loop=True, muted=True, controls=False`), and a video the
presenter starts when they want (`autoplay=False, loop=False, controls=True`).
When the videos are large, ask too whether they go inside the HTML file or
beside it (`embed=False`). Along these lines:

> Each video starts with its slide, loops, plays with sound and shows the
> player controls. Should any of them loop silently on its own like a GIF, or
> wait for you to start it?

Wait for the answer before building the final HTML.

### A deck end to end

One file carrying the pieces above: a cover directive, a subtitle, reveal steps,
a grid holding a figure, an anchored region and a captioned equation. It builds
without a warning.

```markdown
---
templates: [flow]
config:
  text.fontsize: 11
colors:
  accent: "#B5557A"
---

#>
> cover: True
> title: Mixing in a stratified layer
> subtitle: Direct numerical simulation of the transition
> author: Name Surname
> date: March 2026

# What the runs measure

## Two regimes, one control parameter

- Above Ri = 0.25 the buoyancy flux saturates.

> pause

- Below it the layer overturns within one eddy turnover.

> pause
> vspace : 0.5

The transition is what the next slide isolates. [[color="accent"]]

# The spectrum

> grid : [["text", "fig"]], hgap=0.6, width_ratios=[1, 1.2]
> region : "text"

- Energy peaks at the forcing scale and decays steadily below it.
- The slope holds in both runs.

> region : "fig", anchor="center"
> add image : "figures/spectrum.png", width="100%"

# The balance

> region : "content", anchor="center"

$$
(dif E) / (dif t) = P - epsilon - B
$$

> vspace : 0.6

Production feeds the range, dissipation and buoyancy drain it. [[align="center", color="dark_gray", fontsize=9]]
```

## 10. Changing the look

Read this section when the deck's look is what the task is about. A deck that
takes the template it names as it comes needs nothing from here.

Three levels, in order.

**1. Front matter, for anything that is already a config key or a palette
color.** This is the answer for font sizes, slide size, footer visibility, bullet
symbols, code style, and re-tinting any color:

```yaml
---
templates: [<name>]
config:
  text.fontsize: 10
  math.fontsize: 10
  footer.show: false
colors:
  red: "#A8483F"
  accent: "#5B3A86"
---
```

An undefined key raises, and the message lists the defined keys of its
namespace, or every defined key when that namespace has none. A template defines keys in its own namespace (`<template>.<prop>`),
which the front matter sets like any other; a key under that namespace that the
template does not define raises too.

A title too tall for the `title` region is set smaller until the region's
stack fits, down to `title.fit_min_scale` (0.6) of its size; the subtitle and
any other line of the region keep their size. `title.fit: false` keeps every
title at `title.fontsize`.

### Fonts

Each typographic role carries its own family, and the `.font` keys of
`mate --info` are the roles: `text`, `title`, `subtitle`, `h3` to `h6`,
`cover.title`, `cover.subtitle`, `cover.author`, `math` and `code`. Changing the
deck's type is a front-matter block:

```yaml
config:
  text.font: Lato
  title.font: Playfair Display
  math.font: New Computer Modern Math
```

`math.font` sets every formula of the deck, inline and display, and takes a
math font: `Libertinus Math` by default, or `New Computer Modern Math`. A
`font=` span around a formula changes the text around it and leaves the formula
in `math.font`.

Every role also carries `<role>.fontweight`, which takes `"regular"`, `"bold"`
or a number (`700`): `text.fontweight` is the weight of the body text and
`code.fontweight` that of code blocks. A single word or line takes `font=` in a
span (section 5) and leaves the deck alone.

Inline code has three keys of its own, each `None` by default:
`code.inline.font` (Typst's monospace font at `None`), `code.inline.color` (the
color of the text around it at `None`) and `code.inline.bg_color`, which sets
the span on a filled box with rounded corners. A text takes the two colors the
keys name when it is built; the font is the one the key holds when the deck is
compiled.

```yaml
config:
  code.inline.font: DejaVu Sans Mono
  code.inline.color: red
  code.inline.bg_color: lightest_gray
```

The FONTS block of `mate --info` is the whole set of families that resolve, and
naming one outside it raises at build time with the set listed. `font_paths`
adds directories of font files (`.ttf`, `.otf`) to that set, expanding a leading
`~` and otherwise relative to the Markdown file:

```yaml
font_paths: [~/.local/share/fonts, ./assets/fonts]
```

A family draws the weights it has files for. Give it one static file per weight
(`Family-Regular.ttf`, `Family-Bold.ttf`, ...): a variable font file
(`Family[wght].ttf`, `Family-VariableFont_wght.ttf`) renders at its default
weight whatever weight is asked, and a weight with no file of its own comes out
as the nearest one the family has.

A font a template names is a config value like any other: the front matter
overrides it without touching the template.

**2. A different template**, when the user asks about aesthetics. `flow` is the
default; the other built-in templates are starting points to offer, not solutions
to a specific layout problem. Templates stack: `templates: [mine, base]` inherits from both, and the
earlier entry wins where the two define the same thing.

**3. A template file next to the deck**, for everything else: a background, a
cover design, a title treatment, a new command, a restyled code block, a new
region map. Write `my_template.py` beside the Markdown file and list it as
`templates: [my_template]`.

### Writing a template

```python
from __future__ import annotations

from mate import Group, PresentationTemplateBase, Rectangle, Text, VSpace, config


class PresentationTemplate(PresentationTemplateBase):
    def setup(self) -> None:
        """Declare colors and config knobs."""
        config.colors.set_multiple(
            {
                "my_template.paper": "#FAF8F2",
                "my_template.accent": "#1E7A4C",
            }
        )
        config.set_multiple(
            {
                "text.font": "Lato",
                "title.color": "my_template.accent",
                "footer.show": False,
            }
        )

    def setup_layout(self) -> None:
        """Adjust the regions built from the resolved configuration."""
        # Each value moves its border outward; a negative one moves it inward.
        self.layout.get("title").adjust_borders(bottom=-0.5)

    def background(self) -> Group:
        """Return the element drawn behind every slide."""
        W, H = config.slide_width, config.slide_height
        group = Group(anchor="top-left")
        group.add(Rectangle(W, H, fill_color="my_template.paper"))
        return group

    def add_title(self) -> Group:
        """Build the current slide's title: the title, a rule, the subtitle."""
        slide = self.current_slide
        region = self.layout.get("title")
        pieces = []
        if slide.title is not None:
            pieces.append(
                Text(
                    slide.title,
                    font=config.get("title.font"),
                    fontsize=config.get("title.fontsize"),
                    weight=config.get("title.fontweight"),
                    fill_color=config.get("title.color"),
                    max_width=region.width,
                )
            )
            pieces += [VSpace(0.25), Rectangle(1.0, 0.05, fill_color="my_template.accent")]
        if slide.subtitle is not None:
            pieces.append(
                Text(
                    slide.subtitle,
                    font=config.get("subtitle.font"),
                    fontsize=config.get("subtitle.fontsize"),
                    fill_color=config.get("subtitle.color"),
                    max_width=region.width,
                )
            )
        members = Group()
        for piece in pieces:
            region.add(piece)  # the region stacks them when the slide ends
            members.add(piece)
        slide.add(members)
        return members
```

Rules that come from the machinery:

- The class is named `PresentationTemplate` and subclasses
  `PresentationTemplateBase`. It defines no `__init__` and calls no `super()`
  for the hooks; construction runs `setup()`, then the front matter, then
  `build_layout()`, then `setup_layout()`.
- Config and colors go in `setup()`. The front matter is applied after it:
  deck values win over template values.
- A template's own colors and config keys are namespaced with the template's
  name (`my_template.accent`), which lets a deck re-tint them and keeps stacked
  templates from colliding. The template name cannot collide with a core config
  namespace.
- A config key exists once `setup()` sets it: `config.set_multiple({"my_template.rule_width": 0.05})`
  defines the key with its default, the front matter overrides it, and
  `config.get("my_template.rule_width")` reads it. `config.get` takes the key
  alone and raises on one that nothing defines, as does a front matter naming
  it.
- Config values that are colors take palette names, not hex. Hex literals belong
  in the palette declaration.
- A template overrides only what it exists to change. The rest is inherited: do
  not copy a sibling template's whole config dict.
- A hook that also wants the base behaviour calls `super()` explicitly
  (`on_directive` typically does).
- The directive properties `on_directive` reads are declared in a class
  attribute, `directive_properties = {"section": "the running section"}`, one
  line of description each. `mate --info` lists them, and a deck naming a
  property no template declares raises before `on_directive` runs.
- The methods a `> command` line calls are declared the same way, in
  `commands = {"dark_slide": "give this slide the dark backdrop"}`: the method
  name and one line of description. A deck line naming an undeclared method
  raises. Hooks and helpers stay undeclared, and a `python mate` fence calls any
  method through `self`.
- The `h3` to `h6` roles carry their own `.font`, `.fontsize` and `.color` and
  do not follow `text.*` or `title.*`: a template that changes the deck's type
  sets them too, or an in-body heading comes out in the base family.

Hooks worth knowing, all optional:

| hook | purpose |
|---|---|
| `setup` | colors, config keys, bullet symbols (`self.bullet_symbols["name"] = builder`) |
| `build_layout` | replace the region map |
| `setup_layout` | adjust or extend the regions built by `build_layout` |
| `on_slide_start` | runs when a slide opens, before its title and content: reset the state that lasts one slide, give the regions the geometry this slide is laid out in |
| `background` | the element drawn behind every slide (branch on `self.current_slide.is_cover`, or on state the template records for a slide kind of its own). It is built when the slide closes. A backdrop that is the same on every slide of a kind is built once and returned again: a `functools.cache`d method keyed by the slide kind, as in `flow` |
| `on_slide_arranged` | runs when a slide closes, once every region is arranged: read where the content landed and add what depends on it |
| `add_title` | the title design (an eyebrow line, uppercase, tracking) |
| `add_cover` | the cover design, from `title` and the directive properties, each a text or a list of texts |
| `add_footer` | builds and returns the footer group; the slide places it on its first step at `end_slide`. `footer.show` draws it, `footer.show_total` appends `/<total>`, and the `footer.font`, `.fontsize`, `.fontweight` and `.color` keys style the page number |
| `on_directive` | act on `#>` properties: a running section, a theme switch, a section cover |
| `add_code` | build a `Code` subclass instead of the default block |
| `add_table` | build a `Table` subclass instead of the default table |

`setup`, `setup_layout`, `on_slide_start` and `on_slide_arranged` run in every
template of the stack, the earliest-listed one last; the others are ordinary
methods, where the earliest-listed definition is the one that runs.

A new command is a method named in the template's `commands`:

```python
    commands = {
        "full_center_layout": "make the full-slide region active, centered",
    }

    def full_center_layout(self) -> None:
        """Make the full-slide region active, centered."""
        self.layout.set_active("full_with_margins").set_anchor("center")
```

```markdown
> full center layout
```

A command that adds content resolves its region, sizes against it, and adds
the element to the slide and to the region's stack. Each command of the
template has its entry in `commands`:

```python
    def callout(self, text: str, region: str = "active") -> Group:
        """Add a sentence in an accent-tinted box spanning the region."""
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        label = Text(text, max_width=width - 0.6, fill_color="my_template.ink")
        box = Rectangle(width, label.get_height() + 0.6, corner_radius=0.15,
                        fill_color="my_template.tint")
        members = Group([box, label])
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members
```

`resolve_region` honours the `"active"` default and the fence a call sits in.
`self.current_slide.add` is what renders the element and `target_region.add`
what stacks it; a floating element skips the second. `indent` is the ambient
content indent, the text column of a list item: an element carrying it lands
where a paragraph in the same spot lands.

A method named `add_<name>(self, blocks, args)` becomes a new fenced block,
reached as ```` ```markdown <name> : args ````; spaces in the fence name become
underscores, as in a command, and a name with no method raises. `args` is the
fence's verbatim property text and `blocks` its parsed body:

```python
from mate.core.authoring import eval_props
from mate.parser import BulletList, Paragraph, inlines_to_markdown


class PresentationTemplate(PresentationTemplateBase):
    def add_note(self, blocks: list, args: str) -> None:
        """Render a ``markdown note`` body as an aside in the note style."""
        props = {"color": "my_template.accent", **eval_props(args)}
        for block in blocks:
            match block:
                case Paragraph(inlines):
                    el = self.add_text(inlines_to_markdown(inlines))
                    for name, value in props.items():
                        el.apply_prop(name, value)
                case BulletList():
                    self.add_bullet_list(block)
                case _:
                    self.dispatch_block(block)
```

Two vocabularies meet here. A fence's properties are markup names, the ones from
the span table, and `apply_prop(name, value)` is what applies one to an element.
The content methods forward their keyword arguments to a constructor instead,
where the same colour is `fill_color`.

The block types come from `mate.parser`: `Paragraph.inlines`, `BulletList.items`,
`ListItem.blocks`, `MathBlock`, `MethodCall`, plus `inlines_to_markdown` to turn
inlines back into the Markdown a content method takes. `CodeBlock(language,
options, source)` and the other fence types live in `mate.parser.ir`.
`self.dispatch_block(block)` renders any block the way the deck itself would,
which is the fallback for everything the fence does not treat specially.

A directive property the template acts on is declared on the class and read in
`on_directive`, which owns the slides it makes:

```python
    directive_properties = {"section": "open a section cover and set the running section"}

    def on_directive(self, directive) -> None:
        """Open a section cover on ``section:``, then run the base handling."""
        section = directive.get("section")
        if section is not None:
            self._section = section          # state initialised in setup()
            self.new_slide(counted=False)
            self.current_slide.add(Text(section, fontsize=24))
            self.end_slide()
        super().on_directive(directive)
```

`new_slide(counted=False)` and `end_slide()` are the pair that builds a slide
from a hook. `counted=False` keeps the slide off the slide counter, which
`write()` checks against the deck's `#` headings at the end of the build; a
hook slide left counted fails that check. `is_cover=True` marks the slide as a
cover, which `background()` reads, and a cover is uncounted on its own. From
the deck, `> adjust slide count : -1` moves the counter the way a slide
duplicated by hand needs: the copy takes the number of the original and the
total follows, with no reveal machinery involved. The `super()` call keeps the base behaviour, which handles
`cover: True` and ignores every property no template reads.

What `on_directive` records on `self` holds until another directive changes it:
a running section stays for every later slide. State that lasts one slide is
reset in `on_slide_start`, which runs for every slide, a cover and a slide the
template builds itself included.

Two hooks frame each slide, and `background()` runs between them, when the
slide closes:

```python
    def on_slide_start(self) -> None:
        """Open every slide on the light backdrop."""
        self._dark = False

    def dark_slide(self) -> None:
        """Give this slide the dark backdrop."""
        self._dark = True

    def background(self) -> Rectangle:
        """Return the backdrop the slide's commands chose."""
        color = "my_template.ink" if self._dark else "my_template.paper"
        return Rectangle(config.slide_width, config.slide_height, fill_color=color)

    def on_slide_arranged(self) -> None:
        """Draw a rule under the title block, wherever it ends."""
        region = self.layout.get("title")
        if not region.elements:
            return
        _, y, _, height = region.elements[-1].get_bbox()
        self.current_slide.add(
            Rectangle(
                1.0,
                config.get("my_template.rule_width"),
                fill_color="my_template.accent",
                pos=(region.left.x, y - height / 2 - 0.2),
                anchor="top-left",
            )
        )
```

```markdown
# A slide on the dark backdrop

> dark slide
```

- `on_slide_start` runs once the slide is open and numbered, with the active
  region and the region anchors back to their defaults, before the title and
  any content. It is where a region gets the geometry of this slide.
- `background()` is called when the slide closes, with everything the slide's
  commands set in place: `> dark slide` anywhere in the slide chooses its
  backdrop. A command that changes a region's size, or a config value text and
  colors are built from, comes before the content it is meant for: a paragraph
  reads its wrap width and its config when it is added. Such a command opens
  with `self.check_first_line("dark slide")`, which raises when the slide
  already holds anything besides its title. The title is built before the
  slide's first line runs: a command that changes what the title is built from
  (the width of the `title` region, a color, a font size) ends with
  `self.rebuild_title()`, which removes the title and runs `add_title` again.
- `on_slide_arranged` runs after the regions are arranged, where `get_bbox()`
  returns final positions. An element added from it carries its own `pos`, is
  stacked by no region, and shows on every page of the slide, like the footer.
  `region.elements` lists what a region stacked on this slide.

A cover or section title of any length keeps to its band with
`fit_text_height(texts, height)`. It sets the texts smaller by one common scale
until their heights add up to `height` cm or less, down to
`title.fit_min_scale` (or a `min_scale=` of the call), and returns the scale.
Give each text its `max_width` first, call it, then place the texts:

```python
    def add_cover(self, title: str, **props: str | list[str]) -> Group:
        """Build the cover: the title in a band 3 cm tall, the authors under it."""
        region = self.layout.get("full_with_margins")
        title_el = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=config.get("cover.title.fontsize"),
            weight=config.get("cover.title.fontweight"),
            max_width=region.width,
            pos=(region.left.x, 0),
            anchor="bottom-left",
        )
        self.fit_text_height([title_el], 3.0)
        members = Group([title_el])
        authors = props.get("author", [])
        authors = [authors] if isinstance(authors, str) else authors
        if authors:
            members.add(
                Text(", ".join(authors), pos=(region.left.x, -0.5), anchor="top-left")
            )
        self.current_slide.add(members)
        return members
```

A cover property arrives as a text, or as a list of texts when the deck wrote a
list (`author: ["Ana Pérez", "Luis Gómez"]`): `add_cover` handles both.
`self.cover_logos(logos, frame)` returns the `logos:` images set in a row inside
a `Region`, ready to add. The titles of the slides go through the same fit on
their own, against the `title` region (`title.fit`). The fit shrinks the title
alone, and the other elements of the region keep their size. The title is
`slide.title_text`, or the first `Text` the `title` region stacks when
`add_title` set none: an `add_title` that stacks a text above the title (a
section line) sets `slide.title_text = title`.

Helpers a template's own content methods build on:

| helper | what it gives |
|---|---|
| `self.resolve_region(name)`, `self.content_indent` | the region a call lands in and the ambient indent, as in `callout` above |
| `self.resolve_picture_extents(width, height, region, natural_picture)` | the cm width and height of a picture from the `width` / `height` a command received (cm or `"<n>%"`); `natural_picture` builds the picture at its natural size and is called when neither is given |
| `self.resolve_picture_extent(value, extent)` | one such value in cm, a `"<n>%"` string read against `extent` |
| `check_placement_options("add card", floating, options)` | raises when `pos` or `anchor` is among `options` and `floating` is off; imported from `mate.core.template` |
| `self.check_first_line("dark slide")` | raises when the slide holds anything besides its title: the opening of a command that goes on the slide's first line |
| `self.rebuild_title()` | removes the slide's title and runs `add_title` again, for a first-line command that changes what the title is built from |
| `self.list_level`, `self.bullet_for_level(level)` | the nesting level of the list being rendered (0 outside a list) and the `list.bullet.symbols` entry of a level |
| `self.make_bullet(symbol, color)` | the bullet element, unplaced, and its width in cm |
| `self.add_list_item(item, symbol=None, spacing=None)` | one parsed `ListItem` rendered as the deck renders it, with another symbol or gap |
| `self.cap_height()` | the height in cm of a capital in the body font, which is the height of one line of body text |
| `mono_metrics(font, fontsize, fontweight)` | the advance width and cap height in cm of one character of a monospace font; imported from `mate.elements.code` |

To restyle code blocks, subclass `Code`, replace `build()`, and override
`add_code` to instantiate it. `build()` owns the whole geometry and returns every
element the block draws, in a frame whose origin is the block's top-left corner,
which makes copying it the way to start: take the whole method from
`elements/code.py`, or from a built-in template that already subclasses `Code`,
paste it into the deck's template and edit the copy. A line of code is a
`Text(None, ...)` that takes the styled runs of the line as its children:
`text_line.take_children(leaves)`.

```python
    def add_code(self, source, language="", options="", region="active", **code_kwargs):
        target_region, kwargs = self.resolve_code_options(
            options, region, code_kwargs, MyCode
        )
        el = MyCode(source, language=language, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el
```

Passing the subclass to `resolve_code_options` makes its own constructor
parameters valid fence options.

Tables are restyled from the `table.*` keys first: rules, colors, fills,
padding and type are all config values a `setup()` sets.

```python
        config.set_multiple(
            {
                "table.rules": "rows",
                "table.rule_color": "my_template.accent",
                "table.header_color": "my_template.accent",
                "table.stripe_color": "my_template.paper",
                "table.padding_y": 0.25,
            }
        )
```

A look the keys do not reach is a `Table` subclass. `build()` returns every
element the table draws and is made of three methods, each returning a list:
`build_fills()`, `build_rules()` and `build_cells()`. Override the one that
changes. They work in a frame whose origin is the table's top-left corner, from
what the table has already sized: `self.column_edges` (the x of every column
boundary, from 0 to the table's width), `self.row_edges` (the y of every row
boundary, from 0 down to minus its height), `self.cells` (the cell texts row by
row, `None` for an empty cell) and the resolved options (`self.rule_color`,
`self.header`, ...).

```python
class MyTable(Table):
    def build_rules(self) -> list:
        """Draw one accent rule under the header row."""
        y = self.row_edges[1]
        return [
            Line(
                (0, y),
                (self.column_edges[-1], y),
                stroke_color="my_template.accent",
                stroke_width=config.get("my_template.rule_width"),
            )
        ]
```

```python
    def add_table(self, rows, options="", region="active", **table_kwargs):
        target_region, kwargs = self.resolve_table_options(
            options, region, table_kwargs, MyTable
        )
        el = MyTable(rows, **kwargs)
        el.indent = self.content_indent
        self.current_slide.add(el)
        target_region.add(el)
        return el
```

A piece that arrives with its row on a `||` reveal is appended to that row's
segment, `self.reveal_segments[self.row_segments[row]].append(piece)`; a piece
left out of the segments shows from the first step. The methods in
`elements/table.py` are the ones to copy from.

### A template for this deck

A deck on `flow` opens with the values that change its look, commented out, set
to values that differ from the current ones (`mate --info deck.md`):

```yaml
---
templates: [flow]
config:
  # uncomment a line to change it; all options: mate --info deck.md
  # title.color: red        # a palette name (purple, red, ...) or a hex
  # title.font: Lato
  # text.font: Libertinus Serif
  # text.fontsize: 11
  # footer.show: true       # true shows page numbers
---
```

Commented out, they leave the look to the template; a line the user uncomments
overrides it. `h3.color` to `h6.color` join them when the deck has `###`
headings. When the first version is done (it builds clean and every page has
been looked at), point the user at them and offer a template, along these lines:

> The front matter lists, commented out, the values that change the look: the
> title color, the fonts and the text size. Uncomment one, edit it and rebuild;
> `mate --info deck.md` lists every other option. If you'd rather, I can make a
> template themed on the talk, with its own colors and background.

Nothing changes without a yes.

**The first pass is small:** colors and background. Write `custom_template.py`
next to the deck, stacked on top of `flow`
(`templates: [custom_template, flow]`). `flow` paints with these palette names:

| Name | What it colors |
|---|---|
| `flow.backdrop` | the cover's fill, the bar down the left edge of every other slide, the section eyebrow above a title |
| `flow.cover_title` | the cover's title |
| `flow.cover_accent` | the cover's subtitle and the rule under its title |
| `flow.cover_author` | the cover's author and date |
| `flow.streamline` | the wavy lines of the background |
| `flow.streamline_dot` | the dots on those lines |

Its `setup()` in `templates/flow.py` holds the hex of each and of the grays and
accents. Re-set those names in the new template's `setup()`, take the palette from the deck's subject,
and keep the contrast of `flow`. Shift the grays toward the new hue; an accent
(`red`, `blue`, ...) keeps its hue, and the deck's spans keep reading right.
The page under the background is white: a tinted page is a full-slide
`Rectangle` in a `background()` that adds `super().background()` after it. A rule
or a tag of the title goes into the stack of an `add_title()` that builds every
piece, as the one under "Writing a template" does; the pieces have no position
until the slide ends. `flow` puts the running section above the title, as an
eyebrow: `on_directive` receives it as `directive.get("section")`. The
front matter wins over any template: comment out every line in it that the
template takes over. Build, render with `--png` and look at the pages, the
cover first.

**Then offer the bigger changes.** Tell the user the template can go much
further (the title and cover designs, fonts, page numbers, anything on the
slides) and name the changes that apply to what this deck contains: the code
style only when it has code blocks, the math font only when it has math, the
section treatment only when it has `section:` directives. Wait for the answer
before touching the template again.

## 11. Traps

Failure modes verified against the current code, split by what the build does.

### Silent: the build exits clean and the deck is wrong

These are the ones to check by reading the file and the rendered pages.

- **A fence inside a fence needs more backticks than the one it sits in.** A
  three-backtick block holding another three-backtick block ends at the inner
  one, and everything after it, slides included, is swallowed as its content
  without a word. The build succeeds with the slides simply gone. Use four
  backticks outside, and count the slides in the build log.
- **`$$ ... $$` written inside a paragraph line is not display math**: it comes
  out as inline math flanked by literal `$`. The delimiters take their own lines.
- **A `||` inside an emphasis pair breaks it.** `**bold with || a marker**`
  renders its asterisks literally. Keep the marker outside the emphasis.
- **Math is Typst.** `\frac{a}{b}` is not a fraction, and a bare `/` inside math
  builds one where a literal slash was meant (`\/`).
- **A bracket pair inside a code fence becomes a span** when the second bracket
  parses as keyword properties. Real code rarely does, but `[x][color="red"]`
  inside a fence is markup, not code.
- **A `code.theme` role outside the seven is ignored** (`keyword`, `string`,
  `comment`, `number`, `function`, `builtin`, `decorator`). It spells nothing
  on the page.
- **`> modify`, `> animate` and `> mask image` apply from the reveal step of the call
  onward**; placed before their `> pause`, they land a step early.
- **A long title wraps and is set smaller.** A title wraps at the width of the
  `title` region (14.6 cm by default, or what `title.max_width` sets), and when
  the title block is taller than that region (2 cm by default) the title
  shrinks until the block fits, the subtitle keeping its size, down
  to `title.fit_min_scale` of its size: the slide's title comes out smaller than
  its neighbours', and past that floor it runs into the content, which does not
  move out of the way. Shorten the title or move the second half to `##`.
- **A `$` in body text opens math.** Two of them in one paragraph
  (`from $5 to $10`) set what lies between as a formula, or stop the build with
  a Typst error when it is not one. A dollar sign is written `\$`.
- **A table row without its leading `|` is not a row.** A table is a run of
  lines that each open with `|`: a header written `A | B` gives a paragraph of
  pipes, and a body row missing its first pipe ends the table and becomes a
  paragraph under it.
- **A variable font ignores weights.** A family loaded from one variable file
  draws every `weight=` and `.fontweight` at the file's default weight. Bold
  text coming out regular is a family that needs a static file for that weight
  (section 10, "Fonts").
- **Blank lines between list items change nothing.** Items stack with the
  region's gap; `> vspace` is what opens space.
- **A hex string works anywhere a color does**, and putting one in slide content
  defeats re-tinting from the front matter. The palette is the deck's.

### Loud: the build raises and names the construct

- **A paragraph on the line right below a blockquote is swallowed by it**, and
  mate tries to run it as a command. Leave a blank line after a command block
  before a paragraph. Lists, fences, math blocks and headings interrupt the
  blockquote on their own and need no blank line.
- **A `#>` directive property no loaded template declares raises**, listing
  the declared ones. The DIRECTIVES block of `mate --info` is that list.
- **A `> command` no loaded template declares raises**, listing the declared
  ones. The COMMANDS block of `mate --info` is that list.
- **An empty table cell written `||` raises.** `||` is the reveal marker, in a
  table too: the cells on either side of it read as one, and the error counts
  the cells of that row against the header's. Write the empty cell `| |`.
- **`> alt` outside a `markdown alternate` body raises.**
- **`> modify` or `> animate` on an element already replaced raises.** After a
  `markdown overwrite` or once the next `> alt` variant shows, edit what
  replaced it.
- **`pos` or `anchor` without `floating=True` raises.**
- **Ids are cleared at every new slide.** Reusing a key on the next slide is
  fine; targeting an element on a previous slide raises.
- **A deck that does not open with a `#` heading or a directive raises.**
- **A font family that does not resolve raises at build time.** List the families
  before naming one.
- **A `templates:` entry that is neither a built-in nor a sibling `.py` raises**,
  listing the built-in names. So does an anchor outside the nine.
- **`color` is a markup property, not a constructor argument.**
  `Rectangle(3, 1, color="red")` raises; constructors take `fill_color` and
  `stroke_color`. `color=` belongs in a span, a fence option or `> modify`.
  The same holds for `rotate`, `shift` and `scale`, and the error from a
  `> add` or `> add text` line says so.
- **A `Group` takes no `pos`.** A group's position is the union of its children's
  boxes. `Group(children=[...], pos=(5, 3))` raises; build it and place it with
  `move_to((5, 3))`.
- **Image, video and figure paths resolve against the working directory**, not
  against the Markdown file. Run `mate` from the deck's own directory.
- **A video with no `preview=` raises when `ffmpeg` is not installed**, naming
  the file. Install ffmpeg or pass `preview=`.
- **A video file whose extension names no video type raises in `--html`**. The
  PDF and PNG builds draw its preview and pass.

## 12. Before you finish

- The PDF was built after the last edit: `mate deck.md`, without `--png`,
  exits clean. On a deck with videos, so does `mate deck.md --html`.
- The build log names every slide the file carries. A missing one is a fence
  swallowing the rest of the deck.
- No `> draw layout` left in the file.
- The pages were rendered with `--png` and every one of them was looked at:
  nothing runs past its region or off the slide, and no paragraph ends in a
  line of a word or two or a lone formula. Check the figure slides first,
  an oversized image is the usual cause and it takes the caption with it.
- The images rendered with `--png` are deleted, unless the user asked for
  them.
- Every `$$` delimiter sits on a line of its own, no `||` sits inside an
  emphasis pair, and every dollar sign meant as one is written `\$`.
- Every table row opens with `|`, and an empty cell is `| |`.
- Colors are palette names; hex values live in the front matter or in the
  template's palette.
- The build was run once with `--warn` and what it reported was read.
- The reveal steps make sense read in order.
- On a first version of a deck on `flow`, the front matter carries the values
  that change the look, commented out, and the template offer of section 10
  ("A template for this deck") was made.
- On a deck with videos, the user was asked how each one plays (section 9,
  "Videos").
- Every image, video and figure path resolves from the directory the build runs in.
