"""Small internal utilities shared across framework modules."""

from __future__ import annotations

from typing import Any, Dict
import weakref


class IdentityWeakSet:
    def __init__(self) -> None:
        self._data: Dict[int, weakref.ReferenceType[Any]] = {}

    def _purge_dead(self) -> None:
        for key, ref in list(self._data.items()):
            if ref() is None:
                self._data.pop(key, None)

    def add(self, item: Any) -> None:
        key = id(item)

        def _remove(_ref, k=key, selfref=weakref.ref(self)):
            self_obj = selfref()
            if self_obj is not None:
                self_obj._data.pop(k, None)

        self._data[key] = weakref.ref(item, _remove)

    def discard(self, item: Any) -> None:
        self._data.pop(id(item), None)

    def __iter__(self):
        self._purge_dead()
        for key, ref in list(self._data.items()):
            obj = ref()
            if obj is None:
                self._data.pop(key, None)
            else:
                yield obj

    def __len__(self) -> int:
        self._purge_dead()
        return len(self._data)

    def clear(self) -> None:
        self._data.clear()
