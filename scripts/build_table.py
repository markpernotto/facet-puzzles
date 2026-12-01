"""Build web/table.html: the drag-and-snap prototype with a few puzzles baked in.

    python scripts/build_table.py           # writes web/table.html
    python scripts/build_table.py --open    # ...and opens it in your browser
    python scripts/build_table.py --demo    # solo-only small puzzles -> docs/index.html (GitHub Pages)

Edit PRESETS to change which puzzles are included. The page needs nothing but a
browser: open the file directly, or serve the folder with `python -m http.server`.
Only shapely is needed here (no cairo), since the page rasterises the art itself.
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from facetpuzzles.art import procedural_art  # noqa: E402
from facetpuzzles.mesh import build_puzzle  # noqa: E402

# name, shape, fill, edge style, cut style, pieces, seed
PRESETS = [
    ("Reverse triangle", "triangle", "triangles", "jigsaw", "straight", 36, 3),
    ("Circle of rings", "circle", "rings", "jigsaw", "jigsaw", 40, 5),
    ("Shards with tabs", "square", "shards", "straight", "jigsaw", 40, 13),
    ("Shards", "square", "shards", "straight", "straight", 30, 9),
    ("Classic", "rectangle", "grid", "straight", "jigsaw", 48, 11),
    ("Classic, 300 pieces", "rectangle", "grid", "straight", "jigsaw", 300, 21),
    ("Classic, 500 pieces", "rectangle", "grid", "straight", "jigsaw", 500, 22),
    ("Classic, 1000 pieces", "rectangle", "grid", "straight", "jigsaw", 1000, 23),
]

# the public demo (--demo) keeps only the small puzzles, so the page loads fast on a phone
DEMO_MAX = 60


def puzzle_json(pz, name: str, seed: int) -> dict:
    """Everything the page needs: piece outlines, who touches whom, the frame, the art."""
    s = pz.settings
    x0, y0, x1, y1 = pz.bbox
    w, h = x1 - x0, y1 - y0
    neighbours = sorted({tuple(sorted(r.pieces)) for r in pz.runs if -1 not in r.pieces})
    edge = {r.pieces[0] for r in pz.runs if r.outer}
    pieces = []
    for k, ol in enumerate(pz.outlines):
        xs = [p[0] for p in ol]
        ys = [p[1] for p in ol]
        pieces.append({
            "d": "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in ol) + "Z",
            "cx": round(sum(xs) / len(xs), 2), "cy": round(sum(ys) / len(ys), 2),
            "edge": k in edge,
        })
    art = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {w} {h}" '
           f'width="{w * 10:.0f}" height="{h * 10:.0f}">' + procedural_art(seed, x0, y0, w, h) + "</svg>")
    return {
        "name": name,
        "label": f"{s['pieces']} pieces · {s['shape']} · {s['fill']} fill · {s['outer']} edge / {s['inner']} cuts",
        "fill": s["fill"],
        "bbox": [round(v, 2) for v in (x0, y0, x1, y1)],
        "frame": "M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in pz.outline) + "Z",
        "art": art,
        "pieces": pieces,
        "neighbors": neighbours,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--open", action="store_true", help="open the page when done")
    ap.add_argument("--demo", action="store_true",
                    help=f"public demo: solo only, puzzles up to {DEMO_MAX} pieces, writes docs/index.html")
    ap.add_argument("--out", help="output file (default web/table.html, or docs/index.html with --demo)")
    a = ap.parse_args(argv)
    presets = [p for p in PRESETS if p[5] <= DEMO_MAX] if a.demo else PRESETS
    out = Path(a.out or (ROOT / "docs" / "index.html" if a.demo else ROOT / "web" / "table.html"))

    data = []
    for name, shape, fill, outer, inner, n, seed in presets:
        pz = build_puzzle(shape, n, fill, outer, inner, seed=seed)
        d = puzzle_json(pz, name, seed)
        data.append(d)
        print(f"{name}: {len(d['pieces'])} pieces, {len(d['neighbors'])} neighbour pairs")

    template = (ROOT / "web" / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":"))
    assert "</script" not in payload.lower()
    page = template.replace("__DEMO__", "true" if a.demo else "false").replace("__DATA__", payload)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")
    if a.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
