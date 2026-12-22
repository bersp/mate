---
templates: [vandyke]
---

#>
> cover: True
> title: The Brooklyn Bridge
> subtitle: Design and construction of the East River crossing, 1867 to 1883
> author: R. Castellano
> date: 9 May 2023
> project: History of structural engineering, lecture 6
> scale: 1 : 8500

# Drawing register

````markdown contents
1. Design

   John A. Roebling's plan of 1867, principal dimensions

2. Foundations

   Two timber caissons sunk under compressed air

3. Towers and cables

   Masonry to 278 ft, four cables of crucible steel wire

4. Opening

   24 May 1883, the cost and the deaths
````

#>
> section: Design

# John A. Roebling's plan
## New York and Brooklyn Bridge Company, incorporated April 1867

- Roebling proposed a suspension bridge over the East River in 1857.
- Named chief engineer in 1867, he presented a master plan that September.
  - Roadways and elevated rail tracks, their tolls and fares paying for the work.
  - A raised promenade between the roadways.
- He designed the trusses to be six to eight times as strong as he thought necessary.

> pause

In June 1869 a ferry crushed his foot against a piling during the final surveys. He died of tetanus the following month, and his son Washington, aged 32, took his place. [[color="vandyke.accent"]]

# Main span

> region : "content", anchor="center"
> add big number : "1 595.5", "between the towers, the longest span of any suspension bridge until the Williamsburg Bridge of 1903", unit="ft"

# Principal dimensions
## As built

| Element | Feet | Metres |
|:--|--:|--:|
| Main span, tower to tower | 1 595.5 | 486.3 |
| Side span, tower to anchorage | 930 | 283 |
| Total length, Park Row to Sands Street | 6 016 | 1 833.7 |
| Width of deck | 85 | 26 |
| Clearance above mean high water | 127 | 38.7 |
| Towers above mean high water | 278 | 85 |

> vspace : 0.3

A length of 5 989 ft is also quoted, measured from the curb at Centre Street. [[fontsize=8, color="dark_gray"]]

# Elevation of the suspended spans

```python mate
content = self.layout.get("content")
feet = 12.4 / 3455.5  # cm on the slide per foot along the bridge
rise = 3.2 * feet  # heights are drawn at 3.2 times the horizontal scale
x_left = content.center.x - 6.2
water = content.center.y - 0.75
x_towers = (x_left + 930 * feet, x_left + 2525.5 * feet)
x_right = x_left + 3455.5 * feet
deck = water + 119.25 * rise
top = water + 278 * rise
half = 59 * feet

def stroke(points, width=0.022, color="vandyke.ink", **kwargs):
    self.add_element(Curve([MoveTo(points[0])] + [LineTo(p) for p in points[1:]], fill_opacity=0, stroke_color=color, stroke_width=width, **kwargs))

def label(text, pos, anchor="center"):
    self.add_element(Text(text, font="B612 Mono", fontsize=5.5, fill_color="vandyke.ink_muted", pos=pos, anchor=anchor))

stroke([(x_left - 0.5, deck), (x_right + 0.5, deck)])
stroke([(x_left + 1.3, water), (x_right - 1.3, water)], 0.014, "vandyke.ink_muted", stroke_dash="dashed")
for x, depth in zip(x_towers, (78.5, 44.5)):
    stroke([(x - half, water), (x - half, top), (x + half, top), (x + half, water)])
    foot = water - depth * rise
    stroke([(x - 86 * feet, water), (x - 86 * feet, foot), (x + 86 * feet, foot), (x + 86 * feet, water)], 0.014, "vandyke.ink_muted")
    label(f"CAISSON {depth} FT", (x, foot - 0.16), "top-center")
    for reach in (0.25, 0.5, 0.75):
        for side in (-1, 1):
            stroke([(x, top), (x + side * reach * 420 * feet, deck)], 0.01, "vandyke.ink_muted")
span = x_towers[1] - x_towers[0]
sag = top - deck - 0.12
stroke([(x_towers[0] + span * t / 40, top - sag * (1 - (2 * t / 40 - 1) ** 2)) for t in range(41)])
stroke([(x_left, deck), (x_towers[0], top)])
stroke([(x_towers[1], top), (x_right, deck)])
label("MANHATTAN", (x_left, deck - 0.14), "top-left")
label("BROOKLYN", (x_right, deck - 0.14), "top-right")
label("HEIGHTS DRAWN AT 3.2 TIMES THE LENGTHS", ((x_towers[0] + x_towers[1]) / 2, top), "top-center")
label("MEAN HIGH WATER", ((x_towers[0] + x_towers[1]) / 2, water + 0.12), "bottom-center")
bottom = water - 78.5 * rise - 0.75
self.add_dimension((x_left, bottom), (x_towers[0], bottom), "930")
self.add_dimension((x_towers[0], bottom), (x_towers[1], bottom), "1 595.5")
self.add_dimension((x_towers[1], bottom), (x_right, bottom), "930")
self.add_dimension((x_right + 0.5, water), (x_right + 0.5, top), "278", offset=-0.3)
self.add_dimension((x_left - 0.5, water), (x_left - 0.5, deck), "119", offset=0.3)
```

#>
> section: Foundations

# The two caissons
## Southern yellow pine, built at the Webb & Bell yard in Greenpoint

| | Brooklyn | Manhattan |
|:--|--:|--:|
| Launched | 19 March 1870 | 11 May 1871 |
| Plan (ft) | 168 by 102 | 172 by 102 |
| Timber layers in the roof | 15 | 22 |
| Depth below high water (ft) | 44.5 | 78.5 |
| Air pressure at depth (psi) | 21 | 35 |
| Filled with concrete | March 1871 | July 1872 |

> vspace : 0.3

The Brooklyn roof burned in December 1870; the Manhattan caisson was lined with boiler plate. [[fontsize=8, color="dark_gray"]]

# Caisson disease

- About 264 men worked in the Brooklyn caisson each day, some 2 500 in all.
- The project physician, Andrew Smith, named the sickness "caisson disease".
  - He treated 110 cases between 25 January and 31 May 1872.
  - Three workers died of it.
- Probes found the Manhattan bedrock 30 ft below the caisson. Washington Roebling stopped the descent on sand at 78.5 ft.

> pause

Roebling was paralysed by the disease himself. He directed the rest of the work from his apartment, watching the site through a telescope. [[color="vandyke.accent"]]

# Emily Warren Roebling

- Carried the written communications between her husband and the engineers on site.
- Understood catenary curves, the strength of materials and the bridge specifications.
- For 11 years she did much of the chief engineer's work, daily supervision included.

> vspace : 0.2

$$
y = a cosh(x / a), quad a = H / w
$$

The curve of a wire hanging under its own weight $w$ per unit length, with horizontal tension $H$. [[align="center", fontsize=8, color="dark_gray"]]

#>
> section: Towers and cables

# Construction sequence

> region : "content", anchor="center"
> add image : "figures/construction.png", height="100%"

# The main cables

> grid : [["text", "fig"]], hgap=0.6, width_ratios=[1.2, 1]
> region : "text"

- Four cables, each 15.75 in across.
- 5 282 parallel galvanized wires in each, bundled in 19 strands of 278.
- Wire of number 8 Birmingham gauge, about 4 mm.
- Spinning began in June 1877. The last wire crossed on 5 October 1878.

> region : "fig", anchor="center"

```python mate
fig = self.layout.get("fig")
cx, cy = fig.center.x, fig.center.y + 0.1
strand = 0.36
for i in range(-2, 3):
    for j in range(-2, 3):
        if abs(i + j) <= 2:
            pos = (cx + (2 * i + j) * strand, cy + j * strand * 3**0.5)
            self.add_element(Circle(strand, pos=pos, fill_opacity=0, stroke_color="vandyke.ink", stroke_width=0.018))
outer = 5 * strand
self.add_element(Circle(outer, pos=(cx, cy), fill_opacity=0, stroke_color="vandyke.ink", stroke_width=0.03))
self.add_dimension((cx - outer, cy - outer), (cx + outer, cy - outer), "15.75 IN", offset=-0.4)
self.add_element(Text("19 STRANDS", font="B612 Mono", fontsize=5.5, fill_color="vandyke.ink_muted", pos=(cx, cy + outer + 0.2), anchor="bottom-center"))
```

# The wire contract

1. January 1877: the contract for crucible steel wire goes to J. Lloyd Haigh, at the direction of trustee Abram Hewitt.
2. Sampling by Roebling's assistants finds rejected wire in the cables. Of 80 rings tested, 5 meet the standard.
3. The wire already spun cannot be taken out. Roebling reckons the cables four times as strong as needed.
4. 150 wires are added to each cable at Haigh's expense, and the rest of the wire comes from John A. Roebling's Sons.

#>
> section: Opening

# The cost of the New York and Brooklyn Bridge to the two cities, from the share capital of 1867 to the opening on 24 May 1883

1. The act of 1867 let the two cities subscribe \$5 million. It was spent by 1875.
2. The legislature then allotted \$8 million more, and the cities bought the private stock.
3. The bridge cost \$15.5 million, two thirds of it paid by Brooklyn. An estimated 27 men died building it.
4. On the first day 1 800 vehicles and 150 300 people crossed.

> add dimension : (-5.5, -2.6), (5.5, -2.6), "2 JANUARY 1870 · 24 MAY 1883"
