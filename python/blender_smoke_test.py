# SPDX-License-Identifier: GPL-3.0-or-later
"""Installed/source addon, editable meshes, seeded variation and atomic failures."""

import argparse
import json
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]


def source(name, points):
    data = bpy.data.meshes.new(name + "_footprint")
    data.from_pydata([(x, y, 0) for x, y in points], [], [list(range(len(points)))])
    obj = bpy.data.objects.new(name + "_source", data)
    bpy.context.scene.collection.objects.link(obj)
    for old in bpy.context.selected_objects:
        old.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return obj


def validate(obj, normal=(0, 0, 1)):
    assert not obj.data.validate(verbose=True, clean_customdata=False)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    try:
        assert all(e.is_boundary or e.is_manifold for e in bm.edges)
        assert all(v.is_manifold for v in bm.verts)
        upright = [item.value for item in obj.data.attributes["roof_upright_i"].data]
        up = Vector(normal).normalized()
        assert all(
            f.calc_area() > 1e-8
            and (abs(f.normal.dot(up)) < 1e-5 if upright[f.index] else f.normal.dot(up) > 0)
            for f in bm.faces
        )
        assert all(
            abs((v.co - f.verts[0].co).dot(f.normal)) < 2e-5
            for f in bm.faces
            for v in f.verts
        )
    finally:
        bm.free()
    assert obj.data.materials and obj.data.uv_layers.active
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    assert bpy.ops.uv.smart_project(island_margin=0.03) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert any(abs(p.uv.x) + abs(p.uv.y) > 0 for p in obj.data.uv_layers.active.data)
    assert obj.data.attributes.get("roof_feature_i") and obj.data.attributes.get(
        "roof_cell_i"
    )


def render(output):
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name.endswith("_source"):
            obj.hide_render = True
    points = [
        obj.matrix_world @ vertex.co
        for obj in bpy.data.objects
        if obj.type == "MESH" and not obj.hide_render
        for vertex in obj.data.vertices
    ]
    lo = Vector(tuple(min(p[k] for p in points) for k in range(3)))
    hi = Vector(tuple(max(p[k] for p in points) for k in range(3)))
    center = (lo + hi) / 2
    extent = (hi - lo).length
    bpy.ops.object.camera_add(location=center + Vector((extent, -extent, 1.5 * extent)))
    camera = bpy.context.object
    camera.rotation_euler = (
        (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = extent * 1.2
    bpy.context.scene.camera = camera
    bpy.ops.object.light_add(type="AREA", location=center + Vector((0, 0, 40)))
    bpy.context.object.data.energy = 18000
    bpy.context.object.data.size = 60
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 64
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.world.color = (0.25, 0.25, 0.25)
    scene.render.filepath = str(output / "meshes.png")
    bpy.ops.render.render(write_still=True)


def finished_buildings(source):
    """Two buildings at once through the operator, with levels of detail."""
    storeys = []
    for index, (points, x, z) in enumerate((
        (((0, 0), (9, 0), (9, 8), (0, 8)), 80, 3),
        (((0, 0), (9, 0), (9, 5), (0, 5)), 80, 6),
        (((0, 0), (8, 0), (8, 7), (0, 7)), 100, 3),
    )):
        storeys.append(source(f"finished_{index}", points))
        storeys[-1].location = (x, 120, z)
    bpy.context.view_layer.update()
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for obj in storeys:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = storeys[0]
    settings = bpy.context.scene.roof_generator
    settings.roof_type = "gable"
    settings.finish = settings.building = settings.levels = True
    assert bpy.ops.roof_generator.generate() == {"FINISHED"}
    settings.finish = settings.building = settings.levels = False
    roofs = list(bpy.context.selected_objects)
    assert len(roofs) == 3
    for roof in roofs:
        assert roof["roof_overhang_share"] == 1
        levels = [roof, *sorted(roof.children, key=lambda o: o.name)]
        assert [o.name[len(roof.name):] for o in levels] == ["", "_LOD1", "_LOD2"]
        assert all(o.hide_get() and o.hide_render for o in levels[1:])
        counts = [len(o.data.polygons) for o in levels]
        # A lean-to has no ridge, so its first two levels are equal.
        assert counts[0] >= counts[1] > counts[2]
        for obj in levels:
            assert not obj.data.validate(verbose=True, clean_customdata=False)
            assert obj.data.uv_layers.active and len(obj.data.materials) == 4
            parts = [item.value for item in obj.data.attributes["roof_part_i"].data]
            assert all(p.area > 1e-8 for p in obj.data.polygons)
            assert all(p.normal.z > 0 for p, part in zip(obj.data.polygons, parts) if part == 0)
    assert len({tuple(m.name for m in roof.data.materials) for roof in roofs}) == 1


def batch(output):
    """The batch script writes the valid buildings and names the others."""
    import runpy

    square = [[0, 0], [8, 0], [8, 7], [0, 7]]
    (output / "town.json").write_text(json.dumps([
        {"name": "house", "roof_type": "gable", "storeys": [
            {"outline": square, "elevation": 3}, {"outline": square, "elevation": 6}]},
        {"name": "crossed", "storeys": [
            {"outline": [[0, 0], [8, 7], [8, 0], [0, 7]], "elevation": 3}]},
    ]))
    previous = sys.argv
    try:
        sys.argv = ["blender", "--", "--input", str(output / "town.json"), "--levels", "3",
                    "--output", str(output / "town.glb"), "--report", str(output / "town_report.json")]
        assert runpy.run_path(str(ROOT / "python/blender_generate_buildings.py"))["main"]() == 0
    finally:
        sys.argv = previous
    report = json.loads((output / "town_report.json").read_text())
    assert report["buildings"] == 2 and report["failed"] == ["crossed"]
    data = (output / "town.glb").read_bytes()
    scene = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
    assert len(scene["nodes"]) == len(scene["meshes"]) == 3


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip", type=Path)
    p.add_argument("--output-dir", type=Path, default=ROOT / "python/out/blender")
    p.add_argument("--render", action="store_true")
    args = p.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.zip:
        assert bpy.ops.preferences.addon_install(
            filepath=str(args.zip.resolve()), overwrite=True
        ) == {"FINISHED"}
        assert bpy.ops.preferences.addon_enable(module="roof_generator") == {"FINISHED"}
    else:
        sys.path.insert(0, str(ROOT / "addon"))
        import roof_generator

        roof_generator.register()
    import roof_generator

    assert not (Path(roof_generator.__file__).parent / "dependencies.py").exists()
    from roof_generator.blender_output import generate_objects, RoofRequest
    from roof_generator.core.generation import GenerationSettings
    from roof_generator.core.roof_types import ROOF_TYPES
    from roof_generator.core.errors import UnsupportedRoofError

    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    rows = []
    fixtures = [
        ("rectangle_" + kind, ((0, 0), (12, 0), (12, 6), (0, 6)), kind)
        for kind in ROOF_TYPES
    ]
    corner = ((0, 0), (14, 0), (14, 6), (6, 6), (6, 11), (0, 11))
    fixtures += [("corner_" + kind, corner, kind) for kind in ROOF_TYPES]
    fixtures.append(
        (
            "compound_flat",
            ((0, 0), (18, 0), (18, 12), (14, 12), (14, 6), (4, 6), (4, 12), (0, 12)),
            "flat",
        )
    )
    acceptance = json.loads(
        (ROOT / "python/tests/fixtures/roof_acceptance.json").read_text()
    )
    fixtures.append(
        (
            "compound_gable_U",
            next(r["footprint"] for r in acceptance if r["name"] == "orthogonal_U"),
            "gable",
        )
    )
    fixtures.append(
        (
            "compound_gable_cross",
            (
                (0, 0),
                (6, 0),
                (6, -6),
                (10, -6),
                (10, 0),
                (16, 0),
                (16, 4),
                (10, 4),
                (10, 10),
                (6, 10),
                (6, 4),
                (0, 4),
            ),
            "gable",
        )
    )
    fixtures.append(
        (
            "mixed_branch_network",
            (
                (0, 0),
                (32, 0),
                (32, 6),
                (20, 6),
                (20, 14),
                (16, 14),
                (16, 6),
                (4, 6),
                (4, 14),
                (0, 14),
            ),
            "gable",
        )
    )
    for record in acceptance:
        if record["name"] in {"parallelogram", "trapezoid", "general_convex_quad"}:
            fixtures.append((record["name"], record["footprint"], "gable"))
        if record['name']=='residential_multi_reflex':
            fixtures.append((record['name'],record['footprint'],'gable'))
        if record['name']=='oblique_L':
            fixtures.extend((('oblique_compound_'+kind,record['footprint'],kind) for kind in ('gable','hip')))
        if record['name']=='general_convex_quad':
            fixtures.append(('general_convex_quad_hip',record['footprint'],'hip'))
    fixtures.append(('angled_branch',((0,0),(18,0),(19.6,4),(12.6,4),
                                     (16.2,13),(12.2,13),(8.6,4),(1.6,4)),'gable'))
    for i, (name, points, kind) in enumerate(fixtures):
        src = source(name, points)
        # Exhibit spacing must accommodate the 32-unit branch network; source
        # geometry must not overlap another case and create render z-fighting.
        src.location = (i % 3 * 40, i // 3 * 30, 3)
        if i == 1:
            src.rotation_euler = (0.22, -0.17, 0.63)
            src.scale = (1.2, 0.8, 1.1)
        bpy.context.view_layer.update()
        settings = bpy.context.scene.roof_generator
        settings.roof_type = kind
        settings.pitch = 0.5
        settings.seed = 11
        settings.hide_source = True
        settings.finish = False
        assert bpy.ops.roof_generator.generate() == {"FINISHED"}
        obj = bpy.context.active_object
        normal = src.matrix_world.to_3x3().inverted().transposed() @ Vector((0, 0, 1))
        validate(obj, normal)
        assert src.hide_get() and src.hide_render
        rows.append(
            {
                "case": name,
                "faces": len(obj.data.polygons),
                "candidate": obj["roof_candidate_id"],
                "uv": True,
                "material": True,
            }
        )
    # Real mesh variation: square gable axes, with the same source-local frame.
    square = source("square", ((0, 0), (7, 0), (7, 7), (0, 7)))
    square.location = (0, 120, 3)
    bpy.context.view_layer.update()
    ids = {}
    roof_objects = []
    for seed in range(30):
        result = generate_objects(
            (RoofRequest(square, GenerationSettings("gable", seed=seed)),),
            hide_source=False,
        )[0]
        obj, data = result
        if obj["roof_candidate_id"] not in ids:
            ids[obj["roof_candidate_id"]] = seed
            validate(obj)
            roof_objects.append(obj)
        else:
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        if len(ids) == 2:
            break
    assert len(ids) == 2
    roof_objects[1].location.x += 12
    before = set(bpy.data.objects)
    materials = set(bpy.data.materials)
    unsupported = source(
        "unsupported_compound",
        ((0,0),(12,0),(14.5,4),(5,6.5),(7.5,11),(3,9.3)),
    )
    before = set(bpy.data.objects)
    materials = set(bpy.data.materials)
    try:
        generate_objects((RoofRequest(square), RoofRequest(unsupported)))
    except UnsupportedRoofError:
        pass
    else:
        raise AssertionError("unsupported topology must fail explicitly")
    assert set(bpy.data.objects) == before and set(bpy.data.materials) == materials
    assert not unsupported.hide_get() and not unsupported.hide_render
    # Storeys of one building through the operator: lean-to roofs and main roof.
    storeys = []
    for index, (points, z) in enumerate((
        (((0, 0), (12, 0), (12, 5), (7, 5), (7, 9), (0, 9)), 3),
        (((1, 1), (7, 1), (7, 7), (1, 7)), 6),
        (((12, 0), (15, 0), (15, 4), (12, 4)), 6),
    )):
        storeys.append(source(f"storey_{index}", points))
        storeys[-1].location = (40, 120, z)
    bpy.context.view_layer.update()
    for old in bpy.context.selected_objects:
        old.select_set(False)
    for obj in storeys:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = storeys[0]
    settings = bpy.context.scene.roof_generator
    settings.building = True
    assert bpy.ops.roof_generator.generate() == {"FINISHED"}
    settings.building = False
    building = list(bpy.context.selected_objects)
    assert len(building) == 3 and all(obj.hide_get() for obj in storeys)
    for obj in building:
        validate(obj)
        heights = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
        assert abs(min(heights) - bpy.data.objects[obj["roof_source"]].location.z) < 1e-5
    lower = next(o for o in building if o["roof_source"] == storeys[0].name)
    assert any(item.value == 6 for item in lower.data.attributes["roof_feature_i"].data)
    finished_buildings(source)
    # CLI uses the same adapter and carries the seed into object metadata.
    import runpy

    bpy.context.view_layer.objects.active = square
    for old in bpy.context.selected_objects:
        old.select_set(False)
    square.select_set(True)
    previous = sys.argv
    try:
        sys.argv = [
            "blender",
            "--",
            "--object-name",
            square.name,
            "--seed",
            "71",
            "--roof-type",
            "hip",
        ]
        script = runpy.run_path(
            str(ROOT / "python/blender_generate_roof_from_footprint.py")
        )
        assert script["main"]() == 0
        assert bpy.context.active_object["roof_seed"] == "71"
        bpy.context.active_object.hide_render = True
    finally:
        sys.argv = previous
    unsupported.hide_render = True
    if args.render:
        render(args.output_dir)
    bpy.ops.wm.save_as_mainfile(
        filepath=str((args.output_dir / "roofs.blend").resolve())
    )
    batch(args.output_dir)
    (args.output_dir / "report.json").write_text(
        json.dumps(
            {
                "meshes": rows,
                "square_seed_variation": ids,
                "compound_failure_atomic": True,
                "cli": True,
            },
            indent=2,
        )
        + "\n"
    )
    if args.zip:
        bpy.ops.preferences.addon_disable(module="roof_generator")
    else:
        roof_generator.unregister()
    print("CANONICAL_ADDON_SMOKE_OK")


if __name__ == "__main__":
    main()
