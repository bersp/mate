# Drawings, floating elements and Python in a presentation

Contents: elements, style, placing, measuring, ids and draw order, grouping,
Python in a presentation, figure files, composing, regions, floating.

Python owns every coordinate here: a shape is an object placed by hand, in
centimetres from the slide centre. One element goes in a `> add` command, a
longer construction in a `python mate` fence, and a reusable drawing in a figure
file of its own.

```markdown
> add : Rectangle(1.7, 1.1, pos=(-1.4, -1.6), corner_radius=0.15, fill_color="accent1")
> add : Arrow((3.6, -1.6), (5.6, -1.6), stroke_color="dark_gray")
```

## The elements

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
| `Text("words")` | the source string | markup works here; `weight=`, `style=`, `letter_spacing=`, `stretch=`, `underline=True` and `strike=True` are keywords |
| `Image("f.png")` | the path | `width=` / `height=` in cm, `crop=(x, y, w, h)` in fractions of the file, `corner_radius=` as on a `Rectangle` (it clips the picture and leaves its box alone) |
| `Video("clip.mp4")` | the path | `width=` / `height=` in cm, `preview=` and the playback options of [reveals.md](reveals.md) |
| `Group([...])` | the children | takes `anchor=` and `align=`, never `pos=` |
| `Table(rows)` | a list of rows, or the pipe text | the options of [blocks.md](blocks.md) as keywords, `width` and `max_width` in cm; placed like a `Group` |
| `VSpace(h)`, `HSpace(w)` | the size in cm | draws nothing and holds a box |

`Rectangle`, `Circle`, `Ellipse`, `Text`, `Image` and `Video` sit at a `pos=` with an
`anchor=`, one of the nine anchor names. `Line`, `Polygon`, `Curve`, `Arc`
and `Arrow` carry their geometry as points in the frame they are added to and
take neither: the points are the position, and `move_to` relocates one. Every
element takes `id=` and `z_order=`.

## Style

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

The default is a solid black fill with no stroke; an outline is `fill_opacity=0,
stroke_width=0.05`. `Line` and `Arrow` fill nothing and take the stroke fields
alone. A `Curve` with no `Close()` is a line too, an `Arc` included: it fills
nothing unless given a fill, and it is stroked at `line.stroke_width` unless
given a `stroke_width`. Every field in the table is a constructor keyword; the
calls in the Placing table below are methods on the built element (`Rectangle(3,
1, fill_color="red").rotate(15)`), and `color=` is a span property, not a
keyword.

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
Gradient.linear("accent1", "white", angle=45)
Gradient.radial(("white", 0), ("black", "80%"), center=(0.5, 0.5), radius=0.6)
Gradient.radial("white", "black", focal_center=(0.35, 0.35), focal_radius=0.05)
Gradient.conic("red", "blue", "red", center=(0.5, 0.5), angle=90)
```

Centres and radii are fractions of the element's box. A radial gradient shows
its first stop on the circle of `focal_radius` around `focal_center`, which lies
inside the gradient's own circle. A conic gradient sweeps clockwise around
`center`, turned by `angle`; repeating the first stop at the end closes it
without a seam.

## Placing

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

## Measuring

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

## Ids, hiding and draw order

`id="key"` on any element registers it for `> modify`, `> reveal` and `> hide`.
`set_hidden(True)` holds the box and draws nothing.

Every element of a slide is placed on its own and the whole set is sorted
together by `z_order`: higher covers lower, ties keep insertion order, and
everything starts at 0. A value set on a group cascades to every descendant that
carries none. A label coming out under an arrow drawn later is fixed by a
`z_order` on the label or on the group holding it.

## Grouping and stacking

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

## Running Python in a presentation

A longer construction goes in a `python mate` fence, which runs with the `mate`
API in scope and the presentation as `self`. The namespace persists across
fences in the presentation. A name a fence defines is visible, from the line
after the fence on, to the arguments of a `>` command, the options of a fence
and the properties of a span (`> vspace : gap`, `[word][color=accent]`).
`> adjust slide count` is read before the presentation builds and takes a
whole number.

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
setting partway through a presentation:

````markdown
```python mate
config.set("text.fontsize", 8)
self.layout.get("content").set_anchor("center")
```
````

The two lines above differ in reach:

- A `config` value is read by each element as it is built: the change applies to
  the content after the fence and holds for the rest of the presentation (the
  config is process-global). Write the old value back when the change is meant
  for one slide.
- A region's anchor, size or gap is read when the slide is arranged, at the end
  of the slide: the change applies to the whole slide, content above the fence
  included. A paragraph takes its wrap width from the region when it is added: a
  width set in the fence reaches the paragraphs after it. The gap between a
  paragraph's wrapped lines is the `text.line_gap` config value, apart from the
  region's gap. The anchor resets when the next slide opens
  (`set_anchor_default` makes it the presentation's default instead); size and
  gap hold for the rest of the presentation. Write the old value back when the
  change is meant for one slide.

## Figure files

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
picture: palette names resolve against the presentation and ids inside the file
answer to `> modify`. `mate talk.md --figure scene.py` runs the file as a script
under the presentation's front matter, and its `write` compiles a standalone
preview against the presentation's palette. A bare `python scene.py` runs it
against the base palette, where a colour a template or the front matter adds
(`flow.ink`, a `colors:` entry) does not resolve: a figure using one is
previewed with `--figure`.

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

## Composing a drawing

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

## Regions

Every element is either stacked in a region or floating at a fixed position.
The region is the default: a stacked element is placed when the slide is
arranged and follows the content above it when that changes, and a floating one
keeps the coordinates it was given. Floating is for the cases where the position
is the point (a stamp in a corner, a label on a drawing), not a way to take
control of an ordinary block.

The default layout carries `title`, `footer`, `left_margin`, `right_margin`,
`content` (active by default), `full` and `full_with_margins`. A template adds
and resizes regions, and the REGIONS block of `mate --info talk.md` prints the
centre, size, anchor and gap of every one the presentation has.

Under `flow`, `content` spans x [-6.9, 7.15] and y [-3.75, 2.8], anchored
`top-left` with a 0.29 cm gap. `> draw layout` outlines and names every region
on the slide while a grid is being tuned; it comes out before the presentation
is done.

A region stacks its content from its anchor, top to bottom, with `arrange_gap`
between elements. The nine anchors are `top-left`, `top-center`, `top-right`,
`center-left`, `center`, `center-right`, `bottom-left`, `bottom-center`,
`bottom-right`. The anchor's horizontal half also aligns every stacked block
inside the region: under `center` each paragraph and bullet is centred on its
own line, under `center-left` the stack is centred vertically and the blocks
stay left-flush. A block's own `align` overrides that for the block alone.

## Floating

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
