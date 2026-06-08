"""Template capture and resolution for reactive arguments.

Templates preserve the shape of constructor, method, and builder arguments so
reactive dependencies can be resolved back into normal Manim call arguments.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple
import weakref

from ._compat import Mobject
from .core import DBase


def capture_template(obj: Any, deps: List[DBase], anchors: List[Mobject] | None = None) -> Any:
    if isinstance(obj, DBase):
        idx = len(deps)
        deps.append(obj)
        return ("dep", idx)
    if anchors is not None and isinstance(obj, Mobject):
        anchors.append(obj)
        return ("mobject", weakref.ref(obj))
    if isinstance(obj, list):
        return ("list", [capture_template(item, deps, anchors) for item in obj])
    if isinstance(obj, tuple):
        return ("tuple", [capture_template(item, deps, anchors) for item in obj])
    if isinstance(obj, dict):
        return ("dict", [(key, capture_template(value, deps, anchors)) for key, value in obj.items()])
    return ("const", obj)


def resolve_template(spec: Any, values: List[Any]) -> Any:
    tag = spec[0]
    if tag == "dep":
        return values[spec[1]]
    if tag == "mobject":
        mob = spec[1]()
        if mob is None:
            raise RuntimeError("Reactive method anchor was garbage collected.")
        return mob
    if tag == "list":
        return [resolve_template(item, values) for item in spec[1]]
    if tag == "tuple":
        return tuple(resolve_template(item, values) for item in spec[1])
    if tag == "dict":
        return {key: resolve_template(value, values) for key, value in spec[1]}
    if tag == "const":
        return spec[1]
    raise ValueError(f"Unknown template tag: {tag}")


def capture_args_kwargs(args: tuple, kwargs: Dict[str, Any], deps: List[DBase], anchors: List[Mobject] | None = None):
    return (
        [capture_template(arg, deps, anchors) for arg in args],
        {key: capture_template(value, deps, anchors) for key, value in kwargs.items()},
    )


def resolve_args_kwargs(arg_specs: list, kw_specs: dict, values: List[Any]) -> Tuple[list, dict]:
    return (
        [resolve_template(spec, values) for spec in arg_specs],
        {key: resolve_template(spec, values) for key, spec in kw_specs.items()},
    )
