<h1 align="center">
    <a href="https://github.com/bersp/mate">
        <picture>
            <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/mate-logo-dark.svg">
            <img src="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/mate-logo-light.svg" alt="mate" width="70%">
        </picture>
    </a>
</h1>

<p align="center">
    <a href="https://github.com/bersp/mate/blob/main/examples/demo/demo.pdf"><b>Demo</b></a>
    &nbsp;&nbsp;&nbsp;&nbsp;
    <a href="https://github.com/bersp/mate/blob/main/examples/README.md"><b>Templates</b></a>
    &nbsp;&nbsp;&nbsp;&nbsp;
    <a href="https://github.com/bersp/mate/blob/main/src/mate/docs/README.md"><b>Docs</b></a>
</p>

<p align="center">
    <a href="https://pypi.org/project/yerba/"><img src="https://img.shields.io/pypi/v/yerba?label=pip%20install%20yerba" alt="pip install yerba"></a>
    <a href="https://github.com/bersp/mate/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/yerba" alt="License: MIT"></a>
</p>

`mate` is a Python application for creating presentations from plain text. You can make good-looking presentations in a short time, and change any detail with a clean and simple syntax (or at least that's the intention).

Since the presentation is a text file, you can edit it with any editor, keep it in git, and read it without `mate`. The clean syntax also makes it easy to write slides with an AI.

To get started, you can [write the slides yourself](https://github.com/bersp/mate#writing-the-slides-yourself) or [use an AI](https://github.com/bersp/mate#using-an-ai).

<p align="center">
    <a href="https://bersp.github.io/mate/mosaic.pdf"><img src="https://bersp.github.io/mate/mosaic-01.png" alt="mosaic" width="25%"></a><a href="https://bersp.github.io/mate/foolscap.pdf"><img src="https://bersp.github.io/mate/foolscap-01.png" alt="foolscap" width="25%"></a><a href="https://bersp.github.io/mate/cutout.pdf"><img src="https://bersp.github.io/mate/cutout-01.png" alt="cutout" width="25%"></a><a href="https://bersp.github.io/mate/vandyke.pdf"><img src="https://bersp.github.io/mate/vandyke-01.png" alt="vandyke" width="25%"></a><a href="https://bersp.github.io/mate/marker.pdf"><img src="https://bersp.github.io/mate/marker-01.png" alt="marker" width="25%"></a><a href="https://bersp.github.io/mate/annalen.pdf"><img src="https://bersp.github.io/mate/annalen-01.png" alt="annalen" width="25%"></a><a href="https://bersp.github.io/mate/bento.pdf"><img src="https://bersp.github.io/mate/bento-01.png" alt="bento" width="25%"></a><a href="https://bersp.github.io/mate/dunes.pdf"><img src="https://bersp.github.io/mate/dunes-01.png" alt="dunes" width="25%"></a>
    <br>
    <a href="https://github.com/bersp/mate/blob/main/examples/README.md">All the templates</a>
</p>

## Features

- Slides are written in Markdown, with a short extra syntax for things like colors, columns and positions.
- Anything on a slide can appear in steps, even the terms of an equation or the rows of a table.
- It comes with a complete drawing API. The code is plain Python inside the presentation, so you can use loops, functions and your own data.
- It supports videos and animations when exporting to HTML.
- It is easy to make your own template, from scratch or based on one of the built-in ones.
- It is very fast and lightweight. Presentations with hundreds of pages compile in seconds.
- There is nothing else to install, not even LaTeX. Only videos need [ffmpeg](https://ffmpeg.org).

## Getting started

### Writing the slides yourself

_To get_ `mate`, _all you need is_ `yerba`:

```bash
pip install yerba
```

Write a presentation:

```markdown
---
templates: [flow]
---

#>
> cover: True
> title: The title of the talk
> subtitle: And a subtitle
> author: Your name

# A slide title

Some content with **bold**, _italic_ and inline $x^2$ math.

Words can be styled in place: [this is red][color="red"], and
[this is translucent and smaller][opacity=0.4, fontsize=7].

> pause

- Bullet points work as usual
- and this list appears after the pause.

# Another slide
## With a subtitle

And a table:

| First column | Second column | Third column  | Fourth column |
|--------------|---------------|---------------|---------------|
| Some text    | More text     | **Bold text** | $a + b$       |
| Some text    | More text     | _Italic text_ | $a - b$       |
| Some text    | More text     | `Code`        | $a = b$       |
```

and build it:

```bash
mate slides.md
```

This creates `slides.pdf` in the same folder:

<p align="center">
    <a href="https://github.com/bersp/mate/blob/main/.github/assets/slides.pdf"><img src="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/slides.png" alt="Pages of slides.pdf" width="100%"></a>
</p>

To use another template, replace `flow` with the name of any of [these](https://github.com/bersp/mate/blob/main/examples/README.md). To make [your own](https://github.com/bersp/mate/blob/main/src/mate/docs/README.md#templates), the easiest way is to start from one of them and change what you want.

There is also a [demo](https://github.com/bersp/mate/blob/main/examples/demo/demo.pdf) that goes through most of what `mate` can do, and its [source](https://github.com/bersp/mate/blob/main/examples/demo/demo.md) shows how each slide is written.

See the [docs](https://github.com/bersp/mate/blob/main/src/mate/docs/README.md) for the full `mate` syntax, front matter, templates, and the Python API.

### Using an AI

In a web chat, paste the link to this repository and ask for a presentation made with it. That should be enough for the AI to find everything it needs.

If you use an agent on your computer (Claude Code or Codex, for example), install `mate` with `pip install yerba`, or ask the agent to do it, and then ask for the presentation.

You can start from your notes, an outline or just a topic. `mate` has some tools made for the AI, and the instructions in [SKILL.md](https://raw.githubusercontent.com/bersp/mate/main/src/mate/.agents/skills/mate/SKILL.md) teach it how to use them. Once you have the presentation, you can ask for changes, like using another [template](https://github.com/bersp/mate/blob/main/examples/README.md) or making a new one for your talk.

The slides below were made with this prompt:

> Make me a presentation of about 10 slides on how coffee gets from the plant to the cup, for a general audience. Make a template for it too, with colors, a background and a cover that feel like the subject.

<p align="center">
    <a href="https://github.com/bersp/mate/blob/main/.github/assets/coffee.pdf"><img src="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/coffee.png" alt="Three slides of the presentation about coffee" width="100%"></a>
</p>

## How it works

`mate` decides in Python what goes on each slide and where, and a backend draws it. The code is designed to support different backends. Today it uses [Typst](https://typst.app) for the text and the drawings, and [ffmpeg](https://ffmpeg.org) for the videos.

The design is explained in [ARCHITECTURE.md](https://github.com/bersp/mate/blob/main/ARCHITECTURE.md).

## License

MIT. The bundled fonts keep their own licenses (SIL OFL 1.1, under `src/mate/fonts/`).
