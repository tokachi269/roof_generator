# Roof Generator — Blender addon

English | [日本語](README.ja.md)

Generate editable roof surfaces from filled planar footprint meshes in Blender 4.3+.
Orthogonal gables use region-guided exterior end choices and one continuous
polygon roof model. Mathematical rectangle cuts are not independent roofs.
Generation seed selects among fully validated
candidates; unsupported topology produces an explicit error.

## Current capabilities

| Input / roof | Output |
| --- | --- |
| Rectangle, including rotation and square | Every roof type: gable, hip, Dutch gable, half-hip, gambrel, mansard, shed, flat |
| Hole-free simple polygon, including concave outlines | Shed or flat roof as one plane |
| Storeys of one or several buildings | Main roofs and lower roofs that lean on the walls |
| Supported simple orthogonal footprints, including offset bands and branch networks | One solved continuous gable roof; hip facets can remain |
| Convex parallelogram, trapezoid or general quadrilateral | Gable mesh; its direction varies by seed |
| Supported simple polygons at arbitrary angles, including concave outlines | Hip mesh with all exterior edges as eaves |
| Supported nonorthogonal compound footprints with opposed-support terminal caps | One mixed gable/hip mesh; maximal compatible gable-end sets are seeded |

Unresolved polygon events, nonterminal/partial or nonparallel-support compound
gable ends are unsupported. Holes, touching/self-intersecting boundaries,
nonplanar inputs and incomplete searches fail explicitly.

**Finished roof** (on by default) adds overhangs, thickness, ridge caps, gable walls and
UVs in metres, and optional level-of-detail copies. Turn it off to get only the roof
surface with its open perimeter. House walls are a separate modeling task. A script
builds the roofs of a whole town from one JSON file and writes `.blend`, `.glb`, `.gltf`
or `.fbx`; see [finished roofs and batches](python/docs/current/ROOF_FINISH.md). It can
also start from lots and roads and [fit every house to its lot](python/docs/current/LOT_HOUSES.md).

Roof junctions are constructed globally before fixed embedding.
The [documentation index](python/docs/README.md) separates the packaged release,
unpackaged kernel, frozen evaluation and remaining adoption gates.
Connected-grid stress is one corpus, not overall coverage. Unresolved polygon
events, finite gable-end model coverage and incomplete searches remain limits.
Fully declared face planes use a linear fixed-topology embedding; the generic
covariance optimizer remains for problems with unspecified planes. See
[embedding contract](python/docs/current/PLANE_EMBEDDING.md) and its linked evaluation.
See [arbitrary-angle scope](python/docs/current/ARBITRARY_ANGLE_ROOFS.md) and
[measured outcomes](python/docs/history/README.md)
for separate hip, terminal-gable and single-quadrilateral corpora. The terminal
model requires opposed neighboring eave supports and triangular cap incidence;
it does not infer a gable from every parallel edge pair.

## Installation and use

1. Download [`roof_generator-1.7.0.zip`](packages/roof_generator-1.7.0.zip) with **Download raw file**.
2. Use **Edit → Preferences → Add-ons → Install from Disk**, then enable **Roof Generator**.
3. Select filled planar footprint meshes in Object Mode.
4. Open the sidebar (**N**) → **Roof**, set type, pitch, eave offset and seed, then **Generate roofs**.

For a building whose storeys differ, place one outline per storey at the height of its
eaves, select them together and turn on **Outlines are storeys**. Lower roofs fill the
parts no higher storey covers (see
[storey roofs](python/docs/current/STOREY_ROOFS.md)). Several buildings can be selected at
once.

To replace an existing installation, remove the addon in Preferences before
installing the ZIP; Blender's overwrite installation can retain removed files.

No pip installation or third-party wheels are needed. Output is one ordinary mesh
object per footprint, with shared vertices, UVs, material and `roof_cell_i` /
`roof_feature_i` provenance attributes. Rotation, translation and nonuniform
scale are supported without applying transforms. Batch conversion validates all
inputs before changing the scene. The conversion button supports Undo; it is not
a Geometry Nodes implementation.

The same footprint, settings and seed reproduce the same selected candidate.
Blender uses the source object's local reference direction. For coordinate API
calls, rotate `reference_direction` with the footprint to preserve physical seed
choices. This explicit reference resolves the rotational ambiguity of perfectly
symmetric outlines.

## Architecture and development

See [ARCHITECTURE.md](ARCHITECTURE.md), [tools and tests](python/README.md),
[research mapping](python/docs/research/ROOF_PART_INTERPRETATION_RESEARCH.md), and
[release contract](python/docs/current/README.md).

The standalone [full-Line kernel](python/docs/kernel/LINE_KERNEL_IMPLEMENTATION.md)
constructs source-labelled concave EAVE/GABLE complexes with certified event
arithmetic. Its [evaluation](python/docs/history/README.md) separates
inclined roof surfaces from complexes that need internal vertical patches.
This kernel is not yet the packaged addon's generation path.

```bash
python -m pip install -r python/requirements.txt  # development oracles only
python -m unittest discover -s python/tests
python python/build_addon.py
blender -b --factory-startup --python-exit-code 1 --python python/blender_smoke_test.py -- --zip dist/roof_generator-1.7.0.zip
```

`addon/roof_generator/core/` owns the pipeline. `addon/roof_generator/` contains
Blender adapters; `python/` contains inspection, measurements and tests;
`packages/` contains the installable ZIP. Source/research references are under
[reference/](reference/README.md).

## License

Source, tools and tests are **GPL-3.0-or-later**. Commercial use is permitted;
distribution must satisfy the GPL's license and source requirements. Runtime
requires only Blender and Python's standard library. Development-only NumPy and
Shapely/GEOS have their own license conditions. See [LICENSING.md](LICENSING.md)
and [third-party notices](addon/roof_generator/THIRD_PARTY_NOTICES.md).

Native base generation is available at **View3D > Sidebar > Building > Create
Base Meshes**. The modifier keeps editable dimensions, seed, height and a Roof
toggle. Roof generation uses the canonical Python API; an unsupported roof
keeps the native base and walls visible.
