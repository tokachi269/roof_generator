# SPDX-License-Identifier: GPL-3.0-or-later
"""One roof per storey: the part of its outline that no higher storey covers.

Each storey is an outline at the height of its eaves. A lower storey keeps the
area that the storeys standing on it leave open. Along their walls its edges are
walls, elsewhere they are the exterior edges they always were, and every
connected part is an ordinary roof footprint.
"""

from collections import defaultdict
from dataclasses import dataclass, field, replace
import math

from .errors import UnsupportedRoofError
from .footprint import analyze_rings, area, cross, inside, one_ring, sub
from .generation import GeneratedRoof, GenerationSettings, generate

# Outlines closer than this share of their size are drawn on the same line.
SNAP = 1e-5


@dataclass(frozen=True)
class Storey:
    outline: tuple[tuple[float, float], ...]
    elevation: float
    settings: GenerationSettings = field(default_factory=GenerationSettings)
    # Roof parts leaning on a higher storey; None repeats the main settings.
    lower_type: str | None = None
    lower_pitch: float | None = None

    @property
    def eave(self):
        return self.elevation + self.settings.eave_height

    @property
    def lower_settings(self):
        return replace(
            self.settings,
            roof_type=self.lower_type or self.settings.roof_type,
            pitch=self.settings.pitch if self.lower_pitch is None else self.lower_pitch,
        )


@dataclass(frozen=True)
class OpenArea:
    """Exterior ring, then holes. ``walls`` maps an edge to the storey behind it."""

    rings: tuple[tuple[tuple[float, float], ...], ...]
    walls: dict[int, int]


@dataclass(frozen=True)
class StoreyRoof:
    storey: int
    open_area: OpenArea
    roof: GeneratedRoof


def generate_storeys(storeys):
    """Roofs of one building, lowest storey first, or the reason it has none."""
    storeys = tuple(storeys)
    if not storeys:
        raise UnsupportedRoofError("a building needs at least one storey outline")
    if any(not math.isfinite(s.elevation) for s in storeys):
        raise UnsupportedRoofError("storey elevation must be finite")
    result = []
    for index in sorted(range(len(storeys)), key=lambda i: (storeys[i].elevation, i)):
        for part in open_areas(storeys, index):
            fp = analyze_rings(part.rings, part.walls)
            storey = storeys[index]
            roof = generate(fp, storey.lower_settings if part.walls else storey.settings)
            _check_walls(storeys, index, part, roof)
            result.append(StoreyRoof(index, part, roof))
    return tuple(result)


def separate_buildings(storeys):
    """Group storeys whose outlines overlap or touch along an edge in plan."""
    outlines = [_counterclockwise(s.outline) for s in storeys]
    boxes = [tuple((min(p[k] for p in o), max(p[k] for p in o)) for k in (0, 1)) for o in outlines]
    group = list(range(len(outlines)))
    for i, first in enumerate(outlines):
        for j in range(i):
            if group[i] == group[j] or any(
                boxes[i][k][0] > boxes[j][k][1] or boxes[j][k][0] > boxes[i][k][1] for k in (0, 1)
            ):
                continue
            size = _size([*first, *outlines[j]])
            whole = OpenArea((first,), {})
            if any(p.walls for p in _subtract(whole, outlines[j], j, size)) or _overlap(first, outlines[j], size):
                old, new = group[i], group[j]
                group = [new if g == old else g for g in group]
    return tuple(
        tuple(i for i, g in enumerate(group) if g == number) for number in dict.fromkeys(group)
    )


def open_areas(storeys, index):
    """Parts of one storey that carry a roof, with the storeys they lean on."""
    size = _size([p for s in storeys for p in s.outline])
    outlines = tuple(_counterclockwise(s.outline) for s in storeys)
    above = [
        i
        for i, s in enumerate(storeys)
        if s.elevation > storeys[index].elevation + SNAP * size
    ]
    for i, s in enumerate(storeys):
        if (
            i != index
            and i not in above
            and abs(s.elevation - storeys[index].elevation) <= SNAP * size
            and _overlap(outlines[index], outlines[i], size)
        ):
            raise UnsupportedRoofError("two outlines overlap at the same height")
    # A storey standing on another higher one does not stand on this one.
    standing = [
        i
        for i in above
        if not any(
            storeys[j].elevation < storeys[i].elevation - SNAP * size
            and _overlap(outlines[i], outlines[j], size)
            and _overlap(outlines[index], outlines[j], size)
            for j in above
        )
    ]
    parts = (OpenArea((outlines[index],), {}),)
    for i in standing:
        parts = tuple(q for p in parts for q in _subtract(p, outlines[i], i, size))
    return parts


def _check_walls(storeys, index, part, roof):
    fp, graph = roof.generation.footprint, roof.mesh.graph
    for edge in graph.edges:
        if edge.kind != "wall":
            continue
        upper = storeys[part.walls[fp.source_edges[edge.boundary.edge][0]]]
        top = storeys[index].elevation + fp.frame.scale * max(
            roof.mesh.vertices[v][2] for v in edge.vertices
        )
        if top > upper.eave + SNAP * fp.frame.scale:
            raise UnsupportedRoofError(
                f"the lower roof rises {top - upper.eave:.2f} above the eaves of the "
                "storey it leans on; use a lower pitch or a higher storey"
            )


def _size(points):
    return max(max(p[k] for p in points) - min(p[k] for p in points) for k in (0, 1))


def _counterclockwise(outline):
    points = tuple(tuple(float(x) for x in p) for p in outline)
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    if len(points) < 3 or not all(math.isfinite(x) for p in points for x in p):
        raise UnsupportedRoofError("a storey outline must be finite ordered XY points")
    return points if area(points) > 0 else points[::-1]


def _overlap(first, second, size):
    whole = OpenArea((first,), {})
    rest = sum(area(r) for p in _subtract(whole, second, 0, size) for r in p.rings)
    return area(first) - rest > (SNAP * size) * size


def _subtract(part, cutter, storey, size):
    """Remove a counterclockwise outline; its edges inside become walls."""
    near = SNAP * size
    corners = [p for ring in part.rings for p in ring]
    following, start = [], 0
    for ring in part.rings:
        following.extend(start + j for j in one_ring(len(ring)))
        start += len(ring)
    kept = [
        (corners[i], corners[j], part.walls.get(i)) for i, j in enumerate(following)
    ]
    cut = list(zip(cutter, cutter[1:] + cutter[:1]))
    points = _Points(near)
    # The lower outline is the reference: put a nearby cutter corner onto it.
    for p in corners:
        points.add(p)
    lines = [(a, b) for a, b, _ in kept]
    cut = [(points.onto(a, lines), points.onto(b, lines)) for a, b in cut]
    splits = [[a, b] for a, b in lines + cut]
    for i, first in enumerate(lines):
        for j, second in enumerate(cut, len(lines)):
            for p in _contacts(first, second, near):
                p = points.add(p)
                splits[i].append(p)
                splits[j].append(p)
    pieces = []
    for (a, b), found in zip(lines + cut, splits):
        d = sub(b, a)
        chain = sorted(set(found), key=lambda p: (p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1])
        pieces.append(list(zip(chain, chain[1:])))
    ours = [
        (u, v, role)
        for (_, _, role), chain in zip(kept, pieces)
        for u, v in chain
    ]
    theirs = {e for chain in pieces[len(lines):] for e in chain}
    outline = tuple(a for a, _ in cut)
    edges = {}
    for u, v, role in ours:
        if (u, v) in theirs:
            continue
        if (v, u) in theirs:
            # The higher storey stands just outside this edge.
            edges[u, v] = storey if role is None else role
        elif not inside(_middle(u, v), outline):
            edges[u, v] = role
    taken = {(u, v) for u, v, _ in ours}
    ring = tuple(corners)
    for u, v in theirs:
        if (u, v) not in taken and (v, u) not in taken and inside(_middle(u, v), ring, following):
            edges[v, u] = storey
    return _parts(edges, near)


def _middle(u, v):
    return (u[0] + v[0]) / 2, (u[1] + v[1]) / 2


class _Points:
    """Points within the snapping distance are the same point."""

    def __init__(self, near):
        self.near = near
        self.known = []

    def add(self, p):
        for q in self.known:
            if math.dist(p, q) <= self.near:
                return q
        self.known.append(p)
        return p

    def onto(self, p, lines):
        for q in self.known:
            if math.dist(p, q) <= self.near:
                return q
        for a, b in lines:
            foot = _foot(p, a, b)
            if foot is not None and math.dist(p, foot) <= self.near:
                return self.add(foot)
        return self.add(p)


def _foot(p, a, b):
    """Closest point of a segment when it is strictly between its ends."""
    d = sub(b, a)
    t = sum(x * y for x, y in zip(sub(p, a), d)) / (d[0] ** 2 + d[1] ** 2)
    return (a[0] + t * d[0], a[1] + t * d[1]) if 0 < t < 1 else None


def _contacts(first, second, near):
    """Points shared by two segments, including the ends of a common run."""
    (a, b), (c, d) = first, second
    found = []
    for p, u, v in ((a, c, d), (b, c, d), (c, a, b), (d, a, b)):
        foot = _foot(p, u, v)
        if p in (u, v) or foot is not None and math.dist(p, foot) <= near:
            found.append(p)
    if not found:
        e, f = sub(b, a), sub(d, c)
        turn = cross(e, f)
        if abs(turn) > 1e-12 * math.hypot(*e) * math.hypot(*f):
            t, s = cross(sub(c, a), f) / turn, cross(sub(c, a), e) / turn
            if 0 < t < 1 and 0 < s < 1:
                found.append((a[0] + t * e[0], a[1] + t * e[1]))
    return found


def _parts(edges, near):
    """Close the remaining edges around the open area on their left."""
    leaving = defaultdict(list)
    for u, v in edges:
        leaving[u].append(v)
    remaining = dict(edges)
    outer, holes = [], []
    for first in sorted(edges):
        if first not in remaining:
            continue
        ring, (u, v) = [], first
        while (u, v) in remaining:
            ring.append((u, remaining.pop((u, v))))
            back = sub(u, v)

            def turn(w):
                d = sub(w, v)
                angle = math.atan2(cross(d, back), d[0] * back[0] + d[1] * back[1])
                return angle if angle > 1e-12 else angle + 2 * math.pi

            if not leaving[v]:
                raise UnsupportedRoofError("storey outlines leave an open boundary")
            u, v = v, min(leaving[v], key=turn)
        if (u, v) != first:
            raise UnsupportedRoofError("storey outlines leave an open boundary")
        ring = _straighten(ring, near)
        if len(ring) >= 3:
            (outer if area([p for p, _ in ring]) > 0 else holes).append(ring)
    groups = [[ring] for ring in outer]
    for hole in holes:
        around = [
            g for g in groups
            if all(inside(p, tuple(q for q, _ in g[0])) or p in {q for q, _ in g[0]} for p, _ in hole)
        ]
        if not around:
            raise UnsupportedRoofError("storey outlines leave an open boundary")
        min(around, key=lambda g: area([p for p, _ in g[0]])).append(hole)
    result = []
    for group in groups:
        flat = [role for ring in group for _, role in ring]
        result.append(
            OpenArea(
                tuple(tuple(p for p, _ in ring) for ring in group),
                {i: role for i, role in enumerate(flat) if role is not None},
            )
        )
    return tuple(result)


def _straighten(ring, near):
    """Drop corners that only snapping created on one straight edge."""
    ring = list(ring)
    changed = True
    while changed and len(ring) >= 3:
        changed = False
        for i, (p, role) in enumerate(ring):
            (a, before), (b, _) = ring[i - 1], ring[(i + 1) % len(ring)]
            foot = _foot(p, a, b)
            if before == role and foot is not None and math.dist(p, foot) <= near:
                del ring[i]
                changed = True
                break
    return ring
