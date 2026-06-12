"""Public package surface for Manim Stateflow.

This module gathers the stable user-facing API and installs the ``mobject.d``
adapter when the package is imported.
"""

from .core import DBase, DConst, DNode, DState, DValue, deq, dne, jump, lift
from .runtime import DRuntime
from .render import DRender, reactive, register_mutator
from .effects import DApplyEffect, DFrameEffect, DMethodEffect
from .scene import ReactiveMixin, ReactiveScene, ReactiveThreeDScene, dispose_reactive_tree
from .inspect import runtime_snapshot
from . import d
from .adapter import ReactiveMobjectAdapter, install_mobject_adapter

__version__ = "0.1.0a1"

install_mobject_adapter()

__all__ = [
    "DBase",
    "DConst",
    "DNode",
    "DState",
    "DValue",
    "DRuntime",
    "DRender",
    "DApplyEffect",
    "DFrameEffect",
    "DMethodEffect",
    "ReactiveMobjectAdapter",
    "ReactiveMixin",
    "ReactiveScene",
    "ReactiveThreeDScene",
    "__version__",
    "d",
    "deq",
    "dne",
    "dispose_reactive_tree",
    "jump",
    "lift",
    "reactive",
    "register_mutator",
    "runtime_snapshot",
]
