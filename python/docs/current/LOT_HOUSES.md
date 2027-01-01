# Houses fitted to lots

In the package since 1.7.0, plans that survive edits are newer and not in a ZIP yet. `core/lot.py` turns a lot and its roads into storey outlines;
the ordinary [storey roofs](STOREY_ROOFS.md) follow from them. It is available in Python
and in `python/blender_generate_buildings.py`, not yet in the Blender panel.

## Limits

A lot is one simple counterclockwise outline of any shape, with the road width for each
edge on a road and the direction of north. Every limit is a distance from the edges.

| Limit (`LotLimits`) | Default |
| --- | --- |
| `gap` to neighbors | 0.6 m |
| `road_gap` | 1 m |
| `coverage`, `floor_area` | 60 % and 160 % of the lot |
| `corner` | 10 % more coverage where roads meet at a corner of the lot and a third of its outline lies at them |
| `road_slant` | Height up to 1.25 times the distance to the far side of the road, which counts as further away by as much as the whole house, eaves included, stands back |
| `north_height`, `north_slant` | 5 m, plus 1.25 times the distance to the north boundary |
| `eaves` | 0.45 m more room below a slant plane |
| `parking` | 0.16, the worth of a free place for a car; 0 when none is wanted |

The values follow common Japanese rules for low housing. This is no legal check.

## Rule

All shapes on the 0.91 m module compete by one score: a rectangle, a rectangle without one
corner, and a rectangle cut along the limits of slanting edges. The score counts floor
area up to the wanted size, takes off for corners and slanting walls, and adds for a free
parking place at the road. The grid follows a road edge or the longest edge of the lot. No house
is narrower than four modules, no storey above it than three. Who would like more than the lot
allows uses nearly all of it.

Most houses get equal floors, unless the slant planes then leave them less than 80 % of the wanted
area. Otherwise the same search places a smaller upper floor on the lower one, and lower roofs fill the rest. The seed varies the wanted size and this
choice. An upper floor without room is left out.

The batch script then takes the first entry of `roofs` that stays inside the lot and below
the slant planes, including overhangs and ridges. A lot without a house, or a house without
a roof, is named in the report.

## Edits of the road or lot

`plan_on_lot` returns the storeys and a plan: the lot and the house as first planned. With
that plan the house stays when the lot is edited. It moves along with the lot, shifts by up
to one module where a limit requires it, and otherwise moves walls inward by half modules. A
new house replaces it only when it is better by 30 % of the wanted floor area, or when the planned
one is narrower than three and a half modules.

Every edit starts from the plan, not from the last result. Small edits therefore do not add
up, and undoing them brings the first house back. The batch script writes the plan and the
chosen roof into its report; copied into the building as `"plan"` they apply to the next run.
A lot that gets another number of corners is not turned along, only checked.

The roof of the plan stays as long as it rises no more than 0.3 m above a slant plane. A square
house has two gable roofs that are equally good, and the seed picks one by the exact position.
With `ridge_along` the ridge follows `reference_direction` instead and never turns with an edit.

Measured on 57 lots of one town, both corners at the road moved by a random offset. "Changed"
means that old and new ground floor share less than 80 % of their common area:

| Offset | Changed without a plan | Changed with the plan |
| --- | --- | --- |
| up to 0.05 m | 8 | 0 |
| up to 0.2 m | 19 | 0 |
| up to 0.5 m | 26 | 1 |

Measured on a town of 150 houses between the roads of [wire](TOWN.md), every junction and road
end moved at random. All 150 lots stayed in every case:

| Offset in each direction | Changed houses |
| --- | --- |
| up to 0.2 m, ends only | 0 |
| up to 0.5 m | 1 |
| up to 1 m | 4 |
| up to 2 m | 12 |

## Limits of the model

Two wings, courtyards, built-in garages, basements and stepped heights above two different
grids do not exist. The search takes about 0.3 s for a common lot and up to about 5 s for a
large rear lot.

## Checks

`python/tests/test_lot.py` measures the outlines and roofs of many lot shapes with Shapely.
Finite evidence, not a proof.
