"""Value snapshots, equality, and numeric interpolation helpers.

These helpers define how reactive state treats ordinary Python values at the
state boundary. They intentionally copy only common mutable containers and
preserve identity for unknown objects.
"""

from __future__ import annotations

from typing import Any

import numpy as np


def is_numeric_scalar(value: Any) -> bool:
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool)


def values_equal(left: Any, right: Any) -> bool:
    """Return structural equality without leaking ndarray truth values."""
    if left is right:
        return True
    if isinstance(left, np.ndarray) or isinstance(right, np.ndarray):
        try:
            return np.array_equal(np.asarray(left, dtype=object), np.asarray(right, dtype=object))
        except Exception:
            return False
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        if type(left) is not type(right) or len(left) != len(right):
            return False
        return all(values_equal(l_item, r_item) for l_item, r_item in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        if left.keys() != right.keys():
            return False
        return all(values_equal(left[key], right[key]) for key in left)
    try:
        return bool(left == right)
    except Exception:
        return False


def shallow_values_equal(left: Any, right: Any) -> bool:
    def item_equal(l_item: Any, r_item: Any) -> bool:
        if l_item is r_item:
            return True
        try:
            return bool(l_item == r_item)
        except Exception:
            return False

    if left is right:
        return True
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        if type(left) is not type(right) or len(left) != len(right):
            return False
        return all(item_equal(l_item, r_item) for l_item, r_item in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        if left.keys() != right.keys():
            return False
        return all(item_equal(left[key], right[key]) for key in left)
    try:
        return bool(left == right)
    except Exception:
        return False


def snapshot_value(value: Any) -> Any:
    """Snapshot mutable state values at the state boundary.

    State values are public source-of-truth values. Returning and storing
    defensive copies for common mutable containers keeps accidental in-place
    edits from bypassing dependency invalidation.
    """
    if isinstance(value, (int, float, bool, str, type(None), np.integer, np.floating, np.bool_)):
        return value
    if isinstance(value, np.ndarray):
        return value.copy()
    if isinstance(value, list):
        return [snapshot_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(snapshot_value(item) for item in value)
    if isinstance(value, dict):
        return {
            snapshot_value(key): snapshot_value(item)
            for key, item in value.items()
        }
    return value


def interpolate_numeric(start: Any, end: Any, alpha: float) -> Any:
    if is_numeric_scalar(start) and is_numeric_scalar(end):
        return (1 - alpha) * start + alpha * end
    if isinstance(start, np.ndarray) or isinstance(end, np.ndarray):
        start_arr = np.array(start)
        end_arr = np.array(end)
        if start_arr.shape != end_arr.shape:
            raise TypeError("Cannot interpolate arrays with different shapes. Use jump(...) for discrete changes.")
        if not np.issubdtype(start_arr.dtype, np.number) or not np.issubdtype(end_arr.dtype, np.number):
            raise TypeError("Cannot interpolate nonnumeric arrays. Use jump(...) for discrete changes.")
        return (1 - alpha) * start_arr + alpha * end_arr
    if isinstance(start, (list, tuple)) and isinstance(end, (list, tuple)):
        start_arr = np.array(start)
        end_arr = np.array(end)
        if start_arr.shape != end_arr.shape:
            raise TypeError("Cannot interpolate sequences with different shapes. Use jump(...) for discrete changes.")
        if not np.issubdtype(start_arr.dtype, np.number) or not np.issubdtype(end_arr.dtype, np.number):
            raise TypeError("Cannot interpolate nonnumeric sequences. Use jump(...) for discrete changes.")
        result = ((1 - alpha) * start_arr + alpha * end_arr).tolist()
        return tuple(result) if isinstance(start, tuple) else result
    raise TypeError(
        f"Cannot interpolate {type(start).__name__} to {type(end).__name__}. "
        "Wrap the target in jump(...) for a discrete change."
    )
