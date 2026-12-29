# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate a filled planar source mesh and transport canonical solved output."""

from collections import defaultdict
from dataclasses import dataclass, replace
import math
from .mesh_frame import (
    MeshSpec,
    PlaneFrame,
    project_planar_mesh,
    lift_local_vertices_to_world,
    dot,
    unit,
)
from .core.alignment import align
from .core.errors import UnsupportedRoofError
from .core.footprint import analyze, area, EPS
from .core.initialization import _valid_drawing
from .core.graph import _connected
from .core.generation import GenerationSettings, GeneratedRoof, generate_roof
from .core.finish import PARTS, finish_levels
from .core.storeys import SNAP, Storey, StoreyRoof, generate_storeys, separate_buildings

ROOF_COLOR = (0.42, 0.17, 0.085, 1)


@dataclass(frozen=True)
class FootprintMeshResult:
    spec: MeshSpec
    roof: GeneratedRoof
    frame: PlaneFrame
    # Share of the requested overhang that the outline has room for.
    overhang: float | None = None
    # Coarser meshes of the same roof, after ``spec``.
    levels: tuple[MeshSpec, ...] = ()


@dataclass(frozen=True)
class StoreyMesh:
    """A filled planar source mesh at the height of one storey's eaves."""

    vertices: tuple
    faces: tuple
    settings: GenerationSettings = GenerationSettings()
    lower_type: str | None = None
    lower_pitch: float | None = None
    mesh_name: str = "roof"
    normal_hint: tuple = (0, 0, 1)
    reference_hint: tuple | None = None
    mesh_origin: tuple | None = None


@dataclass(frozen=True)
class StoreyMeshResult:
    """All roof parts of one storey in one mesh."""

    storey: int
    spec: MeshSpec
    roofs: tuple[StoreyRoof, ...]
    frame: PlaneFrame
    overhang: float | None = None
    levels: tuple[MeshSpec, ...] = ()


def source_outline(xy, faces):
    if not faces:
        raise UnsupportedRoofError("source footprint must be a filled planar mesh")
    if any(
        len(f) < 3 or len(set(f)) != len(f) or any(i < 0 or i >= len(xy) for i in f)
        for f in faces
    ):
        raise UnsupportedRoofError("invalid source footprint face indices")
    if {v for f in faces for v in f} != set(range(len(xy))):
        raise UnsupportedRoofError("source mesh has unused vertices")
    signed = tuple(area(tuple(xy[v] for v in f)) for f in faces)
    if any(abs(a) <= EPS**2 for a in signed) or any(a * signed[0] <= 0 for a in signed):
        raise UnsupportedRoofError(
            "source faces have zero area or inconsistent normals"
        )
    if signed[0] < 0:
        faces = tuple(tuple(reversed(f)) for f in faces)
    for f in faces:
        analyze(tuple(xy[v] for v in f))
    incidence = defaultdict(list)
    for fi, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            incidence[tuple(sorted((a, b)))].append((fi, a, b))
    boundary = {}
    neighbors = defaultdict(set)
    for items in incidence.values():
        if len(items) == 1:
            _, a, b = items[0]
            if a in boundary:
                raise UnsupportedRoofError("source boundary is touching or branched")
            boundary[a] = b
        elif len(items) == 2:
            (i, a, b), (j, c, d) = items
            if (a, b) != (d, c):
                raise UnsupportedRoofError("source face normals are inconsistent")
            neighbors[i].add(j)
            neighbors[j].add(i)
        else:
            raise UnsupportedRoofError("source footprint has nonmanifold edges")
    if not boundary or set(boundary) != set(boundary.values()):
        raise UnsupportedRoofError("source boundary is not a closed loop")
    start = min(boundary)
    loop = []
    v = start
    while v not in loop:
        loop.append(v)
        v = boundary[v]
    if v != start or len(loop) != len(boundary):
        raise UnsupportedRoofError("multiple boundaries or holes are unsupported")
    if len(faces) > 1 and not _connected(neighbors):
        raise UnsupportedRoofError("source faces are disconnected")
    if len(xy) - len(incidence) + len(faces) != 1:
        raise UnsupportedRoofError("source mesh is not a topological disk")
    outline = tuple(xy[v] for v in loop)
    # Independent source filling validation: indexed cycles and noncrossing
    # projection. No polygon Boolean, triangulation or output topology repair.
    if not _valid_drawing(
        outline,
        xy,
        faces,
        set(loop),
        {edge: "source" for edge in incidence},
    ):
        raise UnsupportedRoofError("source mesh overlaps, crosses or has T-junctions")
    if (
        abs(sum(abs(a) for a in signed) - area(outline))
        > max(1, abs(area(outline))) * 1e-8
    ):
        raise UnsupportedRoofError("source faces do not cover the footprint")
    return outline


def _read_outline(vertices, faces, settings, normal_hint, reference_hint):
    """Source outline, its frame facing the roof, and settings in that frame."""
    try:
        xy, faces, frame = project_planar_mesh(vertices, faces)
        hint = unit(tuple(float(x) for x in normal_hint))
    except (TypeError, ValueError) as exc:
        raise UnsupportedRoofError(str(exc)) from exc
    if len(hint) != 3 or abs(dot(frame.axis_n, hint)) < 1e-6:
        raise UnsupportedRoofError(
            "footprint normal is perpendicular to roof direction"
        )
    if dot(frame.axis_n, hint) < 0:
        frame = PlaneFrame(
            frame.origin,
            frame.axis_u,
            tuple(-x for x in frame.axis_v),
            tuple(-x for x in frame.axis_n),
        )
        xy = tuple((x, -y) for x, y in xy)
    return source_outline(xy, faces), frame, _in_frame(settings, reference_hint, frame)


def _in_frame(settings, reference_hint, frame):
    if reference_hint is None:
        return settings
    try:
        ref = unit(tuple(float(x) for x in reference_hint))
        if len(ref) != 3:
            raise ValueError("reference hint must be 3D")
        return replace(
            settings,
            reference_direction=(dot(ref, frame.axis_u), dot(ref, frame.axis_v)),
        )
    except (TypeError, ValueError) as exc:
        raise UnsupportedRoofError(str(exc)) from exc


def _placed(vertices, frame, elevation, mesh_origin):
    """World position of the object and its vertices relative to it."""
    anchor = tuple(frame.origin if mesh_origin is None else mesh_origin)
    if len(anchor) != 3 or not all(math.isfinite(x) for x in anchor):
        raise UnsupportedRoofError("mesh origin must be a finite world 3D point")
    world = lift_local_vertices_to_world([(x, y, z + elevation) for x, y, z in vertices], frame)
    return anchor, tuple(tuple(p[k] - anchor[k] for k in range(3)) for p in world)


def _body_spec(name, bodies, frame, elevation, mesh_origin):
    """Join the finished roof bodies of one storey, sharing nothing between them."""
    metric, faces = [], []
    for body in bodies:
        start = len(metric)
        metric.extend(body.vertices)
        faces.extend(tuple(start + i for i in f) for f in body.faces)
    anchor, vertices = _placed(metric, frame, elevation, mesh_origin)
    parts = tuple(p for body in bodies for p in body.parts)
    return MeshSpec(
        name, vertices, tuple(faces), anchor, ROOF_COLOR, {"roof_part_i": parts},
        face_groups=parts, uvs=tuple(uv for body in bodies for uv in body.uvs), group_names=PARTS,
    )


def _mesh_spec(name, roofs, frame, elevation, mesh_origin):
    """Join separate roof parts of one storey, sharing nothing between them."""
    metric, faces, cells, upright, groups, features = [], [], [], [], [], {}
    for part, roof in enumerate(roofs):
        start = len(metric)
        for p in roof.mesh.vertices:
            metric.append(roof.generation.footprint.frame.world_xyz(p))
        faces.extend(tuple(start + i for i in f) for f in roof.mesh.faces)
        cells.extend(f.cells[0] for f in roof.mesh.graph.faces)
        upright.extend(int(f.upright) for f in roof.mesh.graph.faces)
        groups.extend(
            part if len(roofs) > 1 else owners[0] for owners in roof.mesh.face_cells
        )
        features.update(
            ((start + a, start + b), kind)
            for (a, b), kind in roof.mesh.edge_features.items()
        )
    anchor, vertices = _placed(metric, frame, elevation, mesh_origin)
    return MeshSpec(
        name,
        vertices,
        tuple(faces),
        anchor,
        ROOF_COLOR,
        {"roof_cell_i": tuple(cells), "roof_upright_i": tuple(upright)},
        features,
        tuple(groups),
    )


def generate_footprint_mesh(
    vertices,
    faces,
    settings=GenerationSettings(),
    *,
    mesh_name="roof",
    normal_hint=(0, 0, 1),
    reference_hint=None,
    mesh_origin=None,
    finish=None,
    levels=1,
    tolerance=0.0
):
    """The roof surface, or with a ``finish`` the roof body around it.

    ``levels`` counts the levels of detail of a finished roof. Edges that agree
    within the ``tolerance`` are drawn on common lines first.
    """
    outline, frame, settings = _read_outline(
        vertices, faces, settings, normal_hint, reference_hint
    )
    outline, = align((outline,), tolerance)
    roof = generate_roof(outline, settings)
    if finish is not None:
        bodies = finish_levels(roof, finish, levels)
        spec, *coarser = (_body_spec(mesh_name, (b,), frame, 0.0, mesh_origin) for b in bodies)
        return FootprintMeshResult(spec, roof, frame, bodies[0].overhang, tuple(coarser))
    spec = _mesh_spec(mesh_name, (roof,), frame, 0.0, mesh_origin)
    return FootprintMeshResult(spec, roof, frame)


def generate_storey_meshes(sources, finish=None, levels=1, tolerance=0.0):
    """Roofs of buildings from an outline mesh per storey, in any order.

    Every outline lies at the height of its own eaves. The outlines are read in
    the frame of the first one, so all of them must be parallel. Outlines that
    overlap or touch along an edge in plan belong to one building.
    """
    sources = tuple(sources)
    if not sources:
        raise UnsupportedRoofError("a building needs at least one storey outline")
    storeys, base = [], None
    for source in sources:
        outline, frame, _ = _read_outline(
            source.vertices, source.faces, source.settings,
            source.normal_hint, source.reference_hint,
        )
        base = base or frame
        world = lift_local_vertices_to_world(tuple((*p, 0.0) for p in outline), frame)
        local = tuple(
            tuple(
                sum((p[k] - base.origin[k]) * axis[k] for k in range(3))
                for axis in (base.axis_u, base.axis_v, base.axis_n)
            )
            for p in world
        )
        heights = [p[2] for p in local]
        size = max(math.dist(p, q) for p in local for q in local)
        if dot(frame.axis_n, base.axis_n) < 0 or max(heights) - min(heights) > SNAP * size:
            raise UnsupportedRoofError("storey outlines must be parallel")
        storeys.append(
            Storey(
                tuple(p[:2] for p in local),
                sum(heights) / len(heights),
                _in_frame(source.settings, source.reference_hint, base),
                source.lower_type,
                source.lower_pitch,
            )
        )
    result = []
    for members in separate_buildings(storeys):
        try:
            aligned = align([storeys[i].outline for i in members], tolerance)
            result.extend(_building_meshes(
                [sources[i] for i in members],
                [replace(storeys[i], outline=o) for i, o in zip(members, aligned)], members,
                base, finish, levels))
        except UnsupportedRoofError as exc:
            names = ", ".join(sources[i].mesh_name for i in members)
            raise UnsupportedRoofError(f"{names}: {exc}", issues=exc.issues) from exc
    return tuple(sorted(result, key=lambda r: r.storey))


def _building_meshes(sources, storeys, numbers, base, finish, levels):
    found = generate_storeys(storeys)
    bodies = [] if finish is None else [finish_levels(r.roof, finish, levels) for r in found]
    if finish is not None:
        _check_clearance(storeys, found, [b[0] for b in bodies], finish)
    result = []
    for index, source in enumerate(sources):
        roofs = tuple(r for r in found if r.storey == index)
        if not roofs:
            continue
        coarser = ()
        placement = base, storeys[index].elevation, source.mesh_origin
        if finish is None:
            spec, overhang = _mesh_spec(source.mesh_name, tuple(r.roof for r in roofs), *placement), None
        else:
            own = [b for r, b in zip(found, bodies) if r.storey == index]
            spec, *coarser = (_body_spec(source.mesh_name, level, *placement) for level in zip(*own))
            overhang = min(b[0].overhang for b in own)
        result.append(StoreyMeshResult(numbers[index], spec, roofs, base, overhang, tuple(coarser)))
    return result


def _check_clearance(storeys, roofs, bodies, finish):
    """A covering must pass below the overhang of the storey it leans on."""
    lowest = {}
    for roof, body in zip(roofs, bodies):
        bottom = storeys[roof.storey].elevation + min(p[2] for p in body.vertices)
        lowest[roof.storey] = min(bottom, lowest.get(roof.storey, bottom))
    for roof in roofs:
        fp, mesh = roof.roof.generation.footprint, roof.roof.mesh
        for edge in mesh.graph.edges:
            if edge.kind != "wall":
                continue
            upper = roof.open_area.walls[fp.source_edges[edge.boundary.edge][0]]
            top = storeys[roof.storey].elevation + finish.thickness + fp.frame.scale * max(
                mesh.vertices[v][2] for v in edge.vertices
            )
            if upper in lowest and top > lowest[upper] + SNAP * fp.frame.scale:
                raise UnsupportedRoofError(
                    f"the lower roof reaches {top - lowest[upper]:.2f} into the eaves above it; "
                    "use a lower pitch, a smaller overhang or a higher storey"
                )
