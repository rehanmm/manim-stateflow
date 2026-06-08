"""Runtime registry and dirty-queue scheduler.

The runtime tracks values, renderers, effects, frame callbacks, and dependency
invalidations, then flushes reactive work in a controlled order.
"""

from __future__ import annotations

from collections import defaultdict, deque
from contextlib import contextmanager
from typing import Any, Dict, List, Optional
import weakref

from ._compat import Mobject, VMobject
from .utils import IdentityWeakSet


class DRuntime:
    _current: Optional["DRuntime"] = None

    def __init__(self) -> None:
        self._sources = IdentityWeakSet()
        self._nodes = IdentityWeakSet()
        self._renderers = IdentityWeakSet()
        self._effects = IdentityWeakSet()
        self._dirty_nodes: Dict[int, weakref.ReferenceType[Any]] = {}
        self._dirty_renderers: Dict[int, weakref.ReferenceType[Any]] = {}
        self._dirty_effects: Dict[int, weakref.ReferenceType[Any]] = {}
        self._effects_by_target = defaultdict(IdentityWeakSet)
        self._effects_by_anchor = defaultdict(IdentityWeakSet)
        self._attached_probe: Optional[Mobject] = None
        self._is_flushing = False
        self._batch_depth = 0
        self._closed = False
        self.stats = {
            "flushes": 0,
            "nodes": 0,
            "renderers": 0,
            "effects": 0,
            "rebuilds": 0,
            "patches": 0,
        }

    @classmethod
    def current(cls) -> Optional["DRuntime"]:
        return cls._current

    @classmethod
    def set_current(cls, runtime: Optional["DRuntime"]) -> None:
        cls._current = runtime

    def activate(self) -> "DRuntime":
        self.set_current(self)
        return self

    def register_source(self, value) -> None:
        if not self._closed:
            self._sources.add(value)

    def unregister_source(self, value) -> None:
        self._sources.discard(value)

    def register_node(self, node) -> None:
        if not self._closed:
            self._nodes.add(node)

    def unregister_node(self, node) -> None:
        self._nodes.discard(node)
        self._dirty_nodes.pop(id(node), None)

    def register_renderer(self, renderer) -> None:
        if not self._closed:
            self._renderers.add(renderer)

    def unregister_renderer(self, renderer) -> None:
        self._renderers.discard(renderer)
        self._dirty_renderers.pop(id(renderer), None)

    def register_effect(self, effect) -> None:
        if self._closed:
            return
        self._effects.add(effect)
        target = effect.target
        if target is not None:
            self._effects_by_target[id(target)].add(effect)
        for anchor in effect.anchors:
            self._effects_by_anchor[id(anchor)].add(effect)

    def unregister_effect(self, effect) -> None:
        self._effects.discard(effect)
        self._dirty_effects.pop(id(effect), None)
        target = effect.target
        if target is not None:
            self._effects_by_target[id(target)].discard(effect)
        for anchor in list(getattr(effect, "anchors", [])):
            self._effects_by_anchor[id(anchor)].discard(effect)

    def mark_node_dirty(self, node) -> None:
        if not self._closed:
            self._dirty_nodes[id(node)] = weakref.ref(node)

    def mark_renderer_dirty(self, renderer) -> None:
        if not self._closed:
            self._dirty_renderers[id(renderer)] = weakref.ref(renderer)

    def mark_effect_dirty(self, effect) -> None:
        if not self._closed:
            self._dirty_effects[id(effect)] = weakref.ref(effect)

    def mark_object_changed(self, mob: Mobject) -> None:
        for effect in tuple(self._effects_by_anchor.get(id(mob), ())):
            effect.mark_dirty()

    def attach(self, scene) -> Mobject:
        self.activate()
        if self._attached_probe is not None:
            return self._attached_probe
        probe = VMobject()

        def tick(_mob, _dt=0):
            self.step()

        probe.add_updater(tick)
        scene.add(probe)
        self._attached_probe = probe
        return probe

    def detach(self, scene=None) -> None:
        probe = self._attached_probe
        if probe is None:
            return
        if scene is not None:
            try:
                scene.remove(probe)
            except Exception:
                pass
        self._attached_probe = None
        if DRuntime.current() is self:
            DRuntime.set_current(None)

    def close(self, scene=None) -> None:
        if self._closed:
            return
        for effect in tuple(self._effects):
            effect.dispose()
        self.detach(scene)
        self._dirty_nodes.clear()
        self._dirty_renderers.clear()
        self._dirty_effects.clear()
        self._closed = True
        if DRuntime.current() is self:
            DRuntime.set_current(None)

    @contextmanager
    def batch(self):
        self._batch_depth += 1
        try:
            yield self
        finally:
            self._batch_depth -= 1
            if self._batch_depth == 0 and (self._dirty_nodes or self._dirty_renderers or self._dirty_effects):
                self.flush()

    def step(self) -> None:
        if self._closed or self._is_flushing:
            return
        changed = False
        for source in tuple(self._sources):
            changed = source.sync() or changed
        if changed or self._dirty_nodes or self._dirty_renderers or self._dirty_effects:
            self.flush()

    def flush(self) -> None:
        if self._closed or self._is_flushing or self._batch_depth > 0:
            return
        self._is_flushing = True
        try:
            self.stats["flushes"] += 1
            dirty_nodes = self._ordered_dirty_nodes()
            self.stats["nodes"] += len(dirty_nodes)
            for node in dirty_nodes:
                node._recompute_if_needed()
            guard = 0
            while self._dirty_renderers and guard < 50:
                guard += 1
                dirty_renderers = self._pop_live(self._dirty_renderers)
                self.stats["renderers"] += len(dirty_renderers)
                for renderer in dirty_renderers:
                    renderer.refresh()
            if guard >= 50:
                raise RuntimeError("Reactive renderers did not settle; check for a cycle in a rebuild builder.")
            guard = 0
            while self._dirty_effects and guard < 100:
                guard += 1
                dirty_effects = self._ordered_effects(self._pop_live(self._dirty_effects))
                self.stats["effects"] += len(dirty_effects)
                for effect in dirty_effects:
                    effect.refresh()
            if guard >= 100:
                raise RuntimeError("Reactive object effects did not settle; check for a cycle.")
        finally:
            self._is_flushing = False

    def _ordered_dirty_nodes(self) -> List[Any]:
        nodes = self._pop_live(self._dirty_nodes)
        node_set = set(nodes)
        indegree = {node: 0 for node in nodes}
        outgoing = {node: [] for node in nodes}
        for node in nodes:
            for dep in node.deps:
                if dep in node_set:
                    indegree[node] += 1
                    outgoing[dep].append(node)
        queue = deque(node for node in nodes if indegree[node] == 0)
        ordered = []
        while queue:
            node = queue.popleft()
            ordered.append(node)
            for nxt in outgoing[node]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        ordered_set = set(ordered)
        ordered.extend(node for node in nodes if node not in ordered_set)
        return ordered

    def _ordered_effects(self, effects: List[Any]) -> List[Any]:
        effect_set = set(effects)
        target_to_effect = {id(effect.target): effect for effect in effects if effect.target is not None}
        indegree = {effect: 0 for effect in effects}
        outgoing = {effect: [] for effect in effects}
        for effect in effects:
            for anchor in effect.anchors:
                parent = target_to_effect.get(id(anchor))
                if parent in effect_set:
                    indegree[effect] += 1
                    outgoing[parent].append(effect)
        queue = deque(effect for effect in effects if indegree[effect] == 0)
        ordered = []
        while queue:
            effect = queue.popleft()
            ordered.append(effect)
            for nxt in outgoing[effect]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        ordered_set = set(ordered)
        ordered.extend(effect for effect in effects if effect not in ordered_set)
        return ordered

    def _pop_live(self, dirty: Dict[int, weakref.ReferenceType[Any]]) -> List[Any]:
        refs = list(dirty.values())
        dirty.clear()
        return [obj for ref in refs if (obj := ref()) is not None]

    def snapshot_stats(self) -> dict[str, int]:
        snap = dict(self.stats)
        self.stats = {key: 0 for key in self.stats}
        return snap

    def dispose_mobject(self, mob: Mobject) -> None:
        renderer = getattr(mob, "_dreactive_renderer", None)
        if renderer is not None:
            renderer.dispose()
        for effect in tuple(self._effects_by_target.get(id(mob), ())):
            effect.dispose()
        for effect in tuple(self._effects_by_anchor.get(id(mob), ())):
            effect.dispose()


def require_runtime(runtime: Optional[DRuntime] = None) -> DRuntime:
    runtime = runtime or DRuntime.current()
    if runtime is None:
        raise RuntimeError("Manim Stateflow requires an active DRuntime. Use ReactiveScene or pass runtime= explicitly.")
    return runtime
