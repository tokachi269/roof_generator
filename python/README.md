# Current polygon roof route
The 1.5.0 addon uses a continuous polygon roof model. Rectangle decompositions
guide exterior end choices; they do not define independently completed roofs.
Arbitrary-angle hip uses all-eave intent; nonorthogonal compounds can use the
opposed-support terminal-cap domain without rectangular decomposition. Existing
single convex-quad gable/shed/flat retains its primitive contract.
See [arbitrary-angle contract and proofs](docs/current/ARBITRARY_ANGLE_ROOFS.md).
Fully declared face planes use a fixed-topology linear embedding; generic
partially specified plane problems retain the covariance optimizer. See
[embedding contract and performance](docs/current/PLANE_EMBEDDING.md).
See [the release contract](docs/current/README.md) for current domains and limits,
and [the documentation index](docs/README.md) for the separate kernel status. The older restricted-model probes below remain comparison tools.

# Tools and verification

Start with [the documentation index](docs/README.md): it owns current status,
release/kernel separation and the remaining adoption gates. Commands below also
include historical comparison tools; their linked reports define revision scope.

```bash
python python/check_docs.py
```

```bash
python python/generate_angle_corpus.py --output python/out/angle-inputs.json.gz
python python/audit_coverage.py --corpus python/docs/evidence/inputs/corpora/angle_inputs_v1.json.gz --seconds 15 --output python/out/angles.json --details python/out/angles.jsonl.gz
python python/inspect_roof.py --fixture oblique_L --roof-type gable --output python/out/oblique.json
```

Production inspection tools use the distributable `roof_generator.core` under `addon/`.
Runtime needs Python's standard library. `requirements.txt` declares development
oracles only; Blender installs the ZIP without pip or external wheels.

The unpackaged full-Line kernel has a separate
[mathematical contract](docs/kernel/ROOF_KERNEL_CONTRACT.md) and
[concave implementation](docs/kernel/LINE_KERNEL_IMPLEMENTATION.md).
`roof_kernel_proof.py` is an independent convex space-time oracle, not a new addon
generator or general wavefront implementation. It binds full Line source roles
before construction, retains event time/source incidence, and exports five frozen
proof meshes. The 498 convex role assignments do not establish concave, partial
or curved-boundary coverage. The distributed generator remains at 1.5.0.

```bash
python -m unittest python.tests.test_roof_kernel_proof -v
blender -b --factory-startup --python-exit-code 1 --python python/blender_kernel_proof.py -- --output python/out/kernel-proof/blender
```

The optional `laycock_regions.py` diagnostic uses only footprint/partition APIs
and external skeleton/polygon oracles; it creates no RoofGraph. It probes section
7 steps 1-5 before any production region-model change. Install its dependencies
into an isolated directory, then inspect the declared growth/priority variants:

```bash
python -m pip install --target python/out/laycock-deps -r python/requirements-laycock.txt
python python/laycock_regions.py --inputs python/tests/fixtures/laycock_inputs_v1.json --output-dir python/out/laycock
python -m unittest discover -s python/tests -p test_laycock_regions.py
python -m unittest discover -s python/tests -p test_roof_regions.py
python -m unittest discover -s python/tests -p test_region_generation.py
python -m unittest discover -s python/tests -p test_opposite_attachments.py
```

The current run used the existing development Shapely/Matplotlib and installed
only `py_straight_skeleton==0.1.0` with `--no-deps` into that directory.

```bash
python -m pip install -r python/requirements.txt
python -m unittest discover -s python/tests
python python/build_addon.py
python python/build_addon.py --check --output packages/roof_generator-1.5.0.zip
python python/inspect_rectangular_partition.py --help
python python/inspect_architectural_parts.py --help
python python/inspect_roof.py --fixture cross --seed 7 --output python/out/cross.json
python python/benchmark_generation.py --output python/out/performance.json
python python/benchmark_generation.py --samples 3 --warmup 1 --buildings 24 --output python/out/authority/performance.json
python python/inspect_authority.py --inputs python/tests/fixtures/authority_inputs_v1.json --output python/out/authority/inspection.json
blender -b --factory-startup --python-exit-code 1 --python python/blender_authority_acceptance.py -- --zip packages/roof_generator-1.5.0.zip --inputs python/tests/fixtures/authority_inputs_v1.json --output-dir python/out/authority/blender
blender -b --factory-startup --python-exit-code 1 --python python/blender_smoke_test.py -- --zip packages/roof_generator-1.5.0.zip --output-dir python/out/addon
```

`inspect_roof.py` reports all validated alternatives, rejected assignments,
selected candidate, its resolved end states, and GeometryProblem. Each gable
candidate records the shared/extension choices before composition; flat roofs
have no pitched-roof end configuration. Its SVGs distinguish artificial cell
cuts and actual graph features. `inspect_junctions.py` is a developer-only
inspection of individual port operations, not a second generation API.

Coordinate API:

```python
import sys
sys.path.insert(0, 'addon')
from roof_generator.core.generation import GenerationSettings, prepare_generation, generate_roof

settings = GenerationSettings('gable', seed=42, reference_direction=(1, 0))
roof = generate_roof(((0, 0), (12, 0), (12, 6), (0, 6)), settings)
problem = prepare_generation(((0, 0), (12, 0), (12, 6), (0, 6)), settings).geometry_problem
```

Mesh coordinates are in the normalized intrinsic frame. Use the generation's
`footprint.frame.world_xyz` to return to input units. The Blender adapter supplies
its own metric plane frame. Complete declared source-plane problems use linear
fixed-topology embedding; partially specified problems retain covariance
optimization. General convex quadrilaterals use the same solve/mesh contracts.
Unsupported incidence or failed convergence raises `UnsupportedRoofError`.

Proofs cover minimum certificates, independent small-polygon/exact-cover
oracles, hundreds of unknown connected-grid shapes, Cell coverage/provenance,
architectural ambiguity, graph disk incidence, seeded metamorphic invariance,
analytic planarity, frozen mesh/topology expectations, and Blender UV/material /
transform / atomic failure. `benchmark_generation.py` reports attempts and
unsupported counts separately; its exact-family fingerprints compare before
and after performance changes.

`audit_roof_support.py` separates the repeated six-fixture batch from 1000 unique
seeded connected-grid outlines. Full assignment diagnostics are streamed to
JSONL; summary incidence is nonexclusive. Sole known blockers censor downstream
failure and are upper bounds, not guaranteed support gains. Example:

```bash
python python/audit_roof_support.py --corpus python/out/support/corpus.json --output python/out/support/audit.json --details python/out/support/details.jsonl
```

`inspect_roof.py --fixture orthogonal_U` inspects all canonical retained
interpretations and the supported unified RoofGraph. `inspect_junctions.py`
inspects one fixed minimum partition/orientation only, so its rejection is not a
whole-footprint support verdict. See [relation audit and scope](docs/history/README.md).


Staged fixed-corpus coverage and independent Blender conversion:

```bash
python python/audit_coverage.py --corpus python/docs/evidence/inputs/corpora/coverage_inputs_v1.json.gz --output python/out/coverage.json --details python/out/coverage.jsonl.gz
```

Grid stress, nonuniform orthogonal, structured orthogonal, convex quad, structured
oblique and general polygon probe results are separate. The additional
`branch_network_inputs_v1.json.gz` proves separated terminal/middle operations.
See [current release scope](docs/current/README.md),
[solver contract](docs/current/SGA21_SOLVER.md), and
[nonorthogonal boundary](docs/history/README.md).

Installed native-base/live-roof acceptance:

```powershell
blender -b --factory-startup --python-exit-code 1 --python python/blender_smoke_test_base_roof.py -- --zip packages/roof_generator-1.5.0.zip
```
