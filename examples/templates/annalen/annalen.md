---
templates: [annalen]
---

#>
> cover: True
> title: The Seven Bridges of Königsberg
> short_title: Seven Bridges of Königsberg
> subtitle: Euler's paper of 1736 and Hierholzer's proof of 1873
> author: Astrid Lindqvist
> date: Combinatorics I, Lecture 2
> received: Uppsala, 9 September 2025
> abstract: The problem asks for a walk through Königsberg that crosses each of its seven bridges exactly once. Euler proved in 1736 that there is none, and gave the condition on the degrees of a graph that decides the question in general. That the condition is also sufficient was proved by Hierholzer, in a paper published in 1873.

#>
> section: The problem

# Königsberg and the Pregel

The city of Königsberg in Prussia (now Kaliningrad, Russia) was set on both sides of the Pregel River. It included two large islands, Kneiphof and Lomse, which were connected to each other and to the two mainland portions of the city, Altstadt and Vorstadt, by seven bridges.

The problem was to devise a walk through the city that would cross each of those bridges once and only once. Two kinds of solution are excluded:

1. reaching an island or a mainland bank other than by one of the bridges;
2. accessing a bridge without crossing to its other end.

# Euler's paper
## Solutio problematis ad geometriam situs pertinentis

- Presented to the St. Petersburg Academy on 26 August 1735.
- Published in the *Commentarii academiae scientiarum Petropolitanae* 8, pages 128 to 140, in 1741. The title reads "The solution of a problem relating to the geometry of position".
- Euler proved that the problem has no solution. The difficulty was the development of a suitable technique of analysis, and of tests that establish the assertion with rigour.
- The "geometry of position" is not about measurements and calculations: only the number of bridges and the list of their endpoints enter the argument.

#>
> section: The graph

# From the city to a multigraph

> grid : [["text", "fig"]], hgap=0.6
> region : "text"

The choice of route inside each land mass is irrelevant. The only important feature of a route is the sequence of bridges crossed.

Each land mass is replaced by a vertex, and each bridge by an edge, which only records which pair of land masses that bridge connects.

It does not matter whether the edges are drawn straight or curved, or whether one vertex lies to the left or right of another.

> region : "fig", anchor="center"
> add mate figure : "figures/graph_1736.py"

Four vertices, seven edges. [[fontsize=8, align="center"]]

# The degrees of the four land masses

```markdown block : kind="definition"
The *degree* $deg v$ of a vertex $v$ is the number of edges that have $v$ as an endpoint. A loop connecting a vertex to itself contributes two units to the degree of its endpoint.
```

| Land mass | | Bridges to | $deg v$ |
|:--|:--|:--|:-:|
| Kneiphof | island | Altstadt (2), Vorstadt (2), Lomse | 5 |
| Altstadt | mainland | Kneiphof (2), Lomse | 3 |
| Vorstadt | mainland | Kneiphof (2), Lomse | 3 |
| Lomse | island | Kneiphof, Altstadt, Vorstadt | 3 |

All four land masses are touched by an odd number of bridges.

#>
> section: The handshaking lemma

# The degree sum formula

```markdown block : kind="lemma", title="Euler, 1736"
In every finite graph with vertex set $V$ and edge set $E$,

$$
sum_(v in V) deg v = 2 thin abs(E).
$$
```

```markdown block : kind="proof"
Count the incident pairs $(v, e)$, where $e$ is an edge and $v$ is one of its endpoints, in two ways. The vertex $v$ belongs to $deg v$ pairs, so the number of pairs is the sum of the degrees. Each edge belongs to exactly two pairs, one for each of its endpoints, so the number of pairs is $2 thin abs(E)$.
```

For the bridges of Königsberg, $5 + 3 + 3 + 3 = 14 = 2 dot 7$.

# The number of odd vertices

```markdown block : kind="lemma", title="handshaking lemma"
In every finite undirected graph, the number of vertices of odd degree is even.
```

```markdown block : kind="proof"
The parity of a sum of integers is not affected by its even terms: the sum is even when it has an even number of odd terms, and odd otherwise. One side of the degree sum formula is the even number $2 thin abs(E)$, so the sum on the other side has an even number of odd terms.
```

```markdown block : kind="remark"
If there is a party of people who shake hands, the number of people who shake an odd number of other people's hands is even. Both lemmas also apply to each connected component of a graph: for any odd vertex there is a path connecting it to another odd vertex.
```

#>
> section: Eulerian trails

# Eulerian trails and circuits

```markdown block : kind="definition"
An *Eulerian trail* is a walk in a finite graph that traverses each edge exactly once. An *Eulerian circuit* is an Eulerian trail that starts and ends at the same vertex.
```

Euler observed that, except at the endpoints of the walk, whenever one enters a vertex by a bridge, one leaves the vertex by a bridge. If every bridge has been traversed exactly once, half of the bridges at a vertex $v$ other than the start and the finish are traversed toward it and the other half away from it:

$$
deg v equiv 0 quad (mod 2).
$$

# Euler's theorem

```markdown block : kind="theorem", title="Euler, 1736; Hierholzer, 1873"
A connected graph has an Eulerian circuit if and only if every vertex has even degree. It has an Eulerian trail if and only if exactly zero or two vertices have odd degree; if there are two, every Eulerian trail starts at one of them and ends at the other.
```

```markdown block : kind="proof", title="necessity"
Along an Eulerian trail the number of times one enters a vertex that is not an endpoint equals the number of times one leaves it, so its degree is even. At most two vertices can serve as the endpoints of a walk.
```

The graph of Königsberg has four vertices of odd degree. It has neither an Eulerian trail nor an Eulerian circuit.

# Hierholzer's proof of the converse
## Mathematische Annalen 6 (1873), pages 30 to 32

Euler stated without proof that a connected graph with all vertices of even degree has an Eulerian circuit. The first complete proof was published posthumously, in 1873, by Carl Hierholzer.

1. Choose any vertex $v$ and follow a trail of edges until returning to $v$. The trail cannot get stuck at another vertex $w$: since $deg w$ is even, there is an unused edge leaving $w$.
2. As long as a vertex $u$ of the current tour has edges not part of the tour, start another trail from $u$ along unused edges until returning to $u$, and join it to the previous tour.
3. Since the graph is connected, repeating the previous step exhausts all edges.

#>
> section: The bridges today

# The present state of the bridges

> grid : [["text", "fig"]], hgap=0.6, width_ratios=[1.2, 1]
> region : "text"

- Two of the seven did not survive the bombing of Königsberg in 1944.
- Two others were later demolished and replaced by a highway.
- Three remain, only two of them from Euler's time (one was rebuilt in 1935).

The two islands now have degree 3 and the two mainland portions degree 2. An Eulerian trail is therefore possible, but it must begin on one island and end on the other.

> region : "fig", anchor="center"
> add mate figure : "figures/graph_present.py"

The five bridges of today. [[fontsize=8, align="center"]]

# Place in the history of mathematics

- Euler's solution is considered to be the first theorem of graph theory and the first true proof in network theory, a subject now generally regarded as a branch of combinatorics.
- His recognition that the key information was the number of bridges and the list of their endpoints, and not their exact positions, presaged the development of topology.
- The "geometry of position" called in question the Aristotelian view that mathematics is the "science of quantity", a view that fits arithmetic and Euclidean geometry but not topology.

# References

1. L. Euler, Solutio problematis ad geometriam situs pertinentis, *Commentarii academiae scientiarum Petropolitanae* 8 (1741), 128–140.
2. C. Hierholzer, Ueber die Möglichkeit, einen Linienzug ohne Wiederholung und ohne Unterbrechung zu umfahren, *Math. Ann.* 6 (1873), 30–32.
3. N. L. Biggs, E. K. Lloyd and R. J. Wilson, *Graph Theory, 1736–1936*, Clarendon Press, Oxford, 1976.
4. J. R. Newman, *The World of Mathematics*. English translation of [1].
