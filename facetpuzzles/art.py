"""Artwork for the puzzle face.

Either a user-supplied image, or procedural art generated from the seed. The
procedural art exists so a printed puzzle is actually solvable: every region
looks a little different, unlike a blank sheet.
"""

from __future__ import annotations

import base64
import colorsys
import mimetypes
import random
from pathlib import Path


def hsl(h: float, s: float, l: float) -> str:
    """Hex colour from hue (deg) and saturation/lightness (percent)."""
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, l / 100, s / 100)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def image_art(path: str | Path, x: float, y: float, w: float, h: float) -> str:
    """Embed an image file, scaled to cover the box (cropped, not stretched)."""
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return (
        f'<image x="{x}" y="{y}" width="{w}" height="{h}" '
        f'preserveAspectRatio="xMidYMid slice" href="data:{mime};base64,{data}"/>'
    )


def procedural_art(seed: int, x: float, y: float, w: float, h: float) -> str:
    """Layered gradient, rings and dots. Deterministic for a given seed."""
    rng = random.Random(seed * 7919 + 13)
    hue = rng.uniform(0, 360)
    hue2 = (hue + rng.uniform(90, 180)) % 360
    gid = f"bg{seed}"
    parts = [
        "<defs>"
        f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{hsl(hue,55,28)}"/>'
        f'<stop offset="0.55" stop-color="{hsl((hue + hue2) / 2,50,52)}"/>'
        f'<stop offset="1" stop-color="{hsl(hue2,65,80)}"/>'
        "</linearGradient></defs>",
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{gid})"/>',
    ]
    size = max(w, h)
    # big concentric ring sets
    for _ in range(4):
        cx, cy = x + rng.uniform(0, w), y + rng.uniform(0, h)
        hh = rng.choice((hue, hue2, (hue + 40) % 360))
        for k in range(rng.randint(4, 9)):
            r = size * (0.04 + 0.035 * k)
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" '
                f'stroke="{hsl((hh + k * 9) % 360,70,45 + k * 4)}" '
                f'stroke-width="{size * 0.008:.2f}" opacity="0.75"/>'
            )
    # scattered translucent discs
    for _ in range(70):
        cx, cy = x + rng.uniform(0, w), y + rng.uniform(0, h)
        r = size * rng.uniform(0.008, 0.06)
        hh = (rng.choice((hue, hue2)) + rng.uniform(-30, 30)) % 360
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" '
            f'fill="{hsl(hh,rng.randint(45, 85),rng.randint(30, 85))}" '
            f'opacity="{rng.uniform(0.45, 0.9):.2f}"/>'
        )
    # a few bold stripes for long-range orientation cues
    for _ in range(3):
        y0 = y + rng.uniform(0, h)
        y1 = y + rng.uniform(0, h)
        parts.append(
            f'<path d="M {x:.1f},{y0:.1f} C {x + w * 0.33:.1f},{y0 + rng.uniform(-h, h) * 0.3:.1f} '
            f'{x + w * 0.66:.1f},{y1 + rng.uniform(-h, h) * 0.3:.1f} {x + w:.1f},{y1:.1f}" '
            f'fill="none" stroke="{hsl(rng.uniform(0, 360),60,92)}" '
            f'stroke-width="{size * 0.012:.2f}" opacity="0.6"/>'
        )
    return "\n".join(parts)


def make_art(seed: int, x: float, y: float, w: float, h: float,
             image: str | Path | None = None) -> str:
    return image_art(image, x, y, w, h) if image else procedural_art(seed, x, y, w, h)
