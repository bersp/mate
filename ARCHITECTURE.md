# mate — architecture

A Python-driven presentation tool.

## Design principles

1. **All logic in Python.** The backend is dumb: it receives "draw this here" and "measure this" instructions.
2. **Backend-agnostic.** To add another backend (LaTeX, SVG, canvas, etc.) only `backends/` is touched. The rest of the project knows nothing about Typst syntax.
3. **Uniform bbox.** Every `Element` (text, shapes, lines, ...) exposes `(x, y, w, h)` in cm, where `(x, y)` is the geometric **centre** in slide coordinates. Without this there is no coherent layout.
4. **Lazy, cached measurement.** Measuring runs an in-process Typst query (embedded fonts plus the project `fonts/` directory, no system-font scan); results are cached until something changes.

## Folder structure

```
mate/
├── __init__.py        # public re-exports
├── cli.py             # `mate <deck.md> [--warn] [--png | --html] [--out DIR] [--figure FILE]` / `mate --info` / `mate --llm-docs` / `mate --version` entry point; a build writes `<deck>.pdf`, one `<deck>-<n>.png` per page with `--png`, or `<deck>.html` with `--html`, and logs a notice when the daily PyPI check (cached under ~/.cache/mate) found a newer release. A mistake in the deck (a `ValueError`, a `TypstError`, or any exception raised in the code of a `python mate` block) is logged as `<deck>:<line>: slide <n> (<title>): <message>` and exits with status 1; any other exception keeps its traceback
├── config.py          # process-global `config` singleton (slide size, color palette)
├── log.py             # process-global `mate` logger
├── cache.py           # `CACHE_DIR`, the `.mate_cache/` directory of the files a build regenerates
├── pyproject.toml
├── core/              # primitives and central abstractions
│   ├── vec.py
│   ├── animation.py
│   ├── authoring.py
│   ├── element.py
│   ├── drawable.py
│   ├── gradient.py
│   ├── registry.py
│   ├── slide.py
│   ├── directive.py
│   ├── template.py
│   ├── presentation.py
│   └── figure.py
├── elements/          # concrete visual element types
│   ├── code.py
│   ├── group.py
│   ├── image.py
│   ├── picture.py
│   ├── shapes.py
│   ├── spacing.py
│   ├── text.py
│   └── video.py
├── parser/            # Markdown → parsed document (front matter, directives, slides); every block and slide carries the line of the deck file it opens on
│   ├── ir.py
│   ├── markdown.py
│   ├── markup.py
│   └── serialize.py
├── backends/          # backend-specific renderers/measurers
│   └── typst/
│       ├── markup.py
│       ├── renderer.py
│       ├── measurer.py
│       └── svg.py
├── html/              # the HTML output: one file holding the SVG pages, a viewer, and the videos
│   ├── document.py
│   ├── viewer.js
│   └── viewer.css
├── composition/       # spatial layout built on top of core + elements
│   ├── arrange.py
│   ├── checks.py
│   ├── layout.py
│   └── utils.py
├── templates/         # built-in presentation templates
│   ├── simple.py
│   └── flow.py
├── fonts/             # bundled font families, one directory per family
├── docs/              # user-facing reference (README.md) and the guide for language models (llm_docs.md)
└── .mate_cache/       # regenerated artifacts (measurement, video previews); safe to delete
```

## Coordinate system

Slide coordinates are in centimetres with origin at the slide's **visual centre**, `+x` pointing right and `+y` pointing up (mathematical convention). A slide of size `(W, H)` therefore spans `x ∈ [-W/2, +W/2]` and `y ∈ [-H/2, +H/2]`. A `Vec(0, 0)` placed with the default `anchor="center"` lands at the centre of the slide.

This convention applies everywhere in the Python model: `_pos`, `_bbox`, the values inspected by `arrange`, `move_to`, `shift`, `center`, etc. Typst's native page coordinates are y-down with origin at the top-left; the renderer applies the user→Typst transform (`dx = _pos.x + W/2`, `dy = H/2 - _pos.y`) at emission time so user `(0, 0)` lands at the Typst page centre. The measurer keeps its aux doc in raw user-coords — only the inline `here().position().x` probe is read back, and it returns the user-x directly.

## Model

### `core/vec.py` — `Vec`

A 2D `np.ndarray` subclass with `.x` and `.y`. Use it whenever something has "two coordinates" (position, size, center). Inherits numpy arithmetic and broadcasting for free.

### `core/element.py` — `Element`

Base class of **everything** that appears on a slide. Attributes:

| Attribute | Meaning |
|---|---|
| `pos` | Stored anchor point `Vec` in slide coordinates (cm). Public, read via property; writes go to `_pos`. Never measures. |
| `_pos` | Storage backing `pos`. Internal hot paths (`_translate`, backend) read/write this directly. |
| `anchor` | Which point of the bbox sits at `_pos`. One of the nine `Anchor` strings: `"top-left"`, `"top-center"`, `"top-right"`, `"center-left"`, `"center"` (default), `"center-right"`, `"bottom-left"`, `"bottom-center"`, `"bottom-right"`. Resolved into `(h_mul, v_mul)` multipliers by `anchor_offsets(anchor)` such that the bbox centre is offset from `_pos` by `((0.5 - h_mul) * w, (0.5 - v_mul) * h)`. Under y-up slide coords, `v_mul = 1` for `"top-*"`, `0.5` for `"center-*"`, `0` for `"bottom-*"`. |
| `_anchor` | Storage backing `anchor`. |
| `center` | Visual bbox center `Vec`. Property: fast path returns `_pos` when `_anchor == "center"` and the element is not inline; otherwise measures. `Group` overrides it to always return the union-bbox center. |
| `placement` | `"fixed"` (drawn with the body's `_anchor` point at `_pos`), `"inline"` (flows in parent's content), or `"omitted"` (not rendered, not measured). |
| `parent` | Owning `Element` (set automatically when adopted via `_take_children`); `None` for root elements directly attached to a `Slide`. |
| `hidden` | If `True`, the element takes space but is not drawn. Propagates through ancestors via `get_effective_hidden()` — `hidden=True` on a Group hides the whole subtree at render time. |
| `opacity` | Opacity of everything the element draws, in `[0, 1]`; `None` draws at 1. It multiplies `fill_opacity` and `stroke_opacity` in the backend. `set_opacity` writes it on every descendant, like the `Drawable` bulk setters. A `Picture` is drawn at 0 (hidden) or 1; one in between raises at render time, outside the frames of an animation. |
| `z_order` | Draw order among the elements placed on a slide: a higher value covers a lower one, and equal values keep the order the elements were added in. `None` (default) inherits from the nearest ancestor that carries one, resolved by `get_effective_z_order()`. |
| `children` | List of sub-`Element`s. Forms a tree. |
| `angle` | Rotation of the element's own body about its centre, in degrees counterclockwise (slide coords are y-up). The backend emits the matching `#rotate`; the measured bbox grows to the rotated extents. Inert on a `Group` (no body of its own). |
| `scale_factor` | Uniform scale of the element's own body about its centre. The backend emits the matching `#scale`; the measured bbox reports the scaled size. On a `Group` (no body of its own) it records the accumulated rigid factor read by `set_scale`. |
| `_mid` | Globally unique id, used by the backend for metadata. |
| `_bbox` | Cached `(x, y, w, h)` or `None` (not measured). `(x, y)` is the geometric **centre** in slide coords (y-up); `w` and `h` are positive extents. Edges: `left = x - w/2`, `right = x + w/2`, `bottom = y - h/2`, `top = y + h/2`. |

Public API: `move_to / shift / next_to / set_anchor / rotate / scale / set_scale / get_bbox / get_anchor_point / get_width / get_height / get_bbox_center / copy` plus the `pos`, `anchor`, and `center` properties. The module-level `bbox_anchor_point(bbox, anchor)` resolves an anchor on any centre-based `(x, y, w, h)` box; every anchor point in the project (element, group union, region) goes through it. Movement (`move_to` / `shift`) forces `placement = "fixed"` and invalidates the bbox cache of the whole tree.

All `Element` constructor parameters (`pos`, `anchor`, `placement`, `id`) are **keyword-only** — subclasses keep their intrinsic positional args (`Rectangle(width, height, ...)`, `Circle(radius, ...)`, `Text(source, ...)`, `Group(children, ...)`) but everything else flows as `**kwargs`. The split is enforced by the `*` in each `__init__`.

- `move_to(p)` — sets `_pos = p`. Reads the current visual anchor point via `_current_anchor_point()` (no measurement for fixed non-Group; measures for inline or Group), and translates every fixed descendant by `p - <old anchor point>` so the subtree moves as a unit.
- `shift(d)` — adds `d` to `_pos` (accumulates over repeated calls). When the element is `"inline"`, freezes `_pos` to its measured anchor point first, so the increment is taken from the flowed position. Same propagation: every fixed descendant gets `+= d`. A fragment inside a math run has no independent bbox: `shift` accumulates `d` into `offset` and stays in the equation, where the backend renders it as an in-place `#move` (the fragment's original slot is kept).
- `next_to(target, side, align=, gap=)` — places this element's box against one side of `target`'s box; a `VecLike` target is taken as a box of zero size. `_SIDE_CONTACTS` maps `(side, align)` to the pair of anchor points brought into contact and the direction the gap opens along; the element then travels through `move_to`, which leaves `_anchor` and `offset` untouched. `gap` defaults to the `arrange.gap` config value. Both boxes are measured in one pass when either is cold.
- `set_anchor(anchor)` — changes `_anchor` without modifying `_pos`. The visual position shifts so the new anchor point sits at the same coordinate. Invalidates the bbox cache.
- `rotate(angle, pivot=None)` — rotates this element and its fixed subtree rigidly by `angle` degrees counterclockwise about `pivot` (default: the element's own centre). `_place_roots` gathers the nodes that get their own `#place` (this element plus every fixed descendant); each one re-orients by `angle` about its centre and revolves about `pivot`, giving a `Group` a single rigid turn. A piece whose centre coincides with the pivot spins in place: its position, anchor, and placement stay untouched, and an inline run stays in flow (the path a per-run `rotate=` markup property takes). A piece that the revolution displaces becomes `"fixed"`, re-anchored to `"center"` at its revolved point. `Group` nodes carry no body of their own and move through their descendants. A fragment inside a math run has no independent bbox: `rotate` accumulates its `angle` and returns without measuring, and the backend emits the rotation inside the equation.
- `scale(factor, origin=None)` — scales this element and its fixed subtree rigidly by `factor` about `origin` (default: the element's own centre), compounding over repeated calls. Each `_place_roots` node multiplies its `scale_factor` and maps its centre to `origin + factor * (centre - origin)`, giving a `Group` a single rigid enlargement. A piece whose centre coincides with `origin` scales in place: its position, anchor, and placement stay untouched, and an inline run stays in flow. A piece the mapping displaces becomes `"fixed"`, re-anchored to `"center"` at its mapped point. A fragment inside a math run accumulates its factor and scales within the equation. `set_scale(factor, origin=None)` is the absolute form: it applies `factor / scale_factor`, landing on `factor` times the original size.
- `get_width()` / `get_height()` — return bbox width/height in cm; shape primitives override with their intrinsic values under the element's own transforms (no measurement): `_transformed_extents` applies the scale factor and the rotated-box extents (`w' = w|cos| + h|sin|`, `h' = w|sin| + h|cos|`); the fast path and the measured bbox agree.
- `get_bbox_center()` — always measures (cache miss → Typst query) and returns the bbox center. Use `center` when the cheaper fast path is enough.

**Inline → fixed freeze.** Inline elements have no anchor of their own — their visible position only exists after Typst lays them out. The freeze captures the current anchor point (`_current_anchor_point()` derives it from the measured bbox and the anchor's offsets) and stores it in `_pos` before applying the increment, which makes `shift((0, 0))` a true visual no-op. The cost is one measurement when the bbox cache is cold.

**Movement propagates by default.** Mutating an element's position translates every fixed descendant by the same delta (`_translate` walks the subtree). `"inline"` descendants are not touched (their `_pos` is meaningless under flow), but the recursion descends through them so fixed grand-descendants follow too.

**Cache invalidation is geometric only.** Three routines cover it, each clearing `_bbox` through `_clear_bbox_subtree`:

- `_apply_translation_to_bbox_cache(delta)`: a pure translation (`move_to` / `shift` on an already-fixed element) moves every descendant's cached bbox by `delta` and drops the ancestors'; the subtree keeps its cache.
- `_invalidate_subtree_and_ancestors()`: a content-dependent change that leaves sibling flow untouched (`set_anchor`) re-measures the subtree and its ancestors.
- `_invalidate_tree()`: a size change or an inline→fixed transition shifts the flowed `x` of inline siblings, dropping the whole tree. The intrinsic-size setters (`set_width`, `set_height`, `set_radius`, `Image.set_crop`, `Image.set_mask`), `rotate`, `scale`, and the freeze inside `shift` take this path.

Visual-only mutators (color, opacity, stroke, hidden) leave the cache alone, since they do not affect typesetting size.

**Placement semantics.** The renderer skips `"omitted"` elements at every level. `"inline"` only makes sense as a descendant of a fixed element — at the slide root it is treated like `"omitted"` for rendering, since there is no parent flow to participate in. The parser in `Text` produces `"inline"` subs by default; users opt into placement explicitly with `move_to` or `shift`.

**`Group.center` and `Group._current_anchor_point` always measure.** A `Group` has no rendered body, so its visual position is the union of children's bboxes — not the stored `_pos`. Both reads override the base to measure on every call. The stored `_pos` exists so `move_to`/`shift` arithmetic is uniform across subclasses; it is not a reliable query of "where is the group".

**`measure_all(elements)`** is the batch-measurement helper. It deduplicates the tree roots reached from the input and runs one `TypstMeasurer` over them, filling `_bbox` everywhere in one Typst query. Layout utilities (`arrange`) use it to amortize measurement over N elements.

**`union_bbox(elements)`** returns the centre-based `(x, y, w, h)` union of the elements' bboxes (measuring on cache miss).

**Copy protocol.** `copy()` is the public entry. `Element._copy(mapping)` uses `copy.copy(self)` to duplicate the instance's `__dict__` and then resets identity-bearing fields (`_mid`, `id`, `parent`, `_bbox`) and deep-clones `children`. Intrinsic-data fields (`w`, `h`, `r`, `content`, ...) come along automatically, so `Rectangle` / `Circle` / `Ellipse` need no override. Only subclasses with **cross-references between descendants** override — `Text._copy` calls `super()._copy(mapping)` and then remaps its `subs` list through the shared `mapping`, so the cloned subs point at the cloned descendants.

### `core/presentation.py` — `Presentation`

- `Presentation` is a :class:`PresentationTemplate` (see below) plus the list of `Slide`s. It owns the global `width` / `height` (every slide has the same size), publishes them to `config`, and tracks `current_slide` (the most recently created slide, set by `new_slide`). It also carries the presentation `name`; `write(path=None, ppi=None)` raises on a suffix of `path` other than `.pdf`, `.png`, `.svg` or `.html` (lowercase: the compiler reads a suffix case-sensitively) and if any slide is still open, then compiles every slide's snapshot placements (flattened across slides) into `path`, defaulting to `<name>.pdf`. The first three go through `TypstRenderer.compile_document`, `ppi` setting the resolution of a `.png`; a `.html` path goes through `TypstRenderer.compile_svg_deck` and `write_html`, which also takes the slide index of each page (see `html/`). `slide_counter` numbers the counted slides: `new_slide(counted=None)` counts every slide but a cover and gives it the counter's value as `number`, a template's hook slide passes `counted=False`, and `adjust_slide_count(delta)` moves the counter and the open slide's number with it (`> adjust slide count : -1` on a slide duplicated by hand gives it the original's number). `end_slide` builds the footer from the number that stands and places it on the first reveal step. `total_slides` is the value the counter is declared to reach (the command line passes the deck's `#` headings plus the deltas of its `> adjust slide count` lines), and `write` raises when the counter ends elsewhere: the check that catches a fence swallowing the rest of the deck.
- `pause()` opens a new reveal step on the current slide (see `core/slide.py`): content added after it lands on a later page.
- `end_slide()` arranges every region of the layout **once over the slide's full content** — so each element's position is baked before any page is rendered — then seals the slide by rendering one `Snapshot` per reveal step (the step's cumulative root elements, all steps in one `TypstRenderer.render_snapshots` call), and clears the regions for the next slide. Because every root is absolutely placed, a page that draws only a prefix of the roots shows them at their final positions with no reflow.
- Measurement is **independent of slide membership**. An orphan element can call `get_bbox()` and the measurer runs over its own tree (rooted at the topmost ancestor reachable via `parent`). The slide never appears in the measurement path.

### `core/figure.py` — `Figure`

A standalone drawing: a flat list of root elements compiled to a one-page document sized to their content. `add(element)` appends a root; `write(path, ppi=None)` raises on a suffix of `path` other than `.pdf`, `.png` or `.svg`, reports the crossing boxes when `warn.collisions` is on, measures everything in one pass, translates the roots in place to centre their union bbox at the origin (idempotent: a repeated `write` translates by zero), and compiles a page of exactly the union's size via `TypstRenderer`. A figure file builds one module-level `Figure` and calls `write` under an `if __name__ == "__main__":` guard: run directly it compiles the PDF; executed under another `__name__` the guard does not fire. `mate <deck.md> --figure <file>` runs the file as `__main__` after building a `Presentation` on the deck's front matter, which applies the templates' `setup` and the deck's palette and config the way an embedding does.

`PresentationTemplateBase.add_mate_figure` (`> add mate figure : "figure.py", ...`) embeds a figure file in a slide. The file path resolves against the working directory, like an image path. The file runs in-process via `runpy` with a non-main `__name__` and with its own directory on `sys.path`, as under a direct `python <file>` run (sibling modules import normally); it must hold exactly one module-level `Figure`, whose elements are wrapped in a `Group` added to the target region and the slide (or left off the region with `floating=True`, keeping authored coordinates unless `pos` is given). The file runs in the deck's process: palette color names resolve against the deck palette and ids (the directive's `id=`, which tags the group, or ids authored inside the file) enter `id_registry`.

### `core/slide.py` — `Slide`, `Snapshot`

- `Slide` is the authored unit (one ``#`` block): `title` / `subtitle` strings (passed to `new_slide`) plus `steps`, a list of reveal steps. `background` holds the element the template draws behind the slide, which `new_slide` adds as the first root; `footer` holds the footer group when the slide has one. `is_cover` marks a cover; `counted` says whether the slide takes a number (a counted slide carries the footer and counts toward the declared total), defaulting to `not is_cover`. Each step is a list of root elements; those with `placement != "fixed"` are skipped at render time. Root elements keep `parent = None` (the slide is not itself an `Element`). `add(element)` appends to the current step and returns it for chaining; `pause()` opens a new step. A slide starts with one (empty) step, so a slide without a pause is a single step. `Slide` never references a backend.
- `reveal_states()` yields `(roots, hidden_ids)` per step: the cumulative root elements visible at step `k` (an element with an entry in `stand_ins` at a step `j <= k` gives its place in the draw order to its latest stand-in, which is how the clone of a `modify` or an `animate` and the body of an overwrite are drawn where the original was, and an element listed in `replaced` at step `j` is dropped, stand-ins included, from every `k >= j`) and the `id()` of the nodes in `reveals` whose step has not arrived, which the renderer draws with `#hide` so a `||` tail holds its space. `Presentation.end_slide` renders one `Snapshot` from each.
- `Snapshot` is one compiled page: `placements`, the frozen list of its rendered placements in draw order, and `animation`, the `PageAnimation` the page plays or `None`. `Slide.animations` holds the `AnimationSamples` of the slide between the resolution of its edits and its sealing. `Presentation.end_slide` fills `snapshots` (one per step); `is_sealed` reflects whether the slide has been sealed. Mutations after sealing do not affect the snapshots.

### `core/animation.py` — animations

`animate(target, update=None, *, duration=, easing=, delay=, **props)` on the template is a `modify` whose change plays: `target` is an element or an id (`modify` takes either too), and the change is `props`, interpolated, or one `update(element, t)` function. `interpolate_props(props)` builds the update of the first form: `shift` and `rotate` apply `t` times their value, `scale` the factor `t` of the way from 1, `move_to` the point `t` of the way from the anchor point, and any other property goes from the value the field of that name holds to the target, on each node its setter writes, for a number or a solid colour; anything else raises. `EASINGS` names the easing curves and `AnimationTiming` holds one call's delay, duration and easing.

`_resolve_modifies` treats an `animate` as an edit with a timing. For a root and a reveal step that carry one, `_sample_animation` copies the root in the state before the step and derives from that copy the final clone (every edit applied whole, the one later steps and the static outputs draw) and one copy per sample: `animation.fps` evenly spaced times per second over the seconds the step's animations take together, each of the step's edits applied at the progress its timing gives. A target whose position takes a measurement to read is measured once in the starting state and every copy inherits those boxes. The result is an `AnimationSamples` on `Slide.animations`. `_hold_sample_edges` holds the samples of a region-stacked root: the first sample and the final clone are measured, and when their sizes agree every sample takes the final clone's translation; otherwise each sample is measured.

`TypstRenderer.render_animations` turns the samples of a slide into one `PageAnimation` per animated step. Each placed node (a `Group` has no body and is skipped) that moves or changes becomes an `AnimatedPiece` with a `mate-animation-K` label, its opacity per sample, and either offsets (with rotations and scales when it turns or changes size) or frames. The node's opacity is divided out of its body before rendering: a fade alone leaves the markup unchanged. A node whose body, drawn with no rotation or scale of its own, is the same at every sample plays as the offset of its centre, its rotation and its scale from the final state, with no Typst work (`_body_centers` measures the unrotated body once when a state is not anchored at its centre); when the page draws it at an opacity other than 1 it carries one frame of the body at full opacity. Any other node gets one frame per distinct placement. A frame is a `#place` of the labelled body, compiled on a page of its own after the deck's pages in the HTML compile; static outputs never compile frames.

### `core/authoring.py` — authored expressions

The Python written inside a deck (a blockquote method call's arguments, a fenced block's property text, the properties of a `[...][...]` markup span) evaluates here. `author_globals()` is the namespace they see: the public `mate` API, so any of them can name an element type, a `Gradient`, or `config`. `eval_props(source)` reads keyword text into a `name -> value` mapping and `eval_call(source, target)` calls `target` with the authored argument text.

### `core/template.py` — `PresentationTemplate`

Base class of `Presentation`: the theme a presentation overrides. Holds the presentation-wide `font`, builds the region `Layout` (`build_layout`), and the optional slide `background` (returns an `Element` or `None`). `new_slide` adds the `background` element first and gives it a `z_order` of `-inf` unless it carries its own: it renders behind all other content and appears on every page of the slide. The same element may be returned for several slides (a slide root takes no parent); `flow` builds its backdrop once per slide kind with a `functools.cache`d method. A concrete theme subclasses `Presentation` and overrides these hooks; the geometry and `config` wiring live in `Presentation`, so the template assumes the slide size is already published when `build_layout` runs.

`build_layout` reads slide-relative geometry from `config` and per-theme knobs from the `config` defaults store (`box.full_with_margins.margins`, `box.content.anchor`), producing named regions: `title`, `footer`, `left_margin`, `right_margin`, `content` (the inner region left after subtracting the four sides), `full`, and `full_with_margins`; `active` starts on `content`.

`add_title()` builds the current slide's `title` and `subtitle` strings into `Text` elements in the template `font` and adds them to both the current slide and the `title` region. Each wraps at the `title` region's width, or at the `title.max_width` / `subtitle.max_width` config value when one is set.

`add_video(path, region="active", *, floating=False, width=None, height=None, **video_kwargs)` builds a `Video` and adds it to the slide and the region (only to the slide with `floating=True`), sized the way `add_image` sizes an image: `width` and `height` are each cm or a `"<n>%"` share of the region's width (less the ambient indent) or height, one alone lets the other follow the preview's aspect ratio, and neither makes the video as large as it fits inside the region. `_resolve_picture_extents` resolves the pair for any `Picture`, each extent through `_resolve_picture_extent`, and builds the picture at its natural size only in that last case. `align` defaults to `video.align`; the other keywords go to `Video`.

### `core/drawable.py` — `Drawable`

Intermediate class for elements with fill/stroke styling. Adds four optional fields, all keyword-only:

| Field | Type | Default → resolved value |
|---|---|---|
| `fill_color` | `str` or `None` | `None` → `"black"` |
| `stroke_color` | `str` or `None` | `None` → `"black"` |
| `fill_opacity` | `float` or `None` | `None` → `1` (set `0` for no fill) |
| `stroke_width` | `float` (cm) or `None` | `None` → `0` (no stroke) |

The backend resolves `None` to the default values locally at render time — every `Drawable` element renders from its own concrete values. To restyle a subtree, the bulk setters (`set_fill_color`, `set_stroke_color`, `set_fill_opacity`, `set_stroke_width`) walk the tree and overwrite the chosen field on every `Drawable` descendant. Plain `Element` descendants (e.g. an `Image` that does not carry fill/stroke) are skipped during the walk.

A node whose look depends on holding its own value for a field lists it in `Element._pinned_fields`: the walk leaves that field alone on that node and carries on into its children. A pin blocks the cascade from an ancestor; setting the field on the node itself writes.

`Rectangle`, `Circle`, `Ellipse`, `Text`, and `Group` all inherit from `Drawable`. `Element` remains the base for nodes that don't carry these fields.

## Elements

### `elements/text.py` — `Text`

`Text` extends `Drawable`. It is either a **leaf** (with `content: str`) or a **composite** (with `children: list[Text]`).

**Markup:** `Text("foo [bar [baz][id=1]][id=2]")` parses balanced brackets; each block followed by a `[<props>]` pair becomes a sub-`Text` (`placement="inline"` by default) appended in source order to the parent's `subs` list, with each property applied through `apply_prop` (so `id=K` registers it in `id_registry` under the key `K`). A `[[<props>]]` anywhere in the source applies its properties to the whole block. A `**bold**` or `*italic*` pair around a span (`**a [b][id=1] c**`) becomes a `Text` of its own holding the emphasized run, with `weight="bold"` or `style="italic"` applied through the same queue as the spans' properties, which the queue applies outermost first. A span's own `weight=`/`style=` overrides the emphasis around it. The spans inside stay in the enclosing node's `subs` (an emphasis is no bracket level of its own), and emphasis with no span inside it stays inline markup on the leaf. Inside a math span, `*` and `_` are math operators and never form an emphasis pair. Subs are real `Element`s: calling `move_to` (or `shift`) on a sub flips it to `placement="fixed"` and lifts it out of parent flow.

Every `Text` carries explicit `font: str` and `fontsize: float` (points) as keyword-only constructor params, defaulting to the `text.font` / `text.fontsize` config values. The backend wraps every rendered/measured Text in `#text(font: "...", size: ...pt, ...)`, built by `_text_style_attrs`. Sub-elements built by the parser inherit the parent's font/size, propagated in the constructor after `_take_children`. An optional `max_width: float | None` (cm) wraps the text: the backend boxes it at `min(natural width, max_width)` via a Typst `#context` block, so the bbox width shrinks to fit and the height grows with the wrapped line count.

`fill_*` and `stroke_*` fold into the same `#text(...)` wrapper as `font` and `size`, each emitted only when the element carries explicit values; an element without them inherits Typst's lexical defaults (black fill, no stroke).

**`_copy()`** override re-maps the `subs` list using the shared `mapping` from `Element._copy`, so the cloned subs point at the cloned descendants. Clones inherit structure but are not registered in `id_registry`: the registry indexes user-tagged originals.

A leaf with `verbatim=True` renders its `content` literally: no Markdown parsing, every punctuation character backslash-escaped and every space emitted as a no-break space, so exact characters and spacing survive Typst's markup mode.

### `elements/code.py` — `Code`

`Code` extends `Group`: a background `Rectangle`, one fixed monospace composite `Text` per source line, one right-anchored `Text` per line number when numbers are on, and a header bar (a `Rectangle` plus a `Text`) when a `title` is given. Lines sit at a fixed vertical step, anchored top-left: Typst's default text edges (cap-height to baseline) give every single-line text the same measured height, so baselines stay aligned with no per-line measurement. One cached probe of a digit supplies the character advance and the cap height; the number gutter and the hugged width are character counts times the advance.

Construction runs in two phases. `__init__` resolves the options against the `code.*` config keys and scans the source into `lines` (the styled leaf `Text` runs of each line, unpositioned), `line_segments` (the reveal segment each line starts in), `reveal_segments`, `max_columns`, and the `char_width` / `cap_height` / `line_step` metrics, all left on the instance. `build()` reads those and returns every element the block draws, positioned in a local frame whose origin is the block's top-left corner. The block's whole visual design lives in `build()`, geometry included: the gutter width, the header height, the hugged width and the total height are computed there. A subclass overrides it to restyle the block.

`corner(corner_radius, name)` returns the radius one `corner_radius` value gives a named corner. A piece drawn over the background uses it for the corners it shares with it: a header bar takes the two top ones, a gutter column the two left ones.

The source is verbatim. Two constructs are parsed out of it: `[body][props]` spans and `||` reveal markers. A bracket pair is a span only when `props` reads as keyword properties, so code like `a[i][j]` stays literal; the props apply to each styled run the span covers, and `id=` registers those runs. `||` splits the whole block into segments recorded in `reveal_segments`. `\||` is the only escape, yielding a literal `||`; every other backslash is code.

Pygments tokenizes the plain source; each token maps to a `code.theme` role whose property dict styles it, the `words` option overlays the theme on whole-word matches, and explicit spans win over both. Each run of uniform style becomes one verbatim leaf `Text`, so the backend renders a `Code` like any other Group.

### `elements/shapes.py` — `Rectangle`, `Circle`, `Ellipse`, `Line`, `Polygon`, `Curve`, `Arrow`

Geometric primitives extending `Drawable` with intrinsic dimensions and no children. The three filled shapes render as solid black with no stroke under the `Drawable` defaults; pass `fill_opacity=0` to make a layout placeholder, and `stroke_width > 0` to draw an outline.

- `Rectangle(width, height, ...)` → `#rect(width: Wcm, height: Hcm, fill: ..., stroke: ...)`. Bbox is `(width, height)`. A `corner_radius` rounds the corners (visual-only: the bbox is unchanged); it is a float for the four of them or a dict keyed by `"top-left"` / `"top-right"` / `"bottom-left"` / `"bottom-right"`, which the backend's `_typst_radius` turns into Typst's `radius:` length or per-corner dictionary. A dict naming something else raises at construction.
- `Circle(radius, ...)` → `#circle(radius: Rcm, fill: ..., stroke: ...)`. Bbox is `(2 radius, 2 radius)`.
- `Ellipse(width, height, ...)` → `#ellipse(width: Wcm, height: Hcm, fill: ..., stroke: ...)`. Bbox is `(width, height)`; semi-axes are `width/2` and `height/2`.

The three filled shapes dispatch through a single `_shape_markup(el)` helper that branches on the concrete type and resolves the four `Drawable` fields via `_typst_fill` / `_typst_stroke`. Measurement returns Typst's `measure()` of the emitted body, which matches the intrinsic dimensions.

- `Line(start, end, ...)` is stroke-only: `start` and `end` are points (cm) in the element's local frame, `point_at(fraction)` is the point that far along them (`Arrow` carries the same, over its authored endpoints), and the bbox is the axis-aligned box bounding them, so a horizontal line has zero height and a vertical line zero width. Bbox is `(|end.x - start.x|, |end.y - start.y|)`. `stroke_width` defaults to the `line.stroke_width` config value; `fill_*` is inert. The backend's `_line_markup(el)` normalizes the endpoints to the bbox's top-left in Typst's y-down frame and emits `#line(start: ..., end: ..., stroke: ...)`, so the segment draws inside its own bounding box and `measure()` returns `(|dx|, |dy|)`.

- `Polygon(points, ...)` is a filled, auto-closed polygon through a list of vertices (cm) in the element's local frame (at least three). Like `Line`, `_pos` is the centre of the box bounding the vertices and the stored `points` are relative to it (`get_points()` returns them in slide coords); the bbox is that vertex box. Fill/stroke follow the `Drawable` defaults. The backend's `_polygon_markup(el)` normalizes vertices to the bbox's top-left in Typst's y-down frame and emits `#polygon(fill:, stroke:, ...)`; Typst's `measure()` of a polygon is exactly the vertex box.

- `Curve(segments, ...)` is a filled/stroked Bézier path. `segments` is a list of `CurveSegment` instances drawn in order; the first must be a `MoveTo`. A path with no `Close()` is built as a line: given neither `fill_color` nor `fill_opacity` it takes `fill_opacity=0`, and a `stroke_width` of `None` reads `line.stroke_width`. The segment types — `MoveTo(point)`, `LineTo(point)`, `CubicTo(control_start, control_end, point)`, `QuadTo(control, point)`, `Close()` — carry points (cm) in the curve's local frame and are pure geometry (a segment never references Typst; the backend dispatches on its type). `_pos` is the centre of the box bounding **every** referenced point (endpoints and control points), and the bbox is that control-point box — a conservative bound that always contains the drawn path (a Bézier lies within the convex hull of its control points). `set_segments` also keeps every referenced point, in segment order and local coordinates, as one `(N, 2)` array in `_local_points`, which the size methods and the backend read. The backend's `_curve_markup(el)` normalizes all points in one array operation to the bbox's top-left in Typst's y-down frame, emits the matching `curve.move`/`curve.line`/`curve.cubic`/`curve.quad`/`curve.close(mode: "straight")` calls, and wraps the `#curve` in a `#box` sized to the bbox, which fixes `measure()` to that size for placement and anchoring. (Typst's native `measure()` of a curve pins the box to the curve's origin and drops extents on the negative side.)

- `Arrow(start, end, ...)` is a `Group` of the shapes it draws with: a `Line` shaft plus one `ArrowTip` per marked endpoint, `tip` at `end` and `tail` at `start`. `tail` defaults to none, `tip` to the `ARROW_TIPS` entry the `arrow.tip` config value names, validated at construction. `gap` (default `arrow.gap`) is the distance each drawn end keeps from its endpoint: `_reseat` plants the markers and the shaft on the endpoints pulled `gap` inward along the direction, and `start`/`end` stay the authored points. `_pos` is the midpoint of the endpoints, the bbox is the union of the pieces, and the backend renders each piece as the shape it is.

  An `ArrowTip` is built in a canonical frame, its point at the origin aiming along `+x`, and planted on an endpoint by `_place_at(point, direction)`. `shaft_inset()` is the room it claims from the shaft: `TriangleTip` returns its `length` and the shaft ends flush with the triangle's base; `BarTip` and `HookTip` return `0` and the shaft runs to the endpoint. `_reseat` places the pieces and collapses the shaft to zero length when the markers leave it no room.

  Each tip is the shape it draws as, paired with the `ArrowTip` interface. `TriangleTip` is a `Polygon` carrying `stroke_color` and `stroke_opacity` as properties over `fill_color` / `fill_opacity` (a filled tip draws no stroke; its stroke colour is what fills it) and pins `stroke_width`: restyling an arrow recolours the head and leaves it unoutlined. `BarTip` and `HookTip` are `Curve`s with `fill_opacity=0` that pin `fill_opacity` and `stroke_dash`, follow the arrow's stroke colour and width, and keep a solid head under a dashed arrow. `Arrow._restyle_pieces` pushes the group's own stroke fields down after construction and after a marker changes.

  Each tip carries the dimensions its own shape needs, in the config namespace `arrow.tip` selects it by: `arrow.triangle.length` and `arrow.triangle.width` are extents along and across the shaft, `arrow.hook.length` and `arrow.hook.opening_angle` are one wing and its angle off the shaft, `arrow.bar.width` is the extent across the shaft. The shaft takes its thickness from `line.stroke_width`. A tip's `width` is pinned as well: `Rectangle` and `Ellipse` carry a field of that name and `set_width` cascades. `HookTip` names its angle `opening_angle`; `angle` belongs to `Element`, which holds the rotation there.

### `elements/spacing.py` — `VSpace`, `HSpace`

Invisible spacers extending `Element` (no fill/stroke) with intrinsic size and no rendered body. `VSpace(height)` has bbox `(0, height)`; `HSpace(width)` has bbox `(width, 0)`. The backend's `_spacer_markup(el)` emits an empty `#box(width: ..., height: ...)` so `measure()` returns the exact size while nothing is drawn. They report their size without a Typst query (`_INTRINSIC_SIZE` in `arrange`), and `arrange` drops the inter-element gap next to a spacer so the spacer alone sets the space between its neighbours.

### `elements/picture.py` — `Picture`

`Picture(path, *, width=None, height=None, ...)` extends `Element` (no fill/stroke): an element drawn as a picture from a file, at the rendered `width` and `height` in cm. With neither the picture renders at its natural scale, with one the other follows its aspect ratio, with both it is forced into the box. It holds `path`, `width`, `height` and their setters `set_width` / `set_height`, which invalidate the tree's bbox cache. `Image` and `Video` extend it; the backend draws each through a branch of its own.

### `elements/video.py` — `Video`, `VideoSource`

`Video(path, *, preview=None, width=None, height=None, ...)` extends `Picture` and is drawn as its `preview` image wherever the video cannot play: layout, measurement and every static output draw that image, through the same `#image` markup as an `Image` inside an inline `#box`, and `width` and `height` size it. A missing `path` or `preview` file raises `ValueError` at construction, and a preview file missing when the video is measured raises `ValueError` naming the preview and the video.

With no `preview`, `_first_frame_preview(path)` supplies the video's first frame, scaled by the sample aspect ratio to the shape the video displays at, as `.mate_cache/previews/<key>.jpg`. The key hashes the video's resolved path, size and mtime and the ffmpeg options. A frame whose file is missing is extracted with ffmpeg; one on disk is read, at the cost of the stats that build the key and no subprocess. The frame is written under a `<key>.<pid>.partial.jpg` name and moved into place, and any exit from the extraction before the move, an interrupt included, removes the partial file; a missing ffmpeg or a failed extraction raises `RuntimeError`. Nothing removes a frame: the directory is safe to delete.

`autoplay`, `loop`, `muted`, `controls` and `embed` are the playback options, each defaulting to its `video.*` config value; they take effect only in an output that plays the video (the HTML one). `get_source()` returns the `VideoSource` NamedTuple of the resolved path and those five options: videos with equal sources play as one, sharing one `<video>` element in the HTML output.

### `elements/group.py` — `Group`

`Group` extends `Drawable` with no markup of its own. It is a real tree node (children are reparented on construction) and its bbox is the **union** of children's bboxes (omitted children excluded), so `group.center` (and `group.get_bbox_center()`) returns the visual center of all the contained content. `group.anchor` applies to that union bbox — `_current_anchor_point()` returns the corresponding corner of it.

A Group has no rendered body, so its own `fill_color` / `stroke_color` / `fill_opacity` / `stroke_width` are inert at render time. Their purpose is to serve as the receiver for the `set_*` bulk setters, which walk and rewrite every `Drawable` descendant.

Movement (`move_to`, `shift`) is inherited from `Element`: every fixed descendant follows the group's translation. `Group(children=[...])` adopts the iterable at construction; `group.add(el)` appends later (reparents and invalidates the tree's bbox cache). An element belongs to one group: adopting one that already has a parent raises. The backend recognises `Group` in `_render_node` (renders children, with fixed ones as placeholders just like a `Text` composite) and in `_assign` (overrides the metadata-derived size with the union).

### `hidden` propagation

`hidden` lives on `Element` (so it applies to nodes without a body too) and propagates through the parent chain via `Element.get_effective_hidden()`. The renderer applies it at every fixed `#place` block (`_render_placed` wraps the body in `#hide[...]` when an ancestor is hidden), so the flag reaches fixed descendants that have escaped lexical scope.

### Draw order

`z_order` lives on `Element` and cascades down the parent chain like `hidden`: `Element.get_effective_z_order()` returns the node's own value, else the nearest ancestor's, else `0`. The slide background defaults to `-inf`. A value set on a `Group` (or on an `Arrow`, whose pieces are fixed children with their own `#place` block) carries the whole subtree; a descendant that sets its own value departs from it.

`TypstRenderer.render_snapshots` lists each page's `#place` blocks in ascending effective `z_order` with a stable sort: equal values keep the order the elements were added in, a slide's roots in `add` order, later reveal steps after earlier ones, and each fixed descendant after its ancestor.

## Composition

### `composition/arrange.py` — `arrange`

`arrange(elements, pos, anchor, *, gap=0.0, width=None, direction="column")` stacks elements in a single column, top-to-bottom in list order, with bboxes flush against each other (plus `gap` between them). `direction="row"` lays them left to right instead (`_arrange_row`): the gap runs horizontally, the row's height is the tallest element's, and the vertical half of `anchor` places every element within it; `width`, `align` and `indent` play no part in a row. The stack as a whole is anchored at `pos` with mode `anchor`: the union bbox is sized as `(max(widths), sum(heights))` (conceptually) and positioned so its `anchor` point lands at `pos`. Horizontal placement is per element: each one sits at its own `align` (`"left"`/`"center"`/`"right"`) within the horizontal extent `width` (the widest element when omitted), falling back to the horizontal half of `anchor` when `align` is `None`, and displaced by its `indent`. The vertical half of `anchor` picks where `pos.y` sits relative to the stack (`top-*` → top edge, `center-*` → vertical center, `bottom-*` → bottom edge). Each element is moved via `move_to`, which honors that element's own anchor.

The `gap` is per-pair: it is inserted between two consecutive elements only when neither is a spacer (`VSpace` / `HSpace`). A spacer carries its own height, so it alone sets the space between its neighbours — `arrange([A, VSpace(v), B], gap=g)` puts `v` between `A` and `B`, not `v + 2g`.

An element's `offset` (the displacement accumulated by `shift`) is added on top of the stack position, so a shifted element keeps its displacement across an `arrange`.

Before the positioning loop it collects the elements that need a measured bbox — everything except the elements whose class sets `Element._intrinsic_size` (`Rectangle`, `Circle`, `Ellipse`, `Line`, `Polygon`, `Curve`, `VSpace`, `HSpace`), which report their own dimensions — and runs `measure_all` over that subset, so the worst case is one Typst query for the whole call. A stack of intrinsic-size elements pays zero queries.

### `composition/layout.py` — `Region`, `Layout`

`Region` is a rectangle (centre, width, height) plus a default `anchor` and `arrange_gap`. It exposes `center`; `left`/`right`/`top`/`bottom` as the midpoint `Vec` of each edge; and `get_anchor_point(anchor)` for the nine anchor points. Slide-relative classmethods (`Region.create_full()`, `create_left(w)`, `create_right(w)`, `create_top(h)`, `create_bottom(h)`, `create_inner(*, left=, right=, top=, bottom=)`) read the slide size from `config` and build regions from it; `create_inner` takes side regions and returns what's left after subtracting each side's extent from the slide; `from_vertices(top_left, bottom_right)` builds one from two opposite corners. `adjust_borders(left=, right=, top=, bottom=)` mutates in place by moving each border outward (positive) or inward (negative); chained setters `set_width`/`set_height`/`set_center`/`set_anchor`/`set_arrange_gap` follow the same return-self pattern. `set_anchor_default(anchor)` also sets the anchor `reset_anchor()` restores when a slide opens. `grid(template, *, hgap=, vgap=, width_ratios=, height_ratios=)` splits the region and merges cells sharing a label into one sub-`Region` (sub-regions inherit the parent's `anchor` and `arrange_gap`).

Region owns its elements: `add(el)`, `remove(el)`, `replace(old, new)`, `remove_all()` mutate `region.elements`. `region.arrange()` stacks `region.elements` via `composition.arrange.arrange` using the region's own `anchor`, `arrange_gap`, and width.

`Layout` is a named container of `Region`s: `Layout()` starts empty; regions are attached with `layout.add(name, region)` (which returns the region) or by direct attribute assignment (`layout.header = Region.create_top(2.0)`). `layout.regions` is the read-only mapping of name to `Region`. `layout.active` (initially `None`) is set with `set_active(region_or_name)` and serves as the "current region" pointer. `layout.remove_all_elements()` clears every region's `elements`.

### `composition/utils.py` — composition helpers

`layout_to_group(layout, names=None, **drawable_kw)` returns a `Group` of one sub-`Group` per region (`names` selects and orders them), each holding a `Rectangle` matching the region (with `drawable_kw` forwarded, so the caller picks outline vs. fill) and a `Text` of the region name centred on it.

`config.py` holds the process-global `config` singleton. It owns a flat store of defaults keyed by dotted paths — `config.get("region.content.anchor")` / `config.set(key, value)` — which templates read as starting values and may override; `get` raises on an undefined key. The slide size lives in this store under `slide.width`/`slide.height`; `config.slide_width`/`slide_height` are read-only views of those keys (read by `Region.create_*`). The color palette is `config.colors`, a `Colors` registry: `config.colors.get(name)` returns the hex for a palette name, passes a literal hex string through unchanged, and raises on anything else; `config.colors.set(name, hex)` defines a name. `config.templates` is the ordered list of template file names a `Presentation` inherits from (see `templates/`). `config.font_paths` is a list of extra font directories the backend hands to Typst (on top of the project `fonts/` dir). `config.apply_overrides(values)` sets each key after checking it against the defined keys, raising on an undefined one. `config.keys_under(namespace)` lists the defined keys of one namespace, which is how `--warn` turns on every `warn.*` switch. `config.items()` and `config.colors.items()` return the whole key store and the whole palette, which is what `--info` prints.

### `composition/checks.py` — the build-time checks

One check per `warn.*` config key, each a `find_*` returning what it found and a `log_*` writing one warning per entry under the subject the caller names (`Slide 7`, a figure's file name).

- `find_overflows(layout, slots=())` — the regions whose arranged content is larger than the region, with the excess in cm. Reads the boxes the arrange pass measured, with no query of its own. `slots` are `(name, region, elements)` groups a region holds without stacking, one per `markdown alternate` variant (`PresentationTemplateBase._alternate_slots`, filled by `add_alternate` and cleared with `_alternates`): a `VSpace` carries the slot's height into the region's stack, so each group is measured against the region's width alone.
- `find_collisions(roots, hidden_ids)` — the pairs of drawn boxes that cross, each with the shared area, ordered by descending area. It walks the roots for the nodes the renderer places (fixed, not a `Group`, not a spacer, not hidden), grows each box by its `stroke_width` (the ink a stroke lays outside the box, which gives a horizontal line a height), and sweeps them ordered by left edge. A pair is dropped when one box holds the other, when the two are ancestor and descendant, or when both are pieces of the same `Arrow`. A pair that survives is then tested by geometry when either side is a `Line` or a `Curve` of `MoveTo`/`LineTo` steps (an open arrow marker): `_segments_of` reads it as segments, and it collides only where a segment, grown by half its stroke, enters the other's box (`_segment_crosses_box`, a Liang-Barsky clip) or crosses one of the other's segments (`_segments_cross`); a diagonal shaft passes the boxes its own box spans.
- `find_widows(elements, min_words)` — the paragraphs whose last line carries `min_words` words or fewer. A candidate is a `Text` carrying a `max_width`; verbatim runs, whole equations, a paragraph holding a hard line break and a paragraph narrower than half the slide (a grid column, where rewording does not steer the wrap) are left out. Each candidate is copied with its last `k` words removed, for `k` up to `min_words`, every copy is measured in one pass, and the smallest `k` whose removal costs the paragraph a line is the number of words its last line carries. The removal runs over the parsed inlines of each leaf: an emphasis emptied by it goes with its content, and a code or math span counts as one word. A word runs across inline nodes with no whitespace between them (`$x$:`, `*word*.`) and is removed whole. A copy loses a line when its height drops by more than half the paragraph's font size; an inline formula on the last line changes the height by far less.

`Presentation.end_slide` runs the three over the slide it is sealing, the slide background left out of the collision pass and a cover slide out of the widow one; `Figure.write` runs the collision one over its elements.

### `templates/` — the template stack

`config.templates` lists template entries (e.g. `["nice"]`); `load_template` resolves each to a module's `PresentationTemplate` class — a `.py` file path is loaded directly, any other name is the built-in `mate.templates.<name>`, and a name that is neither raises listing `built_in_templates()`. The driver resolves a front-matter entry to a sibling `<name>.py` next to the Markdown file when present, else keeps it as a built-in name. Each `PresentationTemplate` subclasses the base `PresentationTemplate`. `Presentation.__new__` reads `config.templates` and builds a dynamic subclass whose bases are `(Presentation, *template_classes)`, so the MRO is `Presentation → templates… → PresentationTemplate`. A template writes its colors, config knobs and bullet symbols in `setup()`, adjusts the layout in `setup_layout()`, and overrides methods like `add_footer`. Earlier-listed templates take precedence, for the two hooks and for overridden methods alike. The `#>` directive properties a template's `on_directive` reads are declared in its `directive_properties` class attribute (name to one-line description); the base declares `cover`, `title`, `subtitle`, `author`, `date` and `logos`, `_declared_directive_properties()` returns the union over the MRO, and `mate --info` prints it as its DIRECTIVES block. `run_directive(directive)` is the deck-side entry point, the counterpart of `run_method_call` for blockquote commands: it raises on a property outside that union, naming it and listing the declared ones, then calls `on_directive`. The base `on_directive` hands a cover's properties to `add_cover` as text, a list or tuple as a list of texts; `_cover_logos(logos, frame)` returns one `Image` per path in `logos`, set in a row at the `cover.logos.anchor` point of `frame` and sized by `cover.logos.height` and `cover.logos.gap`. Content methods share three public pieces a template's own command builds on: `resolve_region(name)` turns a region name into the `Region` a call lands in (honouring the `"active"` default and a fragment or overwrite body), `content_indent` is the ambient indent an element carries into `arrange` (the text column of a list item), and `dispatch_block(block)` renders a parsed block the way the deck itself does.

`PresentationTemplate.__init__` drives the construction in four steps: `_run_template_hook("setup")`, then the front matter's `config`/`colors`, then `build_layout()`, then `_run_template_hook("setup_layout")`. `_run_template_hook(name)` walks `type(self).__mro__` in reverse and calls the definition each class carries in its own `__dict__`, so the base-ward template writes first and the earliest-listed one writes last. The front matter sits between the two hooks: it overrides every key a template set, and the layout is built from the values that won. Templates define neither `__init__` nor `super()` calls, so a hook's position in a template's body carries no meaning.

`resolve_code_options(options, region, code_kwargs, code_class=Code)` turns a code fence's verbatim property text into a target `Region` and the keyword arguments of a `Code`, resolving `region=` and defaulting `width` to the region's width minus the ambient indent. The valid option names come from `code_class`, walking every `__init__` from it down to `Code` (`_code_options`): a subclass's own parameters are accepted as fence options and listed in the error for an unknown one. A template restyling code blocks overrides `add_code`, calls the helper with its class, and attaches the element to the slide and the region itself.

A `Presentation` is built from Markdown with an optional leading `---` YAML front matter (`mate.parser.ir.FrontMatter`: `templates`, `config`, `colors`, `font_paths`). The driver assigns `config.templates` and `config.font_paths` (resolved relative to the Markdown file) before construction and passes the `FrontMatter` to `Presentation`. `PresentationTemplate.__init__` applies the front matter's `config`/`colors` after every template's `setup()` and before anything reads a value, so front-matter values take precedence over template values.

### Why a uniform tree

A `Text` with subs is internally a tree of `Text`s. When `Square`, `Triangle`, etc. are added later they all live in the same tree under an `Element` root. Renderer and measurer walk `children` without knowing the concrete type (except where type-specific dispatch is needed, like Text → glyphs).

## Backend

### `backends/typst/` — `TypstRenderer`, `TypstMeasurer`

`markup.py` translates elements into Typst markup (`_leaf_markup` for every leaf whose body is the same in every pass, and the module-level helpers below) and holds what every compile and query shares: the font paths, the preamble (`_preamble()`: a show rule that keeps an inline equation on one line, then the `typst.preamble` config value) and `TypstError`. `renderer.py` holds `TypstRenderer`, `measurer.py` holds `TypstMeasurer` with the font-family check and the size cache, and `svg.py` makes the SVG pages Typst writes ready for one web page. Two classes with separate responsibilities:

**`TypstRenderer`** — assembles the document source and compiles it to the format named by the output path's suffix, one of `DOCUMENT_SUFFIXES` (`.pdf`, `.png`, `.svg`; `ppi` sets a `.png`'s resolution). `check_output_suffix(path, suffixes, writer)` raises on a path whose suffix is not in `suffixes`, naming the writer and listing them. `render_snapshots(states, canvas)` takes one `(elements, hidden_ids)` state per page (a slide's reveal steps) and returns, for each, the fixed-element placements as a list of `#place` strings (no page preamble, no pagebreak), ordered by each element's `z_order`; a node whose `id()` is in `hidden_ids` is drawn with `#hide`. The markup of each shape, image or spacer is built once per call and reused on every page of the call that draws it. A drawn `Curve` is emitted as a reference to a `#let __curve_<n> = [...]` binding of its markup, one per distinct markup across the whole document (the renderer keeps the bindings for its lifetime); a hidden `Curve` is an empty `#box` of its bbox size, which holds the same space without the path. A `Video`'s body, in every pass, is its preview inside `#box(width: auto, height: auto, ..., clip: false)[...]` (`_video_markup`), an inline-level box passing Typst's default for every property it takes, out of reach of a `set box` rule in the user preamble. A drawn `Video` is that body labelled `<mate-video-K>`, where `K` numbers its `VideoSource` in order of first drawn use over the renderer's lifetime, videos with equal sources sharing it. A hidden `Video` is the same body unlabelled. `compile_document(pages, canvas, path, ppi=None)` emits the `#set page(...)` preamble once followed by the curve bindings, binds every placement that occurs more than once in the document to a `#let __placement_<n> = [...]` after it (each occurrence then references the binding, and Typst parses and evaluates it once), joins the pages with `#pagebreak()`, and hands the in-memory source to the bundled Typst compiler — no intermediate `.typ` is written. `compile_svg_deck(pages, canvas, animations)` compiles the same source, followed by one page per animation frame, to SVG pages in memory and returns their `SvgDeck` (see `svg.py` below). `render_animations(animations, states, canvas)` runs before `render_snapshots` on a slide and labels the animated nodes of the final state (see `core/animation.py`); `render_snapshots` wraps each labelled node's body in `#block[...]<mate-animation-K>` and drops the labels when it returns. A `Slide` captures its snapshots when `end_slide` seals it — the renderer never measures to render, so this is a cheap string build. Slide coords are y-up with origin at the slide centre; the renderer applies the user→Typst transform (`dx = _pos.x + W/2`, `dy = H/2 - _pos.y`) so user `(0, 0)` lands at the page centre. Each fixed element with `_anchor == "top-left"` becomes a plain `#place(top + left, dx: (_pos.x + W/2) cm, dy: (H/2 - _pos.y) cm, [body])` — no inline measure (it's the only anchor where both `h_mul == 0` and `(1 - v_mul) == 0`). Every other anchor becomes a `#context { let __b = [body]; let __s = measure(__b); place(top + left, dx: (_pos.x + W/2) cm - h_mul * __s.width, dy: (H/2 - _pos.y) cm - (1 - v_mul) * __s.height, __b) }` block, where `(h_mul, v_mul) = anchor_offsets(_anchor)`. Typst evaluates `measure(...)` at compile time, so Python never measures to render. Other emitted forms: `#text(font:, size:, fill:)[...]`, `#box(rotate(...))`, `#hide[...]`, `#pagebreak()`.

**`TypstMeasurer`** — builds the source of an auxiliary Typst document in memory and runs an in-process `typst.query` on it to obtain bboxes; no file is written. Constructed with a list of root elements (any subtree, attached to a slide or not) and writes results into `el._bbox` for every reachable node. The aux document opens with `#set page(margin: 0cm)` — page width/height are intentionally left at Typst's default (measurement is page-size agnostic) but the margin must be zero so that `#place(top + left, dx, dy)` (body-relative) and `here().position()` (page-absolute) share the same coordinate system. The measurer invokes `_render_placed` with `canvas=None`, which skips the user→Typst centring/y-flip the renderer applies: the aux doc keeps fixed ancestors at their raw user-coord `(dx, dy)`, which lets each inline `here().position().x` probe return the user-x directly (no offset to subtract). The aux doc never has to be visually correct; only the x probe values are read back.

**`svg.py`**: `svg_deck(pages, video_sources)` returns the `SvgDeck(pages, definitions, videos)` of the SVG pages Typst wrote for a deck. Typst writes a labelled box as a group carrying `data-typst-label`; in a `mate-video-K` group that holds the preview `<image>` (a hidden video's holds none), an empty `<foreignObject>` with the image's transform and size follows the image. That is the video's slot: its `data-mate-video` is the index of the video's source in `videos`, which lists the source of every video with a slot, numbered in order of first slot; a labelled video with no slot on any page is left out. Typst closes each page with `<defs>` containers whose children carry content-hashed ids: the containers are removed and each child is kept once across the deck in `definitions`, and every distinct embedded image becomes one `<symbol>` its occurrences draw through `<use>`. The pages after the deck's own are animation frames: `_svg_animated_piece` reads each piece's labelled group out of its frames (Typst writes a placed labelled block as a group whose transform is the block's translation) and returns an `SvgAnimatedPiece` of one `(dx, dy, opacity, content)` row per sample, offsets relative to the last sample's frame and every distinct group markup stored once; `SvgDeck.animations` lists one `SvgAnimation` per animated page. Markup not in the form Typst writes raises `RuntimeError` naming the `typst` package version.

Module-level helpers in `markup.py` (shared by both classes):
- `_collect_fixed(el)` — recursively gathers descendants with `placement == "fixed"`.
- `_placed_nodes(el)`, `_placed_body(el, render_node)`, `_place_line(el, body, canvas)` — the nodes that get a `#place` of their own, the body one of them carries, and the `#place` block around a body.
- `_render_placed(el, render_node)` — emits the `#place` of every placed node. The body-render function is passed as a callable; it is the only thing that differs between renderer and measurer.
- `_wrap_rotate(el, body)` — wraps `body` in `#box(rotate(-angle deg, origin: center + horizon, reflow: true)[...])` when `el.angle` is nonzero. The negated sign maps `el.angle` (counterclockwise, y-up) onto Typst's clockwise `#rotate`; `reflow: true` makes `measure(...)` report the rotated bounding box. The `#box` keeps the rotation inline (a bare `#rotate` is a block that breaks the surrounding paragraph): an inline run spins within its own line.
- `_wrap_scale(el, body)` — wraps `body` in `#box(scale(factor%, origin: center + horizon, reflow: true)[...])` when `el.scale_factor` is not 1; `reflow: true` makes `measure(...)` report the scaled extents. A `Group` body stays bare: its factor is rigid-scale bookkeeping and each rendered piece carries its own transform.
- `_wrap_transforms(el, body)` — composes the two visual transforms, scale then rotation, applied to every node's body in `_bare` and both `_render_node`s, and to a math fragment's body in `_math_fragment_markup` (re-entering math for the fragment's equation typesetting); measured size and rendered mark then carry the same transforms.
- `_markdown_to_typst`, `_bare` — utilities. `_markdown_to_typst` translates a leaf `Text`'s Markdown content (`**bold**`, `*italic*`/`_italic_`, `` `code` ``, inline `$math$`, display `$$math$$`, a trailing backslash before a newline as a hard line break) into Typst markup; it is the only place the Markdown-to-Typst mapping lives. Literal text goes through `_text_run_to_typst`, which renders it exactly: it backslash-escapes every character that opens a Typst construct (`\`, `` ` ``, `*`, `_`, `$`, `#`, `[`, `]`, `<`, `@`, `~`), the `//` of a line comment (an `http://` or `https://` link stays a link), the `?` of a `-?` soft hyphen, a list, enum, term or heading marker opening a line (the start of the text, of a `#strong`/`#emph` body, after a hard line break or a newline), and a `(`, `;` or field-access `.` right after a `#strong[...]` or `#emph[...]` call. Typst's typographic shorthands stay active: smart quotes, `--` and `---` dashes, `...`, and a `-` before a digit as a minus sign. A leaf with `verbatim=True` goes through `_verbatim_to_typst` instead, which backslash-escapes all punctuation and turns spaces into no-break spaces.

#### Measurement logic (the subtle part)

For each `Element` (other than `"omitted"`, which is pruned everywhere) we need:

- **(w, h)**: the *isolated* size of the element. An element whose class sets `_intrinsic_size` (the shapes and the spacers) reports it from its own geometry (`get_width` / `get_height`), with no markup and no query. Every other one is obtained by writing a `#context [ ... ]` block with one `#metadata((id, w: measure(...).width/1cm, h: ...))<bbox>` per element.
- **x**: the *actual* horizontal position after parent flow, only for inline elements. Obtained by injecting `#context { let p = here().position(); [#metadata((id, x: p.x/1cm))<bbox>] }` right before the inline child, inside the page-rendered tree.
- **y**: by convention, `bbox.y` of an inline element equals `ancestor_top_y - h/2` — the centre under the rule that the inline body's top sits at the line top of the nearest fixed ancestor. Equivalently, for a fixed ancestor with `_pos.y`, anchor multiplier `v_mul`, and measured height `h`, its top edge in y-up slide coords is `_pos.y + (1 - v_mul) * h`; this value is threaded down through `_assign` as `ancestor_top_y`. This is what makes `shift((0, 0))` on an inline element a true visual no-op: freezing `_pos` to the measured anchor point and re-emitting overlaps the inline rendering. Typst's `here().position().y` returns the cursor baseline, not the line top, so it cannot be used directly.

Everything is emitted under the same `<bbox>` label and recovered in a single `typst.query(..., field="value", ignore_system_fonts=True, font_paths=_font_paths())` call. Telling apart size and x is done by checking which key is present in the JSON entry.

#### Persistent size cache

The body handed to `measure(...)` carries no rotation or scale of the element's own (`_bare(el, transforms=False)`); `_transformed_size` works out the size they give it from the one measured. The isolated `(w, h)` of that body is a pure function of the Typst body, the preamble its markup is typeset under, the fonts it resolves against, the image file it draws, and the compiler version. `MeasureCache` stores those sizes on disk (`.mate_cache/measure_cache.json`) keyed by `_size_cache_key(body, font_signature, preamble, image_signature)` — a SHA-256 over the body, the font signature (path/size/mtime of every file under `_font_paths()`), the preamble, the image signature (size and mtime of the file an `Image` draws or of a `Video`'s preview, empty for every other element), the `typst` package version, and a format-version constant. A measurement pass serves every hit from the cache and emits a `measure(...)` record only for the misses; when no size misses and no inline-`x` probes remain, the pass runs no Typst query at all. The file is rewritten on interpreter exit with exactly the keys touched in the run, keeping it scoped to the current deck. The data is written under a `measure_cache.<pid>.partial.json` name and moved into place, and the partial file is removed on any exit before the move: builds sharing a working directory each replace the whole file, which holds the keys of the last one to exit. Inline-`x` records are flow-dependent and are not cached.

#### Fonts

`query` (measure) and `compile` (render) both run with `ignore_system_fonts=True` and the same `_font_paths()`: Typst's embedded faces, the project `fonts/` directory, and the `config.font_paths` directories.

Each family used by a `Text` is checked against `typst.Fonts(...).families()` for the current `_font_paths()` before measuring, case-insensitively; an unresolved family raises. The family set is enumerated once per `font_paths` set and cached.

## HTML output

### `html/` — `write_html` and the viewer

`write_html(path, title, canvas, pages, page_slides, definitions, videos, animations)` writes a deck as one self-contained file. In file order: `viewer.css` inline in the head; one hidden `<svg>` whose `<defs>` holds `definitions`; one `<div class="mate-page" data-slide="N" hidden>` per page around its `<svg>`; a hidden `<div class="mate-videos">` with one `<video id="mate-video-K">` per entry of `videos`; a `<script type="application/json" id="mate-animations">` holding `animations` (per animation its page index, its duration in milliseconds and its pieces); `viewer.js` inline; last, one hidden `<div id="mate-video-file-F" data-src="data:<type>;base64,...">` per distinct embedded video file, its bytes encoded in chunks straight into the file. The body's `--mate-aspect-ratio` sizes each page to the largest box the window holds at the slide's aspect ratio. A video file whose extension does not name a video type raises `ValueError` before anything is written.

An embedded video (`embed=True`) has no `src`: its `data-payload` names the payload of its file, which every `<video>` of that file shares. A referenced one (`embed=False`) has a `src` relative to the HTML file's directory and plays when its file is found at that path. `data-autoplay`, `loop`, `muted` and `controls` carry the playback options.

`viewer.js` shows one page at a time, the URL hash holding its 1-based number. `ArrowRight`, `ArrowDown`, Space and `PageDown` go forward, `ArrowLeft`, `ArrowUp` and `PageUp` back, `Home` and `End` to the ends, and `f` toggles full screen; Space on a focused video of the page shown toggles its playback. A click or tap left of the line one third across the page goes back, anywhere else forward, the black band around the page included; a press released more than 10 px from where it started changes nothing, and each click of a double click counts. A one-finger swipe of at least 50 px, more sideways than vertical, goes forward when it moves left and back when it moves right. A click, tap or swipe that starts on a video with controls (the controls included) acts on it alone; on a video without controls it acts as anywhere else on the page. `viewer.css` turns off text selection and one-finger panning (`touch-action: pinch-zoom`); without panning, a swipe is a user gesture. Showing a page puts a player of each video in each of its slots (the `<video>` itself in the first, a clone in every further one) and pauses the players left without a slot. A player shown on the page before, of the same slide, keeps playing where it is; every other one restarts at 0, playing when the video autoplays and paused otherwise. The videos of the page shown and of its neighbours load once the document is parsed: a referenced one starts buffering its file, an embedded one takes the Blob URL of its file, made from the payload on the first request, which then removes the payload element. A start the browser blocks (sound before a user gesture) leaves the video paused. A page with an animation plays it when shown right after the page before it: on each display frame, every piece's group takes the sample's offset on top of its own transform, its rotation and scale about the piece's centre, the sample's opacity, and the sample's markup; when the duration has passed, or another page is shown, the groups go back to what the page draws. A group given markup sets its own nodes aside and takes them back at the end, a video that was playing in them resuming. Reached any other way, the page shows its own drawing. WebKit browsers (Safari) are not supported for videos.

## Logging

### `log.py` — the `mate` logger

A single `logging` logger named `mate`, attached to a rich `RichHandler`, carries both output layers: user-facing progress at INFO and developer narration at DEBUG. "Debug mode" is the logger sitting at DEBUG level — there is no separate flag. `config.set_debug(enabled)` sets it by writing the logger's level, so the level stays the single source of truth (no parallel boolean).

Messages opt into rich markup per call with `extra={"markup": True, "highlighter": None}`; the handler leaves markup off by default so message data containing brackets is not mangled. Narration is hand-placed `logger.debug(...)` at the lifecycle points worth watching, in library code rather than user scripts, so the same presentation script run with debug on streams the events. Guard an expensive debug payload with `if logger.isEnabledFor(logging.DEBUG)` before building it.

## How to extend

### Add an element type (e.g. `Square`)

1. Add `class Square(Element)` to `elements/shapes.py` (for another shape) or create a new file (for a non-shape element). Define `__init__` with size/style and override `_copy(mapping)` to copy your fields. Set `_intrinsic_size = True` when `get_width` / `get_height` come from the element's own geometry.
2. Re-export from `elements/__init__.py` and `mate/__init__.py`.
3. In `backends/typst/markup.py`, add the element's body to `_leaf_markup` (through `_shape_markup` for a filled shape); `_bare` and the `_render_node` of both renderer (`renderer.py`) and measurer (`measurer.py`) read a leaf's body from there. An element whose body depends on the pass, as a `Text`'s or a `Group`'s does, gets its own branch in those three instead (the `isinstance` dispatch lives in the backend, the one place that knows how to translate each type).

### Add a backend (e.g. SVG)

1. Create a `backends/svg/` package exposing `SvgRenderer` and `SvgMeasurer` with the same public interface (`render(presentation)`, `measure()`).
2. Switch the imports in `core/presentation.py`, `core/figure.py`, `core/element.py` and `cli.py` (or parametrize the presentation with the backend if runtime swapping is desired).

## Notes

- `.mate_cache/` (`CACHE_DIR` in `cache.py`) is created automatically. Deleting it breaks nothing: the next measurement regenerates it, and the next `Video` built with no `preview` extracts its first frame again.
- `Presentation.write` compiles to `<name>.pdf` in the cwd when given no path.
- `_mid` is global and monotonic. Sufficient as long as a single Presentation is built per process. If isolation is needed later, move it to a per-`Presentation` counter.
