# Roofs per storey

In the package since 1.6.0. Owners: `core/storeys.py` decides
which part of a storey is open, `core/wavefront.py` builds its slopes.

## Input

One outline per storey, each placed at the height of its own eaves, in any order.
In Blender, select the outlines and turn on **Outlines are storeys**. Outlines that
overlap or touch along an edge in plan form one building, so several buildings can be
selected at once. In code, call `generate_storeys` or `generate_storey_meshes`.
**Lower roof type** and **Lower roof pitch** apply to parts that lean on a wall;
every other part uses the main settings.

## Rules

1. The roof of a storey covers its outline minus the storeys standing directly on
   it. Each connected part is one roof footprint and may have holes.
2. An edge against a higher storey is a wall. It does not move, like a gable end.
   All other edges keep their ordinary roles.
3. Water must not run toward a wall and stay there. Where the front would leave the
   end of a wall behind, a new slope starts at that corner and climbs along the
   wall. This puts a valley at the corner.
4. An end next to a wall can be a gable under the same rule as every other end.
   A lower roof without such an end closes with eaves only.
5. A slope that surrounds a storey is cut along two `seam` edges, because a mesh
   face cannot have a hole.

A storey that is covered completely gets no roof. Mesh edges carry `wall` (6) and
`seam` (7) in `roof_feature_i`.

## Refused with a reason

- A lower roof that rises above the eaves of the storey it leans on, or whose
  [finished covering](ROOF_FINISH.md) would run into them.
- An area enclosed by walls on all sides, unless its roof is flat.
- Outlines that overlap at the same height, or that are not parallel.
- A shed that no direction can drain away from all walls. See [roof types](ROOF_TYPES.md).
- Courtyards: an outline mesh itself still has no holes.

## Checks

`python/tests/test_storeys.py` compares open areas with Shapely and fixes coverage,
drainage along walls, touching corners, seams, height limits and frames. Random
shapes are finite evidence, not a proof for every outline.
