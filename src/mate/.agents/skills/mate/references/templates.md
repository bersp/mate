# Writing a template: hooks, commands, code and tables

Contents: a whole template, its rules, hooks, commands, fences, directives,
per-slide state, titles that fit, helpers, code, tables.

A template for one talk starts from the file in [look](look.md). This page is
for what goes past its colors, background and cover.

The installed package answers what this page leaves out. Docstrings come first
(`python -c "import mate; help(mate.Text)"`), then the source, in the folder
`python -c "import mate; print(mate.__path__[0])"` prints:

| question | file |
|---|---|
| what a command or a hook does, and its arguments | `core/template.py` |
| every config key and its default | `config.py` |
| an element's arguments and setters | `elements/<type>.py` |
| regions, grids, anchors | `composition/layout.py` |
| worked templates | `templates/` |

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
                "text.font": "Libertinus Serif",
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
  front matter values win over template values.
- A template's own colors and config keys are namespaced with the template's
  name (`my_template.accent`), which lets a presentation re-tint them and keeps
  stacked templates from colliding. The template name cannot collide with a core
  config namespace.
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
  line of description each. `mate --info` lists them, and a presentation naming
  a property no template declares raises before `on_directive` runs.
- The methods a `> command` line calls are declared the same way, in
  `commands = {"dark_slide": "give this slide the dark backdrop"}`: the method
  name and one line of description. A line naming an undeclared method
  raises. Hooks and helpers stay undeclared, and a `python mate` fence calls any
  method through `self`.
- The `h3` to `h6` roles carry their own `.font`, `.fontsize` and `.color` and
  do not follow `text.*` or `title.*`: a template that changes the
  presentation's type sets them too, or an in-body heading comes out in the base
  family.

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
`self.dispatch_block(block)` renders any block as it is drawn outside the fence,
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
`write()` checks against the presentation's `#` headings at the end of the
build; a hook slide left counted fails that check. `is_cover=True` marks the
slide as a cover, which `background()` reads, and a cover is uncounted on its
own. From the presentation, `> adjust slide count : -1` moves the counter the
way a slide duplicated by hand needs: the copy takes the number of the original
and the total follows, with no reveal machinery involved. The `super()` call
keeps the base behaviour, which handles `cover: True` and ignores every property
no template reads.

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

A cover property arrives as a text, or as a list of texts when the presentation
wrote a list (`author: ["Ana Pérez", "Luis Gómez"]`): `add_cover` handles both.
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
| `self.add_list_item(item, symbol=None, spacing=None)` | one parsed `ListItem` rendered as usual, with another symbol or gap |
| `self.cap_height()` | the height in cm of a capital in the body font, which is the height of one line of body text |
| `mono_metrics(font, fontsize, fontweight)` | the advance width and cap height in cm of one character of a monospace font; imported from `mate.elements.code` |

To restyle code blocks, subclass `Code`, replace `build()`, and override
`add_code` to instantiate it. `build()` owns the whole geometry and returns every
element the block draws, in a frame whose origin is the block's top-left corner,
which makes copying it the way to start: take the whole method from
`elements/code.py`, or from a built-in template that already subclasses `Code`,
paste it into the presentation's template and edit the copy. A line of code is a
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
