# Giving a presentation its own look

Colors, fonts and sizes are front matter. A background, a cover or drawings need
a template of the presentation's own: `custom_template.py` next to the Markdown
file, stacked on `flow` with `templates: [custom_template, flow]`.

## Fonts

```yaml
fonts: [Jost]          # families bundled with mate, loaded once named here
config:
  text.font: Jost
  title.font: Young Serif
```

Bundled families, beside the `flow` ones (Young Serif, Atkinson Hyperlegible):
sans Albert Sans, Archivo, Barlow, Bricolage Grotesque, Chivo, Geist, Host
Grotesk, Instrument Sans, Josefin Sans, Jost, Libre Franklin, Mulish, Nunito,
Rubik, Schibsted Grotesk; serif Bodoni Moda, ETBembo, Gentium Book Plus, Libre
Caslon Text, Newsreader 72pt, Old Standard TT, Spectral, Vollkorn; display
Anton, Big Shoulders Display, Bowlby One SC, League Gothic; hand Kalam, Shantell
Sans Informal; mono B612 Mono, Courier Prime, Fragment Mono, Geist Mono, IBM
Plex Mono, Martian Mono.

Every role has its own `.font`, `.fontsize`, `.fontweight` and `.color`: `text`,
`title`, `subtitle`, `h3` to `h6`, `cover.title`, `cover.subtitle`,
`cover.author`, `footer`, `math`, `code`. `math.font` takes a math font (`New
Computer Modern Math`, `Libertinus Math`). `table.*` and `code.inline.*` style
tables and inline code. `mate --info talk.md` prints every key with its value.

In a template, the class lists the bundled families it uses,
`fonts = ["Jost"]`, and `setup()` sets the roles.

Other families come from `font_paths: [./fonts]`, a folder of static `.ttf` or
`.otf` files, one per weight: a variable font draws one weight only.

## Grays and dark pages

`dark_gray` is the subtitles and the cover's date, `lightest_gray` and
`lighter_gray` the code block: shift them toward the new hue. Keep `red`,
`green`, `blue`... recognizable, since the slides name them. The palette's
`black` is the body text: on a dark page give `black` a light color and reverse
the grays.

## A template for this presentation

Start from this file, which builds as it is. Change the palette, and draw in
`_page` something that belongs to the subject.

```python
"""Coffee template: cream page with a sun on the cover."""

from __future__ import annotations

import functools

from mate import *


class PresentationTemplate(PresentationTemplateBase):
    cover_rule_y = -1.0  # height of the wave on the cover and section slides
    title_width = 8.0  # cover and section titles stop here, left of the drawing

    def setup(self) -> None:
        """Set the palette and the type."""
        config.colors.set_multiple(
            {
                "black": "#2A1C15",
                "flow.paper": "#FAF4E8",
                "flow.ink": "#4B2E1E",
                "custom_template.sun": "#D98E32",
            }
        )
        config.set_multiple({"cover.title.fontsize": 36.0})

    def background(self) -> Group:
        """Return the page for this kind of slide."""
        return self._page("cover" if self.current_slide.is_cover else self._slide_kind)

    @functools.cache
    def _page(self, kind: str) -> Group:
        """Return the page of a "cover", "section" or "content" slide."""
        W, H = config.slide_width, config.slide_height
        page = Group([self._backdrop(kind)])  # the page of flow, with its wave
        if kind == "content":
            page.add(Circle(0.3, pos=(6.9, 3.8), fill_color="custom_template.sun"))
        else:
            page.add(Circle(2.4, pos=(4.4, 1.2), fill_color="custom_template.sun"))
        return page

    def _display_title(self, title: str, color: str) -> Text:
        """Return the cover or section title, clear of the drawing."""
        return super()._display_title(title, color).set_max_width(self.title_width)
```

This is all `flow` does, with no need to open its source:

- **`self._backdrop(kind)`** is its page: the wave, a strip on the right edge
  (x 7.7 to 8) and a hairline at x = -7.35. The cover has a band of `flow.ink`
  under y = -3.65, a section slide one of `flow.paper` over y = 3.65, both a
  hairline at x = 7.25. For a page of your own, use
  `Rectangle(W, H, fill_color=...)` in its place.
- **Cover and section text** starts at x = -6.6. The title and subtitle end 0.55
  above `cover_rule_y` and grow upward; the authors and date, or the section's
  lead, start 0.6 below it. A long subtitle runs to x = 2.7: a list breaks it by
  hand, `subtitle: [First line, second line]`. Draw on the right, from x = 3 on,
  running off the edge if it suits.
- **Content text** covers x -6.9 to 7.15 and y -3.75 to 4.2. Keep the drawing to
  an edge or a corner, or faint enough to read over (`fill_opacity=0.1`).
- **The page number** sits at (-7.68, -4.2), in `footer.color`.
- **A mark that moves with the talk** is added to a copy of the cached page,
  which belongs to one group only:

  ```python
      def background(self) -> Group:
          """Return the page, with a dot that travels along the bottom."""
          slide = self.current_slide
          page = self._page("cover" if slide.is_cover else self._slide_kind)
          if slide.number is None or self._slide_kind == "section":
              return page
          x = -6.9 + 14 * slide.number / self.total_slides
          return Group([page.copy(), Circle(0.1, pos=(x, -4.2), fill_color="red")])
  ```

- **On a dark cover**, set `cover.title.color`, `cover.subtitle.color` and
  `cover.author.color`. The date is always `dark_gray`; color it here:

  ```python
      def add_cover(self, title: str, **props) -> Group:
          """Build the cover of ``flow`` with a light date."""
          members = super().add_cover(title, **props)
          members.children[-1].set_fill_color("flow.paper")  # the date comes last
          return members
  ```

- The front matter wins over the template: move the `colors:` of the
  presentation into `setup()`.

## Drawing with few lines

One strong shape, large and cropped by the edge, does more than many small
ones. Write one helper per motif and call it at several positions, sizes and
angles. Put the work in the cover; the content slides take a small echo of it.
Sixty lines of drawing are usually enough.

| element | |
|---|---|
| `Circle(r, pos=)`, `Ellipse(w, h, pos=)`, `Rectangle(w, h, pos=, corner_radius=)` | placed by their centre |
| `Line(a, b)`, `Polygon([p, ...])`, `Arc(r, start, sweep, circle_center=)` | by their points |
| `Curve([MoveTo(p), CubicTo(c1, c2, p), LineTo(p), Close()])` | a free shape; with no `Close()`, a line |
| `Text("a", pos=, fontsize=, font=, fill_color=)`, `Image("f.png", pos=, width=)` | |

Style: `fill_color`, `fill_opacity`, `stroke_color`, `stroke_width` (cm),
`stroke_opacity`, `stroke_dash`. The default is a black fill and no stroke; an
outline is `fill_opacity=0, stroke_width=0.05`. A color can be
`Gradient.linear("a", "b", angle=90)` or `Gradient.radial("a", "b")`.
`Group([...]).rotate(degrees, pivot=p)`, `.scale(s)` and `.shift((dx, dy))` move
a whole drawing. `add` takes one element; a list goes in `Group([...])`. Later
elements cover earlier ones.

Build with the command of `SKILL.md`, look at the cover, a section slide and
two content slides, and correct in one edit.

New commands, another title design, restyled code or tables:
[templates](templates.md) (`mate --skill templates`).
