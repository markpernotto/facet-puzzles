# Facet Puzzles

Generate puzzles you can print, cut, or 3D print. Pick an outline, pick what the pieces are cut from, pick straight or jigsaw for the edge and for the cuts, pick a piece count. Same seed + same settings = same puzzle, every time.

**[Play these puzzles in your browser →](https://markpernotto.github.io/facet-puzzles/)** Drag-and-snap, works on phones.

[![gallery](docs/gallery.png)](https://markpernotto.github.io/facet-puzzles/)

## The four knobs

| Setting | Options | Notes |
|---|---|---|
| `--shape` | `square` `rectangle` `triangle` `circle` | The outline. |
| `--fill` | `grid` `triangles` `hexagons` `rings` `shards` | What the pieces are cut from. Defaults to the shape's natural fill (grid / triangles / rings). Any fill works in any shape; pieces clipped by the outline are merged into their neighbours so nothing's a useless sliver. |
| `--edge` | `straight` `jigsaw` | Style of the outer perimeter. |
| `--cuts` | `straight` `jigsaw` | Style of the cuts between pieces. |
| `--pieces` | 10 and up | Exact. Ask for 55, get 55. |

Edge and cuts combine into four kinds of puzzle:

| | jigsaw cuts | straight cuts |
|---|---|---|
| **straight edge** | Classic jigsaw | Packing puzzle |
| **jigsaw edge** | All-jigsaw | **Reverse puzzle** — the edge pieces are the weird ones, the inside is clean geometry |

With straight cuts, merges that keep pieces convex are preferred, so a grid fill gives rectangles of mixed sizes and a triangle fill gives rhombi, trapezoids and bigger triangles.

## Install & run

```bash
pip install -e .            # needs Python 3.10+; pulls in shapely and cairosvg
facet-puzzle                # 100-piece classic, 10 x 10, letter landscape
facet-puzzle --shape triangle --edge jigsaw --cuts straight --pieces 55 --seed 3
facet-puzzle --shape circle --fill grid --edge jigsaw --cuts straight --pieces 40
facet-puzzle --image photo.jpg --pieces 200 --seed 9
```

Or without installing: `python -m facetpuzzles ...`

Sizes are in millimetres (`--width`, `--height`; for a triangle `--width` is the side, for a circle the diameter). Defaults fit US letter.

## What you get

For each puzzle, in `out/`:

- `*_print.pdf` — letter-size sheet: artwork clipped to the outline with cut lines on top. Print on cardstock. Pass `--image` to use your own picture; otherwise you get generated art so the puzzle is actually solvable.
- `*_cut.svg` — cut lines only, red hairline, puzzle-sized. Load into a Cricut/Silhouette (print-then-cut) or a laser.
- `*_design.svg/.png` — each piece in its own colour; the shape-only view.
- `*.scad` — OpenSCAD model. `part = "pieces"` prints the whole set in place with a small gap (`gap`, default 0.15 mm); `part = "tray"` prints a tray whose cavity follows the outline, tabs included. With a jigsaw edge, the tray is what makes the tabbed perimeter actually lock the puzzle together.

![tray](docs/tray-3d.png)

## Play on screen

`web/` holds a drag-and-snap puzzle table: one HTML file, no server. Pieces snap to the frame and to each other; turn them by tapping, with a two-finger twist, or by scrolling while dragging; pan and zoom like a map; drop in your own photo.

```bash
pip install -e .
python scripts/build_table.py --open    # all puzzles, including 300/500/1000 pieces
python scripts/build_table.py --demo    # the gallery puzzles, solo only -> docs/index.html (what's online)
```

Edit `PRESETS` in `scripts/build_table.py` to bake in different puzzles.

### Where this is going

A shared puzzle for two people on two phones. Each partner's loose pieces are private, and a piece only appears to the other person once it's fitted into the shared picture. Edge pieces always snap to the frame, so nobody can get stuck waiting. The local build (`--open`, not the online demo) has a one-screen preview of this: switch "Viewing as" between Partner A and Partner B.

## How it works

`facetpuzzles/mesh.py` is the whole engine:

1. Tile the outline's bounding box with the fill pattern, clip to the outline, and node everything into one planar mesh (shapely does the heavy geometry).
2. Merge cells smallest-first until there are exactly N pieces. Straight-cut puzzles start from a ~2.6× finer mesh so merging produces varied shapes.
3. Every boundary between two pieces becomes a run, drawn straight or with jigsaw tabs (long runs get several). Tab shape: three chained cubic Béziers with random jitter.
4. Every piece is checked; if tabs collide, the offending ones shrink and it re-checks. Then a final check that pieces are simple polygons, don't overlap, and exactly cover the outline.

Tests: `pytest` runs every outline × fill × style combination.

## Prior art

Programmatic jigsaw generators are a well-trodden hobby (Draradech's jigsaw generator, jkenlooper/piecemaker, proceduraljigsaw's projects, bonniee/svg-puzzle-gen). Puzzles with straight interior cuts were patented in the 1990s (US 5,022,655; US 5,957,454) — those patents have long since expired. What this project adds is the decoupling: any outline, any fill, either style on either boundary, exact piece counts, and the tray for 3D printing.

## License

MIT © Facet Build, LLC
