# Reveals, animations and videos

Contents: reveals, fences that reveal, animations, videos.

A slide compiles to one page per reveal step, each showing everything
accumulated up to that step. Positions are computed once over the full slide;
revealing never moves what is already visible.

- `> pause` opens a step.
- `||` inside a text, an equation or a code fence splits it into pieces that
  arrive one step at a time, with the space reserved from the start. `\||`
  escapes it. In a table, a line holding only `||` reveals the rows below it
  and a `||` inside a cell splits the cell.
- `> modify : "id", <props>` restyles or moves every element carrying that id,
  from its step onward. Several `> modify` lines on one id accumulate: each step
  shows every edit up to it. Written before its `> pause`, it lands a step
  early. Ids are per slide; the same key is free again in
  the next slide.
- `set_hidden(True)` reserves the element's box and draws nothing. It is how a
  layer built in Python inside a figure waits for its step: `> reveal : "id"`
  brings it in with the room held from the first step and the rest of the
  drawing still, and `> hide : "id"` takes it out again. Both take several ids
  on one line and are `> modify : "id", hidden=...` under other names. The held
  box counts in the group's box: a region places the drawing by its full extent
  on every step, and a hidden layer off to one side leaves the visible part
  off-centre until it appears. `opacity` is a different knob: it fades
  everything the element draws, fill and stroke alike, and `opacity=0` draws
  nothing while the box stays. An image or a video is drawn at 0 or 1.
- `> mask image : "id", x=0.2, y=0.3, width=0.4, height=0.5` shows a window of a tagged
  image while the picture holds its place; `> unmask image : "id"` restores it.
  (`crop=` on `> add image` is different: it draws a different picture, and the
  layout sizes that piece alone.)

Three fences treat a run of content as one unit:

````markdown
```markdown fragment : id="block", region="content", color="gray"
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

## Animations

**Write a presentation with no animations unless the user asks for them.**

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
- It plays when the viewer steps forward onto the page. Stepping back or jumping
  to the page shows the end state. An animation on a slide's first step plays
  when the slide opens, and the one on the presentation's first page when the
  presentation opens on it.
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

`move_to` works in it too, which is how an element follows a path:

````markdown
```python mate
corners = [(-3, 1.5), (3, 1.5), (3, -1.5), (-3, -1.5), (-3, 1.5)]
sides = [Line(a, b) for a, b in zip(corners, corners[1:])]

def along(t):
    """Return the point at fraction t of the path, every side in equal time."""
    side = min(int(t * len(sides)), len(sides) - 1)
    return sides[side].point_at(t * len(sides) - side)

self.add_element(Polygon(corners[:-1], fill_opacity=0, stroke_color="gray", stroke_width=0.05))
dot = self.add_element(Circle(0.2, pos=along(0), fill_color="red"))
self.pause()
self.animate(dot, lambda el, t: el.move_to(along(t)), duration=4, easing="linear")
```
````

A motion that ends where it starts leaves two equal pages in the PDF, one per
step. Something else that arrives on the same step tells them apart.

The page images show the end of an animation and the preview of a video. Say in
the final message that neither was seen playing, and ask the user to click
through the HTML once.

A move, a rotation, a scale or a fade costs next to nothing at build time, one
made by a function included. A change of shape, colour, size or text draws one
frame per 1/60 s of its duration: keep those short and few. A video keeps
playing while its element moves, turns or scales, and shows its preview while
one of the other changes plays on it.

## Videos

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
`ffmpeg` installed, and without it the build raises; `preview=` builds the
presentation without ffmpeg. In the HTML the preview shows in the video's place
until it plays. The pages rendered with `--png` show it at its size and place,
and are reviewed like any other.

Five playback options, each a keyword on the line and a config key that sets
it for the presentation:

| argument | config key | default | what it does |
|---|---|---|---|
| `autoplay` | `video.autoplay` | `True` | starts the video when its slide shows |
| `loop` | `video.loop` | `True` | restarts it at the end |
| `muted` | `video.muted` | `False` | plays it without sound |
| `controls` | `video.controls` | `True` | shows the player controls |
| `embed` | `video.embed` | `True` | stores the video inside the HTML file |

`video.align` is the default `align`, `"center"`. A value for the whole
presentation goes in the front matter like any other key:

```yaml
config:
  video.muted: true
```

`mate talk.md --html` writes `talk.html`, one file holding every page and the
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

The defaults suit a clip that plays on its own, with sound and controls. When
the request does not say how a video plays, ask before finishing the
presentation whether they suit it or what to change. Two intents cover most
videos: a clip that loops by itself like a GIF (`autoplay=True, loop=True,
muted=True, controls=False`), and a video the presenter starts when they want
(`autoplay=False, loop=False, controls=True`). When the videos are large, ask
too whether they go inside the HTML file or beside it (`embed=False`). Along
these lines:

> Each video starts with its slide, loops, plays with sound and shows the
> player controls. Should any of them loop silently on its own like a GIF, or
> wait for you to start it?

Wait for the answer before building the final HTML.
