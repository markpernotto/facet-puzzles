"""Command line: facet-puzzle --shape triangle --fill triangles --edge jigsaw --cuts straight --pieces 55"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .mesh import FILLS, NATIVE_FILL, SHAPES, STYLES, build_puzzle
from .output import build


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="facet-puzzle",
        description="Generate printable, cuttable and 3D-printable puzzles.",
        epilog="Classic jigsaw: --edge straight --cuts jigsaw. "
               "Reverse puzzle: --edge jigsaw --cuts straight.",
    )
    ap.add_argument("--shape", choices=SHAPES, default="rectangle", help="outline shape")
    ap.add_argument("--fill", choices=FILLS, default=None,
                    help="what the pieces are cut from (default: matches the shape — "
                         + ", ".join(f"{k}→{v}" for k, v in NATIVE_FILL.items()) + ")")
    ap.add_argument("--edge", choices=STYLES, default="straight", help="perimeter style")
    ap.add_argument("--cuts", choices=STYLES, default="jigsaw", help="style of cuts between pieces")
    ap.add_argument("--pieces", type=int, default=100, help="exact piece count (minimum 10)")
    ap.add_argument("--seed", type=int, default=1, help="same seed + settings = same puzzle")
    ap.add_argument("--width", type=float, help="mm; side length for triangle, diameter for circle")
    ap.add_argument("--height", type=float, help="mm; rectangles only")
    ap.add_argument("--image", help="picture for the puzzle face (default: generated art)")
    ap.add_argument("--out", default="out", help="output folder")
    ap.add_argument("--no-preview", action="store_true", help="skip PNG previews")
    ap.add_argument("--no-scad", action="store_true", help="skip the OpenSCAD model")
    a = ap.parse_args(argv)

    if a.pieces < 10:
        ap.error("--pieces must be at least 10")
    try:
        pz = build_puzzle(a.shape, a.pieces, a.fill, a.edge, a.cuts, a.seed, a.width, a.height)
    except (ValueError, RuntimeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    for path in build(pz, Path(a.out), a.image, preview=not a.no_preview, want_scad=not a.no_scad):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
