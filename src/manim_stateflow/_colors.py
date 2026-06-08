"""Color interpolation helpers for reactive animation values."""

from __future__ import annotations

import re
from typing import Any, Callable

import numpy as np


_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_hex_color(value: Any) -> bool:
    return isinstance(value, str) and _HEX_COLOR_RE.match(value) is not None


def hex_to_rgb(value: str) -> np.ndarray:
    value = value.lstrip("#")
    return np.array([int(value[index:index + 2], 16) for index in (0, 2, 4)], dtype=float) / 255.0


def rgb_to_hex(rgb: np.ndarray) -> str:
    channels = (rgb.clip(0.0, 1.0) * 255.0).round().astype(int)
    return "#{:02x}{:02x}{:02x}".format(*channels)


def make_hex_color_resolver(start: Any, target: Any) -> Callable[[float], str] | None:
    if not (is_hex_color(start) and is_hex_color(target)):
        return None

    start_rgb = hex_to_rgb(start)
    delta = hex_to_rgb(target) - start_rgb
    return lambda alpha: rgb_to_hex(start_rgb + delta * alpha)
