"""A Kepler orbit with two sectors swept in equal times.

The Sun is at a focus. The planet carries its position and velocity, and the Sun
the rotation about it.
"""

import math

from mate import Arc, Arrow, Circle, Ellipse, Figure, Line, Polygon, Text, TriangleTip

A, ECC = 2.3, 0.5  # semi-major axis and eccentricity
B, C = A * math.sqrt(1 - ECC**2), A * ECC
SUN = (C, 0.0)  # the focus on the perihelion side
STEP = 0.7  # mean anomaly swept by each sector
PLANET_E = 1.8  # eccentric anomaly of the planet
INK, SOFT, SHADE = "foolscap.ink", "dark_gray", "foolscap.rule_on_ink"
STROKE = dict(stroke_color=INK, stroke_width=0.03)

fig = Figure()


def on_orbit(eccentric_anomaly):
    return (A * math.cos(eccentric_anomaly), B * math.sin(eccentric_anomaly))


def from_sun(bearing, distance):
    """Return the point at ``distance`` from the Sun along ``bearing`` (degrees)."""
    angle = math.radians(bearing)
    return (SUN[0] + distance * math.cos(angle), SUN[1] + distance * math.sin(angle))


def eccentric(mean_anomaly):
    """Solve Kepler's equation M = E - e sin E by Newton's method."""
    e = mean_anomaly
    for _ in range(40):
        e -= (e - ECC * math.sin(e) - mean_anomaly) / (1 - ECC * math.cos(e))
    return e


def label(math_text, pos, size=11):
    fig.add(Text(math_text, fontsize=size, fill_color=INK, pos=pos, anchor="center"))


def tip(size=0.16):
    return TriangleTip(length=size, width=0.85 * size)


# two sectors swept in the same time, at perihelion and at aphelion
for start in (-STEP / 2, math.pi - STEP / 2):
    e0, e1 = eccentric(start), eccentric(start + STEP)
    arc = [on_orbit(e0 + (e1 - e0) * i / 48) for i in range(49)]
    fig.add(Polygon([SUN, *arc], fill_color=SHADE, fill_opacity=0.6))
    for end in (arc[0], arc[-1]):
        fig.add(Line(SUN, end, stroke_color=INK, stroke_width=0.015))
label("$Delta t$", from_sun(0, 0.78), 10)
label("$Delta t$", from_sun(180, 2.65), 10)

fig.add(
    Ellipse(
        2 * A, 2 * B, pos=(0, 0), fill_opacity=0, stroke_color=INK, stroke_width=0.04
    )
)

# the planet: its position from the Sun, and its velocity along the orbit
planet = on_orbit(PLANET_E)
planet_r = 0.12
dx, dy = planet[0] - SUN[0], planet[1] - SUN[1]
length = math.hypot(dx, dy)
ux, uy = dx / length, dy / length
bearing = math.degrees(math.atan2(dy, dx))
fig.add(
    Arrow(
        SUN,
        (planet[0] - (planet_r + 0.03) * ux, planet[1] - (planet_r + 0.03) * uy),
        tip=tip(),
        gap=0,
        **STROKE,
    )
)
mid = from_sun(bearing, length / 2)
label("$bold(r)$", (mid[0] - 0.24 * uy, mid[1] + 0.24 * ux))

tx, ty = -A * math.sin(PLANET_E), B * math.cos(PLANET_E)
norm = math.hypot(tx, ty)
tx, ty = tx / norm, ty / norm
nx, ny = math.cos(PLANET_E) / A, math.sin(PLANET_E) / B  # outward normal of the orbit
norm = math.hypot(nx, ny)
nx, ny = nx / norm, ny / norm
v_end = (planet[0] + 1.35 * tx, planet[1] + 1.35 * ty)
fig.add(Arrow(planet, v_end, tip=tip(), gap=0, **STROKE))
label("$dot(bold(r))$", (v_end[0] + 0.3 * nx, v_end[1] + 0.3 * ny))
fig.add(Circle(planet_r, pos=planet, fill_color=INK))

# the Sun, the rotation about it, and the angular momentum out of the page
fig.add(Circle(0.17, pos=SUN, fill_color=INK))
ROT_R, ROT_FROM, ROT_TO = 0.7, 202, 284
HEAD_LENGTH, HEAD_WIDTH = 0.16, 0.13
DASH = 3 * 2.54 / 72  # Typst's "dashed": 3pt on, 3pt off
head_base = ROT_TO - math.degrees(
    HEAD_LENGTH / ROT_R
)  # where the arc ends and the head begins
# the arc runs from the head back to the tail and holds a whole number of dashes,
# so a full dash meets the head and another one ends the tail
start = head_base + 0.5
dashes = int((math.radians(start - ROT_FROM) * ROT_R - DASH) / (2 * DASH))
sweep = math.degrees((dashes * 2 * DASH + DASH) / ROT_R)
fig.add(
    Arc(
        ROT_R,
        start,
        -sweep,
        circle_center=SUN,
        stroke_color=INK,
        stroke_width=0.025,
        stroke_dash="dashed",
    )
)
point, base = from_sun(ROT_TO, ROT_R), from_sun(head_base, ROT_R)
hx, hy = point[0] - base[0], point[1] - base[1]
norm = math.hypot(hx, hy)
wx, wy = -hy / norm * HEAD_WIDTH / 2, hx / norm * HEAD_WIDTH / 2
fig.add(
    Polygon(
        [point, (base[0] + wx, base[1] + wy), (base[0] - wx, base[1] - wy)],
        fill_color=INK,
    )
)
label("$R_theta$", from_sun(243, 1.08), 10)

spin = from_sun(96, 0.72)
fig.add(Circle(0.13, pos=spin, fill_opacity=0, **STROKE))
fig.add(Circle(0.04, pos=spin, fill_color=INK))
label("$bold(ell)$", (spin[0], spin[1] + 0.34))

fig.add(
    Text(
        "Equal areas in equal times",
        case="upper",
        fontsize=7,
        weight="bold",
        letter_spacing=0.18,
        fill_color=SOFT,
        pos=(0, -B - 0.45),
        anchor="top-center",
    )
)
