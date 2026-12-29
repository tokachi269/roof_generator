# Houses fitted to lots

In the package since 1.7.0. `core/lot.py` turns a lot and its roads into storey outlines;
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
| `road_slant` | Height up to 1.25 times the distance to the far side of the road |
| `north_height`, `north_slant` | 5 m, plus 1.25 times the distance to the north boundary |
| `eaves` | 0.45 m more room below a slant plane |

The values follow common Japanese rules for low housing. This is no legal check.

## Rule

All shapes on the 0.91 m module compete by one score: a rectangle, a rectangle without one
corner, and a rectangle cut along the limits of slanting edges. The score counts floor
area up to the wanted size, takes off for corners and slanting walls, and adds for a free
parking place at the road. The grid follows a road edge or the longest edge of the lot.

Most houses get equal floors. Otherwise the same search places a smaller upper floor
on the lower one, and lower roofs fill the rest. The seed varies the wanted size and this
choice. An upper floor without room is left out.

The batch script then takes the first entry of `roofs` that stays inside the lot and below
the slant planes, including overhangs and ridges. A lot without a house, or a house without
a roof, is named in the report.

## Limits of the model

Two wings, courtyards, built-in garages, basements and stepped heights above two different
grids do not exist. The search takes about 0.3 s for a common lot and up to about 5 s for a
large rear lot.

## Checks

`python/tests/test_lot.py` measures the outlines and roofs of many lot shapes with Shapely.
Finite evidence, not a proof.
