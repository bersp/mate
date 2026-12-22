# Project fonts

One directory per font family, named as the family without its spaces
(`IBMPlexMono/` holds "IBM Plex Mono"), with its license file. Typst is given
the directories of the families in `config.fonts`: the ones the templates and
the front matter of the deck name in `fonts`. A font that is not here goes in a
`config.font_paths` directory. Typst's embedded faces (Libertinus Serif,
New Computer Modern, ...) are available without any file here.
