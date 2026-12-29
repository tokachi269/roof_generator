# Finished roofs, levels of detail and batches

In the package since 1.6.0. [Houses fitted to lots](LOT_HOUSES.md) have their own page.
Owners: `core/finish.py` builds the body of a roof,
`core/alignment.py` cleans outlines, `mesh_input.py` joins them with the roof model and
`python/blender_generate_buildings.py` runs many buildings.

## Body of a roof

The generated roof surface is the underside of the covering. The planes stay as they
are and only their edges move outward, so eaves drop below the wall top by overhang
times pitch.

| Part (`roof_part_i`) | Material | Content |
| --- | --- | --- |
| 0 covering | Roof covering | Upper surface, one planar face per roof plane |
| 1 trim | Roof trim | Underside of the overhang, fascia and verge boards |
| 2 ridge | Roof ridge | Caps on ridges and hips |
| 3 gable | Roof gable | Walls between the eave height and the roof |

UVs are in metres. On the covering, V runs up the slope from the eave edge.

The defaults (0.45 m eaves, 0.3 m verges, 0.1 m thickness, 0.04 m ridge flashing)
suit slate or metal roofs. A tiled roof needs a higher ridge cap and wider overhangs.

Where facing edges of an outline have no room for the overhang, the whole overhang of
that roof shrinks in tenths. `roof_overhang_share` records the share, and the operator
warns. A lower roof whose covering would run into the eaves above is refused.

## Levels of detail and collision

Level 1 leaves out the ridge caps. Level 2 is the covering and the gable walls only
and also serves as collision. Coarser levels are hidden children named `_LOD1` and
`_LOD2`. All levels share four materials.

## Outline tolerance

Drawn, exported or rounded outlines are almost but not exactly square. Edges that agree
within the tolerance (default 0.01 m) are put on common lines, and parallel lines lie
whole tolerances apart. An outline whose corner would move more than four tolerances
stays as drawn. Zero turns this off. The Python functions default to zero; the operator
and the batch script to 0.01.

## Many buildings

```text
python python/example_town.py town.json --blocks 2 3 --seed 1
blender -b --factory-startup --python-exit-code 1 --python python/blender_generate_buildings.py -- --input town.json --output town.glb --levels 3 --report town_report.json
```

The input format is described in the script. The output is `.blend`, `.glb`, `.gltf` or
`.fbx`. A building without a valid roof is left out and named in the report with its
reason; the exit code stays 0. Only roofs and gable walls are written, not house walls.

`example_town.py` lays out the lots of an ordinary Japanese suburb: narrow roads that are
not quite parallel, slanted lots, cut corners and rear lots with a narrow access. The
generator fits every house to its lot. The shares of roof types are plausible choices,
not survey data.

## Checks

`python/tests/test_finish.py` checks planarity, coverage and overlap of random roofs
with Shapely, and builds every house of an example town.
`python/blender_smoke_test.py` covers the operator, the levels and the batch script.
Finite evidence, not a proof.
