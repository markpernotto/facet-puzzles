"""Turn a Puzzle into files: cutter SVG, printable PDF, colour design view,
and an OpenSCAD model for 3D printing."""

from __future__ import annotations

import colorsys
from pathlib import Path

from . import render
from .art import make_art
from .mesh import Puzzle
from .tabs import Point


def _d(pts: list[Point], close: bool = False) -> str:
    s = "M " + " L ".join(f"{x:.3f},{y:.3f}" for x, y in pts)
    return s + (" Z" if close else "")


def _fit(pz: Puzzle, page: tuple[float, float], margin: float = 10.0):
    """Scale (never up) and translate so the puzzle sits centred on the page."""
    x0, y0, x1, y1 = pz.bbox
    w, h = x1 - x0, y1 - y0
    k = min(1.0, (page[0] - 2 * margin) / w, (page[1] - 2 * margin - 4) / h)
    ox = (page[0] - w * k) / 2 - x0 * k
    oy = (page[1] - 4 - h * k) / 2 - y0 * k
    return k, ox, oy


def _label(pz: Puzzle) -> str:
    s = pz.settings
    return (f"Facet Build · {s['pieces']}-piece {s['shape']} · {s['fill']} fill · "
            f"{s['outer']} edge / {s['inner']} cuts · seed {s['seed']}")


def _cut_paths(pz: Puzzle) -> list[str]:
    return [f'<path d="{_d(r.pts)}"/>' for r in pz.runs]


def cut_svg(pz: Puzzle) -> str:
    """Puzzle-sized cut lines only, red hairline, for a Cricut/Silhouette/laser."""
    x0, y0, x1, y1 = pz.bbox
    pad = 2
    body = (f'<g transform="translate({pad - x0:.3f},{pad - y0:.3f})" {render.CUT_STYLE}>'
            + "\n".join(_cut_paths(pz)) + "</g>")
    return render.svg_doc(round(x1 - x0 + 2 * pad, 3), round(y1 - y0 + 2 * pad, 3), body)


def print_svg(pz: Puzzle, image: str | None = None,
              page: tuple[float, float] = render.LETTER_LANDSCAPE) -> str:
    """Letter page: artwork clipped to the outline, cut lines on top."""
    k, ox, oy = _fit(pz, page)
    x0, y0, x1, y1 = pz.bbox
    body = [
        f'<g transform="translate({ox:.3f},{oy:.3f}) scale({k:.5f})">',
        f'<clipPath id="outline"><path d="{_d(pz.outline, True)}"/></clipPath>',
        f'<g clip-path="url(#outline)">{make_art(pz.settings["seed"], x0, y0, x1 - x0, y1 - y0, image)}</g>',
        f'<g fill="none" stroke="#1a1a1a" stroke-width="{0.35 / k:.3f}" stroke-linejoin="round">',
        *_cut_paths(pz),
        "</g></g>",
        render.footer(_label(pz), *page),
    ]
    return render.svg_doc(page[0], page[1], "\n".join(body))


def design_svg(pz: Puzzle) -> str:
    """Each piece in its own colour: the shape-only view a designer cares about."""
    x0, y0, x1, y1 = pz.bbox
    pad = 6
    parts = [f'<rect width="100%" height="100%" fill="#f4f1ea"/>',
             f'<g transform="translate({pad - x0:.3f},{pad - y0:.3f})">']
    golden = 0.61803398875
    for i, o in enumerate(pz.outlines):
        h = (i * golden) % 1.0
        r, g, b = colorsys.hls_to_rgb(h, 0.62, 0.45)
        parts.append(f'<path d="{_d(o, True)}" fill="#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}" '
                     f'stroke="#222" stroke-width="0.4" stroke-linejoin="round"/>')
    parts.append("</g>")
    return render.svg_doc(round(x1 - x0 + 2 * pad, 2), round(y1 - y0 + 2 * pad, 2), "\n".join(parts))


def scad(pz: Puzzle) -> str:
    """OpenSCAD model: the pieces (printed in place with a small gap) and a
    matching tray whose cavity follows the outline, tabs and all."""
    x0, y0, x1, y1 = pz.bbox

    def pl(pts):  # flip y so the model reads the same as the drawing from above
        return "[" + ",".join(f"[{x - x0:.3f},{y1 - y:.3f}]" for x, y in pts) + "]"

    lines = [
        f"// {_label(pz)}",
        "// Render in OpenSCAD, then F6 + export STL.",
        'part = "pieces";      // "pieces", "tray", or "both"',
        "thickness = 3;        // piece thickness, mm",
        "gap = 0.15;           // shrink each piece edge by this much (print tolerance)",
        "tray_wall = 6;        // tray rim width",
        "tray_floor = 1.6;",
        "tray_depth = 2.4;     // how much of the piece sits inside the tray",
        "",
        "pieces = [",
        ",\n".join("  " + pl(o) for o in pz.outlines),
        "];",
        f"outline = {pl(pz.outline)};",
        "",
        "module pieces() {",
        "  for (p = pieces) linear_extrude(thickness) offset(delta = -gap) polygon(p);",
        "}",
        "module tray() {",
        "  difference() {",
        "    linear_extrude(tray_floor + tray_depth) offset(r = tray_wall) polygon(outline);",
        "    translate([0, 0, tray_floor]) linear_extrude(tray_depth + 1)",
        "      offset(delta = gap) polygon(outline);",
        "  }",
        "}",
        'if (part == "pieces") pieces();',
        'if (part == "tray") tray();',
        'if (part == "both") { tray(); translate([0, 0, tray_floor]) pieces(); }',
    ]
    return "\n".join(lines) + "\n"


def build(pz: Puzzle, out_dir: Path, image: str | None = None, preview: bool = True,
          want_scad: bool = True) -> list[Path]:
    s = pz.settings
    name = f"{s['shape']}_{s['fill']}_{s['outer']}-{s['inner']}_{s['pieces']}pc_seed{s['seed']}"
    stem = out_dir / name
    written = render.write_outputs(cut_svg(pz), stem.with_name(name + "_cut"), pdf=False)
    written += render.write_outputs(print_svg(pz, image), stem.with_name(name + "_print"),
                                    pdf=True, png=preview)
    written += render.write_outputs(design_svg(pz), stem.with_name(name + "_design"),
                                    pdf=False, png=preview, png_width=1200)
    if want_scad:
        p = stem.with_name(name + ".scad")
        p.write_text(scad(pz), encoding="utf-8")
        written.append(p)
    return written
