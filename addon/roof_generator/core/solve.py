# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit geometry constraints and fixed-topology analytic/nonlinear solve."""

from dataclasses import dataclass
from collections import defaultdict
import math
from .graph import RoofGraph
from .errors import UnsupportedRoofError
from .footprint import EPS, sub, rectangle, area, inside, on_segment, cross, _intersects


from .mesh import RoofMesh
from .wavefront import TOUCH


@dataclass(frozen=True)
class GeometryProblem:
    initial_vertices: tuple[tuple[float, float, float], ...]
    faces: tuple[tuple[int, ...], ...]
    variable_xy: tuple[int, ...]
    variable_z: tuple[int, ...]
    fixed_z: tuple[tuple[int, float], ...]
    ridge_directions: tuple[tuple[tuple[int, int], tuple[float, float]], ...] = ()
    slope_constraints: tuple[
        tuple[int, tuple[float, float, float], tuple[float, float], float], ...
    ] = ()
    # Upright faces: a point and the horizontal direction across the face.
    upright_constraints: tuple[
        tuple[int, tuple[float, float], tuple[float, float]], ...
    ] = ()

    def __post_init__(self):
        n = len(self.initial_vertices)
        if not n or any(
            len(p) != 3 or not all(math.isfinite(x) for x in p)
            for p in self.initial_vertices
        ):
            raise UnsupportedRoofError("geometry problem needs finite XYZ")
        for indices in (
            self.variable_xy,
            self.variable_z,
            tuple(i for i, _ in self.fixed_z),
        ):
            if len(set(indices)) != len(indices) or any(
                not isinstance(i, int) or not 0 <= i < n for i in indices
            ):
                raise UnsupportedRoofError("invalid geometry variable indices")
        fixed = dict(self.fixed_z)
        if (
            set(fixed) & set(self.variable_z)
            or set(fixed) | set(self.variable_z) != set(range(n))
            or any(not math.isfinite(z) for z in fixed.values())
        ):
            raise UnsupportedRoofError(
                "geometry problem needs disjoint complete Z ownership"
            )
        if not self.faces or any(
            len(f) < 3 or len(set(f)) != len(f) or any(not 0 <= i < n for i in f)
            for f in self.faces
        ):
            raise UnsupportedRoofError("invalid fixed geometry face cycles")
        for edge, direction in self.ridge_directions:
            if (
                len(edge) != 2
                or any(not 0 <= i < n for i in edge)
                or edge[0] == edge[1]
                or len(direction) != 2
                or not all(math.isfinite(x) for x in direction)
                or abs(math.hypot(*direction) - 1) > 1e-8
            ):
                raise UnsupportedRoofError("invalid declared ridge direction")

        for face, origin, inward, pitch in self.slope_constraints:
            if (
                len(origin) != 3
                or not all(math.isfinite(x) for x in origin)
                or not 0 <= face < len(self.faces)
                or len(inward) != 2
                or not all(math.isfinite(v) for v in inward)
                or abs(math.hypot(*inward) - 1) > 1e-8
                or not math.isfinite(pitch)
                or pitch <= 0
            ):
                raise UnsupportedRoofError("invalid explicit roof slope constraint")


@dataclass(frozen=True)
class Section:
    """Height over the horizontal run from the eaves, common to all slopes.

    Up to the run ``fold`` the slopes rise with ``fold_pitch``, then with ``pitch``.
    """

    pitch: float
    fold: float = 0.0
    fold_pitch: float = 1.0

    def pitch_at(self, run):
        return self.fold_pitch if run < self.fold - TOUCH else self.pitch

    def height(self, run):
        return min(run, self.fold) * self.fold_pitch + max(0.0, run - self.fold) * self.pitch


def _support(face):
    if face.support is not None:
        return face.support
    if not face.eaves:
        raise UnsupportedRoofError("pitched face lacks a declared eave support")
    return face.eaves[0]


def _spring(graph, face):
    """Where the slope starts: a point, its inward direction and rise there."""
    if face.start is not None:
        start = face.start
        return start.point, start.inward, start.rise
    a, vector = _eave_line(graph, face)
    size = math.hypot(*vector)
    return a, (-vector[1] / size, vector[0] / size), 0.0


def _eave_line(graph, face):
    edge = _support(face)
    a, b = graph.outline[edge], graph.outline[graph.following[edge]]
    vector = sub(b, a)
    length = math.hypot(*vector)
    for other in face.eaves:
        c, d = graph.outline[other], graph.outline[graph.following[other]]
        direction = sub(d, c)
        if (
            abs(cross(vector, direction)) > 1e-8 * length * math.hypot(*direction)
            or abs(cross(vector, sub(c, a))) > 4 * EPS * length
        ):
            raise UnsupportedRoofError(
                "pitched face eaves are not one collinear supporting line"
            )
    return a, vector


def problem(graph, pitch=0.5, eave_height=0.0, fold=None):
    """SGA21-ready variables and nonflat anchors; no topology/plane decisions."""
    if (
        not math.isfinite(pitch)
        or (graph.roof_type != "flat" and pitch <= 0)
        or not math.isfinite(eave_height)
    ):
        raise UnsupportedRoofError("positive finite pitch and finite eave required")
    section = Section(pitch) if fold is None else Section(pitch, *fold)
    if graph.roof_type != "flat":
        for face in graph.faces:
            _spring(graph, face)
    if graph.roof_type == "shed":
        a, inward, _ = _spring(graph, graph.faces[0])
        vertices = tuple(
            (
                *v.seed,
                eave_height
                + pitch * sum(x * y for x, y in zip(sub(v.seed, a), inward)),
            )
            for v in graph.vertices
        )
        return GeometryProblem(
            vertices,
            tuple(f.loop for f in graph.faces),
            (),
            (),
            tuple((i, p[2]) for i, p in enumerate(vertices)),
        )
    lengths = [
        math.dist(graph.outline[a], graph.outline[b])
        for a, b in enumerate(graph.following)
    ]
    # A single-quadrilateral roof is a primitive with its own height anchors.
    quadrilateral = (
        len(graph.outline) == 4
        and graph.roof_type in ("gable", "hip")
        and not rectangle(graph.outline)
        and all(e.kind != "wall" for e in graph.edges)
    )
    heights = {}
    # The eave of an end that starts to climb later lies higher.
    at_eave = {
        i for e in graph.edges
        if e.kind == "eave" and graph.faces[e.faces[0]].start is None
        for i in e.vertices
    }
    for i, v in enumerate(graph.vertices):
        # A corner between two gable ends or higher walls touches no eave: its
        # slope is already above the eave there, exactly as at a ridge end.
        raised = v.role == "ridge_end" or v.role == "corner" and i not in at_eave
        if graph.roof_type == "flat" or v.role == "corner" and not raised:
            heights[i] = eave_height
        elif raised:
            if v.boundary is not None:
                face = next(f for f in graph.faces if i in f.loop and not f.upright)
                origin, inward, rise = _spring(graph, face)
                distance = sum(x * y for x, y in zip(sub(v.seed, origin), inward))
                heights[i] = eave_height + section.height(rise) + section.pitch_at(rise) * distance
            else:
                heights[i] = eave_height + pitch * min(lengths) / 2
    for edge in graph.edges:
        if (
            edge.kind != "ridge"
            or any(graph.vertices[v].boundary is not None for v in edge.vertices)
            or all(v in heights for v in edge.vertices)
        ):
            continue
        # A receiver with both end caps consumed has no exterior height anchor.
        # Its declared opposite eaves fix the equal-pitch ridge rise to p*w/2.
        # This supplies solve constraints; it changes no topology or final XY.
        first, second = (graph.faces[f] for f in edge.faces)
        if first.cells != second.cells:
            raise UnsupportedRoofError(
                "interior ridge lacks one declared receiving eave on each slope"
            )
        (a, inward, low), (b, other, high) = (_spring(graph, f) for f in (first, second))
        if abs(cross(inward, other)) > 1e-8:
            # Nonparallel declared planes give a sloping intersection, not a
            # constant-width height anchor. Leave Z to those actual equations.
            continue
        width = abs(sum(x * y for x, y in zip(sub(b, a), inward)))
        if width <= EPS:
            raise UnsupportedRoofError("interior ridge has coincident receiving eaves")
        # Both slopes are cut by one section, so they carry the same pitch here.
        height = eave_height + (
            section.pitch_at(low) * width + section.height(low) + section.height(high)
        ) / 2
        for v in edge.vertices:
            if v in heights and abs(heights[v] - height) > 4 * EPS:
                raise UnsupportedRoofError("interior ridge height anchors conflict")
            heights[v] = height
    if graph.roof_type == "gable" and quadrilateral:
        # One nonflat anchor suffices; the second cap height is a solve variable.
        caps = sorted(i for i, v in enumerate(graph.vertices) if v.role == "ridge_end")
        heights.pop(caps[-1])
    interior_height = max(heights.values()) if heights else eave_height
    seeds = tuple(
        (*v.seed, heights.get(i, interior_height)) for i, v in enumerate(graph.vertices)
    )
    directions = []
    for edge in graph.edges:
        if edge.kind == "ridge":
            if quadrilateral:
                vector = sub(
                    graph.vertices[edge.vertices[1]].seed,
                    graph.vertices[edge.vertices[0]].seed,
                )
            else:
                first, second = (
                    _spring(graph, graph.faces[f])[1] for f in edge.faces
                )
                vector = (first[1], -first[0])
                if abs(cross(first, second)) > 1e-8:
                    # Projected equal-height locus of the two real pitch planes.
                    actual = (second[1] - first[1], first[0] - second[0])
                    if sum(a * b for a, b in zip(actual, vector)) < 0:
                        actual = tuple(-x for x in actual)
                    vector = actual
            size = math.hypot(*vector)
            directions.append((edge.vertices, tuple(v / size for v in vector)))
    slopes, uprights = [], []
    if graph.roof_type != "flat":
        for fi, face in enumerate(graph.faces):
            origin, inward, rise = _spring(graph, face)
            if face.upright:
                uprights.append((fi, origin, inward))
                continue
            slopes.append((fi, (*origin, eave_height + section.height(rise)), inward,
                           section.pitch_at(rise)))
    return GeometryProblem(
        seeds,
        tuple(f.loop for f in graph.faces),
        tuple(i for i, v in enumerate(graph.vertices) if v.boundary is None),
        tuple(i for i in range(len(graph.vertices)) if i not in heights),
        tuple(sorted(heights.items())),
        tuple(directions),
        tuple(slopes),
        tuple(uprights),
    )


def rectangle_vertices(graph, pitch=0.5, eave_height=0.0):
    """Exact rectangle geometry, consuming already selected connectivity."""
    if not rectangle(graph.outline) or any(f.cells != (0,) for f in graph.faces):
        raise UnsupportedRoofError("exact primitive embedding requires one rectangle")
    if (
        not math.isfinite(pitch)
        or (graph.roof_type != "flat" and pitch <= 0)
        or not math.isfinite(eave_height)
    ):
        raise UnsupportedRoofError("invalid roof geometry parameters")
    result = [(*v.seed, eave_height) for v in graph.vertices]
    if graph.roof_type == "flat":
        return tuple(result)
    base = graph.faces[0].eaves[0]
    a = graph.outline[base]
    b = graph.outline[(base + 1) % 4]
    edge = sub(b, a)
    length = math.hypot(*edge)
    inward = (-edge[1] / length, edge[0] / length)
    if graph.roof_type == "shed":
        result = [
            (
                *v.seed,
                eave_height
                + pitch * sum(x * y for x, y in zip(sub(v.seed, a), inward)),
            )
            for v in graph.vertices
        ]
    else:
        width = min(
            math.dist(x, y)
            for x, y in zip(graph.outline, graph.outline[1:] + graph.outline[:1])
        )
        height = eave_height + pitch * width / 2
        for i, v in enumerate(graph.vertices):
            if v.role != "ridge_end":
                continue
            xy = v.seed
            if v.boundary is None:
                hips = [e for e in graph.edges if e.kind == "hip" and i in e.vertices]
                corners = [next(j for j in e.vertices if j != i) for e in hips]
                if len(corners) == 4:
                    xy = tuple(sum(p[k] for p in graph.outline) / 4 for k in range(2))
                else:
                    c, d = (graph.vertices[j].seed for j in corners)
                    midpoint = ((c[0] + d[0]) / 2, (c[1] + d[1]) / 2)
                    centre = tuple(
                        sum(p[k] for p in graph.outline) / 4 for k in range(2)
                    )
                    direction = sub(centre, midpoint)
                    size = math.hypot(*direction)
                    xy = tuple(
                        midpoint[k] + direction[k] / size * width / 2 for k in range(2)
                    )
            result[i] = (*xy, height)
    return tuple(result)


def solve_analytic(graph, pitch=0.5, eave_height=0.0):
    """Fixed graph embedding: flat surface or one rectangle, no topology edits."""
    if graph.roof_type == "flat":
        if not math.isfinite(eave_height):
            raise UnsupportedRoofError("finite eave height required")
        return RoofMesh(graph, tuple((*v.seed, eave_height) for v in graph.vertices))
    return RoofMesh(graph, rectangle_vertices(graph, pitch, eave_height))


def embed(graph, geometry):
    """Solve coordinates only, leaving surface validation to RoofMesh."""
    if geometry.faces != tuple(f.loop for f in graph.faces):
        raise UnsupportedRoofError("solve problem changes roof incidence")
    if graph.roof_type in {"flat", "shed"} or (
        graph.roof_type == "gable" and rectangle(graph.outline)
        and all(f.cells == (0,) for f in graph.faces)
        and all(e.kind != "wall" for e in graph.edges)
    ):
        # The already anchored primitive has an exact embedding. The pitch is
        # read from its explicit height constraints, not selected by the solver.
        return geometry.initial_vertices
    from .constraints import has_fixed_planes
    if has_fixed_planes(geometry):
        from .plane_embedding import embed_planes
        return embed_planes(geometry)
    from .optimization import optimize

    embedding = optimize(geometry)
    return embedding.vertices


def solve(graph, geometry):
    """Consume one GeometryProblem and graph; never choose topology or retry."""
    return RoofMesh(graph, embed(graph, geometry))
