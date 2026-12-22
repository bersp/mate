---
templates: [raster]
---

#>
> cover: True
> title: The Haber–Bosch process
> subtitle: Ammonia from nitrogen and hydrogen
> author: Friederike Stahl
> date: ["Industrial Inorganic Chemistry", "Lecture 6", "21 November 2024"]

#>
> section: The supply of fixed nitrogen around 1900

# Nitrates and ammonia in the 19th century
## Mined deposits supplied the fertilizer and the explosives

- Guano from the Chincha Islands of Peru was exported from the 1820s to the 1860s, until all 12.5 million tons of the deposits were exhausted.
- Saltpetre (sodium nitrate) came from the Atacama Desert. In 1900 Chile produced two-thirds of all the fertilizer used in the world.
- Germany imported 350,000 tonnes of Chilean saltpetre in 1900 and 900,000 tonnes twelve years later.

> vspace : 0.7

William Crookes, President of the British Association in 1898, predicted that demand for nitrogen compounds would exceed supply in the near future.

# Nitrogen in the air

Atmospheric nitrogen makes up about 78% of the air. It is exceptionally stable and does not readily react with other chemicals: the two atoms are held by a triple bond.

Two processes fixed it before Haber, both with electricity.

- Birkeland–Eyde process (electric arc). Norsk Hydro produced 12,000 tonnes of nitrogen in 1913.
- Frank–Caro process (cyanamide). By 1918 there were 35 sites fixing 325,000 tonnes of nitrogen a year.

#>
> section: The equilibrium

# The reaction
## Exothermic, with a loss of gas volume

$$
"N"_2 + 3 thin "H"_2 harpoons.rtlb 2 thin "NH"_3 quad quad Delta_"r" H^degree_(298 "K") = -92.28 thin "kJ per mole of N"_2
$$

- Four volumes of the raw materials give two volumes of ammonia, and higher pressure favours the product.
- The equilibrium constant falls as the temperature rises. It becomes unity at around 150 to 200 °C.
- At room temperature the equilibrium favours ammonia, but the reaction does not proceed at a detectable rate.

# Equilibrium constant and temperature
## Mole fraction of ammonia for a 1 : 3 mixture

| $theta$ (°C) | $K$ ($10^(-5)$) | 1 bar | 100 bar | 200 bar | 300 bar |
|--:|--:|--:|--:|--:|--:|
| 300 | 434 | 2.1% | 51.1% | 62.0% | 67.6% |
| 400 | 16.4 | 0.4% | 24.0% | 35.1% | 42.0% |
| 450 | 4.51 | 0.2% | 15.6% | [24.7%][color="red"] | 31.1% |
| 500 | 1.45 | 0.1% | 10.0% | 17.0% | 22.4% |
| 550 | 0.538 | 0.1% | 6.6% | 11.7% | 16.0% |
| 600 | 0.225 | 0.0% | 4.4% | 8.2% | 11.5% |

The fractions follow from $K$ with every fugacity coefficient set to one. [[fontsize=8.5, color="dark_gray"]]

# Equilibrium ammonia fraction against pressure

> wide
> add image : "figures/equilibrium.pdf", width="100%"

Computed from the tabulated $K(T)$ for an ideal 1 : 3 mixture. Shaded: pressure of the synthesis loop. [[fontsize=8.5, color="dark_gray"]]

# The compromise
## Position of the equilibrium against rate of reaction

$$
K = y_("NH"_3)^2 / (y_("H"_2)^3 thin y_("N"_2)) thin hat(phi)_("NH"_3)^2 / (hat(phi)_("H"_2)^3 thin hat(phi)_("N"_2)) thin lr((P^degree / P))^2
$$

- The catalyst needs at least 400 °C. At atmospheric pressure the equilibrium is then unfavourable.
- A pressure of 15 to 25 MPa restores a substantial yield. Vessels, pipes and valves for it are expensive, and compression takes energy.
- The compromise gives about 15% conversion on each pass. The ammonia is condensed, the unreacted gases are returned, and overall conversion reaches 97%.

#>
> section: From the laboratory to Oppau

# Haber and Le Rossignol, Karlsruhe
## 1905 to 1909

- In 1905 Haber published *Thermodynamik technischer Gasreaktionen*. At 1000 °C over iron he had found only small amounts of ammonia.
- From 1907, in rivalry with Walther Nernst, he turned to high pressure: on the order of 20 MPa, 500 to 600 °C, a catalyst, and recirculation of the gas that had not reacted.
- Robert Le Rossignol designed the high-pressure apparatus.
- The catalyst from early 1909 was osmium, later uranium.

> vspace : 0.7

In July 1909 the apparatus delivered liquid ammonia at about 250 millilitres every two hours in front of visitors from BASF.

# Bosch at BASF
## The converter

In his Nobel lecture Bosch named three obstacles: cheap hydrogen and nitrogen, an efficient and stable catalyst, and the building of the apparatus.

- Krupp built the first two large reactors, each 2.44 m high with walls more than 2.5 cm thick.
- The steel lost its strength in service. Metallographic analysis showed that hydrogen at high pressure and temperature penetrated the walls.
- Bosch separated the two functions of the shell:
  - an inner wall that hydrogen diffuses through,
  - an outer wall that carries the pressure, grooved and drilled with small holes to let the hydrogen escape.

# Mittasch's catalyst search

- Bosch rejected osmium for its rarity, and uranium because it reacts with oxygen and water.
- Alwin Mittasch and his colleagues studied practically all the elements of the periodic table.
- In September 1909 they found an iron compound whose impurities had a catalytic effect.
- When he stopped in 1920, Mittasch estimated that he had tested about 20,000 compounds.

> vspace : 0.7

The catalyst still in use is iron with the promoters $"K"_2"O"$, $"CaO"$, $"SiO"_2$ and $"Al"_2"O"_3$.

# Oppau
## The first industrial plant

```markdown table : header=False
| 7 May 1911 | Construction begins at Oppau |
|:--|:--|
| 9 September 1913 | Production starts, up to 30 tons a day |
| 1914 | 8,700 tons of ammonia in the year |
| 1918 | Nobel Prize in Chemistry to Fritz Haber |
| 1931 | Nobel Prize in Chemistry to Carl Bosch |
```

> vspace : 0.7

During the First World War the ammonia was turned into nitric acid for explosives. The blockade had cut Germany off from Chilean saltpetre.

#>
> section: The process today

# Hydrogen from natural gas
## Steam reforming

$$
"CH"_4 + "H"_2"O" -> "CO" + 3 thin "H"_2 quad quad Delta_"r" H = +206 thin "kJ/mol"
$$

$$
"CO" + "H"_2"O" -> "CO"_2 + "H"_2
$$

- Sulfur is removed first, since it poisons the catalysts.
- Reforming runs over a nickel catalyst; the shift reaction converts the carbon monoxide.
- Carbon dioxide is absorbed, and the last traces of CO and $"CO"_2$ are converted back to methane.

> vspace : 0.7

As of 2012, 72% of ammonia was made from natural gas. In China in 2022, coal supplied 75%.

# The synthesis loop
## A single-train plant, Kellogg design of the 1960s

```markdown table : header=False, width="100%"
| Feed ratio $"N"_2$ : $"H"_2$ | 1 : 3 |
|:--|--:|
| Pressure | 15 to 25 MPa |
| Temperature | 400 to 500 °C |
| Catalyst | α-iron from magnetite, four beds |
| Conversion per pass | about 15% |
| Overall conversion | 97% |
| Output of one line | more than 3,000 tons per day |
```

# Production and its cost

- About 230 million tonnes of anhydrous ammonia were produced in 2018, most of it for fertilizer: ammonia itself, ammonium nitrate, urea.
- The process uses 1 to 2% of the world's energy and 3 to 5% of its natural gas. It emits about 3% of the world's $"CO"_2$.
- Nearly 50% of the nitrogen found in human tissues originated in it.
- World population: 1.6 billion in 1900, 7.7 billion in 2018.

> vspace : 0.7

"With average crop yields remaining at the 1900 level the crop harvest in the year 2000 would have required nearly four times more land." (Vaclav Smil) [[fontsize=9.5, color="dark_gray"]]
