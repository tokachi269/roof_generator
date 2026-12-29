# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the roofs of many buildings from one JSON file.

    blender -b --factory-startup --python-exit-code 1 \\
        --python python/blender_generate_buildings.py -- \\
        --input town.json --output town.glb --report town_report.json

The input is a list of buildings, or an object with "defaults" and "buildings":

    {"name": "house_1", "roof_type": "dutch_gable", "pitch": 0.45,
     "lower_type": "hip", "lower_pitch": 0.3, "finish": {"eave_overhang": 0.6},
     "storeys": [{"outline": [[0, 0], [12, 0], [12, 9], [0, 9]], "elevation": 3.0}]}

Instead of "storeys" a building can name its lot. The house is then fitted to it:

    {"name": "house_2", "elevations": [3.3, 6.15],
     "lot": {"points": [[0, 0], [10, 1.5], [11, 13], [-1, 11]], "roads": {"0": 5}},
     "limits": {"gap": 0.6}, "roofs": [{"roof_type": "gable"}, {"roof_type": "flat"}]}

The report holds the "plan" of such a building. Copied into the building, it keeps the
house and its roof when the lot is edited a little. A large edit replaces the plan.

"roads" gives the road width for each lot edge on a road, counted from 0. The first
entry of "roofs" that stays inside the lot and below its slant planes is used.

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
from roof_generator.core.lot import Lot, LotLimits, contains, plan_on_lot, within_slants
from roof_generator.mesh_input import StoreyMesh, generate_storey_meshes

SETTINGS = {f.name for f in fields(GenerationSettings)}
OTHER = {"name", "storeys", "tolerance", "lower_type", "lower_pitch", "finish", "lot", "limits", "elevations", "roofs", "plan"}

# A roof that was planned may rise this far above a slant plane once the lot was edited.
STANDING = .3


def plan_house(building):
    """The building with the storeys that fit its lot and the plan behind them."""
    lot, old = _lot(building["lot"]), building.get("plan")
    elevations = building.get("elevations", (3.3, 6.15))
    # A plan read from JSON holds lists.
    previous = old and (_lot(old["lot"]), tuple(tuple(map(tuple, s)) for s in old["storeys"]))
    storeys, plan = plan_on_lot(lot, elevations, LotLimits(**building.get("limits", {})),
                                building.get("seed", 0), previous)
    if plan is not previous:
        old = {"lot": building["lot"], "storeys": plan[1]}
    return {**building, "plan": old,
            "storeys": [{"outline": o, "elevation": z} for o, z in zip(storeys, elevations)]}


def _lot(data):
    return Lot(data["points"], data["roads"], data.get("north", (0, 1)))


def building_roofs(building, defaults=None, levels=1):
    """Settings and mesh results of one JSON building; raises with the reason."""
    building = {**(defaults or {}), **building}
    if "lot" not in building:
        return _roofs(building, levels)
    if "storeys" not in building:
        building = plan_house(building)
    lot, plan = _lot(building["lot"]), building.get("plan", {})
    limits = LotLimits(**building.get("limits", {}))
    reasons = []
    choices = list(enumerate(building.get("roofs", ({},))))
    # The roof of the plan comes first, the others keep their order.
    for index, roof in sorted(choices, key=lambda c: c[0] != plan.get("roof")):
        try:
            results = _roofs({**building, **roof}, levels)
        except UnsupportedRoofError as exc:
            reasons.append(str(exc))
            continue
        points = [tuple(a + b for a, b in zip(v, r.spec.location)) for _, r in results for v in r.spec.vertices]
        if not contains(lot, points):
            reasons.append("the roof reaches over the lot boundary")
        elif not within_slants(lot, [(x, y, z - STANDING * (index == plan.get("roof"))) for x, y, z in points], limits):
            reasons.append("the roof rises above a slant plane")
        else:
            plan.setdefault("roof", index)
            return results
    raise UnsupportedRoofError("no roof fits on the lot: " + "; ".join(dict.fromkeys(reasons)))


def _roofs(building, levels):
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
            mesh_name=f"{building['name']}_{index}_roof", reference_hint=(*settings.reference_direction, 0),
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
            building = {**defaults, **building}
            if "lot" in building and "storeys" not in building:
                building = plan_house(building)
            results = building_roofs(building, levels=args.levels)
        except (UnsupportedRoofError, ValueError, KeyError, TypeError) as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
            continue
        roofs = [create_roof(building["name"], settings, r) for settings, r in results]
        if "plan" in building:
            row["plan"] = building["plan"]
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
