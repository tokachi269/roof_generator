# SPDX-License-Identifier: GPL-3.0-or-later
"""Indexed topology, explicit semantics and boundary ownership, without planes."""

from dataclasses import dataclass
from collections import Counter, defaultdict
import math

from .errors import UnsupportedRoofError
from .provenance import BoundaryPoint, BoundarySpan
from .footprint import Point, one_ring

# A "wall" edge is where the roof meets a higher storey, a "crest" the high end of
# a single slope. A "seam" joins two faces of one slope that surrounds a storey,
# because a face cannot have a hole. At a "fold" the slope changes its pitch. An
# upright gable inside the roof stands on a "gable_foot" below its "verge" edges.
EXTERIOR = frozenset(("eave", "gable_end", "wall", "crest"))
KINDS = frozenset(
    ("ridge", "hip", "valley", "seam", "fold", "gable_foot", "verge")
) | EXTERIOR


@dataclass(frozen=True)
class FaceStart:
    """Plane of a face that no eave declares: a point, and the way it climbs.

    ``rise`` is the horizontal run from the eaves that reaches the height of the
    point. An ``upright`` face is a gable standing across ``inward``.
    """

    point: Point
    inward: Point
    rise: float
    upright: bool = False


@dataclass(frozen=True)
class RoofVertex:
    seed: Point
    role: str
    boundary: BoundaryPoint | None
    cells: tuple[int, ...]


@dataclass(frozen=True)
class RoofFace:
    loop: tuple[int, ...]
    cells: tuple[int, ...]
    eaves: tuple[int, ...]
    # Selected supporting exterior eave line when this face has no incident
    # eave. This is geometry authority, separate from physical edge ownership.
    support: int | None = None
    start: FaceStart | None = None

    @property
    def upright(self):
        return self.start is not None and self.start.upright


@dataclass(frozen=True)
class RoofEdge:
    vertices: tuple[int, int]
    faces: tuple[int, ...]
    kind: str
    boundary: BoundarySpan | None


@dataclass(frozen=True)
class RoofGraph:
    outline: tuple[Point, ...]
    source_edges: tuple[tuple[int, ...], ...]
    vertices: tuple[RoofVertex, ...]
    faces: tuple[RoofFace, ...]
    edges: tuple[RoofEdge, ...]
    roof_type: str
    following: tuple[int, ...] = None

    def __post_init__(self):
        if self.following is None:
            object.__setattr__(self, "following", one_ring(len(self.outline)))
        n = len(self.vertices)
        if len(self.outline) < 3 or len(self.source_edges) != len(self.outline):
            raise UnsupportedRoofError("invalid outline/provenance contract")
        if not self.faces or any(
            len(f.loop) < 3
            or len(set(f.loop)) != len(f.loop)
            or any(i < 0 or i >= n for i in f.loop)
            or not f.cells
            for f in self.faces
        ):
            raise UnsupportedRoofError("invalid face cycle/index/cell ownership")
        canonical = [
            min(f.loop[i:] + f.loop[:i] for i in range(len(f.loop))) for f in self.faces
        ]
        if len(set(canonical)) != len(canonical):
            raise UnsupportedRoofError("duplicate face cycle")
        incidence = defaultdict(list)
        owners = defaultdict(set)
        for i, f in enumerate(self.faces):
            for v in f.loop:
                owners[v].update(f.cells)
            for a, b in zip(f.loop, f.loop[1:] + f.loop[:1]):
                incidence[tuple(sorted((a, b)))].append((i, a, b))
        if set(owners) != set(range(n)):
            raise UnsupportedRoofError("unused graph vertex")
        if len(self.edges) != len(incidence) or len(
            {e.vertices for e in self.edges}
        ) != len(self.edges):
            raise UnsupportedRoofError("missing or duplicated graph edge")
        perimeter, adjacency = defaultdict(set), defaultdict(set)
        coverage = defaultdict(list)
        for edge in self.edges:
            items = incidence.get(edge.vertices, ())
            if len(items) not in (1, 2) or edge.faces != tuple(i for i, _, _ in items):
                raise UnsupportedRoofError("edge/face incidence mismatch")
            if edge.kind not in KINDS:
                raise UnsupportedRoofError("undeclared roof edge semantics")
            if len(items) == 2:
                (i, a, b), (j, c, d) = items
                if (
                    (a, b) != (d, c)
                    or edge.boundary is not None
                    or edge.kind in EXTERIOR
                ):
                    raise UnsupportedRoofError("invalid oriented interior edge")
                adjacency[i].add(j)
                adjacency[j].add(i)
            else:
                a, b = edge.vertices
                if edge.boundary is None or edge.kind not in EXTERIOR:
                    raise UnsupportedRoofError("perimeter lacks boundary ownership")
                span = edge.boundary
                if (
                    not 0 <= span.edge < len(self.outline)
                    or span.original_edges != self.source_edges[span.edge]
                ):
                    raise UnsupportedRoofError("invalid exterior-edge provenance")
                lo, hi = span.interval
                if not 0 <= lo < hi <= 1:
                    raise UnsupportedRoofError("invalid boundary interval")
                coverage[span.edge].append((lo, hi))
                perimeter[a].add(b)
                perimeter[b].add(a)
        for i in range(len(self.outline)):
            spans = sorted(coverage[i])
            last = 0.0
            for lo, hi in spans:
                if abs(lo - last) > 1e-9:
                    raise UnsupportedRoofError("exterior boundary gap/overlap")
                last = hi
            if abs(last - 1) > 1e-9:
                raise UnsupportedRoofError("unowned exterior boundary")
        rings = _components(dict(enumerate(({i} for i in self.following))))
        if any(len(v) != 2 for v in perimeter.values()) or _components(perimeter) != rings:
            raise UnsupportedRoofError("graph boundary does not follow the outline rings")
        if len(self.faces) > 1 and not _connected(adjacency):
            raise UnsupportedRoofError("disconnected roof faces")
        if n - len(self.edges) + len(self.faces) != 2 - rings:
            raise UnsupportedRoofError("roof graph does not cover the outline once")
        for face in self.faces:
            if face.support is not None and (
                type(face.support) is not int or not 0 <= face.support < len(self.outline)
                or not any(edge.kind == "eave" and edge.boundary.edge == face.support
                           and self.faces[edge.faces[0]].cells == face.cells
                           for edge in self.edges if edge.boundary is not None)
            ):
                raise UnsupportedRoofError("face support lacks an exterior eave of its declared member")
        for i, vertex in enumerate(self.vertices):
            if vertex.cells != tuple(sorted(owners[i])) or not all(
                math.isfinite(v) for v in vertex.seed
            ):
                raise UnsupportedRoofError("invalid vertex seed/cell provenance")
            if (i in perimeter) != (vertex.boundary is not None):
                raise UnsupportedRoofError("boundary vertex ownership mismatch")
            if vertex.boundary is not None:
                p = vertex.boundary
                if (
                    not 0 <= p.edge < len(self.outline)
                    or not math.isfinite(p.t)
                    or not 0 <= p.t < 1
                ):
                    raise UnsupportedRoofError("invalid fixed boundary point")
                a, b = (
                    self.outline[p.edge],
                    self.outline[self.following[p.edge]],
                )
                expected = tuple(a[k] + p.t * (b[k] - a[k]) for k in (0, 1))
                if math.dist(vertex.seed, expected) > 2e-8:
                    raise UnsupportedRoofError("seed violates fixed footprint boundary")
            link = defaultdict(set)
            for face in self.faces:
                if i in face.loop:
                    j = face.loop.index(i)
                    a, b = face.loop[j - 1], face.loop[(j + 1) % len(face.loop)]
                    link[a].add(b)
                    link[b].add(a)
            degrees = [len(adjacent) for adjacent in link.values()]
            if (
                not _connected(link)
                or any(d not in (1, 2) for d in degrees)
                or degrees.count(1) != (2 if i in perimeter else 0)
            ):
                raise UnsupportedRoofError("nonmanifold vertex link")

    def plan(self):
        """Faces and edges seen from above, where upright faces are only lines."""
        faces = tuple(f.loop for f in self.faces if not f.upright)
        edges = {e.vertices: e.kind for e in self.edges}
        for face in (f for f in self.faces if f.upright):
            x, y = face.start.inward
            order = sorted(face.loop, key=lambda v: self.vertices[v].seed[0] * y - self.vertices[v].seed[1] * x)
            for a, b in zip(face.loop, face.loop[1:] + face.loop[:1]):
                i, j = sorted((order.index(a), order.index(b)))
                between = order[i + 1:j]
                if not between:
                    continue
                kind = edges.pop(tuple(sorted((a, b))))
                for pair in zip(order[i:j], order[i + 1:j + 1]):
                    edges.setdefault(tuple(sorted(pair)), kind)
                faces = tuple(_through(loop, order[i:j + 1]) for loop in faces)
        return faces, edges

    def inspect(self):
        """Read the authoritative graph; do not derive semantics from geometry."""
        from dataclasses import asdict

        degrees = Counter(v for e in self.edges for v in e.vertices)
        return {
            "roof_type": self.roof_type,
            "outline": self.outline,
            "source_edges": self.source_edges,
            "vertices": [
                dict(asdict(v), id=i, degree=degrees[i])
                for i, v in enumerate(self.vertices)
            ],
            "faces": [dict(asdict(f), id=i) for i, f in enumerate(self.faces)],
            "edges": [asdict(e) for e in self.edges],
            "features": dict(Counter(e.kind for e in self.edges)),
            "face_adjacency": [e.faces for e in self.edges if len(e.faces) == 2],
        }


def _through(loop, path):
    """Let the edge between the ends of a path run along the whole path."""
    result = []
    for a, b in zip(loop, loop[1:] + loop[:1]):
        result.append(a)
        if (a, b) == (path[0], path[-1]):
            result.extend(path[1:-1])
        elif (b, a) == (path[0], path[-1]):
            result.extend(path[-2:0:-1])
    return tuple(result)


def _connected(graph):
    return _components(graph) == 1


def _components(graph):
    count, seen = 0, set()
    for start in graph:
        if start in seen:
            continue
        count += 1
        pending = [start]
        while pending:
            v = pending.pop()
            if v not in seen:
                seen.add(v)
                pending.extend(graph[v] - seen)
    return count


def make_graph(
    outline, source_edges, seeds, locations, roles, faces, semantics, roof_type,
    following=None,
):
    """Assemble incidence once from selected cycles and explicit edge meanings."""
    following = following or one_ring(len(outline))
    incidence, cells = defaultdict(list), defaultdict(set)
    for i, face in enumerate(faces):
        for v in face.loop:
            cells[v].update(face.cells)
        for a, b in zip(face.loop, face.loop[1:] + face.loop[:1]):
            incidence[tuple(sorted((a, b)))].append(i)
    if set(semantics) != set(incidence):
        raise UnsupportedRoofError("every selected graph edge needs one meaning")
    edges = []
    for (a, b), owners in sorted(incidence.items()):
        span = None
        if len(owners) == 1:
            first, second = locations.get(a), locations.get(b)
            if first is None or second is None:
                raise UnsupportedRoofError("perimeter vertex has no boundary location")
            span = boundary_span(outline, source_edges, first, second, following)
        edges.append(RoofEdge((a, b), tuple(owners), semantics[a, b], span))
    vertices = tuple(
        RoofVertex(tuple(p), roles[i], locations.get(i), tuple(sorted(cells[i])))
        for i, p in enumerate(seeds)
    )
    return RoofGraph(
        tuple(outline),
        tuple(source_edges),
        vertices,
        tuple(faces),
        tuple(edges),
        roof_type,
        following,
    )


def boundary_span(outline, source_edges, first, second, following=None):
    """Resolve declared boundary locations, never infer from roof geometry."""
    following = following or one_ring(len(outline))
    candidates = []
    for edge in range(len(following)):
        values = []
        for p in (first, second):
            if p.edge == edge:
                values.append(p.t)
            elif p.edge == following[edge] and p.t == 0:
                values.append(1.0)
        if len(values) == 2 and values[0] != values[1]:
            candidates.append(
                BoundarySpan(edge, tuple(sorted(values)), source_edges[edge])
            )
    if len(candidates) != 1:
        raise UnsupportedRoofError("ambiguous boundary segment ownership")
    return candidates[0]
