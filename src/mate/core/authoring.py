"""Evaluation of the Python expressions authored inside a Markdown deck:
``python mate`` blocks, blockquote method-call arguments, fenced-block property
text, and the properties of a ``[...][...]`` markup span."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from functools import cache
from typing import Any

# The namespace of the deck being built: the public ``mate`` API, ``self`` and
# every name its ``python mate`` blocks define. Empty until a deck starts.
_deck_namespace: dict = {}


@cache
def author_globals() -> dict:
    """Return the public ``mate`` API, by name."""
    import mate

    return {name: getattr(mate, name) for name in mate.__all__}


def start_deck_namespace(presentation: object) -> None:
    """Start the namespace of a new deck: the public ``mate`` API and
    ``self``, the ``presentation``. The names of an earlier deck are dropped."""
    _deck_namespace.clear()
    _deck_namespace.update(author_globals())
    _deck_namespace["self"] = presentation


def deck_namespace() -> dict:
    """Return the namespace an authored expression evaluates in.

    Inside a deck it is the deck's, shared with its ``python mate`` blocks: a
    name a block defines is visible to every expression evaluated after it.
    Outside a deck (a figure file run on its own) it is a copy of the public
    ``mate`` API.
    """
    return _deck_namespace or dict(author_globals())


def _evaluate(expression: str, source: str, local: dict) -> Any:
    """Evaluate ``expression``, built around the authored ``source``, in the
    deck's namespace with ``local`` on top.

    A mistake in ``source`` (a syntax error, an undefined name, a failing
    call) raises :class:`ValueError` quoting it.
    """
    try:
        return eval(expression, deck_namespace(), local)
    except SyntaxError as exc:
        raise ValueError(f"cannot read {source!r} as Python: {exc.msg}") from None
    except NameError as exc:
        raise ValueError(
            f"cannot evaluate {source!r}: {exc}. A name comes from the mate API "
            "or from a 'python mate' block above this line."
        ) from None
    except Exception as exc:
        raise ValueError(
            f"cannot evaluate {source!r}: {type(exc).__name__}: {exc}"
        ) from None


def eval_props(source: str) -> dict:
    """Evaluate authored keyword text (``color="red", fontsize=9``) into a
    ``name -> value`` mapping."""
    return _evaluate(f"_props({source})", source, {"_props": dict})


def eval_call(source: str, target: Callable) -> Any:
    """Call ``target`` with the authored argument text ``source``.

    ``source`` is spliced into a call expression, so it carries positional and
    keyword arguments alike (``"map", x=1``). The arguments are evaluated
    first and checked against the signature of ``target``: a missing, extra or
    unknown one raises :class:`ValueError` quoting ``source``. Then ``target``
    runs on them, and an exception it raises leaves as it is.
    """
    args, kwargs = _evaluate(
        f"_arguments({source})",
        source,
        {"_arguments": lambda *args, **kwargs: (args, kwargs)},
    )
    try:
        inspect.signature(target).bind(*args, **kwargs)
    except TypeError as exc:
        raise ValueError(f"wrong arguments ({source}): {exc}") from None
    return target(*args, **kwargs)
