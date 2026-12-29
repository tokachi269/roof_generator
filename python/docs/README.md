# Documentation index

| Area | Purpose |
| --- | --- |
| [current/](current/README.md) | Behavior and supported inputs of the addon |
| [kernel/](kernel/ROOF_KERNEL_CONTRACT.md) | Exact full-Line kernel, used as the test oracle and not packaged |
| `research/` | Source interpretation, alternatives and adoption limits |
| [history/](history/README.md) | What was tried, what it showed and why it was kept or dropped |
| [evidence/](evidence/README.md) | Frozen inputs |

Earlier reports, measurements and one-off scripts are in Git tag `evidence-archive-2026-12-29`.
Run `python python/check_docs.py` after changing links or frozen inputs.

## Current state (1.7.0)

| Item | State | Authority |
| --- | --- | --- |
| Distributed addon 1.7.0 | Ordinary polygon incidence + declared terminal-gable choices, fixed embedding; native bases and editable meshes | [Release contract](current/README.md) |
| Slopes | Slopes built directly from edge roles by `core/wavefront.py`; the bundled Straight Skeleton is removed; checked against the full-Line kernel in `python/tests/test_wavefront.py` | [Angle contract](current/ARBITRARY_ANGLE_ROOFS.md) |
| Storeys | Lower roofs leaning on a higher storey, on one or more sides or all around | [Storey roofs](current/STOREY_ROOFS.md) |
| Roof types | Dutch gable, half-hip, gambrel, mansard, and shed or flat roofs on any outline | [Roof types](current/ROOF_TYPES.md) |
| Finish | Overhang, thickness, ridge caps, gable walls, UVs, levels of detail, outline tolerance and batches of buildings | [Finished roofs](current/ROOF_FINISH.md) |
| Lots | Two-storey houses fitted to lots of any simple shape, with gaps and slant planes | [Houses on lots](current/LOT_HOUSES.md) |
| Towns, not packaged | Lots, finished houses, poles and service drops between roads drawn in the `wire` project, rendered by `python/blender_street.py` | [Town design and its border to `wire`](current/TOWN.md), [parameters](research/TOWN_PARAMETERS.md) |
| Full-Line kernel | Concave full-edge EAVE/GABLE source propagation, exact events and validated source complexes implemented | [Kernel contract](kernel/ROOF_KERNEL_CONTRACT.md), [algorithm](kernel/LINE_KERNEL_IMPLEMENTATION.md) |
| Verified but not packaged | 1384 all-EAVE inputs and 720 fixed mixed-role assignments have frozen independent observations; 10 source complexes exported in Blender | [Evaluation](history/README.md); finite evidence, not universal coverage |
| Mathematical obligations | Sufficient independent admissibility and zero-speed exhaustiveness/termination remain unproved | [Adoption gates](kernel/ROOF_KERNEL_CONTRACT.md#adoption-and-extension-gates) |
| Product obligations | Automatic architectural intent/profile and installed-addon authority transfer remain unimplemented | Same adoption gates; standalone Blender export is not integration |
| Later model work | Partial collinear role transitions, Arc/Curve evolution, broader speed/pitch domains | Same adoption gates; not inferred from a successful Line mesh |
| Performance | Measured kernel construction still exceeds single-digit milliseconds; release and kernel timings measure different work | [Kernel evaluation](history/README.md) |

Next work is to settle the admissibility/profile contract and automatic intent,
then prove addon migration with packaging and installed-Blender checks. Detailed
completion evidence for each obligation is in the kernel contract. Documentation
reorganization does not satisfy those algorithm/product gates.
