# SPDX-License-Identifier: GPL-3.0-or-later
"""Scalar outline analysis and visibility, independent of polygon libraries."""

from dataclasses import dataclass
import math
from .errors import UnsupportedRoofError

Point = tuple[float, float]
EPS = 2e-9  # normalized by perimeter; numerical allowance, not rectification
ANGLE = 1e-8


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def area(points):
    origin = points[0]
    return (
        sum(
            cross(sub(a, origin), sub(b, origin))
            for a, b in zip(points, points[1:] + points[:1])
        )
        / 2
    )


def on_segment(p, a, b):
    d, v = sub(b, a), sub(p, a)
    size = math.hypot(*d)
    if size <= EPS:
        return math.dist(p, a) <= EPS
    t = (v[0] * d[0] + v[1] * d[1]) / size**2
    return -EPS / size <= t <= 1 + EPS / size and abs(cross(d, v)) <= EPS * size


def one_ring(size):
    """Next corner of every corner when the outline is a single ring."""
    return (*range(1, size), 0)


def inside(p, ring, following=None):
    """Strictly inside; ``following`` links the corners of an outline with holes."""
    edges = tuple(
        zip(ring, ring[1:] + ring[:1])
        if following is None
        else ((ring[i], ring[j]) for i, j in enumerate(following))
    )
    if any(on_segment(p, a, b) for a, b in edges):
        return False
    return (
        sum(
            (a[1] > p[1]) != (b[1] > p[1])
            and p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1])
            for a, b in edges
        )
        % 2
        == 1
    )


def _intersects(a, b, c, d):
    # on_segment allows EPS along and normal to a segment. An endpoint can
    # therefore exceed its axis-aligned box by at most 2*EPS. Proper crossings
    # need overlapping unexpanded boxes. This conservative exclusion preserves
    # the exact narrow-phase predicate, including its numerical allowance.
    if any(
        max(a[k], b[k]) + 2 * EPS < min(c[k], d[k])
        or max(c[k], d[k]) + 2 * EPS < min(a[k], b[k])
        for k in (0, 1)
    ):
        return False
    if any(
        on_segment(p, u, v) for p, u, v in ((a, c, d), (b, c, d), (c, a, b), (d, a, b))
    ):
        return True
    return (
        cross(sub(b, a), sub(c, a)) * cross(sub(b, a), sub(d, a)) < 0
        and cross(sub(d, c), sub(a, c)) * cross(sub(d, c), sub(b, c)) < 0
    )


@dataclass(frozen=True)
class Frame:
    origin: Point
    direction: Point
    scale: float

    def world_xy(self, p):
        ux, uy = self.direction
        return self.origin[0] + self.scale * (ux * p[0] - uy * p[1]), self.origin[
            1
        ] + self.scale * (uy * p[0] + ux * p[1])

    def world_xyz(self, p):
        return (*self.world_xy(p[:2]), p[2] * self.scale)


@dataclass(frozen=True)
class Footprint:
    vertices: tuple[Point, ...]
    source_edges: tuple[tuple[int, ...], ...]
    directions: tuple[Point, ...]
    reflex: tuple[int, ...]
    parallel: tuple[tuple[int, int], ...]
    orthogonal: bool
    frame: Frame
    # Edges standing against a higher storey. Every other edge is exterior.
    walls: tuple[int, ...] = ()
    # Edge i runs from corner i to corner following[i], interior on its left.
    following: tuple[int, ...] = None

    def __post_init__(self):
        if self.following is None:
            object.__setattr__(self, "following", one_ring(len(self.vertices)))

    @property
    def previous(self):
        return tuple(self.following.index(i) for i in range(len(self.vertices)))


def _snap_rectilinear(vertices, following):
    """Absorb bounded coordinate noise, without rectifying a building shape.

    Blender transform matrices are float32. Cluster only coordinates separated
    by at most 4*EPS in perimeter units, with bounded cluster diameter (no
    transitive chaining). Keep the input if any edge is not nearly axis aligned
    or if the resulting displacement exceeds the same numerical allowance.
    """
    tolerance = 4 * EPS
    vectors = tuple(sub(vertices[j], vertices[i]) for i, j in enumerate(following))
    if any(min(abs(x), abs(y)) > 16 * ANGLE * math.hypot(x, y) for x, y in vectors):
        return vertices
    coordinates = []
    for axis in (0, 1):
        groups = []
        for value in sorted({p[axis] for p in vertices}):
            if not groups or value - groups[-1][0] > tolerance:
                groups.append([value])
            else:
                groups[-1].append(value)
        mapping = {x: sum(group) / len(group) for group in groups for x in group}
        coordinates.append(tuple(mapping[p[axis]] for p in vertices))
    snapped = tuple(zip(*coordinates))
    if any(math.dist(a, b) > tolerance for a, b in zip(vertices, snapped)):
        return vertices
    if any(math.dist(snapped[i], snapped[j]) <= EPS for i, j in enumerate(following)):
        return vertices
    return snapped


def analyze(points):
    """One exterior outline without holes."""
    return analyze_rings((points,))


def analyze_rings(rings, walls=()):
    """The exterior ring first, then its holes, normalized in one frame.

    ``walls`` numbers the edges against a higher storey, counted through all
    rings. A straight run is one edge only while its role stays the same. The
    corner of a higher storey may touch a corner of the outline.
    """
    raw, members = [], []
    try:
        for ring in rings:
            points = [tuple(float(v) for v in p) for p in ring]
            if points and points[0] == points[-1]:
                points.pop()
            members.append(list(range(len(raw), len(raw) + len(points))))
            raw.extend(points)
    except (TypeError, ValueError) as exc:
        raise UnsupportedRoofError("outline must be finite ordered XY points") from exc
    if (
        not members
        or any(len(ids) < 3 for ids in members)
        or any(len(p) != 2 or not all(math.isfinite(v) for v in p) for p in raw)
    ):
        raise UnsupportedRoofError("outline must be finite ordered XY points")
    pairs = tuple(e for ids in members for e in zip(ids, ids[1:] + ids[:1]))
    lengths = tuple(math.dist(raw[a], raw[b]) for a, b in pairs)
    scale = sum(lengths)
    if (
        not math.isfinite(scale)
        or scale <= 0
        or any(size <= scale * EPS for size in lengths)
    ):
        raise UnsupportedRoofError("zero-length outline edge")
    centered = tuple(
        ((p[0] - raw[0][0]) / scale, (p[1] - raw[0][1]) / scale) for p in raw
    )
    turns = tuple(area(tuple(centered[i] for i in ids)) for ids in members)
    if any(abs(turn) <= EPS**2 for turn in turns):
        raise UnsupportedRoofError("zero-area outline")
    for k, (a, b) in enumerate(pairs):
        for c, d in pairs[k + 1 :]:
            if {a, b} & {c, d}:
                continue
            if walls and _meet_at_corner(*(centered[i] for i in (a, b, c, d))):
                continue
            if _intersects(centered[a], centered[b], centered[c], centered[d]):
                raise UnsupportedRoofError("outline self-intersection or touching")
    roles = tuple(e in set(walls) for e in range(len(raw)))
    ordered, sources = [], []
    for index, (ids, turn) in enumerate(zip(members, turns)):
        forward = (turn > 0) == (index == 0)
        order, origins = _ring(ids, centered, roles, forward)
        ordered.append(order)
        sources.extend(origins)
    exterior = tuple(centered[i] for i in ordered[0])
    if any(
        not inside(centered[i], exterior)
        and not (walls and centered[i] in exterior)
        for order in ordered[1:]
        for i in order
    ):
        raise UnsupportedRoofError("hole lies outside its exterior ring")
    first, second = ordered[0][:2]
    d = sub(raw[second], raw[first])
    size = math.hypot(*d)
    u = d[0] / size, d[1] / size
    frame = Frame(raw[first], u, scale)
    vertices = tuple(
        (
            (p[0] - frame.origin[0]) * u[0] / scale
            + (p[1] - frame.origin[1]) * u[1] / scale,
            -(p[0] - frame.origin[0]) * u[1] / scale
            + (p[1] - frame.origin[1]) * u[0] / scale,
        )
        for p in (raw[i] for order in ordered for i in order)
    )
    following = []
    for order in ordered:
        start = len(following)
        following.extend(start + j for j in one_ring(len(order)))
    following = tuple(following)
    vertices = _snap_rectilinear(vertices, following)
    directions = tuple(
        (d[0] / math.hypot(*d), d[1] / math.hypot(*d))
        for d in (sub(vertices[j], vertices[i]) for i, j in enumerate(following))
    )
    reflex = tuple(
        sorted(
            j
            for i, j in enumerate(following)
            if cross(directions[i], directions[j]) < -ANGLE
        )
    )
    parallel = tuple(
        (i, j)
        for i in range(len(vertices))
        for j in range(i + 1, len(vertices))
        if abs(cross(directions[i], directions[j])) <= ANGLE
    )
    orthogonal = all(min(abs(d[0]), abs(d[1])) <= ANGLE for d in directions)
    return Footprint(
        vertices,
        tuple(sources),
        directions,
        reflex,
        parallel,
        orthogonal,
        frame,
        tuple(i for i, origin in enumerate(sources) if roles[origin[0]]),
        following,
    )


def _meet_at_corner(a, b, c, d):
    """Two edges that share one end position and nothing else."""
    for (p, q), (r, s) in (
        (x, y) for x in ((a, b), (b, a)) for y in ((c, d), (d, c))
    ):
        if math.dist(p, r) <= EPS:
            return not on_segment(q, r, s) and not on_segment(s, p, q)
    return False


def _ring(members, centered, roles, forward):
    """Corners of one ring in stable order, and the input edges behind each edge."""
    n = len(members)
    base = members[0]

    def role(a, b):
        # The input edge between two consecutive input corners.
        return roles[a if forward else b]

    ids = list(members) if forward else list(reversed(members))
    while len(ids) > 3:
        for k, i in enumerate(ids):
            before, after = ids[k - 1], ids[(k + 1) % len(ids)]
            a = sub(centered[i], centered[before])
            b = sub(centered[after], centered[i])
            step = 1 if forward else -1
            if (
                abs(cross(a, b)) <= EPS * math.hypot(*a)
                and a[0] * b[0] + a[1] * b[1] >= 0
                and role(base + (i - base - step) % n, i)
                == role(i, base + (i - base + step) % n)
            ):
                ids.pop(k)
                break
        else:
            break
    origins = {}
    for a, b in zip(ids, ids[1:] + ids[:1]):
        current, edges = a, []
        while current != b:
            nxt = base + (current - base + (1 if forward else -1)) % n
            edges.append(current if forward else nxt)
            current = nxt
        origins[a] = tuple(sorted(edges))
    ring = tuple(centered[i] for i in ids)
    edges = tuple(sub(b, a) for a, b in zip(ring, ring[1:] + ring[:1]))
    directions = tuple((x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in edges)
    signature = tuple(
        (
            round(math.hypot(*edges[i]), 10),
            round(sum(a * b for a, b in zip(directions[i - 1], directions[i])), 10),
            round(cross(directions[i - 1], directions[i]), 10),
            roles[origins[ids[i]][0]],
        )
        for i in range(len(ids))
    )
    start = min(range(len(ids)), key=lambda i: signature[i:] + signature[:i])
    ids = ids[start:] + ids[:start]
    return ids, tuple(origins[i] for i in ids)


def rectangle(points):
    if len(points) != 4 or area(points) <= 0:
        return False
    vectors = tuple(sub(b, a) for a, b in zip(points, points[1:] + points[:1]))
    return all(
        cross(vectors[i - 1], vectors[i]) > 0
        and abs(sum(a * b for a, b in zip(vectors[i - 1], vectors[i])))
        <= ANGLE * math.hypot(*vectors[i - 1]) * math.hypot(*vectors[i])
        for i in range(4)
    )


def ray_hit(ring, vertex, direction):
    origin = ring[vertex]
    best = None
    for j, a in enumerate(ring):
        b = ring[(j + 1) % len(ring)]
        if j in (vertex, (vertex - 1) % len(ring)):
            continue
        edge, offset = sub(b, a), sub(a, origin)
        determinant = cross(direction, edge)
        if abs(determinant) <= EPS * math.hypot(*edge):
            continue
        t, u = cross(offset, edge) / determinant, cross(offset, direction) / determinant
        if t > EPS and -EPS <= u <= 1 + EPS and (best is None or t < best[0]):
            p = (
                a
                if abs(u) <= EPS
                else (
                    b
                    if abs(u - 1) <= EPS
                    else (origin[0] + t * direction[0], origin[1] + t * direction[1])
                )
            )
            best = t, p, j
    if best is not None and inside(
        ((origin[0] + best[1][0]) / 2, (origin[1] + best[1][1]) / 2), ring
    ):
        return best[1:]
    return None
