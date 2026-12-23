# mate documentation

`mate` builds a PDF presentation from a Markdown file:

```bash
mate slides.md
```

This creates `slides.pdf` in the same folder. The other outputs and flags are under [Command line](#command-line).

## Contents

- [Markdown elements](#markdown-elements)
- [Front matter](#front-matter)
- [Styling text](#styling-text)
- [Math](#math)
- [Code blocks](#code-blocks)
- [Tables](#tables)
- [Commands](#commands)
- [Vertical space](#vertical-space)
- [Images](#images)
- [Videos](#videos)
- [Figures](#figures)
- [Layout and regions](#layout-and-regions)
- [Revealing content](#revealing-content)
- [Animations](#animations)
- [Fragments, overwrites and alternates](#fragments-overwrites-and-alternates)
- [Directives and covers](#directives-and-covers)
- [Configuration](#configuration)
- [Colors](#colors)
- [Templates](#templates)
- [Python and shapes](#python-and-shapes)
- [Command line](#command-line)
- [HTML output](#html-output)
- [As a library](#as-a-library)

## Markdown elements

Slides are plain Markdown. A `#` heading opens a new slide and is its title; everything below it is slide content, rendered in source order.

| element | syntax |
|---|---|
| new slide with title | `# Title` |
| subtitle | `## Subtitle`, placed right after the title |
| bold | `**bold**` |
| italic | `*italic*` or `_italic_` |
| code | `` `code` `` |
| math | `$x^2$` (see [Math](#math)) |
| bullet list | `- item` |
| numbered list | `1. item` |
| heading inside a slide | `### Heading`, down to `######` |
| code block | a fence of three backticks (see [Code blocks](#code-blocks)) |
| table | `\| a \| b \|` rows (see [Tables](#tables)) |

A full slide looks like this:

```markdown
# The title of a new slide
## An optional subtitle

Regular paragraphs. **Bold**, _italic_ and `code` work as usual.

- Bullet lists too,
- with nested and multi-paragraph items.
```

Nesting, multi-paragraph items, hard line breaks and the rest follow standard Markdown syntax.

Headings from `###` to `######` go inside the slide, and each level has its own style. Numbered lists take their numbers as markers, at the body size.

In running text `---` prints an em dash, `--` an en dash, and straight quotes turn curly. A `$` opens math; a literal one is written `\$`.

## Front matter

An optional YAML block opens the file and configures the presentation:

```markdown
---
templates: [flow]
fonts: [Spectral]
config:
  title.font: Spectral
  title.fontsize: 21
colors:
  red: "#C95E61"
font_paths: [../my_fonts]
---
```

- `templates` lists the templates the presentation uses. Each entry is the name of a built-in template or of a `.py` file next to the presentation (see [Templates](#templates)). `mate --info` prints the built-in ones with a description of each. A presentation that names none is a plain page in a serif font.
- `config` overrides configuration keys (see [Configuration](#configuration)).
- `colors` redefines or adds palette colors by name; values are quoted hex strings (see [Colors](#colors)).
- `fonts` loads font families that come with `mate`, listed under FONTS in `mate --info`. A template loads the ones it uses by itself.
- `font_paths` adds directories with your own fonts, relative to the presentation (`~` expands). A family needs one static file per weight: a variable font renders at its default weight whatever weight is asked.

Front matter values win over template values.

## Styling text

`mate` repurposes Markdown's link syntax for styling: a stretch of text wrapped in `[...]` takes properties in a second bracket pair. Properties use Python keyword syntax, so strings are quoted and tuples go in parentheses:

```markdown
Words can be styled in place: [this is red][color="red"], and
[this is translucent and smaller][opacity=0.4, fontsize=7].
```

`shift` displaces a span from where it would normally sit, without touching the rest of the line:

```markdown
The star [*][shift=(0, 0.12), color="yellow"] floats above the baseline.
```

`rotate` spins a span in place, in degrees counterclockwise:

```markdown
Flip a digit with [6][rotate=180], or tilt a [label][rotate=15].
```

`scale` resizes a span in place, as a factor of its drawn size:

```markdown
Fine print [at half size][scale=0.5] next to an enlarged [term][scale=1.3].
```

A `[[...]]` anywhere in a block applies its properties to the whole block:

```markdown
This entire paragraph is gray and small. [[color="gray", fontsize=9]]
```

The most common properties:

| property | example | notes |
|---|---|---|
| `color` | `color="red"` | palette name or hex string |
| `opacity` | `opacity=0.4` | 0 to 1 |
| `fontsize` | `fontsize=8` | points |
| `font` | `font="Young Serif"` | a loaded font family (see [Front matter](#front-matter)) |
| `weight` | `weight="bold"` | weight name or an integer 100 to 900 |
| `style` | `style="italic"` | `"normal"`, `"italic"` or `"oblique"` |
| `underline` | `underline=True` | a line under the words, in their color |
| `strike` | `strike=True` | a line through the words, in their color |
| `case` | `case="upper"` | `"upper"` or `"lower"` |
| `letter_spacing` | `letter_spacing=0.2` | extra tracking, in em |
| `stretch` | `stretch=75` | glyph width in percent, 50 to 200; it changes the face only in a family that ships several widths |
| `shift` | `shift=(0.1, 0.3)` | displace by `(dx, dy)` cm |
| `rotate` | `rotate=15` | spin in place, degrees counterclockwise |
| `scale` | `scale=1.5` | resize in place, times the drawn size |
| `id` | `id="key"` | tag the span for later targeting |

These act on a whole block, written in `[[...]]`:

| property | example | notes |
|---|---|---|
| `align` | `align="center"` | place the block in its region |
| `text_align` | `text_align="center"` | align the wrapped lines inside the block |
| `max_width` | `max_width=8` | widest line, in cm |
| `line_gap` | `line_gap=0.4` | space between the wrapped lines, in cm |
| `z_order` | `z_order=1` | draw order (see [Draw order](#draw-order)) |

An `id` tags the span: every element carrying the same id can be addressed later by commands like `> modify` (see [Revealing content](#revealing-content)).

Spans nest, and they also work inside math:

```markdown
$$ x(t) = [A e^(-gamma t)][id="envelope", color="red"] [cos(omega_0 t + phi)][opacity=0.4] $$
```

The span becomes a piece of the equation: it takes any of the text styling properties, `shift`, `rotate` and `scale` move, turn and resize it in place within the equation, and its `id` can be targeted by `> modify` later (see [Revealing content](#revealing-content)).

## Math

`$...$` holds inline math, and `$$...$$` display math, which takes a block of its own:

```markdown
The inline form $x^2 + y^2 = r^2$ sits in the running text.

$$
integral_0^oo e^(-x^2) dif x = sqrt(pi) / 2
$$
```

Equations are written in [Typst math syntax](https://typst.app/docs/reference/math/). Support for LaTeX input via MiTex is planned.

A name in math is a symbol or a function, and words go in quotes: `T_"hot"`. A transpose is `x^tack.b`.

Display math is centered by default (`math.align`). An equation is a block like any other, and a `[[...]]` property re-aligns it within the region:

```markdown
$$
x(t) = x_0 e^(-t / tau) [[align="left"]]
$$
```

Macros go in the `typst.preamble` configuration key:

```yaml
config:
  typst.preamble: |
    #let vb(x) = math.bold(math.upright(x))
```

Styling spans and `||` reveal markers work inside an equation too; see [Styling text](#styling-text) and [Revealing content](#revealing-content).

## Code blocks

A fenced code block renders its source in monospace over a background box, highlighted by language:

````markdown
```python
def f(x):
    return x**2
```
````

The language is a [Pygments](https://pygments.org) lexer name (`python`, `c`, `bash`, `rust`, ...); a fence without one renders plain text. Options follow the language after a `:`

````markdown
```python : numbers=True, numbers_start=25, bg_color="lighter_gray"
def f(x):
    return x**2
```
````

| option | example | notes |
|---|---|---|
| `title` | `title="solver.py"` | name shown in a header bar above the code |
| `numbers` | `numbers=True` | line numbers in a gutter |
| `numbers_start` | `numbers_start=25` | number of the first line |
| `numbers_color` | `numbers_color="gray"` | line number color |
| `bg_color` | `bg_color="gray"` | background color |
| `header_bg_color` | `header_bg_color="gray"` | header bar color |
| `title_color` | `title_color="black"` | title color |
| `font`, `color` | `color="black"` | monospace family and base color |
| `fontsize` | `fontsize=9` | points |
| `fontweight` | `fontweight="bold"` | weight name or an integer 100 to 900 |
| `line_height` | `line_height=1.4` | line step, in multiples of the font size |
| `padding` | `padding=0.5` | cm between the code and the box edges |
| `corner_radius` | `corner_radius=0.2` | corner rounding of the box, in cm |
| `width` | `width=8` | box width in cm; the region's width by default |
| `words` | `words={"x": {"color": "red"}}` | style specific words, see below |
| `theme` | `theme={"keyword": {"color": "red"}}` | restyle the syntax roles, see below |
| `region` | `region="right"` | target region, instead of the active one |
| `align`, `id`, `z_order` | `id="solver"` | as on any block |

A `title` opens a header bar above the code, for the file the source comes from:

````markdown
```python : title="solver.py"
def f(x):
    return x**2
```
````

A template can restyle the block as a whole, header included, and add options of its own (see [Templates](#templates)).

Styling spans and `||` reveal markers work inside a fence like everywhere else (see [Styling text](#styling-text) and [Revealing content](#revealing-content)):

````markdown
```python
def f(x):
    return x**2

||print(f([x][color="red", id="arg"]))
```
````

Everything else is verbatim: Markdown markup does not apply, spacing is preserved exactly, and a bracket pair is a span only when its second bracket reads as properties, so real code like `a[i][j]` stays code. `\||` writes a literal `||`; languages where `||` is an operator need the escape.

`words` styles every whole-word occurrence on top of the language highlighting; each value is a dict of span properties (see [Styling text](#styling-text)):

````markdown
```python : words={"x": {"color": "red", "weight": "bold"}}
def f(x):
    return x**2
```
````

The highlighting itself is a theme: a mapping from each syntax role (`keyword`, `string`, `comment`, `number`, `function`, `builtin`, `decorator`) to the properties of its tokens, span properties again. The `code.theme` configuration key holds the theme of the whole presentation, and the `theme` option updates it for one fence, role by role: an entry replaces that role's properties, and roles left out stay as they are.

````markdown
```python : theme={"keyword": {"color": "red"}}
def f(x):
    return x**2  # the other roles keep the theme
```
````

Set from the front matter, `code.theme` is the whole mapping: a role it leaves out is not styled.

The other `code.*` keys set the font, colors and geometry (see [Configuration](#configuration)).

Inline code (a backtick span in running text) has keys of its own: `code.inline.font`, `code.inline.color` and `code.inline.bg_color`. With a background color the span is drawn on a small rounded box, which does not break across lines.

## Tables

A table is a Markdown pipe table: a header row, a delimiter row and the body rows, every line opening with `|`.

```markdown
| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |
| C | | 0.40 |
```

The delimiter row aligns each column: `:--` left, `:-:` center, `--:` right. A cell takes the same markup as a paragraph (bold, code, math, styling spans), and `\|` writes a literal pipe. Every row has as many cells as the header; an empty one is written with a space between its pipes, `| |`.

A column is as wide as its widest cell. A table wider than its region narrows its widest columns, and their cells wrap.

Options go on a `markdown table` fence around the same lines:

````markdown
```markdown table : rules="rows", width="100%", stripe_color="lightest_gray"
| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |
```
````

| option | example | notes |
|---|---|---|
| `width` | `width="80%"` | table width, in cm or as a percentage of the region |
| `max_width` | `max_width=9` | widest the table gets, in cm; the region's width by default |
| `widths` | `widths=[2, 1, 1]` | relative column widths; the table then spans `width`, or the region |
| `column_align` | `column_align="center"` | alignment of every column, or a list with one per column; it wins over the delimiter row |
| `vertical_align` | `vertical_align="center"` | `"top"`, `"center"` or `"bottom"`, for a cell shorter than its row |
| `rules` | `rules="grid"` | `"horizontal"` (above the table, under the header and below the table), `"rows"` (those and one between every two rows), `"grid"` or `"none"` |
| `rule_color` | `rule_color="gray"` | color of the rules |
| `outer_rule_width`, `inner_rule_width` | `inner_rule_width=0.02` | cm width of the rules around the table and inside it |
| `header` | `header=False` | whether the first row is styled as a header |
| `header_font`, `header_fontweight`, `header_color`, `header_bg_color` | `header_color="red"` | type and fill of the header |
| `header_case` | `header_case="upper"` | `"upper"` or `"lower"` |
| `bg_color`, `stripe_color` | `stripe_color="lightest_gray"` | fill of the whole table, and of every second body row |
| `corner_radius` | `corner_radius=0.15` | rounds the fills and the frame of a grid, in cm |
| `padding_x`, `padding_y` | `padding_y=0.25` | cm between the text of a cell and its edges |
| `font`, `fontweight`, `fontsize`, `color` | `fontsize=10` | type of the cells |
| `region`, `align`, `id`, `z_order` | `align="center"` | as on any block |

The options from `column_align` to `color` also exist as `table.*` configuration keys, which set them for the whole presentation.

A line holding only `||` between two rows opens a reveal step: the rows below it appear on the next page. A `||` inside a cell reveals the rest of that cell one step after its row:

```markdown
| Run | Ri | Regime |
|:--|--:|:--|
| A | 0.12 | overturning |
||
| B | 0.25 | marginal || (the transition) |
```

## Commands

A blockquote line calls a method of the presentation. The syntax is `> name : args`, or just `> name` for a call without arguments. Spaces in the name become underscores (`> add image` calls `add_image`) and the arguments are Python:

```markdown
> vspace : 0.5
> add image : "figure.png", width="50%"
> pause
```

Each line is one call, and one blockquote can carry several. `mate --info slides.md` lists the commands the presentation can use with a description of each, including the ones its templates add. Any other name stops the build with that list in the message. The `mate` API is in scope in the arguments; a call can take a whole element (see [Python and shapes](#python-and-shapes)).

The commands every presentation has:

| command | what it does |
|---|---|
| `> add : Circle(1)` | add an element (see [Python and shapes](#python-and-shapes)) |
| `> add text : "words"` | add a text with options that a paragraph does not take, like `region="right"` |
| `> add image`, `> add video` | see [Images](#images) and [Videos](#videos) |
| `> add mate figure` | see [Figures](#figures) |
| `> add table : [["Run", "Ri"], ["A", 0.12]]` | add a table from a list of rows (see [Tables](#tables)) |
| `> vspace` | see [Vertical space](#vertical-space) |
| `> grid`, `> region`, `> draw layout` | see [Layout and regions](#layout-and-regions) |
| `> pause`, `> modify`, `> reveal`, `> hide` | see [Revealing content](#revealing-content) |
| `> animate` | see [Animations](#animations) |
| `> mask image`, `> unmask image` | see [Masking](#masking) |
| `> adjust slide count : -1` | add a number to the slide counter; `-1` gives a slide the number of the one before it |

Commands follow Markdown's blockquote conventions; in particular, a paragraph starting on the line right below a blockquote is folded *into* the blockquote. This works:

```markdown
> vspace : 0.5
> pause

Content separated by a blank line renders normally.
```

This does not:

```markdown
> pause
This line has no blank line above it, so Markdown treats it as part of
the blockquote and mate tries to run it as a command.
```

Leaving a blank line after the commands avoids the problem.

## Vertical space

`> vspace` sets the vertical space at one point of a region's stack:

```markdown
The point above the gap.

> vspace : 0.7

The point below it, exactly 0.7 cm under the one above.
```

The spacer replaces the stack's usual gap, so the separation ends up at exactly 0.7 cm, and `> vspace : 0` puts two elements right against each other.

## Images

`> add image` places an image in the current region:

```markdown
> add image : "figure.png"
```

With no size the image scales as large as fits inside the region. Setting `width` or `height` alone keeps the file's aspect ratio; setting both forces the image into that box. Sizes are in cm, or a percentage of the region:

```markdown
> add image : "figure.png", width="50%"
> add image : "diagram.svg", height=4
```

The options of `add image`:

| option | example | notes |
|---|---|---|
| `width` | `width=5`, `width="50%"` | cm, or a percentage of the region width |
| `height` | `height=3`, `height="80%"` | cm, or a percentage of the region height |
| `region` | `region="right"` | target region, instead of the active one |
| `align` | `align="left"` | horizontal alignment inside the region |
| `crop` | `crop=(0, 0, 0.5, 1)` | draw one piece of the file, `(x, y, width, height)` in fractions from its top-left corner |
| `corner_radius` | `corner_radius=0.2` | rounded corners, in cm |
| `id` | `id="fig"` | tag for `modify` and `mask image` |
| `floating` | `floating=True` | leave the region's stack; place with `pos`/`anchor` |
| `pos`, `anchor` | `pos=(2, 1), anchor="center"` | position for a floating image |
| `z_order` | `z_order=-1` | draw order; a higher value covers a lower one |

### Masking

`> mask image` shows only a window of a tagged image. The window is given as fractions of the image, with the origin at its top-left corner, and the defaults name the whole image, so a single axis can be masked alone:

```markdown
> add image : "map.png", id="map"
> pause
> mask image : "map", x=0.25, y=0.25, width=0.5, height=0.5
```

The mask applies from that reveal step onward, and the picture stays where it is. `> unmask image : "map"` shows the whole image again. The `crop` option of `> add image` is different: it draws a piece of the file as an image of its own, with the size and the place the layout gives it.

## Videos

`> add video` places a video the way `> add image` places an image, with the same `region`, `width`, `height`, `align`, `id`, `z_order` and `floating` options:

```markdown
> add video : "clip.mp4", width="80%"
```

The video plays in the [HTML output](#html-output). The PDF and the PNG pages show a still image in its place: the first frame, which needs [ffmpeg](https://ffmpeg.org) installed, or the image given in `preview`.

| option | default | notes |
|---|---|---|
| `preview` | the first frame | image file shown where the video does not play |
| `autoplay` | `True` | start when the slide shows |
| `loop` | `True` | start again at the end |
| `muted` | `False` | play without sound |
| `controls` | `True` | show the player controls |
| `embed` | `True` | store the video inside the HTML file; with `False` the HTML refers to the file by its relative path |

A clip that loops by itself, like a GIF:

```markdown
> add video : "clip.mp4", muted=True, controls=False
```

The last five are also `video.*` configuration keys. The browser has to know the format: `.mp4` (H.264) and `.webm` work.

## Figures

A figure is a drawing built with the Python API in a file of its own. The file creates one `Figure`, adds elements to it, and writes a PDF under a main guard:

```python
from mate import Figure, Rectangle, Circle

fig = Figure()
fig.add(Rectangle(4, 2, fill_color="blue"))
fig.add(Circle(1, pos=(3, 0), fill_color="red"))

if __name__ == "__main__":
    fig.write("scene.pdf")
```

Run directly (`python scene.py`), the file compiles a PDF sized to the drawing. The suffix of the path picks the format (`.pdf`, `.png` or `.svg`) and `ppi=` sets the resolution of a raster one. `mate slides.md --figure scene.py` runs it the same way with the presentation's front matter applied first, so a color the presentation defines resolves in the preview. `> add mate figure` embeds the same file in a presentation:

```markdown
> add mate figure : "scene.py"
```

The guard keeps `write` out of the embedding: mate runs the file, takes its `Figure`, and places the drawing in the current region as a single unit. The figure embeds as elements, not as a rendered image: palette names resolve against the presentation's palette, and ids tagged inside the file work with `> modify` like any other id. Helper modules next to the file import normally.

The options of `add mate figure`:

| option | example | notes |
|---|---|---|
| `region` | `region="right"` | target region, instead of the active one |
| `align` | `align="left"` | horizontal alignment inside the region |
| `id` | `id="fig"` | tag the whole figure for `modify` |
| `floating` | `floating=True` | leave the region's stack; the figure keeps its own coordinates, or lands with its `anchor` at `pos` |
| `pos`, `anchor` | `pos=(2, 1), anchor="center"` | position for a floating figure |
| `z_order` | `z_order=-1` | draw order of the whole drawing |

The figure lands at its drawn size; `> modify` with `scale` resizes the whole drawing:

```markdown
> add mate figure : "scene.py", id="scene"
> modify : "scene", scale=0.5
```

The shapes and their arguments are listed in [Python and shapes](#python-and-shapes).

## Layout and regions

Every element on a slide is either in a region, which stacks its content top to bottom, or floating at a fixed position (see [Floating elements](#floating-elements)). The default layout defines `title`, `footer`, `left_margin`, `right_margin`, `content` (the default active region), `full` and `full_with_margins`.

`> region` switches the active region, and `> grid` splits a region into named cells. The minimal two-column slide:

```markdown
> grid : [["text", "fig"]], hgap=0.5
> region : "text"

The setup is sketched on the right. The laser hits the sample at a
grazing angle.

> region : "fig"
> add image : "setup.png", width="90%"
```

Since content commands take a `region` argument, the last two lines could also be a single one, without touching the active region:

```markdown
> add image : "setup.png", width="90%", region="fig"
```

The grid template is a rows-by-columns array of labels, with row 0 on top. Cells sharing a label merge into one region, so a header or a footer can span several columns:

```markdown
> grid : [["top", "top"], ["left", "right"], ["bottom", "bottom"]], vgap=0.4, height_ratios=[1, 3, 1]
> region : "top"

A full-width line above two columns.

> add image : "experiment.png", region="left"
> add image : "simulation.png", region="right"

> region : "bottom", anchor="center"

And a full-width caption under both. [[color="gray", fontsize=9]]
```

Here `height_ratios` gives the middle row three times the height of the other two, and switching to `"bottom"` with `anchor="center"` centers the caption in its cell instead of stacking it from the top-left corner.

The arguments of `grid`:

| argument | example | notes |
|---|---|---|
| `hgap`, `vgap` | `hgap=0.5` | gaps between columns and rows, in cm |
| `width_ratios` | `width_ratios=[2, 1]` | relative column widths, uniform by default |
| `height_ratios` | `height_ratios=[1, 3]` | relative row heights, uniform by default |
| `anchors` | `anchors={"fig": "center"}` | anchor per cell (see below) |
| `region` | `region="content"` | which region to split; the active one by default |

A region's anchor names the point its content stacks from, one of nine: `"top-left"`, `"top-center"`, `"top-right"`, `"center-left"`, `"center"`, `"center-right"`, `"bottom-left"`, `"bottom-center"`, `"bottom-right"`. Content regions default to `"top-left"`, and an anchor given to `> region` lasts for that slide. A cell holding a lone image usually looks better centered, either through the grid's `anchors` argument or when switching to it, as with the caption above.

While building a layout, `> draw layout` overlays every region as a labelled outline, which makes gaps and ratios easy to tune.

### Floating elements

`floating=True` detaches content from the region system: nothing stacks it, and it sits with its `anchor` point at `pos`, in cm from the slide center with the y axis pointing up. `pos` and `anchor` belong to that mode, and setting either without `floating=True` is an error. `> add image` takes it directly:

```markdown
> add image : "stamp.png", width=2, floating=True, pos=(6, 3.5), anchor="top-right"
```

A floating fragment does the same for a whole run of content (see [Fragments](#fragments-overwrites-and-alternates)): the body stacks on its own, wraps at the region's width, and lands with its anchor at `pos`, or on the region's anchor point when `pos` is omitted:

````markdown
```markdown fragment : floating=True, pos=(0, -3.5), anchor="bottom-center"
A remark pinned near the bottom edge of the slide, outside the content
region's stack.
```
````

### Draw order

Elements are drawn in the order they were added, and a later one covers an earlier one. `z_order` sets that order explicitly. A higher value goes over a lower one, ties keep the order they were added in, and everything starts at `0`:

```markdown
> add : Rectangle(12, 2, pos=(0, -1), fill_color="lightest_gray", z_order=-1)
```

Shapes, images, videos, figures, tables and code blocks take it as an option, a `markdown fragment` fence pushes it onto its whole body, and `> modify` changes it from a reveal step onward.

## Revealing content

So far everything lands on the slide at once; the reveal system decides *when* things appear. A slide compiles to one page per reveal step, and each page shows the content accumulated up to that step. Positions are computed once over the full slide, so revealing content never moves what is already visible.

`> pause` starts a new step; content after it appears on the next page:

```markdown
First the question.

> pause

Then the answer.
```

`||` (the pause symbol) splits a text into segments that appear one step at a time, while the space of the hidden part is reserved from the start:

```markdown
This shows first, || then this, || and this at the end.
```

`\||` escapes the marker and renders a literal `||`.

A `||` inside `$...$` or `$$...$$` splits the equation the same way, keeping the math spacing:

```markdown
$$ f(x) = x^2 || - 2x || + 1 $$
```

### Changing what is already on the slide

`> modify` restyles or moves every element tagged with an id, from its reveal step onward. Tag a span, pause, then change it:

```markdown
Compare [the left term][id="lhs"] with [the right term][id="rhs"].

> pause
> modify : "lhs", color="red"

> pause
> modify : "lhs", color="black"
> modify : "rhs", color="red"
```

`> reveal : "a", "b"` and `> hide : "a", "b"` are the same call for the common case: they set `hidden` on every id given, and a hidden element keeps its place on the slide while drawing nothing.

An `opacity` of 0 also draws nothing and keeps the place. Any value in between fades the whole element, fill and stroke alike.

The properties are the ones from [Styling text](#styling-text) and the arguments of the element: `shift`, `rotate`, `scale`, `width`, `fill_color`, and so on. Ids can be strings or numbers, several elements can share one id (they all change together), and one element can carry several ids. A step can combine new content with modifications of old content:

```markdown
This paragraph carries [a tagged span][id="target"].

> pause
> modify : "target", color="red", weight="bold"

This appears on the second step, || this on the third,

> pause
> modify : "target", color="gray", weight="regular"

and this on the fourth, while the span above changes color each time.
```

## Animations

`> animate` is a `> modify` whose change plays in the [HTML output](#html-output). The PDF and the PNG pages show the end of it:

```markdown
> add : Circle(0.5, pos=(-5, 0), id="ball")

> pause
> animate : "ball", shift=(10, 0)
> animate : "ball", color="red", duration=0.4, delay=0.6
```

The properties that animate are `shift`, `move_to`, `rotate`, `scale`, `opacity`, and any other whose value is a number or a solid color.

| option | default | notes |
|---|---|---|
| `duration` | `0.6` | seconds |
| `delay` | `0` | seconds between the page showing and the animation starting |
| `easing` | `"ease-in-out"` | `"linear"`, `"ease-in"`, `"ease-out"`, `"ease-in-out"`, or a function of the elapsed fraction, from 0 to 1 |

The animations of one reveal step start together when its page shows, and `delay` staggers them. They play when stepping forward onto the page; going back, or jumping to the page, shows the end. The defaults are the `animation.duration` and `animation.easing` configuration keys.

For a motion the properties cannot describe, `animate` takes a function of the element and of `t`, which goes from 0 to 1. Each call receives the element as it was before the animation:

````markdown
```python mate
import math

ball = self.add_element(Circle(0.5, pos=(-5, 0)))
self.pause()
self.animate(ball, lambda el, t: el.shift((10 * t, 2 * math.sin(math.pi * t))), duration=2)
```
````

A change of shape, color, size or text draws one frame per 1/60 s of its duration, which adds to the build time. Moving, turning, scaling and fading do not.

## Fragments, overwrites and alternates

Three fenced blocks treat a run of content as one unit: `fragment` groups it, `overwrite` rewrites it in place, and `alternate` cycles variants through a single slot.

### Fragments

A `markdown fragment` fence groups blocks and applies properties to the group: an `id` for later targeting, a `region` for placement, or any span property:

````markdown
```markdown fragment : region="right", color="gray"
This paragraph and the list below render in the "right" region, in gray.

- one
- two
```
````

With `floating=True` the fragment leaves the region's stack and is placed on its own (see [Floating elements](#floating-elements)).

### Overwrites

A `markdown overwrite` fence replaces a tagged block from its step onward. The new content is drawn inside the original block's box, so nothing around it moves. This is made for rewriting something that stayed *above*:

````markdown
```markdown fragment : id="block"
This paragraph shows from the first step.
```

This text sits below the tagged paragraph and never moves.

> pause

```markdown overwrite : "block"
This text replaces the tagged paragraph, drawn inside its box.
```
````

A fragment can also reveal itself gradually and then be replaced all at once:

````markdown
```markdown fragment : id="steps"
This shows on the first step.

> pause

This joins it on the second.

> pause

And this on the third.
```

> pause

```markdown overwrite : "steps"
This replaces the three paragraphs at once, inside their box.
```
````

### Alternates

A `markdown alternate` fence shows variants in one slot, one per step, separated by `> alt` lines. The slot reserves the height of the tallest variant, so the content below never moves. Stepping through versions of a figure is the typical use:

````markdown
```markdown alternate
> add image : "step1.png", height="70%"
> alt
> add image : "step2.png", height="70%"
> alt
> add image : "step3.png", height="70%"
```
````

## Directives and covers

`#>` opens an off-slide directive: the `>` lines right below it are `key: value` properties handed to the template between slides. The marker carries no name of its own; everything the template acts on lives in the properties. `cover: True` renders a cover page from the same block.

A short presentation usually needs a single directive at the top of the file, for its cover:

```markdown
#>
> cover: True
> title: Bayesian model comparison
> author: Jane Doe

# First slide

...
```

The cover takes its `title` and shows `subtitle`, `author` and `date` when present. `logos` takes one image path or a list of them and shows them in a row, at the bottom right by default; the `cover.logos.*` keys in [Configuration](#configuration) move and size it.

`subtitle`, `author` and `date` take a text or a list, which sets one line per item:

```markdown
#>
> cover: True
> title: Bayesian model comparison
> author: [Jane Doe, "John Roe, Jr."]
> date: March 2026
```

The items of a list go without quotes, except one that holds a comma. A text that is itself in brackets takes quotes too: `title: "[WIP]"`. Any other value is read as a Python literal when it parses as one, and as plain text otherwise.

A directive placed anywhere in the file runs at that point, and what it does is up to the template: it receives every property and decides. The `flow` template, for instance, opens a section slide on `section`:

```markdown
---
templates: [flow]
---

#>
> section: The runs
> subtitle: Three resolutions, one forcing
```

A template can also put a running label on the slides that follow, switch the theme halfway through the talk, drop the footer or restyle code. Each template declares the properties it reads, `mate --info slides.md` lists them under DIRECTIVES, and a property outside that list raises with the list in the message.

## Configuration

Configuration keys are dotted paths, set from the presentation's front matter or from a template (`config.set("title.fontsize", 15)`). From the front matter:

```markdown
---
config:
  slide.width: 20
  slide.height: 11.25
  text.fontsize: 11
  list.bullet.symbols: ["circle", "dash", "circle_outline"]
  footer.show: false
---
```

`mate --info slides.md` prints every key with the value it has in that presentation, templates included. The keys and their defaults:

| key | default |
|---|---|
| `slide.width`, `slide.height` | `16.0`, `9.0` (cm) |
| `text.font`, `text.fontweight`, `text.fontsize`, `text.color` | `"libertinus serif"`, `"regular"`, `12.0`, `"black"` |
| `text.line_gap` | `0.25` (cm between the lines of a paragraph) |
| `title.*`, `subtitle.*` | same four dimensions per role |
| `title.max_width`, `subtitle.max_width` | `None` (cm; the width of the title region) |
| `title.fit`, `title.fit_min_scale` | `True`, `0.6` (a title taller than its region is set smaller, down to this scale; the subtitle keeps its size) |
| `h3.*` .. `h6.*` | same four dimensions, one role per heading level inside a slide |
| `math.*` | same four dimensions; the font is `"Libertinus Math"` |
| `math.align` | `"center"` (horizontal placement of a display equation) |
| `cover.title.*`, `cover.subtitle.*`, `cover.author.*` | same four dimensions per role |
| `cover.logos.anchor`, `cover.logos.height`, `cover.logos.gap` | `"bottom-right"`, `0.9`, `0.5` (where the row of logos sits on the cover, one of the nine anchors; height of each logo in cm; cm between two logos) |
| `list.bullet.symbols` | `["circle", "dash", "circle_outline"]` (symbol per nesting level; a level past the list reuses the last). Built-in symbols: `"square"`, `"square_outline"`, `"circle"`, `"circle_outline"`, `"dash"` |
| `list.bullet.scale`, `list.bullet.gap` | `0.7`, `0.15` (size of the bullet, in heights of a capital letter; cm between it and the text) |
| `list.bullet.dash_thickness`, `list.bullet.outline_width` | `0.04`, `0.04` (bar height of `dash`; stroke of the outline symbols) |
| `footer.show`, `footer.show_total` | `True`, `False` |
| `footer.font`, `footer.fontweight`, `footer.fontsize`, `footer.color` | `"libertinus serif"`, `"regular"`, `9.0`, `"dark_gray"` |
| `region.default` | `"content"` (the region active when a slide opens) |
| `region.content.anchor`, `region.content.arrange_gap` | `"top-left"`, `0.25` (cm between two elements, two paragraphs for instance) |
| `region.full_with_margins.margins` | `0.7` |
| `image.align` | `"center"` |
| `video.align` | `"center"` |
| `video.autoplay`, `video.loop`, `video.muted`, `video.controls`, `video.embed` | `True`, `True`, `False`, `True`, `True` (see [Videos](#videos)) |
| `animation.duration`, `animation.easing`, `animation.fps` | `0.6`, `"ease-in-out"`, `60` (see [Animations](#animations)) |
| `code.font`, `code.fontweight`, `code.fontsize`, `code.color` | `"DejaVu Sans Mono"`, `"regular"`, `10.0`, `"black"` |
| `code.bg_color`, `code.padding`, `code.corner_radius` | `"lightest_gray"`, `0.35` (cm), `0.1` (cm) |
| `code.header_bg_color`, `code.title_color` | `"lighter_gray"`, `"dark_gray"` (the header bar of a `title`) |
| `code.line_height` | `1.25` (line step, in multiples of the font size) |
| `code.numbers`, `code.numbers_start`, `code.numbers_color` | `False`, `1`, `"gray"` |
| `code.theme` | syntax role to properties mapping (see [Code blocks](#code-blocks)) |
| `code.inline.font`, `code.inline.color`, `code.inline.bg_color` | `None` (a monospace font, in the color of the text around it, on no background) |
| `table.rules`, `table.rule_color` | `"horizontal"`, `None` (the color of the table's text) |
| `table.outer_rule_width`, `table.inner_rule_width` | `0.035`, `0.018` (cm) |
| `table.padding_x`, `table.padding_y`, `table.corner_radius` | `0.3`, `0.18`, `0.0` (cm) |
| `table.column_align`, `table.vertical_align` | `"left"`, `"top"` |
| `table.font`, `table.fontweight`, `table.fontsize`, `table.color` | `None` (the `text.*` value) |
| `table.header`, `table.header_fontweight` | `True`, `"bold"` |
| `table.header_font`, `table.header_color`, `table.header_case` | `None` (as the rest of the table) |
| `table.header_bg_color`, `table.bg_color`, `table.stripe_color` | `None` (no fill) |
| `line.stroke_width` | `0.05` |
| `arrow.tip` | `"hook"` |
| `arrow.gap` | `0.15` (cm each drawn end stops short of its endpoint) |
| `arrow.triangle.length`, `arrow.triangle.width` | `0.25`, `0.2` |
| `arrow.hook.length`, `arrow.hook.opening_angle` | `0.2`, `45.0` |
| `arrow.bar.width` | `0.2` |
| `arrange.gap` | `0.2` |
| `warn.overflow`, `warn.collisions`, `warn.widows`, `warn.widow_min_words` | `False`, `False`, `False`, `2` (see [Command line](#command-line)) |
| `typst.preamble` | `""` (markup prepended to every generated document) |

Every typographic role (`text`, `title`, `subtitle`, `h3`..`h6`, `math`, `cover.title`, `cover.subtitle`, `cover.author`, `footer`, `code`) carries the same four dimensions: `font`, `fontweight`, `fontsize` and `color`.

A template can define keys of its own, in the namespace carrying its name (`my_template.rule_width`), and the front matter sets them like any other. A key nobody defines stops the build, and the message lists the ones that exist.

## Colors

Every color-valued property and key takes a palette name or a literal hex string, so `color="red"` and `color="#C95E61"` are both valid anywhere a color goes.

The default palette defines `black`, `white`, `red`, `orange`, `yellow`, `green`, `aqua`, `blue`, `purple`, and six grays: `darkest_gray`, `darker_gray`, `dark_gray`, `gray`, `lighter_gray` and `lightest_gray`. Templates add or re-tint entries, and the front matter `colors:` section overrides any of them by name, or adds new ones:

```markdown
---
templates: [flow]
colors:
  red: "#D08770"
  flow.ink: "#22303a"
  accent: "#5B3A86"
---
```

Overriding a name restyles everything that refers to it, so re-tinting a template is a couple of lines. New names (like `accent` above) become available to spans, commands and Python code alike.

The colors a template defines for itself are namespaced with the template's name (`flow.ink` above), so stacked templates do not collide.

A gradient works anywhere a color does. Each stop is a color, optionally paired with its position along the gradient:

```python
Gradient.linear("red", ("yellow", "30%"), "blue", angle=45)
Gradient.radial("white", "blue", center=(0.5, 0.5), radius=0.6)
Gradient.radial("white", "blue", focal_center=(0.35, 0.35), focal_radius=0.05)
Gradient.conic("red", "blue", "red", center=(0.5, 0.5), angle=90)
```

`linear` runs at `angle` degrees (0 is left to right). `radial` grows from `center`, and `focal_center` and `focal_radius` move the circle where it shows its first color. `conic` sweeps clockwise around `center`, turned by `angle`. Centers and radii are fractions of the element's box.

## Templates

A template defines the look of the presentation: fonts, colors, backgrounds, layout and slide logic. The front matter lists the templates to use; entries can stack, and earlier entries win where two define the same thing.

A template is a file defining a `PresentationTemplate` class:

```python
from mate import PresentationTemplateBase, Rectangle, config


class PresentationTemplate(PresentationTemplateBase):
    fonts = ["Spectral"]

    def setup(self):
        """Color the titles with the accent, hide the footer."""
        config.colors.set_multiple({"my_template.accent": "#5B3A86"})
        config.set_multiple(
            {
                "title.font": "Spectral",
                "title.color": "my_template.accent",
                "footer.show": False,
                "my_template.bar_width": 0.15,
            }
        )

    def background(self):
        """Draw an accent bar along the left edge of every slide."""
        W, H = config.slide_width, config.slide_height
        width = config.get("my_template.bar_width")
        return Rectangle(
            width, H, pos=(-W / 2, 0), anchor="center-left", fill_color="my_template.accent"
        )
```

Saved as `my_template.py` next to the presentation, it is used with `templates: [my_template]`.

- `setup` declares the colors and the configuration. The front matter is applied after it, and its values win.
- A template's colors are palette entries, namespaced with the template's name (see [Colors](#colors)). Configuration keys accept both hex values and palette names, but a name lets the presentation re-tint it from the front matter.
- A key that `setup` sets for the first time, like `my_template.bar_width`, becomes a configuration key the presentation can change.
- `fonts` lists the families the template uses among the ones that come with `mate`. Any other goes in the presentation's `font_paths`.

The methods one usually overrides:

| method | what it does |
|---|---|
| `setup` | declare colors, configuration and bullet symbols |
| `build_layout` | return the region map |
| `setup_layout` | adjust or add regions |
| `background` | return what is drawn behind the slide; called when the slide closes |
| `add_title` | build the title and the subtitle |
| `add_cover` | build the cover, from the title and the directive's properties |
| `add_footer` | build the footer |
| `on_directive` | act on the properties of a `#>` directive |
| `on_slide_start` | runs when a slide opens, before its title |
| `on_slide_arranged` | runs when a slide closes, with every element in its final position |
| `add_text`, `add_image`, `add_code`, `add_table`, ... | the content methods |

With several templates, `setup`, `setup_layout`, `on_slide_start` and `on_slide_arranged` run in all of them, and the first one listed runs last. For any other method, the first template that defines it wins. In principle a template can change every behavior, internals included: `mate/core/template.py` holds the full set of methods.

The built-in templates, in `mate/templates/`, are also worked examples. `simple` is a short one (a font and a restyled title) and `flow` a complete one (its own palette, a generated background, a custom cover and section slides).

### Commands and directives

A template adds commands to the presentation by writing them as methods and declaring them in `commands`, and it declares the directive properties it reads in `directive_properties`. Each entry carries the description that `mate --info` prints:

```python
from mate import Group, PresentationTemplateBase, Rectangle, Text


class PresentationTemplate(PresentationTemplateBase):
    commands = {"callout": "a sentence in a gray box"}
    directive_properties = {"section": "open a slide with the name of the section"}

    def callout(self, text, region="active"):
        """Add ``text`` in a box as wide as the region."""
        target_region = self.resolve_region(region)
        width = target_region.width - self.content_indent
        label = Text(text, max_width=width - 0.6)
        box = Rectangle(
            width, label.get_height() + 0.6, corner_radius=0.15, fill_color="lightest_gray"
        )
        members = Group([box, label])
        members.indent = self.content_indent
        self.current_slide.add(members)
        target_region.add(members)
        return members

    def on_directive(self, directive):
        """Open a section slide, then handle the cover as usual."""
        section = directive.get("section")
        if section is not None:
            self.new_slide(counted=False)
            self.current_slide.add(Text(section, fontsize=24))
            self.end_slide()
        super().on_directive(directive)
```

The presentation then uses them:

```markdown
#>
> section: Results

# A slide

> callout : "The flux saturates above the threshold."
```

`current_slide.add` draws the element, and the region's `add` stacks it. A slide that a template builds passes `counted=False`, which leaves it out of the page numbers.

A method called `add_<name>(self, blocks, args)` adds a fence, written ` ```markdown <name> : args ` in the presentation. `blocks` is the parsed content, and `self.dispatch_block(block)` draws one of its blocks as it is drawn outside the fence.

### State of a slide

What a directive records on the template holds for every slide after it, until another directive changes it. Something that lasts one slide is reset in `on_slide_start`:

```python
from mate import PresentationTemplateBase, Rectangle, config


class PresentationTemplate(PresentationTemplateBase):
    commands = {"tinted_slide": "give this slide a gray background"}

    def on_slide_start(self):
        """Open every slide with the white background."""
        self.tinted = False

    def tinted_slide(self):
        """Give this slide the gray background."""
        self.tinted = True

    def background(self):
        """Return the background this slide asked for."""
        color = "lightest_gray" if self.tinted else "#ffffff"
        return Rectangle(config.slide_width, config.slide_height, fill_color=color)
```

`background` is called when the slide closes, with all its commands already run, and `> tinted slide` works anywhere in the slide. Text is different: it reads its colors and its width when it is added. A command that changes them starts with `self.check_first_line("tinted slide")`, which stops the build when the slide already has content, and ends with `self.rebuild_title()`, which builds the title again with the new values.

### Titles that fit

The title of a slide is set smaller when it does not fit in its region (`title.fit`). A cover or a section title gets the same with `fit_text_height(texts, height)`, which shrinks the texts by a common scale until they fit in `height` cm:

```python
from mate import Group, PresentationTemplateBase, Text, config


class PresentationTemplate(PresentationTemplateBase):
    def add_cover(self, title, **props):
        """Build the cover: the title over the middle, the authors under it."""
        region = self.layout.get("full_with_margins")
        title_text = Text(
            title,
            font=config.get("cover.title.font"),
            fontsize=36,
            max_width=region.width,
            pos=(region.left.x, 0),
            anchor="bottom-left",
        )
        self.fit_text_height([title_text], 3.5)
        members = Group([title_text])
        authors = props.get("author", [])
        if isinstance(authors, str):
            authors = [authors]
        if authors:
            members.add(
                Text(", ".join(authors), pos=(region.left.x, -0.5), anchor="top-left")
            )
        self.current_slide.add(members)
        return members
```

A property of the cover arrives as a text, or as a list of texts when the presentation wrote a list.

### Other helpers

| helper | what it gives |
|---|---|
| `self.resolve_region(name)` | the region a call lands in |
| `self.content_indent` | the indent of the current list item, in cm |
| `self.resolve_picture_extents(width, height, region, natural_picture)` | a picture's size in cm, from values in cm or `"<n>%"`; `natural_picture` is a function that builds the picture with no size given |
| `self.cover_logos(logos, frame)` | the `logos` images in a row inside a `Region` |
| `self.list_level`, `self.bullet_for_level(level)` | the nesting level of the current list, and the bullet symbol of a level |
| `self.make_bullet(symbol, color)` | a bullet, and its width in cm |
| `self.add_list_item(item, symbol=None, spacing=None)` | one parsed list item, with another symbol or gap |
| `self.cap_height()` | the height of a capital letter in the body font, in cm |
| `check_placement_options(operation, floating, options)` | raises when `pos` or `anchor` comes without `floating`; in `mate.core.template` |
| `mono_metrics(font, fontsize, fontweight)` | the width and the cap height of a character in a monospace font, in cm; in `mate.elements.code` |

### Restyling code blocks

A `Code` block's whole look lives in its `build` method, which returns every element the block draws from the styled lines the constructor prepares. A template restyles code blocks by subclassing `Code`, replacing `build`, and overriding `add_code` to instantiate it:

```python
from mate import Code, PresentationTemplateBase, Rectangle, Text, config


class MyCode(Code):
    def __init__(self, source, *, accent_color="my_template.accent", **code_kwargs):
        self.accent_color = accent_color
        super().__init__(source, **code_kwargs)

    def build(self):
        """Draw an accent bar down the left edge, then the code."""
        width = self.width
        height = 2 * self.padding + len(self.lines) * self.line_step
        members = [
            Rectangle(width, height, fill_color=self.bg_color, pos=(0, 0), anchor="top-left"),
            Rectangle(0.1, height, fill_color=self.accent_color, pos=(0, 0), anchor="top-left"),
        ]
        for index, leaves in enumerate(self.lines):
            top_y = -self.padding - index * self.line_step
            line = Text(None, font=self.font, fontsize=self.fontsize,
                        fill_color=self.color, pos=(self.padding, top_y), anchor="top-left")
            line.take_children(leaves)
            members.append(line)
        return members


class PresentationTemplate(PresentationTemplateBase):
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

`build` reads what the constructor leaves on the instance: `lines` (the styled leaf runs of each source line), `line_segments` (the reveal segment each line starts in), `max_columns`, the `char_width` / `cap_height` / `line_step` metrics, and every resolved option (`title`, `width`, `font`, `padding`, ...). It positions everything in a local frame whose origin is the block's top-left corner, and the geometry is its own to decide. A line number must join `reveal_segments[self.line_segments[index]]` to appear with its line.

Passing the subclass to `resolve_code_options` makes its own parameters available as fence options: `accent_color="red"` above works in a presentation.

### Restyling tables

The `table.*` keys cover the usual changes: rules, colors, fills, padding and type. Past that, a template subclasses `Table` and overrides `add_table` to instantiate it. `build` puts together what three methods return, `build_fills`, `build_rules` and `build_cells`, and a subclass replaces the one it changes:

```python
from mate import Line, PresentationTemplateBase, Table


class MyTable(Table):
    def build_rules(self):
        """Draw one accent rule under the header."""
        y = self.row_edges[1]
        return [
            Line(
                (0, y),
                (self.column_edges[-1], y),
                stroke_color="my_template.accent",
                stroke_width=0.06,
            )
        ]


class PresentationTemplate(PresentationTemplateBase):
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

The origin is the table's top-left corner, as in a code block. `column_edges` and `row_edges` hold the position of every column and row boundary, `cells` the text of each cell (`None` for an empty one), and every option is on the instance under its name. A piece that appears together with a row goes in `reveal_segments[self.row_segments[row]]`.

## Python and shapes

`> add` puts one element on the slide, written as the Python expression that builds it:

```markdown
> add : Rectangle(3, 1.8, pos=(-4, -2), fill_color="blue")
> add : Circle(0.9, pos=(0, -2), fill_color=Gradient.radial("yellow", "orange"))
```

The element lands where its own `pos` and `anchor` put it, with no region stacking it (see [Floating elements](#floating-elements)). Coordinates are in centimeters, with the origin at the slide center and the y axis pointing up. To stack it in a region instead, name one:

```markdown
> add : Rectangle(6, 0.05, fill_color="gray"), region="content"
```

A longer construction belongs in a `python mate` fence, which runs while the slides are built, with the `mate` API in scope and the presentation available as `self`. The namespace persists across blocks, so imports and definitions carry over:

````markdown
```python mate
self.add_text("Text added from a *python mate* block.")

slide = self.current_slide
slide.add(Rectangle(3.0, 1.8, pos=(-4, -2), fill_color="blue"))
slide.add(Circle(0.9, pos=(0, -2), fill_color=Gradient.radial("yellow", "orange")))
slide.add(Line((3, -2.8), (5.5, -1.2), stroke_color="red", stroke_width=0.06))
```
````

Elements added with `slide.add(...)`, like the shapes above, are floating just as with `> add`. The content methods on `self` (`add_text`, `add_image`, `add_table`, `add_bullet_item`, `add_vspace`, ...) go through the region system as usual, and every command is a method too (`self.pause()`, `self.modify(...)`).

A name defined in a block is also visible in the lines after it: in the arguments of a command, the options of a fence and the properties of a span.

The available shapes:

| shape | positional arguments |
|---|---|
| `Rectangle` | `width`, `height` |
| `Circle` | `radius` |
| `Ellipse` | `width`, `height` (the bounding box of the ellipse) |
| `Line` | `start`, `end` |
| `Polygon` | `points` (three or more vertices) |
| `Curve` | `segments` (`MoveTo`, `LineTo`, `QuadTo`, `CubicTo`, `Close`) |
| `Arrow` | `start`, `end` |
| `Arc` | `radius`, `start_angle`, `sweep_angle` (degrees counterclockwise from the right; `circle_center=` places the circle) |

All of them share the same keyword arguments: `pos`, `anchor`, `id`, `z_order` (see [Draw order](#draw-order)), `fill_color`, `stroke_color`, `fill_opacity`, `stroke_width`, `stroke_dash`, `stroke_cap`, `stroke_join` and `stroke_opacity`. The defaults are a solid black fill with no stroke; `fill_opacity=0` gives a stroke-only shape. A `Line`, an `Arc` and a `Curve` without a `Close` draw only their stroke. `Line`, `Polygon`, `Curve`, `Arrow` and `Arc` take their position from their points, and have no `pos` or `anchor`. A `Rectangle` also takes `corner_radius`.

An `Arrow` is a segment with a marker on one or both ends, and takes the same stroke arguments as a `Line`. `tip` is the marker at `end`, `tail` the one at `start`. There are three:

- `TriangleTip(length, width)` is a solid head. The shaft stops at its base.
- `HookTip(length, opening_angle)` is an open V. Its wings run `length` back from the point, `opening_angle` degrees off the shaft.
- `BarTip(width)` is a bar across the shaft.

`tail` defaults to nothing. `tip` defaults to `arrow.tip`: `"triangle"`, `"hook"` or `"bar"`, starting at `"hook"`. Every size defaults to an `arrow.*` config value. Setting a color on the arrow sets it on the markers too.

```python
Arrow((-3, 0), (3, 0))
Arrow((-3, -1), (3, -1), tip=HookTip(), tail=BarTip(), stroke_color="red")
Arrow((-3, -2), (3, -2), tip=TriangleTip(length=0.5, width=0.4), stroke_dash="dashed")
```

An arrow stops `gap` cm short of its two points (`arrow.gap`, 0.15 by default), which keeps it clear of the boxes it joins.

The other elements:

| element | positional arguments | notes |
|---|---|---|
| `Text` | the text | takes the same markup as a paragraph, and `font`, `fontsize`, `weight`, `style`, `letter_spacing`, `stretch`, `underline`, `strike`, `case`, `max_width`, `text_align` as arguments |
| `Image` | the path | `width`, `height`, `crop`, `corner_radius` |
| `Video` | the path | `width`, `height` and the options in [Videos](#videos) |
| `Code` | the source | `language` and the options in [Code blocks](#code-blocks) |
| `Table` | a list of rows, or the text of a pipe table | the options in [Tables](#tables) |
| `Group` | a list of elements | moves, turns and scales as one |

Every element has methods to place it, which can be chained:

```python
box = self.add_element(Rectangle(3, 1.2, pos=(-3, 0), fill_color="blue"))
self.add_element(Text("input").next_to(box, "top", gap=0.2))
self.add_element(Text("solver", fill_color="white").move_to(box.center))
arrow = self.add_element(Arrow((-1.5, 0), (2, 0)))
self.add_element(Text("writes", fontsize=9).next_to(arrow.point_at(0.5), "top"))
self.add_element(Rectangle(1.2, 1.2, pos=(3, 0), fill_color="red").rotate(45))
```

| method | what it does |
|---|---|
| `move_to(point)` | puts the element's anchor at a point |
| `shift((dx, dy))` | moves it by a distance |
| `next_to(target, side, align=, gap=)` | puts it against a side of another element, or of a point |
| `rotate(degrees, pivot=)` | turns it counterclockwise |
| `scale(factor, origin=)` | resizes it |

## Command line

`mate --info slides.md` prints everything the presentation can use: the templates, every configuration key with its current value, the palette, the commands, the directive properties, the regions with their sizes, the fonts that resolve and the API names. The front matter is applied first, so the listing is the one that presentation builds with; `mate --info` alone prints the defaults.

`mate --version` prints the installed version.

`mate slides.md` builds `slides.pdf`. `mate slides.md --png` writes the pages as PNG images instead (`slides-1.png`, `slides-2.png`, ...). `mate slides.md --sheet` puts every page in a single image, `slides-sheet.png`, and `mate slides.md --html` writes `slides.html` (see [HTML output](#html-output)). They are all saved in the same folder as the presentation. `--out DIR` (or `-o DIR`) writes them in another directory.

`mate slides.md --warn` builds with three checks turned on. They only print warnings. `warn.overflow` reports a region holding more than fits in it. `warn.collisions` reports two drawn things that cross: a label over a line, two labels on top of each other. Lines, arcs and open arrow heads are compared by their strokes, circles and ellipses by their outline, a text against a shape by its glyphs, and everything else by its bounding box. A box inside another one (a label inside a shape, the slide background) is not a collision, and neither are two shapes that cross when none of them has an `id`. `warn.widows` reports a paragraph whose last line has `warn.widow_min_words` words or fewer (2 by default); a paragraph with a hard line break is skipped, and so is one narrower than half the slide, a grid column say, where rewording does not steer the wrap. Each check is also a configuration key; the front matter keeps one on for every build.

`mate slides.md --figure scene.py` runs a figure file with the presentation's front matter applied first, so a palette name the presentation defines resolves in the preview. A plain `python scene.py` only knows the base palette. See [Figures](#figures).

`mate --skill` prints the guide written for an AI agent that makes presentations, and the folder it is installed in. The guide is split into a main file, [`SKILL.md`](../.agents/skills/mate/SKILL.md), and a few references, one per subject: `mate --skill look` prints the one about the look of a presentation, and `mate --help` lists the others.

## HTML output

`mate slides.md --html` writes one file, `slides.html`, that shows the presentation in a browser. It is the output that plays [videos](#videos) and [animations](#animations). Everything is inside the file, except the videos added with `embed=False`.

| key | what it does |
|---|---|
| right, down, Space, PageDown | next page |
| left, up, PageUp | previous page |
| Home, End | first and last page |
| `f` | full screen |

A click goes forward, or back on the left third of the page, and so does a swipe on a touch screen.

A video keeps playing across the reveal steps of its slide. Browsers do not start a video with sound before the first key press or click, which matters for one on the first page; `muted=True` avoids it. Safari does not play the videos in place; Chrome and Firefox do.

## As a library

`mate` is also usable as a plain library, with the same API:

```python
from mate import Presentation

pres = Presentation("slides")
pres.new_slide("Built from Python")
pres.add_title()
pres.add_text("A paragraph added with *add_text*.")
pres.add_vspace(0.4)
pres.add_bullet_item("a bullet item")
pres.end_slide()
pres.write()  # slides.pdf
```

`write` also takes an output path, with the same formats as a figure plus `.html`. A `.png` or `.svg` path needs `{n}` in the name for the page number, `pres.write("talk-{n}.png", ppi=200)`, and `pres.write("talk.png", sheet=True)` puts every page in one image.
