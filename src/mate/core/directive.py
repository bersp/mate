"""The :class:`Directive` domain object: an off-slide instruction placed between
slides by a ``#>`` marker."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Directive:
    """An off-slide instruction placed between slides by a ``#>`` marker.

    ``line`` is the line of the deck file the marker opens on. ``props`` maps each ``key: value`` line of the marker's blockquote to the
    value read as a Python literal; which keys are meaningful is up to the
    template that consumes the directive through ``on_directive``, and each
    template declares the ones it reads in its ``directive_properties``.
    """

    line: int
    props: dict[str, object] = field(default_factory=dict)

    def get(self, key: str, default: object = None) -> object:
        """Return the value of a declared property, or ``default``."""
        return self.props.get(key, default)
