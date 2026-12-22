---
templates: [cutout]
---

#>
> cover: True
> title: The design of UTF-8
> subtitle: Thompson and Pike's 1992 encoding, byte by byte
> author: Ansgar Thorsen
> date: Systems programming seminar, 21 November 2024

#>
> section: Before UTF-8
> subtitle: ASCII, code pages and UCS-2

# Text encodings around 1990
## Each one fixed a problem and kept another

- ASCII: 7 bits, 128 characters, enough for English.
- 8-bit code pages (ISO 8859-1, KOI8-R): 256 characters each.
  - A file does not say which one it uses. Read with the wrong one, `é` comes out as `Ã©`: mojibake.
- UCS-2: 16 bits for every character. ASCII text doubles in size and fills with zero bytes, which end a C string.
- UTF-1, from the ISO 10646 draft: bytes `0x21` to `0x7E` can occur inside a longer character, including `0x2F`, the Unix path separator.

# One byte, five code pages

> region : "content", anchor="center"
> statement : "Byte E9", align="center"
> pill : "é in ISO 8859-1", floating=True, pos=(-4.4, 1.3), tail="bottom"
> pill : "Ú in code page 850", floating=True, pos=(4.2, 1.4), tail="bottom"
> pill : "È in Mac OS Roman", floating=True, pos=(-4.7, -2.25), tail="top"
> pill : "Cyrillic I in KOI8-R", floating=True, pos=(0.0, -2.95), tail="top", fill_color="cutout.lime"
> pill : "Greek iota in ISO 8859-7", floating=True, pos=(4.75, -2.25), tail="top"

#>
> section: The design
> subtitle: September 1992, Bell Labs

# From a committee proposal to Plan 9

```markdown steps
- July 1992: X/Open looks for a replacement for UTF-1. Dave Prosser submits FSS-UTF
- 2 September: Ken Thompson outlines his version on a placemat in a New Jersey diner, with Rob Pike
- Days later: the two implement it and convert all of Plan 9 to it
- January 1993: presented at the USENIX conference in San Diego
```

# The encoding

| From | To | Byte 1 | Byte 2 | Byte 3 | Byte 4 |
|---|---|---|---|---|---|
| U+0000 | U+007F | `0xxxxxxx` | | | |
| U+0080 | U+07FF | `110xxxxx` | `10xxxxxx` | | |
| U+0800 | U+FFFF | `1110xxxx` | `10xxxxxx` | `10xxxxxx` | |
| U+10000 | U+10FFFF | `11110xxx` | `10xxxxxx` | `10xxxxxx` | `10xxxxxx` |

U+6841 is `0110 1000 0100 0001` and encodes as `11100110 10100001 10000001`. [[fontsize=9, color="dark_gray"]]

# What the bit patterns give

> grid : [["a", "b", "c"]], hgap=0.5

> card : "A byte below 0x80 only ever stands for itself. No slash or NUL hides inside a longer character.", region="a", title="ASCII is unchanged", height="100%"
> card : "Continuation bytes start with 10, lead bytes never do. A reader backs up at most three bytes to a character start.", region="b", title="Self-synchronising", height="100%", title_fill_color="cutout.blue"
> card : "Sorting strings byte by byte gives the same order as sorting them in UTF-32.", region="c", title="Sorts by code point", height="100%", title_fill_color="cutout.mint"

# An encoder

```python : title="utf8.py", numbers=True
def encode(cp: int) -> bytes:
    if cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        raise ValueError(f"U+{cp:04X} is not a scalar value")
    tail = lambda shift: 0x80 | cp >> shift & 0x3F  # 10xxxxxx
    if cp < 0x80:
        return bytes([cp])
    if cp < 0x800:
        return bytes([0xC0 | cp >> 6, tail(0)])
    if cp < 0x10000:
        return bytes([0xE0 | cp >> 12, tail(6), tail(0)])
    return bytes([0xF0 | cp >> 18, tail(12), tail(6), tail(0)])
```

# Length in code points and in bytes

```python : title="length.py"
>>> s = "Åström, €5"
>>> len(s)                        # code points
10
>>> data = s.encode("utf-8")
>>> len(data)                     # bytes
14
>>> sum(b & 0xC0 != 0x80 for b in data)
10
```

The last line counts code points without decoding: every byte that is not a continuation byte starts one.

#>
> section: Invalid sequences and adoption

# Overlong forms
## A code point encoded with more bytes than it needs

- The slash, U+002F, is the single byte `2F`. Forced into the two-byte row it becomes `C0 AF`.
- A filter that looks for `../` in the bytes does not see it; a lenient decoder behind the filter produces it.
  - IIS and Tomcat both had vulnerabilities of this kind.
- An overlong form is an error and is never decoded. `C0` and `C1` cannot occur in valid UTF-8 at all.

# What a decoder has to treat as an error, following RFC 3629 of November 2003 and the Unicode Standard

- A continuation byte, `80` to `BF`, where a character should start.
- A character cut short by a lead byte or by the end of the input.
- An overlong form.
- A surrogate, U+D800 to U+DFFF: those belong to UTF-16.
- Anything above U+10FFFF. RFC 2279 went up to six bytes and 31 bits; RFC 3629 stops where UTF-16 stops.
- Most decoders now replace each error with U+FFFD and go on.

# Code points by encoded length

> add image : "figures/code_points.png", height="82%"

Two bytes reach Latin, Greek, Cyrillic, Hebrew and Arabic; three cover the rest of the BMP. [[fontsize=9, color="dark_gray", align="center"]]

# Adoption

```markdown stats
- 1998: RFC 2277 makes UTF-8 the encoding for new internet standards
- 2008: the most common encoding on the web from this year on
- 99.1%: of surveyed websites in September 2026
- 2019: the Windows API accepts UTF-8 as a code page, in May
```
