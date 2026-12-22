---
templates: [foolscap]
---

#>
> cover: True
> title: The Tacoma Narrows Bridge, 1940
> subtitle: The collapse of 7 November and the Federal Works Agency inquiry
> author: ["Henrik Aasen", "Department of Civil Engineering"]
> date: Structural Dynamics, week 9

#>
> contents: ["Summary", "Timeline", "Findings", "Replacement"]
> title: Contents

#>
> section: Summary
> subtitle: Opened to traffic on 1 July 1940, collapsed into Puget Sound on 7 November of the same year.

# The bridge
## A suspension bridge between Tacoma and the Kitsap Peninsula, Washington

In 1940 its main span was the third longest in the world, behind the Golden
Gate Bridge and the George Washington Bridge.

- Construction began on 23 November 1938 and took nineteen months.
- It cost $6.4 million, paid by a PWA grant and an RFC loan.
- Planners expected light traffic: the deck carried two lanes.

#>
> numbers: [("2,800 ft", "main span between the towers"), ("5,939 ft", "total length"), ("39 ft", "width of the deck"), ("8 ft", "depth of the plate girders")]

# Moisseiff's design

> grid : [["text", "figures"]], hgap=0.8, width_ratios=[1.4, 1]
> region : "text"

- Clark Eldridge, the state engineer, drew a conventional bridge stiffened by trusses, at $11 million.
- Leon Moisseiff argued from his theory of elastic distribution that the main cables absorb up to half of the static wind pressure.
- The PWA approved nearly $6 million for his design on 23 June 1938.

> region : "figures"
> stat : "25 ft", "trusses in Eldridge's design"
> vspace : 0.4
> stat : "8 ft", "plate girders in Moisseiff's"

#>
> section: Timeline
> subtitle: The deck moved in the wind from the time it was built.

# Galloping Gertie

A mild to moderate wind made alternate halves of the centre span rise and
fall several feet, over intervals of four to five seconds.

- The workmen gave the bridge its nickname during construction.
- The public felt the motion on the opening day, 1 July 1940.
- At the time the mass of the bridge was considered sufficient to keep it sound.

# Measures tried before the collapse

| Measure | Where | Result |
|---|---|---|
| Tie-down cables | girders to 50-ton blocks on shore | snapped shortly after installation |
| Inclined cable stays | main cables to deck at mid-span | in place until the collapse, ineffective |
| Hydraulic buffers | between towers and deck | seals damaged by sand-blasting |

F. B. Farquharson's wind tunnel studies ended on 2 November 1940. They recommended deflector vanes along the girders, which were never fitted. [[fontsize=9, color="dark_gray"]]

# The morning of 7 November 1940

- **About 9:45 a.m.** Strong winds set the deck swaying from side to side.
- A delivery truck tips over. Ruby Jacox, Arthur Hagen and Leonard Coatsworth leave their vehicles and reach the shore on foot.
  - Coatsworth crawls 500 yards or more to the towers on hands and knees.
- Traffic is stopped.
- Howard Clifford, a photographer, walks out to rescue the dog left in Coatsworth's car and turns back when the span begins to break in the centre.
- **About 11:00 a.m.** The main span falls into the strait.

#>
> section: Findings
> subtitle: The board of engineers was Othmar Ammann, Theodore von Kármán and Glenn B. Woodruff.

# The three possible causes that the Federal Works Agency commission explored without drawing a definitive conclusion

1. Aerodynamic instability by self-induced vibrations in the structure.
2. Eddy formations that might be periodic.
3. Random effects of turbulence in the velocity of the wind.

From the report: "It is very improbable that the resonance with alternating vortices plays an important role in the oscillations of suspension bridges."

# The torsional mode

> grid : [["text", "figures"]], hgap=0.8, width_ratios=[1.4, 1]
> region : "text"

- When the left side of the roadway went down the right side rose, with the centre line of the road motionless.
- The mode had not been seen before that morning.
- Suspender cables failed, their load passed to the adjacent ones, and those broke in turn.

> region : "figures"
> stat : "42 mph", "steady wind, according to Farquharson"
> vspace : 0.4
> stat : "0.2 Hz", "the destructive mode, 12 cycles a minute"

# The textbook account

Many physics textbooks explain the collapse as forced resonance,

$$
m dot.double(x) + c dot(x) + k x = F cos(omega t)
$$

driven by vortex shedding at the Strouhal frequency $f_s = S U \/ D$.

With $D$ about 8 ft and $S = 0.20$, shedding at 42 mph was at about 1 Hz. The destructive mode was at 0.2 Hz, or 12 cycles a minute.

# Resonance and flutter

| | Forced resonance | Aeroelastic flutter |
|---|---|---|
| Periodic force | external, from shed vortices | self-induced by the motion of the deck |
| Wind speed | shedding must match a natural frequency | any steady wind above about 35 mph |
| Amplitude | self-limiting | grows without bound, negative damping |

After K. Y. Billah and R. H. Scanlan, American Journal of Physics, 1991. [[fontsize=9, color="dark_gray"]]

#>
> section: Replacement

# The bridge of 1950

1. Opened to traffic on 14 October 1950, ten years after the collapse.
2. 5,979 ft long, 40 ft longer than the original.
3. Built on the tower pedestals and cable anchorages of the 1940 bridge, with a deeper and heavier truss.

### Other bridges

The Bronx-Whitestone Bridge, of similar design, was reinforced with 14 ft steel trusses in 1943. Wind tunnel testing of designs was eventually made mandatory.
