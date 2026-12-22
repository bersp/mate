---
templates: [foolscap]
---

#>
> cover: True
> title: Noether's theorem
> subtitle: Symmetries and conserved quantities in classical mechanics
> author: ["Marit Solberg", "Department of Physics"]
> date: Analytical Mechanics, week 6

#>
> contents: ["The action", "The theorem", "Central forces", "Scope"]
> title: Contents

#>
> section: The action
> subtitle: The equations of motion of a system come from one function, the Lagrangian.

# Hamilton's principle

The motion between two fixed configurations makes the action stationary:

$$
S = integral_(t_1)^(t_2) L(q, dot(q), t) thin d t, quad quad delta S = 0
$$

This holds for every variation of the path when

$$
(d) / (d t) (partial L) / (partial dot(q)) = (partial L) / (partial q)
$$

- The Lagrangian of a particle in a potential is $L = 1/2 m dot(bold(r))^2 - V(bold(r))$.
- A coordinate that $L$ does not contain has a constant momentum $p = partial L \/ partial dot(q)$.

# Symmetries of the Lagrangian

A transformation $q -> q + epsilon delta q$ is a symmetry when it leaves $L$ unchanged to first order in $epsilon$.

- **Translations.** Particles that interact through their distances have the same $L$ after they all move by the same vector.
- **Rotations.** A potential $V(r)$ depends only on the distance to the centre.
  - A uniform field keeps only the rotations about its own axis.
- **Time.** An isolated system has the same $L$ today and tomorrow.

#>
> section: The theorem
> subtitle: Emmy Noether, Göttingen, 1918.

# Invariante Variationsprobleme

> grid : [["text", "figures"]], hgap=0.8, width_ratios=[1.4, 1]
> region : "text"

- Hilbert and Klein invited Noether to Göttingen in 1915, while they worked on the conservation of energy in general relativity.
- Klein presented her paper to the Royal Society of Sciences on 26 July 1918.
- It has two theorems. The first is the one used in mechanics.

> region : "figures"
> stat : "1915", "Noether arrives in Göttingen"
> vspace : 0.4
> stat : "1918", "the paper is published"

# Proof

1. Under the transformation, the Lagrangian changes by

$$
delta L = (partial L) / (partial q) delta q + (partial L) / (partial dot(q)) delta dot(q)
$$

2. On a solution, the equation of motion replaces $partial L \/ partial q$, and the two terms are the derivative of a product:

$$
delta L = (d) / (d t) ( (partial L) / (partial dot(q)) delta q )
$$

3. For a symmetry $delta L = 0$, and the quantity in brackets is constant.

# Symmetries and conserved quantities

```markdown table : width="100%"
| Symmetry | Conserved quantity | For one particle |
|---|---|---|
| Translation in space | linear momentum | $m dot(bold(r))$ |
| Rotation | angular momentum | $bold(r) times m dot(bold(r))$ |
| Translation in time | energy | $m dot(bold(r))^2 \/ 2 + V$ |
```

Energy needs a version of the proof in which $t$ also changes. [[fontsize=9, color="dark_gray"]]

#>
> section: Central forces
> subtitle: Kepler found the law of areas in the observations of Mars by Tycho Brahe.

# Noether's theorem
## Rotational symmetry and Kepler's second law

> grid : [["text", "diagram"]], hgap=0.6, width_ratios=[1.45, 1]
> region : "text"

Every continuous symmetry of the Lagrangian has a conserved quantity: [[fontsize=10]]

$$
delta L = 0 quad ==> quad (d) / (d t) ( (partial L) / (partial dot(q)) delta q ) = 0
$$

For a planet, $L = 1/2 m dot(bold(r))^2 - V(r)$ is unchanged by rotations, $delta bold(r) = epsilon hat(bold(z)) times bold(r)$, and the conserved quantity is the angular momentum: [[fontsize=10]]

$$
(partial L) / (partial dot(bold(r))) dot (hat(bold(z)) times bold(r)) = hat(bold(z)) dot (bold(r) times m dot(bold(r))) = ell
$$

Hence $dot(A) = ell \/ 2m$: equal areas in equal times. [[fontsize=10]]

> add mate figure : "figures/orbit.py", region="diagram", align="center"

#>
> numbers: [("60 times", "faster at perihelion than at aphelion"), ("0.59 au", "Halley's comet at perihelion"), ("35 au", "Halley's comet at aphelion"), ("75 yr", "period of its orbit")]

# The orbit of the Earth

> grid : [["text", "figures"]], hgap=0.8, width_ratios=[1.4, 1]
> region : "text"

- At perihelion and at aphelion the velocity is perpendicular to $bold(r)$, and $ell = m r v$.
- The Earth is 147.1 million km from the Sun in January and 152.1 million km in July.
- The product $r v$ is the same at both ends, $4.46 times 10^15 thin "m"^2\/"s"$.

> region : "figures"
> stat : "30.3 km/s", "at perihelion, in January"
> vspace : 0.4
> stat : "29.3 km/s", "at aphelion, in July"

#>
> section: Scope

# What the theorem does not cover

- **Discrete symmetries.** A reflection has no infinitesimal version, and the proof does not apply to it.
- **Friction.** The force $-b dot(x)$ has no potential, and energy is lost.
- **Fields that change in time.** $L$ depends on $t$, and energy is not constant.

### The second theorem

It covers symmetries that depend on arbitrary functions, as in general relativity. They give identities between the equations of motion.
