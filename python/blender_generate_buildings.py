# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the roofs of many buildings from one JSON file.

    blender -b --factory-startup --python-exit-code 1 \\
        --python python/blender_generate_buildings.py -- \\
        --input town.json --output town.glb --report town_report.json

The input is a list of buildings, or an object with "defaults" and "buildings":

    {"name": "house_1", "roof_type": "dutch_gable", "pitch": 0.45,
     "lower_type": "hip", "lower_pitch": 0.3, "finish": {"eave_overhang": 0.6},
     "storeys": [{"outline": [[0, 0], [12, 0], [12, 9], [0, 9]], "elevation": 3.0}]}

"elevation" is the height of the eaves. A storey can override the roof settings of
its building. A building that has no valid roof is left out and named in the report
with its reason; the others are still written. The output format follows the file
extension: .blend, .glb, .gltf or .fbx.
"""
import argparse
from dataclasses import fields, replace
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.finish import LEVELS, RoofFinish
from roof_generator.core.generation import GenerationSettings
from roof_generator.mesh_input import StoreyMesh, generate_storey_meshes

SETTINGS = {f.name for f in fields(GenerationSettings)}
OTHER = {"name", "storeys", "tolerance", "lower_type", "lower_pitch", "finish"}


def building_roofs(building, defaults=None, levels=1):
    """Settings and mesh results of one JSON building; raises with the reason."""
    building = {**(defaults or {}), **building}
    unknown = set(building) - SETTINGS - OTHER
    if unknown:
        raise ValueError("unknown building settings: " + ", ".join(sorted(unknown)))
    finish = building.get("finish", {})
    finish = None if finish is None else RoofFinish(**finish)
    main = GenerationSettings(**{k: v for k, v in building.items() if k in SETTINGS})
    sources = []
    for index, storey in enumerate(building["storeys"]):
        unknown = set(storey) - SETTINGS - {"outline", "elevation", "lower_type", "lower_pitch"}
        if unknown:
            raise ValueError("unknown storey settings: " + ", ".join(sorted(unknown)))
        outline = [(float(x), float(y), float(storey["elevation"])) for x, y in storey["outline"]]
        settings = replace(main, **{k: v for k, v in storey.items() if k in SETTINGS})
        sources.append(StoreyMesh(
            outline, (tuple(range(len(outline))),), settings,
            storey.get("lower_type", building.get("lower_type")),
            storey.get("lower_pitch", building.get("lower_pitch")),
            mesh_name=f"{building['name']}_{index}_roof", reference_hint=(1, 0, 0),
        ))
    results = generate_storey_meshes(sources, finish, levels if finish is not None else 1,
                                     building.get("tolerance", .01))
    return [(sources[r.storey].settings, r) for r in results]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--levels", type=int, choices=range(1, LEVELS + 1), default=1,
                        help="levels of detail of every roof")
    args = parser.parse_args(argv)
    writers = {".blend": _blend, ".glb": _gltf, ".gltf": _gltf, ".fbx": _fbx}
    if args.output.suffix.lower() not in writers:
        parser.error("the output must be a .blend, .glb, .gltf or .fbx file")
    import bpy
    from roof_generator.blender_output import create_roof

    data = json.loads(args.input.read_text(encoding="utf-8"))
    defaults, buildings = ({}, data) if isinstance(data, list) else (data.get("defaults", {}), data["buildings"])
    for obj in tuple(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    rows, start = [], time.perf_counter()
    for index, building in enumerate(buildings):
        building = {"name": f"building_{index}", **building}
        row = {"name": building["name"]}
        rows.append(row)
        try:
            results = building_roofs(building, defaults, args.levels)
        except (UnsupportedRoofError, ValueError, KeyError, TypeError) as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
            continue
        roofs = [create_roof(building["name"], settings, r) for settings, r in results]
        row["objects"] = [o.name for o in roofs]
        row["triangles"] = sum(len(p.vertices) - 2 for o in roofs for p in o.data.polygons)
        row["overhang_share"] = min((r.overhang for _, r in results if r.overhang is not None), default=None)
    failed = [r["name"] for r in rows if "error" in r]
    report = {"buildings": len(rows), "failed": failed,
              "seconds": round(time.perf_counter() - start, 3), "results": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    writers[args.output.suffix.lower()](bpy, str(args.output.resolve()))
    if args.report:
        args.report.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows) - len(failed)} of {len(rows)} buildings written, {len(failed)} left out")
    for row in rows:
        if "error" in row:
            print(f"  {row['name']}: {row['error']}")
    return 0


def _show(bpy):
    # Exporters skip or misplace objects that the view layer hides.
    for obj in bpy.data.objects:
        obj.hide_set(False)


def _blend(bpy, path):
    bpy.ops.wm.save_as_mainfile(filepath=path)


def _gltf(bpy, path):
    _show(bpy)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB" if path.lower().endswith(".glb") else "GLTF_SEPARATE")


def _fbx(bpy, path):
    _show(bpy)
    bpy.ops.export_scene.fbx(filepath=path)


if __name__ == "__main__":
    sys.exit(main())
