"""Reactive rendering for Manim mobjects.

Renderers build, mutate, or rebuild mobjects from reactive dependencies while
preserving framework ownership, user updaters, and layout hooks.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Sequence, Union
import weakref

from ._compat import Mobject, VGroup
from .core import DBase, NodeLike, ensure_node
from .runtime import DRuntime, require_runtime
from .templates import capture_args_kwargs, resolve_args_kwargs

RenderBuilder = Callable[..., Union[Mobject, Sequence[Mobject]]]
RenderUpdater = Callable[..., None]
Mutator = Callable[..., None]

_MUTATOR_REGISTRY: Dict[type, Mutator] = {}


def register_mutator(manim_class: type, mutator: Mutator) -> None:
    _MUTATOR_REGISTRY[manim_class] = mutator


def _is_mobject_sequence(obj: Any) -> bool:
    return isinstance(obj, (list, tuple)) and all(isinstance(item, Mobject) for item in obj)


def replace_mobject_state(mob: Mobject, new_mob: Mobject) -> None:
    """Replace a mobject with freshly built state while preserving reactive owners."""

    preserved = {
        key: value
        for key, value in vars(mob).items()
        if key in {"_dreactive_renderer", "updaters"} or key.startswith("_dreactive_effect_")
    }
    try:
        mob.become(new_mob)
        mob.__dict__.update(
            {
                key: value
                for key, value in vars(new_mob).items()
                if key not in {"points", "submobjects", "updaters"}
            }
        )
    except NotImplementedError:
        mob.__dict__.update(vars(new_mob))
    mob.__dict__.update(preserved)


def bind_runtime(runtime: DRuntime, *nodes: DBase) -> None:
    seen: set[int] = set()

    def walk(node: DBase):
        if id(node) in seen:
            return
        seen.add(id(node))
        if hasattr(node, "bind_runtime"):
            node.bind_runtime(runtime)
        for dep in getattr(node, "deps", ()):
            walk(dep)

    for node in nodes:
        walk(node)


class DRender:
    def __init__(
        self,
        builder: RenderBuilder,
        *deps: NodeLike,
        updater: Optional[RenderUpdater] = None,
        mode: str = "rebuild",
        name: Optional[str] = None,
        runtime: Optional[DRuntime] = None,
    ) -> None:
        self.builder = builder
        self.deps = [ensure_node(dep) for dep in deps]
        self.updater_fn = updater
        self.mode = mode
        self.name = name
        self.runtime = require_runtime(runtime)
        self._mob_ref: Optional[weakref.ReferenceType[Mobject]] = None
        self._disposed = False
        self._dirty = True
        self._last_versions = None
        self._last_rendered_center = None
        self._last_rendered_z_index = None
        self._preserve_center_on_rebuild = False
        self._preserve_z_index_on_rebuild = False
        self.post_build_hook: Optional[Callable[[Mobject], None]] = None
        if self.mode not in {"rebuild", "mutate", "auto"}:
            raise ValueError("mode must be 'rebuild', 'mutate', or 'auto'")
        if self.mode == "mutate" and self.updater_fn is None:
            raise ValueError("mutate mode requires updater=...")
        for dep in self.deps:
            dep._register_render_dependent(self)
        self.runtime.register_renderer(self)
        bind_runtime(self.runtime, *self.deps)

    @property
    def mob(self) -> Optional[Mobject]:
        return self._mob_ref() if self._mob_ref is not None else None

    def _dep_versions(self):
        return tuple(dep.version for dep in self.deps)

    def _dep_values(self):
        return [dep.get() for dep in self.deps]

    def _normalize_built(self, built):
        if isinstance(built, Mobject):
            return built
        if _is_mobject_sequence(built):
            return VGroup(*built)
        raise TypeError(f"DRender builder must return Mobject or sequence of Mobject, got {type(built).__name__}")

    def mark_dirty(self) -> None:
        if not self._disposed:
            self._dirty = True
            self.runtime.mark_renderer_dirty(self)

    def set_post_build_hook(self, hook: Optional[Callable[[Mobject], None]]) -> "DRender":
        """Set a placement/fitting hook that runs after every rebuild."""

        self.post_build_hook = hook
        return self

    def build(self) -> Mobject:
        mob = self._normalize_built(self.builder(*self._dep_values()))
        self._mob_ref = weakref.ref(mob)
        self._last_versions = self._dep_versions()
        self._last_rendered_center = mob.get_center().copy()
        self._last_rendered_z_index = getattr(mob, "z_index", None)
        self._dirty = False
        return mob

    def refresh(self) -> None:
        if self._disposed:
            return
        mob = self.mob
        if mob is None:
            self.dispose()
            return
        versions = self._dep_versions()
        if not self._dirty and versions == self._last_versions:
            return
        values = self._dep_values()
        if self.mode == "mutate" or (self.mode == "auto" and self.updater_fn is not None):
            assert self.updater_fn is not None
            self.updater_fn(mob, *values)
            self.runtime.stats["patches"] += 1
        else:
            previous_center = mob.get_center()
            previous_z_index = getattr(mob, "z_index", None)
            external_center_changed = (
                self._last_rendered_center is not None
                and not (abs(previous_center - self._last_rendered_center) < 1e-9).all()
            )
            if external_center_changed:
                self._preserve_center_on_rebuild = True
            external_z_index_changed = (
                self._last_rendered_z_index is not None
                and previous_z_index != self._last_rendered_z_index
            )
            if external_z_index_changed:
                self._preserve_z_index_on_rebuild = True
            new_mob = self._normalize_built(self.builder(*values))
            replace_mobject_state(mob, new_mob)
            if self.post_build_hook is not None:
                self.post_build_hook(mob)
            elif self._preserve_center_on_rebuild:
                mob.move_to(previous_center)
            if self._preserve_z_index_on_rebuild and previous_z_index is not None:
                mob.set_z_index(previous_z_index)
            self.runtime.stats["rebuilds"] += 1
            self._last_rendered_center = mob.get_center().copy()
            self._last_rendered_z_index = getattr(mob, "z_index", None)
        self._last_versions = versions
        self._dirty = False
        self.runtime.mark_object_changed(mob)

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self.runtime.unregister_renderer(self)
        for dep in self.deps:
            dep._render_dependents.discard(self)
        mob = self.mob
        if mob is not None and getattr(mob, "_dreactive_renderer", None) is self:
            delattr(mob, "_dreactive_renderer")
        self.deps = []
        self._mob_ref = None
        self.updater_fn = None


def drender(builder: RenderBuilder, *deps: NodeLike, updater=None, mode="rebuild", name=None, runtime=None) -> Mobject:
    renderer = DRender(builder, *deps, updater=updater, mode=mode, name=name, runtime=runtime)
    mob = renderer.build()
    setattr(mob, "_dreactive_renderer", renderer)
    return mob


def reactive(manim_class: type, *, mutator: Optional[Mutator] = None, mode: str = "auto", name: Optional[str] = None):
    def wrapper(*args, runtime: Optional[DRuntime] = None, mode_override: Optional[str] = None, **kwargs) -> Mobject:
        deps = []
        arg_specs, kw_specs = capture_args_kwargs(args, kwargs, deps)

        def builder(*values):
            mapped_args, mapped_kwargs = resolve_args_kwargs(arg_specs, kw_specs, list(values))
            try:
                mob = manim_class(*mapped_args, **mapped_kwargs)
                if hasattr(mob, "original_text"):
                    mob.text = mob.original_text
                return mob
            except TypeError as error:
                layout_kwargs = {key: mapped_kwargs.pop(key) for key in ("width", "height") if key in mapped_kwargs}
                if not layout_kwargs:
                    raise
                try:
                    mob = manim_class(*mapped_args, **mapped_kwargs)
                except TypeError:
                    raise error
                if "width" in layout_kwargs and hasattr(mob, "set_width"):
                    mob.set_width(layout_kwargs["width"])
                if "height" in layout_kwargs and hasattr(mob, "set_height"):
                    mob.set_height(layout_kwargs["height"])
                if hasattr(mob, "original_text"):
                    mob.text = mob.original_text
                return mob

        selected_mutator = mutator or _MUTATOR_REGISTRY.get(manim_class)
        updater_fn = None
        if selected_mutator is not None:
            def updater_fn(mob, *values):
                mapped_args, mapped_kwargs = resolve_args_kwargs(arg_specs, kw_specs, list(values))
                selected_mutator(mob, *mapped_args, **mapped_kwargs)

        effective_mode = mode_override or mode
        if effective_mode == "auto":
            effective_mode = "mutate" if updater_fn is not None else "rebuild"
        return drender(builder, *deps, updater=updater_fn, mode=effective_mode, name=name, runtime=runtime)

    wrapper.__name__ = f"d{manim_class.__name__}"
    return wrapper
