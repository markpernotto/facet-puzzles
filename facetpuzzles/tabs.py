"""Jigsaw tab geometry.

A tab edge is three cubic Bezier curves chained together (10 control points).
Points are built in a local frame where x runs 0..1 along the edge and y is
the perpendicular offset as a fraction of the edge length, then mapped to the
world. The shape follows the well-known parametric jigsaw tab construction:
a neck that pinches in, a round knob, and small random jitter so no two
tabs are identical.
"""

from __future__ import annotations

import math
import random

Point = tuple[float, float]


def tab_local(rng: random.Random, tab: float = 0.1, jitter: float = 0.04) -> list[Point]:
    """Return 10 local control points for one randomized tab (knob side random)."""
    t = tab * rng.uniform(0.9, 1.1)
    a, b, c, d, e = (rng.uniform(-jitter, jitter) for _ in range(5))
    side = rng.choice((-1.0, 1.0))
    pts = [
        (0.0, 0.0),
        (0.2, a),
        (0.5 + b + d, -t + c),
        (0.5 - t + b, t + c),
        (0.5 - 2 * t + b - d, 3 * t + c),
        (0.5 + 2 * t + b - d, 3 * t + c),
        (0.5 + t + b, t + c),
        (0.5 + b + d, -t + c),
        (0.8, e),
        (1.0, 0.0),
    ]
    return [(x, side * y) for x, y in pts]


def to_world(local: list[Point], p0: Point, p1: Point) -> list[Point]:
    """Map local tab control points onto the segment p0 -> p1."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length  # unit normal
    return [
        (p0[0] + x * dx + y * length * nx, p0[1] + x * dy + y * length * ny)
        for x, y in local
    ]


def tab_edge(rng: random.Random, p0: Point, p1: Point, tab: float = 0.1,
             jitter: float = 0.04) -> list[Point]:
    """World-space control points (10) for a tabbed edge from p0 to p1."""
    return to_world(tab_local(rng, tab, jitter), p0, p1)


def fmt(p: Point) -> str:
    return f"{p[0]:.3f},{p[1]:.3f}"


def bezier_path_cmds(ctrl: list[Point]) -> str:
    """SVG commands continuing from ctrl[0] (current point) through ctrl[-1]."""
    return " ".join(
        f"C {fmt(ctrl[i])} {fmt(ctrl[i + 1])} {fmt(ctrl[i + 2])}" for i in (1, 4, 7)
    )


def sample(ctrl: list[Point], steps: int = 12) -> list[Point]:
    """Polyline approximation of the 3-curve chain, excluding the final point."""
    out: list[Point] = []
    for i in (0, 3, 6):
        p0, p1, p2, p3 = ctrl[i:i + 4]
        for s in range(steps):
            u = s / steps
            v = 1 - u
            out.append((
                v**3 * p0[0] + 3 * v * v * u * p1[0] + 3 * v * u * u * p2[0] + u**3 * p3[0],
                v**3 * p0[1] + 3 * v * v * u * p1[1] + 3 * v * u * u * p2[1] + u**3 * p3[1],
            ))
    return out
