---
name: mate
description: Create, theme and edit presentations (slides, decks, talks, lectures) with mate, a tool that builds a Markdown file into a PDF, PNG or HTML presentation. Use when the user asks for a presentation or slides, or when working on a presentation built with the `mate` command (PyPI package `yerba`).
---

# Writing presentations with mate

A presentation is one Markdown file. `mate talk.md` writes `talk.pdf` next to it
in about a second. `#` opens a slide, content is plain Markdown, and three
extras cover the rest: `> command` lines, `[span][props]` markup and fenced
blocks. The look (fonts, colors, background, cover) belongs to the template.

## How to work

1. **Material.** Use the notes, data and images the user gives, and look at the
   images first. With a topic and no notes, write the content yourself and say
   which facts came from you. Ask only for what blocks the work.
2. **Write the whole presentation in one go**, with a palette from its subject
   in the front matter ("The look"). This guide has what a presentation on
   `flow` needs: no need to list or test anything first.
3. **Build and look in one step.** From the presentation's folder (image paths
   resolve from there), one command runs the checks, puts every page in one
   image and builds the PDF:

   ```bash
   mate talk.md --warn --sheet --out .mate_cache && mate talk.md
   ```

   Send the reading of `.mate_cache/talk-sheet.png` together with the command. A
   mistake in the presentation stops the build with its line and the fix. Check
   each overlap warning on the image: a label wider than its box is reported in
   the same words as two shapes that overlap on purpose. For a page at full
   size, `mate talk.md --png --out .mate_cache` writes `talk-1.png`,
   `talk-2.png`... (`talk-01.png` from ten pages on).
4. **Fix everything in one edit** and repeat the command. One round is normal. A
   second is for a defect the audience would notice: text over text, something
   cut, an unreadable label. A short last line alone is not worth a round.
5. **Finish**: the PDF is already built. Tell the user what to check.
   `.mate_cache` is a cache and stays. Videos and animations play only in the
   HTML file, and the PDF shows a still of each: a presentation with any of them
   is also built with `mate talk.md --html`.

A later request (a new slide, a bigger text) is the same loop: one edit, one
command, one look at the pages it touches.

`mate --info talk.md` lists every config key, color, command, region and font.
Run it only for a name that is not in this guide; a wrong name stops the build
with the valid ones in the message.

## References

What this file covers needs no other. Read one of these before writing what it
covers. `mate --skill look` prints the first one, and the rest work the same way:

| file | for |
|---|---|
| [look](references/look.md) | a template for the presentation: its own background, cover, fonts |
| [drawings](references/drawings.md) | drawings beyond the recipes below, floating elements, figure files |
| [blocks](references/blocks.md) | every option of tables and code, rarer spans and math |
| [reveals](references/reveals.md) | a reveal beyond `> pause` and `\|\|`, animations, videos |
| [templates](references/templates.md) | new commands, fences or directives, restyled code or tables |

## A presentation

````markdown
---
templates: [flow]
config:
  text.fontsize: 12
---

#>
> cover: True
> title: Mixing in a stratified layer
> subtitle: Direct numerical simulation of the transition
> author: [Ana Pérez, Luis Gómez]
> date: March 2026

# Two regimes, one control parameter

> region : "content", anchor="center-left"

- Above $"Ri" = 0.25$ the buoyancy flux **saturates**.

> pause

- Below it the layer overturns within one turnover.

> vspace : 0.5

The transition is what the next slides isolate. [[color="accent1"]]

#>
> section: The runs
> subtitle: Three resolutions, one forcing

# The spectrum

> grid : [["text", "fig"]], hgap=0.6, width_ratios=[1, 1.4]
> region : "text", anchor="center-left"

- Energy peaks at the forcing scale.
- The slope holds in [both runs][color="red", weight="bold"].

> region : "fig", anchor="center"
> add image : "figures/spectrum.png", width="100%"

# The balance

> region : "content", anchor="center"

$$
(dif E) / (dif t) = P - epsilon - B
$$

> vspace : 0.6

Production feeds the range; dissipation drains it. [[align="center", color="dark_gray", fontsize=10]]

# The runs

```markdown table : width="100%", rules="rows"
| Run | Resolution | Ri |
|:--|:-:|--:|
| A | $512^3$ | 0.12 |
| B | $1024^3$ | 0.25 |
```
````

- **Front matter**: `templates`, `config`, `colors`, `fonts`, `font_paths`. Its
  values win over the template's.
- **`#>` directives** act between slides. `cover: True` builds the cover, from
  `title`, `subtitle`, `author`, `date` and `logos` (`logos: ["a.png"]`). Under
  `flow`, `section:` opens a section slide with `subtitle:` as its lead. A value
  in brackets is a list, set one item per line; a text that is itself in
  brackets, or an item holding a comma, takes quotes.
- **`##`** right under the title is the slide's subtitle; `###` to `######` are
  headings inside the body.
- A code block is a fence with its language and options:
  ```` ```python : title="solver.py", numbers=True ````.
- `flow` is the template to use unless the user names another. `mate --info`
  describes the others in a line each, and `mate --info talk.md` lists the
  colors, regions and directives of the one the presentation names.

## Commands

A blockquote line calls a command: `> name : python, arguments=here`. Leave a
blank line between a command and the paragraph after it.

| command | what it does |
|---|---|
| `> pause` | opens a reveal step: what follows shows on the next page |
| `> vspace : 0.5` | cm of space in place of the region's gap |
| `> region : "name", anchor="center"` | content goes to that region; the anchor lasts for this slide |
| `> grid : [["a", "b"]]` | splits the active region into named regions; `hgap`, `vgap`, `width_ratios`, `height_ratios`, `anchors={"b": "center"}`. Rows go top to bottom, and a repeated label merges its cells |
| `> add image : "f.png"` | `width`/`height` in cm or `"80%"` of the region, `region`, `crop=(x, y, w, h)` in fractions from the top left, `corner_radius`, `id` |
| `> add text : "words"` | text with constructor options: `region`, `align`, `fontsize`, `weight`, `fill_color` |
| `> add : Circle(0.5, pos=(6, 3))` | any element, at its own position |
| `> add video : "clip.mp4"` | placed like an image; the options are in [reveals](references/reveals.md) |
| `> animate : "id", shift=(3, 0)` | moves or changes the element with that `id`; see [reveals](references/reveals.md) |

Anchors are `top-left` ... `center` ... `bottom-right`: a vertical half (`top`,
`center`, `bottom`) and a horizontal one (`left`, `center`, `right`).

Coordinates are cm from the slide's centre, x right and y up, on a 16 x 9 cm
slide. Under `flow`:

| | |
|---|---|
| region `content` | x -6.9 to 7.15, y -3.75 to 2.8 (14 x 6.5 cm), from the top left |
| title | one line of about 40 characters; a bold sans fits fewer |
| sizes in points | text 11, title 19, `##` 10.5, math 11, table 10, code 8.5 |
| a line of text | about 70 characters across the slide at 12 pt, 30 in half of it |
| a full slide | 11 lines at 12 pt |

## Text and math

`[words][color="red", weight="bold"]` styles a span, and `[[align="center"]]` at
the end of a block styles the whole block. Properties: `color`, `opacity`,
`fontsize` (points), `font`, `weight`, `style`, `underline`, `strike`, `align`
(the block in its region), `text_align` (the lines in the block), `max_width`
(cm), `id`.

Colors are palette names: `red`, `orange`, `yellow`, `green`, `aqua`, `blue`,
`purple`, `accent1`, `accent2`, `black`, `darkest_gray`, `darker_gray`,
`dark_gray`, `gray`, `lighter_gray`, `lightest_gray`, `white`. A new color gets a
name in the front matter's `colors:`, and the slides use the name.

Math is [Typst](https://typst.app/docs/reference/math/), not LaTeX. `$x$` is
inline; `$$` stands alone on the lines before and after a display equation.

| intent | write |
|---|---|
| fraction, literal slash | `a / b` or `frac(a, b)`, `a \/ b` |
| integral, sum, limits | `integral_0^oo`, `sum_(i=1)^n`, `max_(p in P)` |
| greek, operators | `epsilon`, `partial`, `approx`, `prop`, `->`, `oo`, `times`, `dot` |
| accents, vectors | `hat(x)`, `overline(x)`, `dot(q)`, `bold(upright(v))`, `cal(L)` |
| words, units | `"Re"_lambda`, `T_"hot"`, `15 thin "cm"` |
| ħ, transpose | `planck`, `x^tack.b` |

A reveal marker `||` inside a text, an equation or code shows the part after it
one step later. In an equation it goes outside every parenthesis:
`a || <= frac(b, c)`. A line holding only `||` between two table rows does the
same for the rows below it.

## Slides that work

- **One idea per slide**, with a title that states it. Split a slide in two
  before shrinking its text.
- **Size the text once**, in `text.fontsize`: 12 or 13 for short bullets, 11 for
  dense slides. Equations and tables keep their own size: set `math.fontsize`
  and `table.fontsize` too, equal to it or a point larger.
- **Balance short content**: a stack under half the region's height gets
  `anchor="center-left"` (text) or `"center"` (one equation, a table, a figure).
  A full one keeps the default.
- **Text beside a figure** goes in a grid, as above, with short lines: a column
  narrower than a third of the slide wraps every sentence.
- **A figure over its caption** is sized by height, `height="80%"`, and the
  caption takes what is left: an image given a width alone can run off the
  slide.
- **`> pause`** goes between the parts of an argument, not between every bullet.
- **Show, when there is something to show**: a table, three numbers, a figure, a
  process. A presentation of only bullets is missing one; a drawing on every
  slide is too much. The recipes below cover most cases.
- **A number and its unit** stay together with a non-breaking space (U+00A0)
  between them, which matters in a narrow column.
- Body text stays plain; color and bold mark the one word that matters.
- No animations unless asked.

## Drawing recipes

A `python mate` fence draws with shapes placed by hand, in cm; `self` is the
presentation. The data changes, the geometry stays: these fit `flow` as they are,
centred in the content area. On a slide with text too, put the text above or
below with `> vspace`, or move the `y` values.

````markdown
```python mate
# big numbers with their labels
numbers = [("3 to 4", "years before a tree gives fruit"), ("9", "months from flower to cherry"), ("1", "harvest a year")]
for i, (number, label) in enumerate(numbers):
    x = (i - 1) * 4.7
    self.add_element(Text(number, pos=(x, 0), anchor="bottom-center", fontsize=44, weight="bold", fill_color="red"))
    self.add_element(Text(label, pos=(x, -0.5), anchor="top-center", max_width=3.8, text_align="center"))
```

```python mate
# steps of a process
steps = [("Grow", "3 to 4 years"), ("Pick", "one season"), ("Dry", "1 to 4 weeks"), ("Roast", "10 minutes")]
pitch = 14 / len(steps)
for i, (name, note) in enumerate(steps):
    x = (i - (len(steps) - 1) / 2) * pitch
    self.add_element(Circle(0.5, pos=(x, 0.4), fill_color="flow.ink"))
    self.add_element(Text(str(i + 1), pos=(x, 0.4), fontsize=15, weight="bold", fill_color="white"))
    self.add_element(Text(name, pos=(x, -0.5), anchor="top-center", weight="bold"))
    self.add_element(Text(note, pos=(x, -1.05), anchor="top-center", fontsize=10, max_width=pitch - 0.3, text_align="center", fill_color="dark_gray"))
    if i:
        self.add_element(Arrow((x - pitch + 0.5, 0.4), (x - 0.5, 0.4), stroke_color="gray"))
```

```python mate
# horizontal bars
bars = [("Fresh", 55, "red"), ("Dried", 11, "green"), ("Roasted", 2, "orange")]
for i, (name, value, color) in enumerate(bars):
    y = 1 - i * 1.3
    length = 7.5 * value / max(value for _, value, _ in bars)
    self.add_element(Text(name, pos=(-2.2, y), anchor="center-right"))
    self.add_element(Rectangle(length, 0.8, pos=(-2, y), anchor="center-left", fill_color=color))
    self.add_element(Text(f"{value}%", pos=(length - 1.8, y), anchor="center-left", weight="bold"))
```

```python mate
# boxes and arrows: the labels wrap inside their box
def box(label, x, y, color="flow.ink", w=3.2, h=1.1):
    self.add_element(Rectangle(w, h, pos=(x, y), corner_radius=0.15, fill_color=color))
    self.add_element(Text(label, pos=(x, y), fontsize=11, weight="bold", fill_color="white", max_width=w - 0.3, text_align="center"))

def link(start, end, label="", side="top"):
    arrow = self.add_element(Arrow(start, end, stroke_color="dark_gray"))
    if label:
        self.add_element(Text(label, fontsize=10, fill_color="dark_gray").next_to(arrow.point_at(0.5), side, gap=0.15))

box("Evaporator", -5, 0, "blue")
box("Compressor", 0, 0)
link((-3.4, 0), (-1.6, 0), "vapour")
link((0, 2.1), (0, 0.55), "electricity", "right")
```
````

`box` and `link` stay defined for the rest of the presentation. A label on an
arrow needs 2 cm between the boxes. An arrow stops 0.15 cm short of its two
points; with `gap=0` it reaches them, to continue a `Line` around a corner.
Shapes take `fill_color`, `fill_opacity`, `stroke_color`, `stroke_width` (cm)
and `corner_radius`; `color=` is for spans only.

## The look

`flow` paints with a few named colors. Set them in the front matter from the
subject of the talk:

```yaml
colors:
  flow.paper: "#F3E9DC"        # the page, and the text on section slides
  flow.ink: "#4B2E1E"          # edge, cover band, section slides, ###, table header
  flow.title: "#2E1A12"        # titles, authors, page number
  flow.wave: "#A8713A"         # the wave
  flow.wave_on_ink: "#E3B27A"  # the wave on section slides
  black: "#2A1C15"             # body text
  red: "#A8332A"               # any palette name is re-tinted the same way
```

When the user asks for more (a background, a cover, "adapt the template to the
talk"), write a template next to the presentation: read
[references/look.md](references/look.md), which has the file to start from.

## Errors that build without a message

- A fence that holds another fence needs more backticks than the inner one.
  With the same number, the slides after it vanish. Count the slides in the log.
- `$$` inside a line of text is not display math.
- A `$` in running text opens math: write a dollar sign as `\$`.
- `||` inside `**bold**` leaves the asterisks on the page.
- Every table row opens with `|`, and an empty cell is `| |`.
- A title too long for its region is set smaller than its neighbours: shorten
  it, or move the second half to `##`.
