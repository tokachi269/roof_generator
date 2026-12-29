# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare all canonical meshes before mutating the Blender scene."""

from dataclasses import dataclass
from .core.generation import GenerationSettings
from .core.errors import UnsupportedRoofError

FEATURE_CODES = {"ridge": 1, "hip": 2, "valley": 3, "eave": 4, "gable_end": 5,
                 "wall": 6, "seam": 7, "crest": 8, "fold": 9, "gable_foot": 10, "verge": 11}

PART_COLORS = {
    "covering": (0.09, 0.09, 0.095, 1),
    "trim": (0.62, 0.61, 0.59, 1),
    "ridge": (0.07, 0.07, 0.075, 1),
    "gable": (0.68, 0.66, 0.62, 1),
}


@dataclass(frozen=True)
class RoofRequest:
    source: object
    settings: GenerationSettings = GenerationSettings()
    mesh_name: str | None = None
    # Used where this outline is a storey and its roof leans on a higher one.
    lower_type: str | None = None
    lower_pitch: float | None = None


def generate_object(
    source_object,
    *,
    roof_type="gable",
    pitch=0.5,
    eave_height=0,
    seed=0,
    mesh_name=None,
    debug_cells=False,
    hide_source=True,
    finish=None,
    levels=1,
    tolerance=0.0,
):
    request = RoofRequest(
        source_object,
        GenerationSettings(roof_type, pitch, eave_height, seed),
        mesh_name,
    )
    return generate_objects(
        (request,), debug_cells=debug_cells, hide_source=hide_source,
        finish=finish, levels=levels, tolerance=tolerance
    )[0]


def generate_objects(requests, *, building=False, debug_cells=False, hide_source=True,
                     finish=None, levels=1, tolerance=0.0):
    """One roof per outline, or with ``building`` the roofs of buildings by storey.

    The result is the bare roof surface, or with a ``finish`` the roof body.
    Coarser levels of detail are hidden children of the finest one.
    A storey that higher storeys cover completely gets no roof object.
    """
    import bpy

    requests = tuple(requests)
    sources = tuple(r.source for r in requests)
    if not sources or len({id(s) for s in sources}) != len(sources):
        raise UnsupportedRoofError("select distinct planar footprint objects")
    active = bpy.context.active_object
    depsgraph = bpy.context.evaluated_depsgraph_get()
    prepared = (_building if building else _separate)(requests, depsgraph, finish, levels, tolerance)
    created = []
    try:
        for request, result in prepared:
            created.append((create_roof(request.source.name, request.settings, result, debug_cells), result))
    except Exception:
        for obj, _ in created:
            _remove(obj)
        raise
    if hide_source:
        for source in sources:
            source.hide_set(True)
            source.hide_render = True
    for old in bpy.context.selected_objects:
        old.select_set(False)
    for obj, _ in created:
        obj.select_set(True)
    active_index = next((i for i, (r, _) in enumerate(prepared) if r.source == active), 0)
    bpy.context.view_layer.objects.active = created[active_index][0]
    return tuple(created)


def create_roof(source_name, settings, result, debug_cells=False):
    """Object of one mesh result with its coarser levels as hidden children."""
    obj = _create_mesh(source_name, settings, result, result.spec, debug_cells)
    try:
        for level, spec in enumerate(result.levels, 1):
            child = _create_mesh(source_name, settings, result, spec, suffix=f"_LOD{level}")
            child.parent = obj
            child.location = (0, 0, 0)
            child.hide_set(True)
            child.hide_render = True
    except Exception:
        _remove(obj)
        raise
    return obj


def _remove(obj):
    import bpy

    for child in obj.children:
        _remove(child)
    data = obj.data
    materials = tuple(data.materials)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(data)
    for mat in materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def _separate(requests, depsgraph, finish=None, levels=1, tolerance=0.0):
    from .mesh_input import generate_footprint_mesh

    prepared = []
    for request in requests:
        try:
            vertices, faces, placement = _read(request, depsgraph)
            result = generate_footprint_mesh(vertices, faces, request.settings, finish=finish,
                                             levels=levels, tolerance=tolerance, **placement)
        except UnsupportedRoofError as exc:
            raise UnsupportedRoofError(
                f'{request.source.name if request.source else "footprint"}: {exc}'
            ) from exc
        prepared.append((request, result))
    return prepared


def _building(requests, depsgraph, finish=None, levels=1, tolerance=0.0):
    from .mesh_input import StoreyMesh, generate_storey_meshes

    storeys = []
    for request in requests:
        vertices, faces, placement = _read(request, depsgraph)
        storeys.append(
            StoreyMesh(vertices, faces, request.settings,
                       request.lower_type, request.lower_pitch, **placement)
        )
    return [(requests[r.storey], r) for r in generate_storey_meshes(storeys, finish, levels, tolerance)]


def _read(request, depsgraph):
    """Evaluated world mesh of one outline and where its roof belongs."""
    from mathutils import Vector

    source = request.source
    if source is None or source.type != "MESH" or source.mode != "OBJECT":
        raise UnsupportedRoofError("select a filled planar footprint in Object Mode")
    evaluated = source.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        if mesh is None:
            raise UnsupportedRoofError("evaluated footprint has no mesh")
        # Blender vectors store float32 results. Evaluate the affine transform
        # in host doubles so translated/rotated corners do not gain independent
        # coordinate rounding before the core's geometric normalization.
        matrix = tuple(tuple(float(x) for x in row) for row in evaluated.matrix_world)
        vertices = tuple(
            tuple(
                sum(matrix[k][j] * float(v.co[j]) for j in range(3)) + matrix[k][3]
                for k in range(3)
            )
            for v in mesh.vertices
        )
        faces = tuple(tuple(int(i) for i in f.vertices) for f in mesh.polygons)
        transform = evaluated.matrix_world.copy()
    finally:
        evaluated.to_mesh_clear()
    linear = transform.to_3x3()
    if abs(linear.determinant()) < 1e-12:
        raise UnsupportedRoofError("source scale must be nonsingular")
    normal = linear.inverted().transposed() @ Vector((0, 0, 1))
    direction = request.settings.reference_direction
    reference = linear @ Vector((*direction, 0))
    return vertices, faces, {
        "mesh_name": request.mesh_name or f"{source.name}_roof",
        "normal_hint": tuple(normal),
        "reference_hint": tuple(reference),
        "mesh_origin": tuple(transform.translation),
    }


def _part_material(part):
    """One material per part for all roofs, so that a town shares four of them."""
    import bpy

    name = f"Roof {part}"
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        material.diffuse_color = PART_COLORS[part]
        material.node_tree.nodes["Principled BSDF"].inputs[
            "Base Color"
        ].default_value = PART_COLORS[part]
    return material


def _create_mesh(source_name, settings, result, spec, debug_cells=False, suffix=""):
    import bpy

    data = bpy.data.meshes.new(spec.name + suffix)
    obj = None
    materials = []
    try:
        data.from_pydata(spec.vertices, [], spec.faces)
        data.update()
        for name, values in spec.face_int_attributes.items():
            attribute = data.attributes.new(name, "INT", "FACE")
            for item, value in zip(attribute.data, values):
                item.value = value
        if spec.edge_features:
            feature = data.attributes.new("roof_feature_i", "INT", "EDGE")
            for edge in data.edges:
                key = tuple(sorted(int(i) for i in edge.vertices))
                feature.data[edge.index].value = FEATURE_CODES[spec.edge_features[key]]
        layer = data.uv_layers.new(name="Roof UV")
        if spec.uvs:
            layer.data.foreach_set("uv", [x for face in spec.uvs for uv in face for x in uv])
        # Display the decided face ownership. Analysis/guide rectangles are
        # not independently roofed regions in the global polygon model.
        count = 0 if spec.group_names else max(spec.face_groups) + 1 if debug_cells else 1
        colors = (
            (0.55, 0.16, 0.08, 1),
            (0.16, 0.34, 0.55, 1),
            (0.28, 0.5, 0.23, 1),
            (0.58, 0.42, 0.13, 1),
        )
        for i in range(count):
            mat = bpy.data.materials.new(f"{spec.name}_material_{i}")
            materials.append(mat)
            mat.use_nodes = True
            mat.diffuse_color = colors[i % len(colors)] if debug_cells else spec.color
            mat.node_tree.nodes["Principled BSDF"].inputs[
                "Base Color"
            ].default_value = mat.diffuse_color
            data.materials.append(mat)
        for name in spec.group_names:
            data.materials.append(_part_material(name))
        if debug_cells or spec.group_names:
            for face, group in zip(data.polygons, spec.face_groups):
                face.material_index = group
        obj = bpy.data.objects.new(spec.name + suffix, data)
        obj.location = spec.location
        obj["roof_source"] = source_name
        obj["roof_type"] = settings.roof_type
        obj["roof_pitch"] = settings.pitch
        obj["roof_seed"] = str(settings.seed)
        if result.overhang is not None:
            obj["roof_overhang_share"] = result.overhang
        roofs = tuple(r.roof for r in result.roofs) if hasattr(result, "roofs") else (result.roof,)
        obj["roof_candidate_id"] = ",".join(r.generation.selected.id for r in roofs)
        collection = bpy.data.collections.get("Generated roofs")
        if collection is None:
            collection = bpy.data.collections.new("Generated roofs")
            bpy.context.scene.collection.children.link(collection)
        collection.objects.link(obj)
    except Exception:
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(data)
        for mat in materials:
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        raise
    return obj
