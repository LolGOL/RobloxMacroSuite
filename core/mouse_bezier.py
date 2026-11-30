"""Pure-Python cubic Bezier trajectory math, minimum-jerk easing, and sub-pixel accumulator."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Tuple


def minimum_jerk(tau: float) -> float:
    """Evaluate 5th-order minimum-jerk easing curve on [0, 1]."""
    if tau <= 0.0:
        return 0.0
    if tau >= 1.0:
        return 1.0
    t2 = tau * tau
    t3 = t2 * tau
    return t3 * (10.0 - 15.0 * tau + 6.0 * t2)


@dataclass(frozen=True, slots=True)
class CubicBezierCurve:
    """Precomputed cubic Bezier curve endpoints and control points."""

    p0x: float
    p0y: float
    p1x: float
    p1y: float
    p2x: float
    p2y: float
    p3x: float
    p3y: float

    def evaluate(self, t: float) -> Tuple[float, float]:
        """Evaluate curve position at parameter t in [0, 1]."""
        if t <= 0.0:
            return self.p0x, self.p0y
        if t >= 1.0:
            return self.p3x, self.p3y

        u = 1.0 - t
        uu = u * u
        tt = t * t
        uuu = uu * u
        ttt = tt * t
        u2t3 = 3.0 * uu * t
        ut23 = 3.0 * u * tt

        x = uuu * self.p0x + u2t3 * self.p1x + ut23 * self.p2x + ttt * self.p3x
        y = uuu * self.p0y + u2t3 * self.p1y + ut23 * self.p2y + ttt * self.p3y
        return x, y

    def evaluate_eased(self, tau: float) -> Tuple[float, float]:
        """Evaluate curve position at normalized time tau using minimum-jerk easing."""
        return self.evaluate(minimum_jerk(tau))


def generate_control_points(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    curvature: float = 0.18,
    max_offset: float = 120.0,
    rng: random.Random | None = None,
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Generate natural asymmetric cubic Bezier control points (P1, P2)."""
    dx = float(end_x) - float(start_x)
    dy = float(end_y) - float(start_y)
    dist = math.hypot(dx, dy)

    if dist < 1e-6 or curvature <= 0.0:
        return (
            (start_x + dx * (1.0 / 3.0), start_y + dy * (1.0 / 3.0)),
            (start_x + dx * (2.0 / 3.0), start_y + dy * (2.0 / 3.0)),
        )

    rand = rng if rng is not None else random
    nx = -dy / dist
    ny = dx / dist

    t1 = rand.uniform(0.20, 0.38)
    t2 = rand.uniform(0.62, 0.85)
    amp = min(max(0.0, float(max_offset)), dist * max(0.0, float(curvature)))

    sign1 = -1.0 if rand.random() < 0.5 else 1.0
    sign2 = -1.0 if rand.random() < 0.5 else 1.0
    off1 = rand.uniform(0.25, 1.0) * amp * sign1
    off2 = rand.uniform(0.25, 1.0) * amp * sign2

    p1 = (start_x + dx * t1 + nx * off1, start_y + dy * t1 + ny * off1)
    p2 = (start_x + dx * t2 + nx * off2, start_y + dy * t2 + ny * off2)
    return p1, p2


def create_bezier_curve(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    curvature: float = 0.18,
    max_offset: float = 120.0,
    rng: random.Random | None = None,
) -> CubicBezierCurve:
    """Create a CubicBezierCurve from start to end with randomized natural control points."""
    p1, p2 = generate_control_points(
        start_x,
        start_y,
        end_x,
        end_y,
        curvature=curvature,
        max_offset=max_offset,
        rng=rng,
    )
    return CubicBezierCurve(
        p0x=float(start_x),
        p0y=float(start_y),
        p1x=p1[0],
        p1y=p1[1],
        p2x=p2[0],
        p2y=p2[1],
        p3x=float(end_x),
        p3y=float(end_y),
    )


def compute_move_duration(
    distance: float,
    min_duration: float = 0.04,
    max_duration: float = 0.35,
    speed: float = 1.0,
) -> float:
    """Compute Fitts-inspired smooth mouse transition duration in seconds."""
    if distance <= 0.0:
        return 0.0
    safe_speed = max(0.1, float(speed))
    base = 0.035 + 0.038 * math.log2(1.0 + distance / 16.0)
    clamped = max(min_duration, min(max_duration, base))
    return clamped / safe_speed


def allocate_move_budget(
    base_delay: float,
    distance: float,
    *,
    speed: float = 1.0,
    min_distance: float = 10.0,
    min_budget: float = 0.025,
    delay_fraction: float = 0.85,
    max_duration: float = 0.35,
) -> Tuple[float, float]:
    """Split base_delay into (pre_sleep, move_duration) while preserving total timing.

    Applies Fast-Path Bypass (returns move_duration == 0.0) when distance or
    available delay is too small for smooth interpolation.
    """
    delay = max(0.0, float(base_delay))
    if distance < min_distance or delay < min_budget:
        return delay, 0.0

    desired = compute_move_duration(
        distance,
        min_duration=min_budget,
        max_duration=max_duration,
        speed=speed,
    )
    move_duration = min(desired, delay * delay_fraction)
    if move_duration < min_budget:
        return delay, 0.0

    pre_sleep = max(0.0, delay - move_duration)
    return pre_sleep, move_duration


class ResidualAccumulator:
    """Accumulate sub-pixel float deltas so rounded integer steps preserve exact total delta."""

    __slots__ = ("err_x", "err_y", "_prev_x", "_prev_y")

    def __init__(self, start_x: float = 0.0, start_y: float = 0.0) -> None:
        self.err_x: float = 0.0
        self.err_y: float = 0.0
        self._prev_x: float = float(start_x)
        self._prev_y: float = float(start_y)

    def step_to(self, target_x: float, target_y: float) -> Tuple[int, int]:
        """Compute next integer (dx, dy) step toward (target_x, target_y) keeping fractional residual."""
        dx_f = (target_x - self._prev_x) + self.err_x
        dy_f = (target_y - self._prev_y) + self.err_y
        ix = int(round(dx_f))
        iy = int(round(dy_f))
        self.err_x = dx_f - ix
        self.err_y = dy_f - iy
        self._prev_x = target_x
        self._prev_y = target_y
        return ix, iy
