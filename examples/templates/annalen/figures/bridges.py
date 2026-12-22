"""The multigraph of the bridges of Königsberg: four land masses, one edge per bridge."""

import math

from mate import Circle, Curve, Group, LineTo, MoveTo, Text

STROKE = 0.018
VERTEX_RADIUS = 0.085
LAND = {
    "Kneiphof": (-1.2, 0.0),
    "Altstadt": (0.0, 1.2),
    "Vorstadt": (0.0, -1.2),
    "Lomse": (1.35, 0.0),
}
LABEL_SIDE = {
    "Kneiphof": "left",
    "Altstadt": "top",
    "Vorstadt": "bottom",
    "Lomse": "right",
}


def edge(a: tuple[float, float], b: tuple[float, float], bow: float) -> Curve:
    """Return an edge from ``a`` to ``b``, a parabola bowed ``bow`` chord
    lengths to the left of the chord, drawn between the two vertex circles."""
    (ax, ay), (bx, by) = a, b
    cx = (ax + bx) / 2 - bow * (by - ay)
    cy = (ay + by) / 2 + bow * (bx - ax)
    points = []
    for i in range(61):
        t = i / 60
        x = (1 - t) ** 2 * ax + 2 * t * (1 - t) * cx + t**2 * bx
        y = (1 - t) ** 2 * ay + 2 * t * (1 - t) * cy + t**2 * by
        if min(math.dist((x, y), a), math.dist((x, y), b)) > VERTEX_RADIUS + STROKE:
            points.append((x, y))
    return Curve(
        [MoveTo(points[0]), *(LineTo(point) for point in points[1:])],
        fill_opacity=0,
        stroke_color="black",
        stroke_width=STROKE,
    )


def build(bridges: dict[tuple[str, str], int]) -> Group:
    """Return the graph with ``bridges[(a, b)]`` edges between ``a`` and ``b``:
    a single edge is straight, a double edge bows to both sides of the chord."""
    graph = Group()
    for (a, b), count in bridges.items():
        for bow in (0.0,) if count == 1 else (0.28, -0.28):
            graph.add(edge(LAND[a], LAND[b], bow))
    for name, point in LAND.items():
        vertex = graph.add(
            Circle(
                VERTEX_RADIUS,
                pos=point,
                fill_opacity=0,
                stroke_color="black",
                stroke_width=STROKE,
            )
        )
        graph.add(
            Text(name, fontsize=8.5, style="italic").next_to(
                vertex, LABEL_SIDE[name], gap=0.14
            )
        )
    return graph
