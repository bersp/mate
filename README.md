<h1 align="center">
    <a href="https://github.com/bersp/mate">
        <picture>
            <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/mate-logo-dark.svg">
            <img src="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/mate-logo-light.svg" alt="mate" width="70%">
        </picture>
    </a>
</h1>

<p align="center">
    <a href="https://github.com/bersp/mate/blob/main/examples/example_deck/example_deck.pdf"><b>Example deck</b></a>
    &nbsp;·&nbsp;
    <a href="https://github.com/bersp/mate/blob/main/src/mate/docs/README.md"><b>Docs</b></a>
    &nbsp;·&nbsp;
    <a href="https://github.com/bersp/mate/blob/main/src/mate/docs/llm_docs.md"><b>LLM docs</b></a>
</p>

<p align="center">
    <a href="https://pypi.org/project/yerba/"><img src="https://img.shields.io/pypi/v/yerba?label=pip%20install%20yerba" alt="pip install yerba"></a>
    <a href="https://github.com/bersp/mate/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/yerba" alt="License: MIT"></a>
</p>

`mate` is a Python application for creating presentations by writing Markdown files. The goal is to build aesthetically pleasing presentations in a short amount of time while staying highly customizable and versatile: the content is plain Markdown, and the details can be tweaked with a short, clean syntax (or at least that's the intention).

That clean syntax also makes it easy to write slides with an LLM. A deck is a single text file with very little syntax, and a model can write a decent first version from your notes. From there you can keep working on it by hand or ask the model for changes.

<p align="center">
    <a href="https://github.com/bersp/mate/blob/main/.github/assets/showcase-full.webp"><img src="https://raw.githubusercontent.com/bersp/mate/main/.github/assets/showcase-bento.webp" alt="Example slides" width="100%"></a>
    <br>
    <sub>Example slides with different templates.</sub>
</p>

## Features

- Slides are written in plain Markdown: `#` opens a slide, and bold, italics, code and math work as usual.
- Whatever Markdown cannot express, the extended syntax can: any element of a slide can be created, styled, positioned and aligned.
- Templates control fonts, colors, backgrounds and slide logic. Use a built-in one, or write your own as a small Python file next to your deck.
- Slides reveal their content in stages, with a versatile system of pauses, in-place reveals and overwrites.
- There is a drawing API as well: shapes, Bézier curves, images and gradients can go on a slide alongside the text.
- `mate` is fast: everything is heavily cached, so builds stay quick even for large decks.
- There is nothing else to install: no LaTeX, no external tools. The rendering backend ships inside the package.

## Getting started

_To get_ `mate`, _all you need is_ `yerba`:

```bash
pip install yerba
```

Write a deck:

```markdown
# A slide title

Some content with **bold**, _italic_ and inline $x^2$ math.

Words can be styled in place: [this is red][color="red"], and
[this is translucent and smaller][opacity=0.4, fontsize=7].

> pause

- Bullet points work as usual
- and this list appears after the pause.

# Another slide
## With a subtitle

More content.
```

and build it:

```bash
mate slides.md
```

The PDF lands next to the source, as `slides.pdf`.

There is also an [example deck](https://github.com/bersp/mate/blob/main/examples/example_deck/example_deck.pdf) that goes through most of what `mate` can do, and its [source](https://github.com/bersp/mate/blob/main/examples/example_deck/example_deck.md) shows how each slide is written.

See the [docs](https://github.com/bersp/mate/blob/main/src/mate/docs/README.md) for the full `mate` syntax, front matter, templates, and the Python API.
If you want to write the slides with the help of an LLM, the [LLM docs](https://github.com/bersp/mate/blob/main/src/mate/docs/llm_docs.md) are (hopefully) all you need to give it. An agent with a terminal can read them on its own with `mate --llm-docs`.

## Backends

The code is built to support different backends. Typst is the only one supported today; new backends will follow once the current one is fully functional and free of known bugs.

## License

MIT. The bundled fonts keep their own licenses (SIL OFL 1.1, under `fonts/`).
