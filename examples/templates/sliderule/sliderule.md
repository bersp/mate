---
templates: [sliderule]
---

#>
> cover: True
> title: Stellar parallax
> subtitle: The search for the annual shift of the stars and its measurement since 1838
> author: Astronomy 214, Positional astronomy, lecture 9
> date: 12 November 2025

#>
> section: The missing parallax

# The annual parallax of a star

Stellar parallax is the apparent shift in position of a nearby star against the background of distant stars as Earth moves along its orbit.

- The shift is largest between observations about six months apart, when Earth is on opposite sides of the Sun: a baseline of about 2 AU.
- The parallax itself is taken as half of that maximum, the angle subtended at the star by the mean radius of Earth's orbit.
- The largest known belongs to Proxima Centauri: 0.7685 ± 0.0002 arcseconds, about the angle of an object 2 cm across seen from 5.3 km.

# The absence of parallax as an objection to Copernicus

- If Earth moves around the Sun, the fixed stars must show an annual shift. None was observed.
- Euclid's geometry allows this if the stars are far enough away, but such distances seemed implausible.
- For Tycho Brahe it was a principal objection: with no observable parallax there would have to be an enormous and unlikely void between the orbit of Saturn and the eighth sphere.
- Kepler had hypothesised a stellar parallax of 24 arcseconds, as Robert Hooke reported in 1674.

# Attempts before 1838
## Instruments that could not yet show the shift

- 1674: Hooke, dissatisfied with naked-eye instruments, proposes a zenith telescope cut through two floors of Gresham College.
- 1729: James Bradley tries to measure stellar parallaxes. The movement is too small for his telescope; he finds the aberration of light and the nutation of Earth's axis instead, and catalogues 3,222 stars.
- 1805–1806: Calandrelli gives Vega 4 arcseconds, a gross overestimate.
- 1812: Arago and Mathieu record 500 mas for 61 Cygni. From von Lindenau's observations at Seeburg, Peters computes 470 ± 510 mas.

#>
> section: The measurements of the 1830s

# Distance from parallax

For the right triangle with the Sun, Earth and the star at its vertices, and a parallax $p$ small compared with one radian,

$$
tan p = (1 "au") / d quad => quad d approx (1 "au") / p , wide d "(pc)" approx 1 / (p "(arcsec)")
$$

The parsec is the distance at which the annual parallax is one arcsecond. Herbert Hall Turner coined the name in 1913.

$$
1 "pc" = 648000 / pi thin "au" approx 206 thin 264.8 "au" approx 3.26 "light-years"
$$

# The error of a parallax distance

For Proxima Centauri, $p = 0.7685$ arcseconds gives $d = 1 \/ 0.7685 = 1.301$ pc. An error $delta p$ in the angle becomes

$$
delta d = abs(partial / (partial p) (1 / p)) delta p = (delta p) / p^2
$$

- The same error in angle costs more in distance the smaller the parallax is.
- The estimate holds for errors small relative to the parallax. Floor van Leeuwen recommends a parallax error of no more than 10% of the parallax when it is used.

# 61 Cygni

- James Bradley noticed that it was a double star on 25 September 1753.
- Giuseppe Piazzi demonstrated its large proper motion in 1804, which earned it the name "Flying Star".
- A large proper motion suggested a near star. Among the stars visible to the naked eye it still has the highest.
- Bessel's own first attempts, like those of others, had errors greater than the quantity measured.

# Bessel at Königsberg, 1837–1838

> grid : [["text", "values"]], hgap=1.0, width_ratios=[1.15, 1]
> region : "text"

- A heliometer of 6.2 inches aperture from Fraunhofer's firm, delivered after his death.
- Its divided object glass gives a wider field than the great refractors of the period.
- Observed in 1837 and 1838, published in 1838.

> region : "values"

| Component | Parallax (mas) |
|:--|--:|
| 61 Cygni A | 369.0 ± 19.1 |
| 61 Cygni B | 260.5 ± 18.8 |
| centre point | [313.6 ± 13.6][color="sliderule.brass"] |
| today | 286.0 |

Bessel's centre point puts the pair at about 600,000 AU, or 10.4 light-years. [[color="sliderule.dim", fontsize=10]]

# Three parallaxes, 1832–1839

```markdown table : width="100%"
| Star | Observer | Observed | Published | Value | Today |
|:--|:--|:--|:--|--:|--:|
| Alpha Centauri | Thomas Henderson | 1832–1833 | 1839 | 3.25 ly | 4.34 ly |
| Vega | F. G. W. von Struve | 1835–1836 | 1837 | 0.125″ | 0.130″ |
| 61 Cygni | Friedrich Bessel | 1837–1838 | 1838 | 0.314″ | 0.286″ |
```

- Henderson, at the Cape of Good Hope, withheld his result because he suspected it was too large to be true.
- Struve, at Dorpat, nearly doubled his value for Vega once Bessel's appeared. Most astronomers of the time, Struve included, credited Bessel.

#>
> section: Photography and space astrometry

# Parallaxes from the ground after Bessel

- By the end of the 19th century only about 60 stellar parallaxes had been obtained, mostly with the filar micrometer.
- The heliometer installed at the Kuffner Observatory in Vienna in 1896 had produced 16 parallax distances by 1910, out of 108 then known.
- Astrographs with photographic plates sped the work in the early 20th century; automated plate-measuring machines followed in the 1960s.
- In the 1980s charge-coupled devices replaced plates and brought the uncertainty down to one milliarcsecond.

# Hipparcos, 1989–1993

- Launched on 8 August 1989 on an Ariane 4 from Kourou. The apogee motor failed to fire, and the satellite was operated in its transfer orbit for almost 3.5 years.
- The first all-sky measurement of absolute parallaxes, which is not possible from the ground.
- *Hipparcos Catalogue*, 1997: more than 118,200 stars, with a median accuracy slightly better than 1 mas.
- *Tycho-2 Catalogue*, 2000: 2.5 million stars at lower precision.
- Its parallaxes reach stars up to about 1,600 light-years away, a little more than one percent of the diameter of the Milky Way.

# Gaia, 2013–2025

- Launched on 19 December 2013 into a Lissajous orbit around the Sun–Earth L2 point; switched off on 27 March 2025.
- Two telescopes on one focal plane of 106 CCDs, 937.8 megapixels in all.
- Each object was observed about 70 times in the five-year nominal mission.
- Data Release 2 (2018): parallaxes and proper motions for about 1.3 billion stars, with mean parallax errors of 20 to 40 microarcseconds at magnitude 15 and brighter.

# The uncertainty of a parallax, 1812–2018

> add image : "figures/uncertainty.svg", width="100%"

Uncertainty of a published parallax against the year of the measurement, in milliarcseconds on a logarithmic axis. The values of 1813 to 1849 are for 61 Cygni. [[fontsize=8, color="sliderule.dim"]]
