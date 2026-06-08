"""Helpers for replacing Manim object state while keeping reactive ownership."""

from __future__ import annotations

from ._compat import Mobject


def replace_mobject_state(mob: Mobject, source: Mobject) -> None:
    """Replace a mobject with fresh state while preserving reactive owners."""

    preserved = {
        key: value
        for key, value in vars(mob).items()
        if key in {"_dreactive_renderer", "updaters"} or key.startswith("_dreactive_effect_")
    }
    try:
        mob.become(source)
        mob.__dict__.update(
            {
                key: value
                for key, value in vars(source).items()
                if key not in {"points", "submobjects", "updaters"}
            }
        )
    except NotImplementedError:
        mob.__dict__.update(vars(source))
    mob.__dict__.update(preserved)
