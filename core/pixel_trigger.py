"""Fast screen pixel capture (via mss) and RGB trigger comparison."""

from __future__ import annotations

import logging
import threading
from typing import Sequence

import mss

logger = logging.getLogger(__name__)
_thread_local = threading.local()


def _get_sct() -> mss.base.MSSBase:
    sct = getattr(_thread_local, "sct", None)
    if sct is None:
        sct = mss.mss()
        _thread_local.sct = sct
    return sct


def close_thread_sct() -> None:
    """Close and clear the thread-local mss instance to prevent GDI handle leaks."""
    sct = getattr(_thread_local, "sct", None)
    if sct is not None:
        _thread_local.sct = None
        try:
            sct.close()
        except Exception as exc:
            logger.debug("Failed to close thread-local mss instance: %s", exc)


def get_pixel_rgb(x: int, y: int) -> tuple[int, int, int]:
    """Capture a 1x1 pixel at physical screen coordinates (x, y) and return (R, G, B)."""
    sct = _get_sct()
    monitor = {"left": int(x), "top": int(y), "width": 1, "height": 1}
    img = sct.grab(monitor)
    rgb = img.rgb
    return int(rgb[0]), int(rgb[1]), int(rgb[2])


def rgb_matches(
    actual: Sequence[int],
    target: Sequence[int],
    tolerance: int = 15,
) -> bool:
    """Return True if all RGB channels of actual are within +-tolerance of target."""
    tol = max(0, int(tolerance))
    return (
        abs(int(actual[0]) - int(target[0])) <= tol
        and abs(int(actual[1]) - int(target[1])) <= tol
        and abs(int(actual[2]) - int(target[2])) <= tol
    )


def evaluate_pixel_condition(
    actual: Sequence[int],
    target: Sequence[int],
    tolerance: int = 15,
    condition: str = "match",
) -> bool:
    """Evaluate 'match' (wait for color) or 'mismatch' (wait for color change)."""
    matched = rgb_matches(actual, target, tolerance)
    if str(condition).strip().lower() == "mismatch":
        return not matched
    return matched


def sample_region_pixels(
    left: int,
    top: int,
    width: int,
    height: int,
    points: Sequence[tuple[int, int]],
) -> list[tuple[int, int, int]]:
    """Capture a screen region once and sample relative (dx, dy) points as RGB tuples."""
    if width <= 0 or height <= 0 or not points:
        return []
    sct = _get_sct()
    img = sct.grab({"left": int(left), "top": int(top), "width": int(width), "height": int(height)})
    rgb_bytes = img.rgb
    stride = width * 3
    samples: list[tuple[int, int, int]] = []
    for dx, dy in points:
        cx = max(0, min(width - 1, int(dx)))
        cy = max(0, min(height - 1, int(dy)))
        offset = cy * stride + cx * 3
        samples.append((rgb_bytes[offset], rgb_bytes[offset + 1], rgb_bytes[offset + 2]))
    return samples
