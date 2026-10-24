# mate documentation

`mate` builds a PDF presentation from a Markdown file:

```bash
mate slides.md
```

The PDF lands next to the source, as `slides.pdf`. The other flags are under [Command line](#command-line).

## Contents

- [Markdown elements](#markdown-elements)
- [Front matter](#front-matter)
- [Styling text](#styling-text)
- [Math](#math)
- [Code blocks](#code-blocks)
- [Commands](#commands)
- [Vertical space](#vertical-space)
- [Images](#images)
- [Figures](#figures)
- [Layout and regions](#layout-and-regions)
- [Revealing content](#revealing-content)
- [Fragments, overwrites and alternates](#fragments-overwrites-and-alternates)
- [Directives and covers](#directives-and-covers)
- [Configuration](#configuration)
- [Colors](#colors)
- [Templates](#templates)
- [Python and shapes](#python-and-shapes)
- [Command line](#command-line)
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
| bullet list | `- item` |

A full slide looks like this:

```markdown
# The title of a new slide
## An optional subtitle

Regular paragraphs. **Bold**, _italic_ and `code` work as usual.

- Bullet lists too,
- with nested and multi-paragraph items.
```

Nesting, multi-paragraph items, hard line breaks and the rest follow standard Markdown syntax.

In-body `###`..`######` headings render with the `h3`..`h6` styling, one role per markdown level. Numbered lists (`1. item`) render with their numbers as markers, at the body size.

## Front matter

An optional YAML block opens the file and configures the deck:

```markdown
---
templates: [simple]
config:
  slide.width: 16
  title.fontsize: 15
colors:
  red: "#C95E61"
font_paths: [../my_fonts]
---
```

- `templates` lists the templates the deck inherits from. Each entry is the name of a built-in template (`simple` or `flow`, for instance) or of a `.py` file next to the deck (see [Templates](#templates)).
- `config` overrides configuration keys (see [Configuration](#configuration)).
- `colors` redefines or adds palette colors by name; values are quoted hex strings (see [Colors](#colors)).
- `font_paths` adds font directories, relative to the deck (`~` expands).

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
| `font` | `font="Lato"` | font family name |
| `weight` | `weight="bold"` | weight name or an integer 100 to 900 |
| `style` | `style="italic"` | `"normal"`, `"italic"` or `"oblique"` |
| `letter_spacing` | `letter_spacing=0.2` | extra tracking, in em |
| `shift` | `shift=(0.1, 0.3)` | displace by `(dx, dy)` cm |
| `rotate` | `rotate=15` | spin in place, degrees counterclockwise |
| `scale` | `scale=1.5` | resize in place, times the drawn size |
| `id` | `id="key"` | tag the span for later targeting |

An `id` tags the span: every element carrying the same id can be addressed later by `> modify`, `markdown overwrite` blocks and `> crop image` (see [Revealing content](#revealing-content)).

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

Display math is centered by default; an equation is a block like any other, so a `[[...]]` property re-aligns it within the region:

```markdown
$$
x(t) = x_0 e^(-t / tau) [[align="left"]]
$$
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
| `bg_color` | `bg_color="gray"` | background color |
| `header_bg_color` | `header_bg_color="gray"` | header bar color |
| `title_color` | `title_color="black"` | title color |
| `fontsize` | `fontsize=9` | points |
| `padding` | `padding=0.5` | cm between the code and the box edges |
| `corner_radius` | `corner_radius=0.2` | corner rounding of the box, in cm |
| `width` | `width=8` | box width in cm; the region's width by default |
| `words` | `words={"x": {"color": "red"}}` | style specific words, see below |
| `theme` | `theme={"keyword": {"color": "red"}}` | restyle the syntax roles, see below |
| `region` | `region="right"` | target region, instead of the active one |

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

The highlighting itself is a theme: a mapping from each syntax role (`keyword`, `string`, `comment`, `number`, `function`, `builtin`, `decorator`) to the properties of its tokens, span properties again. The `code.theme` configuration key holds the deck-wide theme, and the `theme` option updates it for one fence, role by role: an entry replaces that role's properties, and roles left out keep the deck theme.

````markdown
```python : theme={"keyword": {"color": "red"}}
def f(x):
    return x**2  # keywords turn red; every other role keeps the theme
```
````

The other `code.*` keys set the font, colors and geometry (see [Configuration](#configuration)).

## Commands

A blockquote line calls a method of the presentation. The syntax is `> name : args`, or just `> name` for a call without arguments. Spaces in the name become underscores (`> add vspace` calls `add_vspace`) and the arguments are Python:

```markdown
> add vspace : 0.5
> add image : "figure.png", width="50%"
> pause
```

Each line is one call, and one blockquote can carry several. Any public method of the presentation can be called this way, including the ones a template defines. The `mate` API is in scope in the arguments; a call can take a whole element (see [Python and shapes](#python-and-shapes)).

Commands follow Markdown's blockquote conventions; in particular, a paragraph starting on the line right below a blockquote is folded *into* the blockquote. This works:

```markdown
> add vspace : 0.5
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

`> add vspace` sets the vertical space at one point of a region's stack:

```markdown
The point above the gap.

> add vspace : 0.7

The point below it, exactly 0.7 cm under the one above.
```

The spacer replaces the stack's usual gap, so the separation ends up at exactly 0.7 cm, and `> add vspace : 0` puts two elements right against each other.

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
| `id` | `id="fig"` | tag for `modify` and `crop image` |
| `floating` | `floating=True` | leave the region's stack; place with `pos`/`anchor` |
| `pos`, `anchor` | `pos=(2, 1), anchor="center"` | position for a floating image |
| `z_order` | `z_order=-1` | draw order; a higher value covers a lower one |

### Cropping

`> crop image` shows only a window of a tagged image. The window is given as fractions of the image, with the origin at its top-left corner, and the defaults name the whole image, so a single axis can be cropped alone:

```markdown
> add image : "map.png", id="map"
> pause
> crop image : "map", x=0.25, y=0.25, width=0.5, height=0.5
```

The crop applies from that reveal step onward, so this reads as a zoom-in. `> uncrop image : "map"` shows the whole image again.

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

Run directly (`python scene.py`), the file compiles a PDF sized to the drawing. The suffix of the path picks the format (`.pdf`, `.png` or `.svg`) and `ppi=` sets the resolution of a raster one. `mate slides.md --figure scene.py` runs it the same way with the deck's front matter applied first, so a color the deck defines resolves in the preview. `> add mate figure` embeds the same file in a deck:

```markdown
> add mate figure : "scene.py"
```

The guard keeps `write` out of the embedding: mate runs the file, takes its `Figure`, and places the drawing in the current region as a single unit. The figure embeds as elements, not as a rendered image: palette names resolve against the deck's palette, and ids tagged inside the file work with `> modify` like any other id. Helper modules next to the file import normally.

The options of `add mate figure`:

| option | example | notes |
|---|---|---|
| `region` | `region="right"` | target region, instead of the active one |
| `align` | `align="left"` | horizontal alignment inside the region |
| `id` | `id="fig"` | tag the whole figure for `modify` |
| `floating` | `floating=True` | leave the region's stack; the figure keeps its own coordinates, or lands with its `anchor` at `pos` |
| `pos`, `anchor` | `pos=(2, 1), anchor="center"` | position for a floating figure |
| `z_order` | `z_order=-1` | draw order of the whole drawing |

The figure lands at its drawn size; `> modify` with `scale` resizes the whole drawing rigidly:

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

A region's anchor names the point its content stacks from, one of the nine bbox points: `"top-left"`, `"top-center"`, `"top-right"`, `"center-left"`, `"center"`, `"center-right"`, `"bottom-left"`, `"bottom-center"`, `"bottom-right"`. Content regions default to `"top-left"`. A cell holding a lone image usually looks better centered, either through the grid's `anchors` argument or when switching to it, as with the caption above.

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

Shapes, images, figures and code blocks take it as an option, a `markdown fragment` fence pushes it onto its whole body, and `> modify` changes it from a reveal step onward.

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

Any property with a setter works: the span properties from [Styling text](#styling-text), plus things like `shift` and `crop`. Ids can be strings or numbers, several elements can share one id (they all change together), and one element can carry several ids. A step can combine new content with modifications of old content:

```markdown
This paragraph carries [a tagged span][id="target"].

> pause
> modify : "target", color="red", weight="bold"

This appears on the second step, || this on the third,

> pause
> modify : "target", color="gray", weight="regular"

and this on the fourth, while the span above changes color each time.
```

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

The cover takes its `title` and shows `subtitle`, `author` and `date` when present. `logos` takes one image path or a list of them and shows them in a row, at the bottom right by default; the `cover.logos.*` keys in [Configuration](#configuration) move and size it. Property values are Python literals when they parse as one, and raw strings otherwise.

A directive placed anywhere in the file runs at that point, and what it does is up to the template: it receives every property and decides. A template can put a running section label on the slides that follow, switch the theme halfway through the talk, drop the footer, restyle code, or act on whatever property it reads. Each template declares the properties it reads, `mate --info slides.md` lists them under DIRECTIVES, and a property outside that list raises with the list in the message.

## Configuration

Configuration keys are dotted paths, set from the deck's front matter or from a template (`config.set("title.fontsize", 15)`). From the front matter:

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

The keys and their defaults:

| key | default |
|---|---|
| `slide.width`, `slide.height` | `16.0`, `9.0` (cm) |
| `text.font`, `text.fontweight`, `text.fontsize`, `text.color` | `"libertinus serif"`, `"regular"`, `12.0`, `"black"` |
| `text.line_gap` | `0.25` |
| `title.*`, `subtitle.*`, `math.*` | same four dimensions per role |
| `math.align` | `"center"` (horizontal placement of a display equation) |
| `h3.*` .. `h6.*` | same four dimensions, one role per in-body heading level |
| `cover.title.*`, `cover.subtitle.*`, `cover.author.*` | same four dimensions per role |
| `cover.logos.anchor`, `cover.logos.height`, `cover.logos.gap` | `"bottom-right"`, `0.9`, `0.5` (where the row of logos sits on the cover, one of the nine anchors; height of each logo in cm; cm between two logos) |
| `list.bullet.symbols` | `["circle", "dash", "circle_outline"]` (symbol per nesting level; a level past the list reuses the last). Built-in symbols: `"square"`, `"square_outline"`, `"circle"`, `"circle_outline"`, `"dash"` |
| `list.bullet.scale`, `list.bullet.gap` | `0.7`, `0.15` |
| `list.bullet.dash_thickness`, `list.bullet.outline_width` | `0.04`, `0.04` (bar height of `dash`; stroke of the outline symbols) |
| `footer.show`, `footer.show_total` | `True`, `False` |
| `warn.overflow`, `warn.collisions`, `warn.widows`, `warn.widow_min_words` | `False`, `False`, `False`, `2` |
| `footer.font`, `footer.fontweight`, `footer.fontsize`, `footer.color` | `"libertinus serif"`, `"regular"`, `9.0`, `"dark_gray"` |
| `region.default` | `"content"` |
| `region.content.anchor`, `region.content.arrange_gap` | `"top-left"`, `0.25` |
| `region.full_with_margins.margins` | `0.7` |
| `image.align` | `"center"` |
| `code.font`, `code.fontsize`, `code.color` | `"DejaVu Sans Mono"`, `10.0`, `"black"` |
| `code.bg_color`, `code.padding`, `code.corner_radius` | `"lightest_gray"`, `0.35` (cm), `0.1` (cm) |
| `code.line_height` | `1.25` (line step, in multiples of the font size) |
| `code.numbers`, `code.numbers_start`, `code.numbers_color` | `False`, `1`, `"gray"` |
| `code.theme` | syntax role to properties mapping (see [Code blocks](#code-blocks)) |
| `line.stroke_width` | `0.05` |
| `arrow.tip` | `"hook"` |
| `arrow.gap` | `0.15` (cm each drawn end stops short of its endpoint) |
| `arrow.triangle.length`, `arrow.triangle.width` | `0.25`, `0.2` |
| `arrow.hook.length`, `arrow.hook.opening_angle` | `0.2`, `45.0` |
| `arrow.bar.width` | `0.2` |
| `arrange.gap` | `0.2` |
| `typst.preamble` | `""` (markup prepended to every generated document) |

Every typographic role (`text`, `title`, `subtitle`, `h3`..`h6`, `math`, `cover.title`, `cover.subtitle`, `cover.author`) carries the same four dimensions: `font`, `fontweight`, `fontsize` and `color`.

Templates read their own knobs from the namespace carrying their name (`flow.<prop>` keys belong to the `flow` template), which the front matter can set freely.

## Colors

Every color-valued property and key takes a palette name or a literal hex string, so `color="red"` and `color="#C95E61"` are both valid anywhere a color goes.

The default palette defines `black`, `white`, `red`, `orange`, `yellow`, `green`, `aqua`, `blue`, `purple`, and six grays: `darkest_gray`, `darker_gray`, `dark_gray`, `gray`, `lighter_gray` and `lightest_gray`. Templates add or re-tint entries, and the front matter `colors:` section overrides any of them by name, or adds new ones:

```markdown
---
templates: [flow]
colors:
  red: "#D08770"
  flow.backdrop: "#22303a"
  accent: "#5B3A86"
---
```

Overriding a name restyles everything that refers to it, so re-tinting a template is a couple of lines. New names (like `accent` above) become available to spans, commands and Python code alike.

The colors a template defines for itself are namespaced with the template's name (`flow.backdrop` above), so stacked templates do not collide.

A gradient works anywhere a color does: `Gradient.linear(*stops, angle=...)` runs at `angle` degrees (0 is left to right) and `Gradient.radial(*stops, center=..., radius=...)` grows from its center. Each stop is a color, optionally paired with its position along the gradient:

```python
Gradient.linear("red", ("yellow", "30%"), "blue", angle=45)
```

## Templates

A template defines the look of the deck: fonts, colors, backgrounds, layout and slide logic. The front matter lists the templates to use; entries can stack, and earlier entries win where two define the same thing.

A template is a file defining a `PresentationTemplate` class:

```python
from mate import PresentationTemplateBase, Rectangle, config


class PresentationTemplate(PresentationTemplateBase):
    palette = {
        "my_template.accent": "#5B3A86",
    }

    def __init__(self) -> None:
        """Color the titles with the accent, hide the footer."""
        config.set("title.color", "my_template.accent")
        config.set("footer.show", False)
        config.colors.set_multiple(self.palette)
        super().__init__()

    def background(self):
        """Draw a thin accent bar along the left edge of every slide."""
        W, H = config.slide_width, config.slide_height
        return Rectangle(0.15, H, pos=(-W / 2 + 0.075, 0), fill_color="my_template.accent")
```

Saved as `my_template.py` next to the deck, it is used with `templates: [my_template]`.

- A template's colors are palette entries, namespaced with the template's name (see [Colors](#colors)). Configuration keys accept both hex values and palette names, but a name lets the deck re-tint it from the front matter.
- Configuration is set before `super().__init__()`; the front matter is applied there, so deck values win over template values.
The hooks one usually overrides are `build_layout` (the region map), `background` (drawn behind every slide), `add_title`, `add_cover`, `on_directive`, `add_footer` and the `add_*` content methods, and any new method is callable from the deck as a command. In principle, though, a template can change every behavior, internals included: `mate/core/template.py` holds the full set of methods.

The built-in templates are also worked examples: `simple` shows the minimal case (a font stack and a restyled title) and `flow` a complete one (its own palette, a generated background, custom cover and title logic). They live in `mate/templates/`.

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
            line._take_children(leaves)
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

Passing the subclass to `resolve_code_options` makes its own parameters available as fence options: `accent_color="red"` above works from a deck.

## Python and shapes

`> add` puts one element on the slide, written as the Python expression that builds it:

```markdown
> add : Rectangle(3, 1.8, pos=(-4, -2), fill_color="blue")
> add : Circle(0.9, pos=(0, -2), fill_color=Gradient.radial("yellow", "orange"))
```

The element lands where its own `pos` and `anchor` put it, with no region stacking it (see [Floating elements](#floating-elements)). Coordinates are in centimetres, with the origin at the slide centre and the y axis pointing up. To stack it in a region instead, name one:

```markdown
> add : Rectangle(6, 0.05, fill_color="gray"), region="content"
```

A longer construction belongs in a `python mate` fence, which runs inside the deck with the `mate` API in scope and the presentation available as `self`. The namespace persists across blocks, so imports and definitions carry over:

````markdown
```python mate
self.add_text("Text added from a *python mate* block.")

slide = self.current_slide
slide.add(Rectangle(3.0, 1.8, pos=(-4, -2), fill_color="blue"))
slide.add(Circle(0.9, pos=(0, -2), fill_color=Gradient.radial("yellow", "orange")))
slide.add(Line((3, -2.8), (5.5, -1.2), stroke_color="red", stroke_width=0.06))
```
````

Elements added with `slide.add(...)`, like the shapes above, are floating just as with `> add`. The content methods on `self` (`add_text`, `add_image`, `add_bullet_item`, `add_vspace`, `pause`, `modify`, `grid`, `region`, ...) go through the region system as usual.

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

All of them share the same keyword arguments: `pos`, `anchor`, `id`, `z_order` (see [Draw order](#draw-order)), `fill_color`, `stroke_color`, `fill_opacity`, `stroke_width`, `stroke_dash`, `stroke_cap`, `stroke_join` and `stroke_opacity`. The defaults are a solid black fill with no stroke; `fill_opacity=0` gives a stroke-only shape, and a `Line` draws only its stroke.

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

## Command line

`mate --info slides.md` prints everything the deck can use: the templates, every configuration key with its current value, the palette, the commands, the directive properties, the regions with their sizes, the fonts that resolve and the API names. The front matter is applied first, so the listing is the one that deck builds with; `mate --info` alone prints the defaults.

`mate --version` prints the installed version.

`mate slides.md` builds `slides.pdf`. `mate slides.md --png` writes the pages as PNG images instead (`slides-1.png`, `slides-2.png`, ...). Both land next to the deck; `--out DIR` (or `-o DIR`) writes them in another directory.

`mate slides.md --warn` builds with three checks turned on. They only print warnings. `warn.overflow` reports a region holding more than fits in it. `warn.collisions` reports two drawn things that cross: a label over a line, two labels on top of each other. Lines and open arrow heads are compared by their strokes, everything else by its bounding box, and a box inside another one (a label inside a shape, the slide background) is not a collision. `warn.widows` reports a paragraph whose last line has `warn.widow_min_words` words or fewer (2 by default); a paragraph with a hard line break is skipped, and so is one narrower than half the slide, a grid column say, where rewording does not steer the wrap. Each check is also a configuration key; the front matter keeps one on for every build.

`mate slides.md --figure scene.py` runs a figure file with the deck's front matter applied first, so a palette name the deck defines resolves in the preview. A plain `python scene.py` only knows the base palette. See [Figures](#figures).

`mate --llm-docs` prints the documentation written for a language model that writes decks, the same text as [`llm_docs.md`](llm_docs.md).

## As a library

`mate` is also usable as a plain library, with the same API:

```python
from mate import Presentation

pres = Presentation("deck")
pres.new_slide("Built from Python")
pres.add_title()
pres.add_text("A paragraph added with *add_text*.")
pres.add_vspace(0.4)
pres.add_bullet_item("a bullet item")
pres.end_slide()
pres.write()  # deck.pdf
```

`write` also takes an output path, with the same formats as a figure; a raster one needs `{n}` in the name for the page number, `pres.write("talk-{n}.png", ppi=200)`.
