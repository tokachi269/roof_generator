# Roof types

Unreleased source, not in the 1.5.0 package. `core/roof_types.py` lists the types;
all of them come from one model (`core/polygon_roof.py`).

| Type | What it asks of the common model |
| --- | --- |
| Gable | The selected ends do not move. |
| Hip | Every edge is an eave. |
| Dutch gable | A selected end starts as a slope and stops at `end_share` of its rise. An upright gable stands above it. |
| Half-hip | A selected end starts as a gable and becomes a slope at `end_share`. |
| Gambrel | Gable whose slopes change their pitch at the fold. |
| Mansard | Hip whose slopes change their pitch at the fold. |
| Shed | One plane over the whole outline. |
| Flat | One level plane. |

`fold_share` places the fold at a share of the deepest horizontal run of the all-eave
roof, so it has one height on the whole roof. `fold_pitch` is the pitch below it, and
`pitch` the pitch above. A narrow wing can close below the fold.

A Dutch gable needs a slope on both sides of the end. An end beside a higher storey
therefore stays a plain slope.

A shed climbs from one of the edges, the one closest to the direction across
`reference_direction`. Against a higher storey it takes the direction that falls away
from the walls. The lowest corner lies at the height of the eaves.

## Output

An upright gable is a real face with `roof_upright_i` = 1. New edge codes in
`roof_feature_i`: `crest` (8, high end of a shed), `fold` (9), `gable_foot` (10) and
`verge` (11, sloping edge of an upright gable).

## Refused with a reason

- Dutch gable, half-hip and gambrel where no end lies between two parallel eaves.
- A shed around a higher storey: no direction falls away from all walls.

## Checks

`python/tests/test_roof_types.py` compares random outlines with the plain roof that
has the same ends: a fold changes only the height over the same plan, and a changed
end lies between the hip and the gable. Finite evidence, not a proof.
