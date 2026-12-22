# Text, math, code and tables: every option

Contents: spans, math, lists, code, tables.

## Styling spans

Markdown's link syntax carries properties in the second bracket pair, written as
Python keywords:

```markdown
A [red word][color="red"] and [a smaller, faded one][fontsize=8, opacity=0.4].

This whole paragraph is gray. [[color="gray", fontsize=9]]
```

`[[...]]` anywhere in a block applies to the whole block. Spans nest, and they
work inside math. Inside the parentheses of a math function a span covers one
whole argument, `frac([a][id="n"], b)`, and is not nested in another span.

| property | example |
|---|---|
| `color` | `color="red"` (palette name or hex) |
| `opacity` | `opacity=0.4` |
| `fontsize` | `fontsize=8` (points) |
| `font` | `font="Young Serif"` |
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

## Math is Typst, not LaTeX

`$x^2$` is inline math inside a line of text. `$$ ... $$` is display math and
takes lines of its own, delimiters included:

```markdown
The inline form $x^2 + y^2 = r^2$ sits in the running text.

$$
integral_0^oo e^(-x^2) dif x = sqrt(pi) / 2
$$
```

A display equation is centered. The `math.align` config key moves every equation
in the presentation; a `[[align="left"]]` inside one moves that one:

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
| constants | `planck` is ħ (`hbar` raises) |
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

## Lists

Standard Markdown, bullets and numbered lists alike. Nesting picks the next
bullet symbol from `list.bullet.symbols`; a numbered item carries its number at
the body size. A list item can hold further blocks (paragraphs, images, math,
`> pause`) indented under it, and they land in the item's text column.

## Code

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
roles left out stay as they are; a key that is none of the seven raises.
That merge is the fence option's. The `code.theme` config key, set from the
front matter or a template, is the whole mapping: a value with fewer than seven
roles leaves the missing ones unstyled, and an unknown key is ignored.

Inside a fence everything is verbatim except two constructs: `[body][props]`
spans (only when the second bracket reads as keyword properties; `a[i][j]`
stays code) and `||` reveal markers. `\||` writes a literal `||`.

Inline code is a backtick span in running text. It is set in Typst's own
monospace font and in the color of the text around it until the `code.inline.*`
config keys say otherwise (`code.inline.font`, `code.inline.color`,
`code.inline.bg_color`).

## Tables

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
| `header_case` | `"upper"` or `"lower"` sets the header's words in that case, whatever the presentation wrote |
| `bg_color`, `stripe_color` | a fill behind the whole table, and one behind every second body row |
| `corner_radius` | rounds the fills and the frame of a grid |
| `padding_x`, `padding_y` | the cm between a cell's text and the cell's edges |
| `font`, `fontweight`, `fontsize`, `color` | the type of the cells |
| `region`, `align`, `id`, `z_order` | as on any block |

Every option from `column_align` down to `color` has a `table.<option>` config
key that sets it for the presentation. An unknown option raises with the full
list.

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
