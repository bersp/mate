"""Animations: easing curves, interpolated properties, and the states and
tracks an animated element goes through between two reveal steps."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from ..config import config
from .element import Element
from .gradient import Gradient
from .vec import Vec

# An edit of one element at progress ``t``: ``0`` leaves the element as it
# was, ``1`` is the state the element holds once the animation ends.
Update = Callable[[Element, float], None]

# The named easing curves: each maps the fraction of an animation's duration
# that has passed to the progress handed to its update.
EASINGS: dict[str, Callable[[float], float]] = {
    "linear": lambda t: t,
    "ease-in": lambda t: t * t,
    "ease-out": lambda t: t * (2 - t),
    "ease-in-out": lambda t: t * t * (3 - 2 * t),
}

# The value a field holding ``None`` stands for, by property name.
_UNSET_VALUES: dict[str, float] = {
    "opacity": 1.0,
    "fill_opacity": 1.0,
    "stroke_opacity": 1.0,
    "stroke_width": 0.0,
}

_COLOR_PROPERTIES = ("fill_color", "stroke_color")


def resolve_easing(easing: str | Callable[[float], float]) -> Callable[[float], float]:
    """Return the easing curve ``easing`` names, or ``easing`` itself when callable.

    Raises :class:`ValueError` on a name outside :data:`EASINGS`.
    """
    if callable(easing):
        return easing
    if easing not in EASINGS:
        raise ValueError(
            f"animate: unknown easing {easing!r}; use one of "
            f"{', '.join(repr(name) for name in EASINGS)} or a function of t"
        )
    return EASINGS[easing]


@dataclass
class AnimationTiming:
    """When an animation runs within its reveal step, in seconds, and its easing."""

    delay: float
    duration: float
    easing: Callable[[float], float]

    @property
    def end(self) -> float:
        """The time the animation ends at, counted from the start of the step."""
        return self.delay + self.duration

    def progress(self, time: float) -> float:
        """Return the eased progress at ``time`` seconds into the step."""
        fraction = min(max((time - self.delay) / self.duration, 0.0), 1.0)
        return self.easing(fraction)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _cannot_interpolate(name: str, value: object, reason: str) -> ValueError:
    return ValueError(
        f"animate: cannot interpolate {name}={value!r}: {reason}. Pass a function "
        "(element, t) that edits the element at progress t, or apply the "
        "property with modify."
    )


def _mix_hex(start: str, end: str, t: float) -> str:
    """Return the ``#rrggbb`` colour ``t`` of the way from ``start`` to ``end``."""
    channels = []
    for offset in (1, 3, 5):
        a = int(start[offset : offset + 2], 16)
        b = int(end[offset : offset + 2], 16)
        channels.append(round(a + (b - a) * t))
    return "#" + "".join(f"{channel:02x}" for channel in channels)


@cache
def _cascades(element_type: type[Element], name: str) -> bool:
    """Whether ``set_<name>`` of ``element_type`` takes ``propagate``."""
    setter = getattr(element_type, f"set_{name}")
    return "propagate" in inspect.signature(setter).parameters


def _carriers(el: Element, name: str) -> list[Element]:
    """Return the nodes a ``set_<name>`` call on ``el`` writes.

    A setter taking ``propagate`` cascades over the subtree, past the nodes
    that pin the field; any other setter writes ``el`` alone.
    """
    if not _cascades(type(el), name):
        return [el]
    out: list[Element] = []

    def walk(node: Element) -> None:
        if hasattr(node, name) and (
            node is el or name not in node._pinned_fields
        ):
            out.append(node)
        for child in node.children:
            walk(child)

    walk(el)
    return out


def _interpolate_field(el: Element, name: str, value: object, t: float) -> None:
    """Move the ``name`` field of ``el`` to ``t`` of the way toward ``value``.

    Each node the setter writes goes from the value its own field holds
    (the authored one: a rectangle's ``width``, not its scaled extent). A number
    and a solid colour interpolate; anything else raises :class:`ValueError`.
    """
    setter = getattr(el, f"set_{name}", None)
    if not callable(setter) or not hasattr(el, name):
        raise _cannot_interpolate(
            name, value, f"{type(el).__name__} has no {name} field with a set_{name}"
        )
    if name in _COLOR_PROPERTIES:
        if not isinstance(value, str):
            raise _cannot_interpolate(name, value, "only a solid colour interpolates")
        target: object = config.colors.get(value)
    elif _is_number(value):
        target = value
    else:
        raise _cannot_interpolate(name, value, "the value is neither a number nor a colour")
    for node in _carriers(el, name):
        node_setter = getattr(node, f"set_{name}")
        cascades = _cascades(type(node), name)
        current = getattr(node, name)
        if current is None:
            current = _UNSET_VALUES.get(name)
        if name in _COLOR_PROPERTIES:
            if isinstance(current, Gradient):
                raise _cannot_interpolate(name, value, "the element is filled with a gradient")
            new: object = _mix_hex(current or "#000000", target, t)
        elif _is_number(current):
            new = current + (target - current) * t
        else:
            raise _cannot_interpolate(name, value, f"its current value is {current!r}")
        if cascades:
            node_setter(new, propagate=False)
        else:
            node_setter(new)


def _interpolate_prop(el: Element, name: str, value: object, t: float) -> None:
    """Apply the property ``name=value`` to ``el`` at progress ``t``.

    ``shift`` and ``rotate`` apply ``t`` times their value, ``scale`` sets
    the factor ``t`` of the way from the element's own, and ``move_to`` the
    point ``t`` of the way from the element's anchor point. ``color`` is ``fill_color`` and
    ``stroke_color`` together. Any other property interpolates between the
    value of the field of that name and ``value``.
    """
    if name == "shift":
        if t:
            el.shift(Vec(value) * t)
    elif name == "rotate":
        if t:
            el.rotate(value * t)
    elif name == "scale":
        if t:
            el.set_scale(el.scale_factor + (value - el.scale_factor) * t)
    elif name == "move_to":
        start = el._current_anchor_point()
        el.move_to(start + (Vec(value) - start) * t)
    elif name == "color":
        for field in _COLOR_PROPERTIES:
            _interpolate_field(el, field, value, t)
    else:
        _interpolate_field(el, name, value, t)


def interpolate_props(props: dict[str, object]) -> Update:
    """Return the update that takes an element ``t`` of the way to ``props``.

    At ``t = 1`` the element is in the state ``modify`` gives it with the
    same properties (see :func:`_interpolate_prop`).
    """

    def update(el: Element, t: float) -> None:
        for name, value in props.items():
            _interpolate_prop(el, name, value, t)

    return update


@dataclass
class AnimationSamples:
    """The states one root element goes through while a reveal step animates.

    Attributes
    ----------
    step : int
        The reveal step whose page plays the animation.
    duration : float
        Seconds the animations of the step take together.
    start : Element
        The root in the state before the step.
    final : dict[int, Element]
        The nodes of the root the step's page draws, each keyed by the
        ``id()`` of the node of ``start`` it is a copy of.
    samples : list[tuple[Element, dict[int, Element]]]
        A copy of the root at each of the evenly spaced times from ``0`` to
        ``duration``, with its nodes keyed like ``final``. The copies are
        the renderer's to change.
    """

    step: int
    duration: float
    start: Element
    final: dict[int, Element]
    samples: list[tuple[Element, dict[int, Element]]]


@dataclass
class AnimatedPiece:
    """What one placed node does over the samples of an animation.

    Attributes
    ----------
    label : int
        The number of the ``mate-animation-<label>`` label the node carries
        on its page and in its frames.
    opacities : list[float]
        The node's opacity at each sample; its frames are drawn without it.
    offsets : list[tuple[float, float]] or None
        The displacement of the node's centre at each sample from where its
        page draws it, in points, rightward and downward. ``None`` when the
        frames tell it.
    angles : list[float] or None
        The node's rotation about its centre at each sample from how its
        page draws it, in degrees counterclockwise. ``None`` when its
        rotation and scale are the same at every sample, or the frames tell
        them.
    scales : list[float] or None
        The node's scale about its centre at each sample, as a factor of the
        size its page draws it at. ``None`` where ``angles`` is.
    center : tuple[float, float] or None
        The node's centre where its page draws it, in points from the page's
        top-left corner, rightward and downward. ``None`` where ``angles`` is.
    frames : list[int | None] or None
        For each sample, the index of the frame that draws the node, in
        :attr:`PageAnimation.frame_lines`; an entry is ``None`` where the
        node is not drawn. ``None`` when the node looks at every sample as
        its page draws it.
    """

    label: int
    opacities: list[float]
    offsets: list[tuple[float, float]] | None
    angles: list[float] | None
    scales: list[float] | None
    center: tuple[float, float] | None
    frames: list[int | None] | None


@dataclass
class PageAnimation:
    """The animation a page plays when it is shown after the page before it.

    Attributes
    ----------
    duration : float
        Seconds from the first sample to the last.
    pieces : list[AnimatedPiece]
        The placed nodes that move or change.
    frame_lines : list[str]
        The placements of the frames, each one drawn on a page of its own.
    """

    duration: float
    pieces: list[AnimatedPiece]
    frame_lines: list[str]
