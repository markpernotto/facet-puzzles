"""The puzzle engine.

Every puzzle is built from four independent choices:

    outline  square | rectangle | triangle | circle
    fill     grid | triangles | hexagons | rings | shards
    outer    straight | jigsaw     (style of the perimeter)
    inner    straight | jigsaw     (style of the cuts between pieces)

Pipeline:
1. Tile the outline's bounding box with the fill pattern, clip to the outline,
   and node everything into one planar mesh of small cells.
2. Merge cells, smallest first, until there are exactly N pieces. This also
   absorbs the slivers that clipping leaves along the rim. For straight-cut
   puzzles, merges that keep pieces convex (rectangles stay rectangles) are
   preferred.
3. Each boundary between two pieces (or a piece and the outside) becomes a
   "run". Runs are drawn straight or with jigsaw tabs depending on style;
   long runs get several tabs.
4. Every piece is checked for colliding tabs; offenders get smaller tabs.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from shapely.geometry import GeometryCollection, MultiPoint, Polygon, box
from shapely import union_all
from shapely.ops import polygonize, unary_union, voronoi_diagram

from .tabs import Point, sample, tab_local

TAU = 2 * math.pi
GRID = 1e-3          # coordinate snapping, mm
ARC_STEPS = 720      # circle resolution (0.5 degree)

SHAPES = ("square", "rectangle", "triangle", "circle")
FILLS = ("grid", "triangles", "hexagons", "rings", "shards")
STYLES = ("straight", "jigsaw")
NATIVE_FILL = {"square": "grid", "rectangle": "grid", "triangle": "triangles", "circle": "rings"}


# --------------------------------------------------------------------------- outlines

def make_outline(shape: str, width: float | None, height: float | None) -> Polygon:
    if shape == "square":
        s = width or height or 190.0
        return box(0, 0, s, s)
    if shape == "rectangle":
        return box(0, 0, width or 254.0, height or 190.5)
    if shape == "triangle":
        s = width or 220.0
        h = s * math.sqrt(3) / 2
        return Polygon([(s / 2, 0), (s, h), (0, h)])
    if shape == "circle":
        r = (width or 190.0) / 2
        return Polygon([(r + r * math.cos(TAU * i / ARC_STEPS), r + r * math.sin(TAU * i / ARC_STEPS))
                        for i in range(ARC_STEPS)])
    raise ValueError(f"unknown shape {shape!r} (choose from {', '.join(SHAPES)})")


# --------------------------------------------------------------------------- fills

def _grid_dims(n: int, width: float, height: float) -> tuple[int, int]:
    """cols x rows close to n with near-square cells (fewest extra cells)."""
    best = None
    for cols in range(1, n + 1):
        rows = math.ceil(n / cols)
        aspect = abs(math.log((width / cols) / (height / rows)))
        score = (cols * rows - n) + 3 * aspect
        if best is None or score < best[0]:
            best = (score, cols, rows)
    return best[1], best[2]


def fill_grid(outline: Polygon, cells: int, shape: str, rng) -> list[Polygon]:
    minx, miny, maxx, maxy = outline.bounds
    w, h = maxx - minx, maxy - miny
    if shape in ("square", "rectangle"):
        cols, rows = _grid_dims(cells, w, h)
        cw, rh = w / cols, h / rows
        x0, y0 = minx, miny
    else:
        cw = rh = math.sqrt(outline.area / cells)
        cols, rows = math.ceil(w / cw) + 2, math.ceil(h / rh) + 2
        x0 = (minx + maxx) / 2 - cols * cw / 2
        y0 = (miny + maxy) / 2 - rows * rh / 2
    return [box(x0 + c * cw, y0 + r * rh, x0 + (c + 1) * cw, y0 + (r + 1) * rh)
            for c in range(cols) for r in range(rows)]


def fill_triangles(outline: Polygon, cells: int, shape: str, rng) -> list[Polygon]:
    minx, miny, maxx, maxy = outline.bounds
    if shape == "triangle":  # align the lattice exactly with the outline
        n = math.ceil(math.sqrt(cells))
        u = (maxx - minx) / n
        ax, ay = (minx + maxx) / 2, miny
    else:
        u = math.sqrt(4 * (outline.area / cells) / math.sqrt(3))
        ax, ay = (minx + maxx) / 2, (miny + maxy) / 2
    h = u * math.sqrt(3) / 2

    def pt(r, k):
        return (ax + (k - r / 2) * u, ay + r * h)

    tiles = []
    for r in range(math.floor((miny - ay) / h) - 1, math.ceil((maxy - ay) / h) + 1):
        lo = math.floor(r / 2 + (minx - ax) / u) - 2
        hi = math.ceil(r / 2 + (maxx - ax) / u) + 2
        for k in range(lo, hi):
            tiles.append(Polygon([pt(r, k), pt(r + 1, k), pt(r + 1, k + 1)]))
            tiles.append(Polygon([pt(r, k), pt(r, k + 1), pt(r + 1, k + 1)]))
    return tiles


def fill_hexagons(outline: Polygon, cells: int, shape: str, rng) -> list[Polygon]:
    minx, miny, maxx, maxy = outline.bounds
    a = math.sqrt(2 * (outline.area / cells) / (3 * math.sqrt(3)))
    dx, dy = 1.5 * a, math.sqrt(3) * a
    cx0, cy0 = (minx + maxx) / 2, (miny + maxy) / 2
    tiles = []
    for i in range(math.floor((minx - cx0) / dx) - 1, math.ceil((maxx - cx0) / dx) + 2):
        for j in range(math.floor((miny - cy0) / dy) - 1, math.ceil((maxy - cy0) / dy) + 2):
            cx = cx0 + i * dx
            cy = cy0 + j * dy + (dy / 2 if i % 2 else 0)
            tiles.append(Polygon([(cx + a * math.cos(TAU * s / 6), cy + a * math.sin(TAU * s / 6))
                                  for s in range(6)]))
    return tiles


def fill_rings(outline: Polygon, cells: int, shape: str, rng) -> list[Polygon]:
    """Dartboard: centre disc plus staggered rings, cells roughly equal in area."""
    c = outline.centroid
    cx, cy = c.x, c.y
    if shape == "circle":
        rmax = (outline.bounds[2] - outline.bounds[0]) / 2 * 1.01
        usable = outline.area * 1.01 ** 2
    else:
        rmax = max(math.hypot(x - cx, y - cy) for x, y in outline.exterior.coords) * 1.01
        usable = math.pi * rmax ** 2
    area = outline.area / cells
    s = math.sqrt(area)
    r0 = math.sqrt(1.6 * area / math.pi)
    rings = max(1, round((rmax - r0) / s))
    radii = [r0 + (rmax - r0) * i / rings for i in range(rings + 1)]
    scale = usable / (math.pi * rmax ** 2)  # circle outline: only part of the last ring is inside
    sectors = [max(3, round(scale * math.pi * (radii[i + 1] ** 2 - radii[i] ** 2) / area))
               for i in range(rings)]

    theta = []  # outer-end angles of each ring's radial cuts
    for s_i in sectors:
        off = rng.uniform(0, TAU)
        theta.append([(off + TAU * j / s_i) % TAU for j in range(s_i)])
    phi = [list(theta[0])]  # inner-end angles, snapped onto the ring below if close
    for i in range(1, rings):
        snapped = []
        for a in theta[i]:
            near = min(theta[i - 1], key=lambda b: abs((a - b + math.pi) % TAU - math.pi))
            gap = abs((a - near + math.pi) % TAU - math.pi)
            snapped.append(near if gap < 0.3 * TAU / sectors[i] else a)
        phi.append(snapped)

    def arc(r, a0, a1):
        """Points on radius r from a0 CCW to a1, on the shared 0.5-degree grid."""
        span = (a1 - a0) % TAU or TAU
        step = TAU / ARC_STEPS
        angs = [a0] + [a0 + ((k * step - a0) % TAU) for k in range(ARC_STEPS)
                       if 1e-9 < (k * step - a0) % TAU < span - 1e-9]
        angs.sort()
        angs.append(a0 + span)
        return [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in angs]

    tiles = [Polygon(arc(radii[0], 0, TAU)[:-1])]
    for i in range(rings):
        n_i = sectors[i]
        for j in range(n_i):
            j2 = (j + 1) % n_i
            inner = arc(radii[i], phi[i][j], phi[i][j2])
            outer = arc(radii[i + 1], theta[i][j], theta[i][j2])
            tiles.append(Polygon(inner + list(reversed(outer))))
    return tiles


def fill_shards(outline: Polygon, cells: int, shape: str, rng) -> list[Polygon]:
    """Relaxed Voronoi cells: irregular, glass-shard pieces."""
    minx, miny, maxx, maxy = outline.bounds
    env = box(minx - 1, miny - 1, maxx + 1, maxy + 1)
    count = max(cells, round(cells * env.area / outline.area))
    pts = [(rng.uniform(minx, maxx), rng.uniform(miny, maxy)) for _ in range(count)]
    for _ in range(3):  # Lloyd relaxation evens out cell sizes
        cells_v = [p.intersection(env) for p in voronoi_diagram(MultiPoint(pts), envelope=env).geoms]
        pts = [(p.centroid.x, p.centroid.y) for p in cells_v if not p.is_empty]
    return [p.intersection(env) for p in voronoi_diagram(MultiPoint(pts), envelope=env).geoms]


FILL_FUNCS = {"grid": fill_grid, "triangles": fill_triangles, "hexagons": fill_hexagons,
              "rings": fill_rings, "shards": fill_shards}


# --------------------------------------------------------------------------- planar mesh

@dataclass
class Mesh:
    verts: list[Point] = field(default_factory=list)
    edges: list[tuple[int, int]] = field(default_factory=list)
    edge_cells: list[list[int]] = field(default_factory=list)
    cells: list[list[tuple[int, bool]]] = field(default_factory=list)  # (edge id, forward)
    polys: list[Polygon] = field(default_factory=list)


def build_mesh(outline: Polygon, tiles: list[Polygon]) -> Mesh:
    """Clip tiles to the outline and node them into a shared-edge mesh."""
    rings = [outline.exterior]
    for t in tiles:
        clipped = t.intersection(outline, grid_size=GRID)
        for part in getattr(clipped, "geoms", [clipped]):
            if isinstance(part, Polygon) and part.area > 0:
                rings.append(part.exterior)
    faces = [f for f in polygonize(union_all(rings, grid_size=GRID))
             if f.area > 0 and outline.contains(f.representative_point())]

    m = Mesh()
    vid: dict[tuple, int] = {}
    eid: dict[tuple, int] = {}

    def v(p):
        key = (round(p[0], 3), round(p[1], 3))
        if key not in vid:
            vid[key] = len(m.verts)
            m.verts.append(key)
        return vid[key]

    for face in faces:
        coords = list(face.exterior.coords)[:-1]
        if face.exterior.is_ccw:  # y-down screen coords: store all loops one way
            coords.reverse()
        ids = [v(p) for p in coords]
        ids = [a for i, a in enumerate(ids) if a != ids[i - 1]]
        if len(ids) < 3:
            continue
        cid = len(m.cells)
        loop = []
        for i, a in enumerate(ids):
            b = ids[(i + 1) % len(ids)]
            key = (min(a, b), max(a, b))
            if key not in eid:
                eid[key] = len(m.edges)
                m.edges.append(key)
                m.edge_cells.append([])
            e = eid[key]
            m.edge_cells[e].append(cid)
            loop.append((e, m.edges[e][0] == a))
        m.cells.append(loop)
        m.polys.append(face)
    return m


# --------------------------------------------------------------------------- merging

def merge_cells(m: Mesh, target: int, rng: random.Random, prefer_convex: bool) -> list[list[int]]:
    n = len(m.cells)
    owner = list(range(n))
    members = {i: [i] for i in range(n)}
    hull = {i: m.polys[i].convex_hull for i in range(n)}
    area = {i: m.polys[i].area for i in range(n)}
    piece_area = sum(area.values()) / target

    def neighbours(p):
        out = set()
        for c in members[p]:
            for e, _ in m.cells[c]:
                for o in m.edge_cells[e]:
                    if owner[o] != p:
                        out.add(owner[o])
        return out

    while len(members) > target:
        order = sorted(members, key=lambda p: area[p] * rng.uniform(1.0, 1.35))
        done = False
        for strict in ((True, False) if prefer_convex else (False,)):
            for p in order:
                cands = neighbours(p)
                if not cands:
                    continue
                if strict:
                    # pieces never overlap, so the union is convex exactly when its
                    # hull has the same area as the two pieces together
                    ok = [q for q in cands
                          if GeometryCollection([hull[p], hull[q]]).convex_hull.area
                          <= (area[p] + area[q]) * (1 + 1e-4)]
                    if not ok:
                        if area[p] > 0.4 * piece_area:
                            continue
                        ok = list(cands)  # slivers merge wherever they can
                else:
                    ok = list(cands)
                q = min(ok, key=lambda q: area[q] * rng.uniform(1.0, 1.5))
                for c in members[q]:
                    owner[c] = p
                members[p] += members.pop(q)
                area[p] += area.pop(q)
                hull[p] = GeometryCollection([hull[p], hull.pop(q)]).convex_hull
                done = True
                break
            if done:
                break
        if not done:
            break
    return list(members.values())


# --------------------------------------------------------------------------- runs

@dataclass
class Run:
    verts: list[int]              # mesh vertex ids, start..end
    atoms: list[tuple[int, bool]]  # (edge id, edge direction matches run direction)
    pieces: tuple[int, int]       # (piece, piece) or (piece, -1) for the perimeter
    seed: float
    scale: float = 1.0            # tab size multiplier, shrunk if tabs collide
    pts: list[Point] = field(default_factory=list)

    @property
    def outer(self) -> bool:
        return -1 in self.pieces


def build_runs(m: Mesh, owner: dict[int, int], rng: random.Random) -> list[Run]:
    cut: dict[int, tuple] = {}
    for e, cs in enumerate(m.edge_cells):
        if len(cs) == 1:
            cut[e] = (owner[cs[0]], -1)
        elif owner[cs[0]] != owner[cs[1]]:
            cut[e] = tuple(sorted((owner[cs[0]], owner[cs[1]])))
    inc: dict[int, list[int]] = {}
    for e in cut:
        for v in m.edges[e]:
            inc.setdefault(v, []).append(e)

    def other(e, v):
        a, b = m.edges[e]
        return b if a == v else a

    def is_junction(v):
        es = inc[v]
        if len(es) != 2 or cut[es[0]] != cut[es[1]]:
            return True
        p = m.verts[v]
        a, b = m.verts[other(es[0], v)], m.verts[other(es[1], v)]
        d1 = (p[0] - a[0], p[1] - a[1])
        d2 = (b[0] - p[0], b[1] - p[1])
        cosang = (d1[0] * d2[0] + d1[1] * d2[1]) / (math.hypot(*d1) * math.hypot(*d2))
        return cosang < math.cos(math.radians(20))  # a real corner, not a curve

    junction = {v for v in inc if is_junction(v)}
    seen: set[int] = set()
    runs: list[Run] = []

    def walk(v0, e0):
        verts, atoms, v, e = [v0], [], v0, e0
        while True:
            seen.add(e)
            nxt = other(e, v)
            atoms.append((e, m.edges[e][0] == v))
            verts.append(nxt)
            v = nxt
            if v in junction or v == v0:
                break
            e = next((x for x in inc[v] if x not in seen), None)
            if e is None:
                break
        runs.append(Run(verts, atoms, cut[e0], rng.random()))

    for v in sorted(junction):
        for e in inc[v]:
            if e not in seen:
                walk(v, e)
    for e in cut:  # closed loops with no junctions at all
        if e not in seen:
            walk(m.edges[e][0], e)
    return runs


def _point_along(pts: list[Point], cum: list[float], s: float) -> Point:
    i = max(0, min(len(cum) - 2, next((k for k in range(1, len(cum)) if cum[k] >= s), len(cum) - 1) - 1))
    seg = cum[i + 1] - cum[i]
    t = 0.0 if seg == 0 else (s - cum[i]) / seg
    return (pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1]))


def render_run(m: Mesh, run: Run, style: str, ref: float,
               tab: float = 0.1, jitter: float = 0.04) -> list[Point]:
    base = [m.verts[v] for v in run.verts]
    cum = [0.0]
    for a, b in zip(base, base[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    length = cum[-1]
    if style != "jigsaw" or length < 0.35 * ref or run.scale < 0.15:
        return base
    rng = random.Random(run.seed)
    count = max(1, round(length / (1.4 * ref)))
    out: list[Point] = [base[0]]
    for j in range(count):
        s0, s1 = length * j / count, length * (j + 1) / count
        c0, c1 = _point_along(base, cum, s0), _point_along(base, cum, s1)
        lc = math.hypot(c1[0] - c0[0], c1[1] - c0[1])
        nx, ny = -(c1[1] - c0[1]) / lc, (c1[0] - c0[0]) / lc
        k = min(1.0, ref / lc) * run.scale
        local = sample(tab_local(rng, tab * k, jitter * k), steps=14)[1:] + [(1.0, 0.0)]
        for x, y in local:
            px, py = _point_along(base, cum, s0 + x * (s1 - s0))
            out.append((px + y * lc * nx, py + y * lc * ny))
    out[-1] = base[-1]
    return out


# --------------------------------------------------------------------------- puzzle

@dataclass
class Puzzle:
    outline_poly: Polygon
    mesh: Mesh
    pieces: list[list[int]]
    runs: list[Run]
    outlines: list[list[Point]]  # closed polygon per piece
    outline: list[Point]         # whole-puzzle perimeter, with tabs
    settings: dict

    @property
    def bbox(self):
        xs = [p[0] for p in self.outline]
        ys = [p[1] for p in self.outline]
        return min(xs), min(ys), max(xs), max(ys)


def _chain(segments: list[tuple[int, int, list[Point]]]) -> list[list[Point]]:
    """Chain directed (start_v, end_v, pts) segments into closed loops."""
    by_start: dict[int, list] = {}
    for s in segments:
        by_start.setdefault(s[0], []).append(s)
    loops = []
    while by_start:
        start = next(iter(by_start))
        v, pts = start, []
        while v in by_start:
            seg = by_start[v].pop()
            if not by_start[v]:
                del by_start[v]
            pts.extend(seg[2][:-1])
            v = seg[1]
            if v == start:
                break
        loops.append(pts)
    return loops


def _assemble(m: Mesh, groups, runs) -> tuple[list[list[Point]], list[Point]]:
    atom_dir = []
    for g in groups:
        d = {}
        for c in g:
            for e, fwd in m.cells[c]:
                d[e] = fwd
        atom_dir.append(d)
    per_piece: list[list] = [[] for _ in groups]
    perimeter = []
    for r in runs:
        e0, rf = r.atoms[0]
        for p in r.pieces:
            if p < 0:
                continue
            forward = atom_dir[p][e0] == rf
            seg = (r.verts[0], r.verts[-1], r.pts) if forward else \
                  (r.verts[-1], r.verts[0], list(reversed(r.pts)))
            per_piece[p].append(seg)
            if r.outer:
                perimeter.append(seg)
    outlines = []
    for segs in per_piece:
        loops = _chain(segs)
        if len(loops) != 1:
            raise _Invalid("piece with a hole")
        outlines.append(loops[0])
    return outlines, _chain(perimeter)[0]


class _Invalid(Exception):
    pass


def _bad_pieces(outlines: list[list[Point]], whole: Polygon) -> set[int]:
    from shapely.strtree import STRtree
    polys = [Polygon(o) for o in outlines]
    bad = {i for i, p in enumerate(polys) if not p.is_valid}
    good = [p if p.is_valid else p.buffer(0) for p in polys]
    tree = STRtree(good)
    for i, p in enumerate(good):
        for j in tree.query(p):
            if j > i and p.intersection(good[j]).area > 1e-6 * whole.area:
                bad |= {i, int(j)}
    return bad


def build_puzzle(shape: str = "rectangle", pieces: int = 100, fill: str | None = None,
                 outer: str = "straight", inner: str = "jigsaw", seed: int = 1,
                 width: float | None = None, height: float | None = None) -> Puzzle:
    if pieces < 10:
        raise ValueError("minimum is 10 pieces")
    fill = fill or NATIVE_FILL[shape]
    if fill not in FILL_FUNCS:
        raise ValueError(f"unknown fill {fill!r} (choose from {', '.join(FILLS)})")
    for s in (outer, inner):
        if s not in STYLES:
            raise ValueError(f"style must be one of {STYLES}")
    last = None
    for attempt in range(12):
        rng = random.Random(seed * 1000 + attempt)
        try:
            pz = _build_once(shape, pieces, fill, outer, inner, rng, width, height)
            pz.settings.update(seed=seed, attempt=attempt)
            return pz
        except _Invalid as err:
            last = err
    raise RuntimeError(f"could not build a valid layout: {last}")


def _build_once(shape, n, fill, outer, inner, rng, width, height) -> Puzzle:
    outline = make_outline(shape, width, height)
    straight_inside = inner == "straight"
    over = 2.6 if straight_inside else 1.0  # finer mesh for straight cuts -> varied shapes

    cells = math.ceil(n * over)
    for _ in range(5):
        mesh = build_mesh(outline, FILL_FUNCS[fill](outline, cells, shape, rng))
        if len(mesh.cells) >= n:
            break
        cells = math.ceil(cells * 1.25)
    else:
        raise _Invalid("not enough cells")

    groups = merge_cells(mesh, n, rng, prefer_convex=straight_inside)
    if len(groups) != n:
        raise _Invalid(f"merging stalled at {len(groups)} pieces")
    owner = {c: i for i, g in enumerate(groups) for c in g}
    ref = 0.8 * math.sqrt(outline.area / n)  # typical piece width, sets tab size

    runs = build_runs(mesh, owner, rng)
    for _ in range(6):  # render, check for colliding tabs, shrink offenders
        for r in runs:
            r.pts = render_run(mesh, r, outer if r.outer else inner, ref)
        outlines, perimeter = _assemble(mesh, groups, runs)
        bad = _bad_pieces(outlines, outline)
        if not bad:
            break
        for r in runs:
            if any(p in bad for p in r.pieces):
                r.scale *= 0.6
    else:
        raise _Invalid("tabs still collide")

    pz = Puzzle(outline, mesh, groups, runs, outlines, perimeter,
                dict(shape=shape, fill=fill, pieces=len(groups), outer=outer, inner=inner))
    problem = validate(pz)
    if problem:
        raise _Invalid(problem)
    return pz


def validate(pz: Puzzle) -> str | None:
    """Pieces are simple polygons, don't overlap, and exactly cover the outline."""
    polys = [Polygon(o) for o in pz.outlines]
    for i, p in enumerate(polys):
        if not p.is_valid:
            return f"piece {i} self-intersects"
    whole = Polygon(pz.outline)
    if not whole.is_valid:
        return "outline self-intersects"
    union = unary_union(polys)
    total = sum(p.area for p in polys)
    if abs(total - union.area) > 1e-3 * whole.area:
        return "pieces overlap"
    if abs(union.area - whole.area) > 1e-3 * whole.area:
        return "pieces don't cover the outline"
    return None
