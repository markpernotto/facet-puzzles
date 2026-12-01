"""Regenerate docs/gallery.png — a contact sheet of outline/fill/style combos."""
import colorsys

from facetpuzzles.mesh import build_puzzle

COMBOS = [
    ("circle", "rings", "jigsaw", "jigsaw", 40),
    ("circle", "grid", "jigsaw", "straight", 40),
    ("circle", "triangles", "jigsaw", "straight", 45),
    ("square", "hexagons", "straight", "jigsaw", 36),
    ("rectangle", "grid", "jigsaw", "straight", 50),
    ("square", "shards", "straight", "straight", 30),
    ("triangle", "rings", "jigsaw", "straight", 40),
    ("triangle", "hexagons", "straight", "jigsaw", 30),
    ("rectangle", "hexagons", "jigsaw", "jigsaw", 48),
]
SEED = 5  # every gallery puzzle uses this seed; scripts/build_table.py --demo builds the same nine
CELL, COLS, LABEL = 360, 3, 56


def piece_colour(j: int) -> str:
    """Gallery palette: golden-ratio hue steps, so neighbouring piece numbers differ. Shared with build_table.py."""
    r, g, b = colorsys.hls_to_rgb((j * 0.618) % 1, 0.62, 0.45)
    return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"


def main(path="docs/gallery.png"):
    import cairosvg  # only needed to draw the PNG

    rows = (len(COMBOS) + COLS - 1) // COLS
    W, H = CELL * COLS, (CELL + LABEL) * rows
    parts = [f'<rect width="{W}" height="{H}" fill="#f4f1ea"/>']
    for idx, (sh, f, o, i, n) in enumerate(COMBOS):
        pz = build_puzzle(sh, n, f, o, i, seed=SEED)
        x0, y0, x1, y1 = pz.bbox
        k = (CELL - 40) / max(x1 - x0, y1 - y0)
        gx, gy = (idx % COLS) * CELL, (idx // COLS) * (CELL + LABEL)
        cx = gx + (CELL - (x1 - x0) * k) / 2
        cy = gy + 20 + (CELL - 40 - (y1 - y0) * k) / 2
        parts.append(f'<g transform="translate({cx - x0 * k:.2f},{cy - y0 * k:.2f}) scale({k:.4f})">')
        for j, ol in enumerate(pz.outlines):
            d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in ol) + " Z"
            parts.append(f'<path d="{d}" fill="{piece_colour(j)}" '
                         f'stroke="#222" stroke-width="{0.9 / k:.2f}" stroke-linejoin="round"/>')
        parts.append("</g>")
        for line, (txt, size, col) in enumerate([(f"{sh} · {f} fill · {n} pc", 15, "#222"),
                                                  (f"{o} edge / {i} cuts", 13, "#666")]):
            parts.append(f'<text x="{gx + CELL / 2}" y="{gy + CELL + 4 + line * 19}" text-anchor="middle" '
                         f'font-family="Helvetica" font-size="{size}" fill="{col}">{txt}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}">' + "\n".join(parts) + "</svg>")
    cairosvg.svg2png(bytestring=svg.encode(), write_to=path, output_width=int(W * 1.5))


if __name__ == "__main__":
    main()
