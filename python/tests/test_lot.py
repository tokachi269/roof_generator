# SPDX-License-Identifier: GPL-3.0-or-later
"""Houses fitted to lots, checked with Shapely against the limits themselves."""
import python
import json
import math
import random
import sys
import unittest
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon

from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.lot import Lot, LotLimits, _notches, _without_corner, house_on_lot, plan_on_lot, within_slants

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blender_generate_buildings import building_roofs, plan_house
from example_town import town

LOTS = {
    'square': (((0, 0), (11, 0), (11, 12.5), (0, 12.5)), {0: 5}),
    'narrow': (((0, 0), (5.5, 0), (5.5, 16), (0, 16)), {0: 4}),
    'slanted': (((0, 0), (10, 1.5), (11.5, 13), (-1.5, 11)), {0: 5}),
    'triangle': (((0, 0), (17, 0), (3, 13)), {0: 5}),
    'flag': (((0, 0), (2.5, 0), (2.5, 11), (13, 11), (13, 22), (0, 22)), {0: 4}),
    'corner': (((0, 0), (9, 0), (12, 3), (12, 12), (0, 11)), {0: 5, 1: 6, 2: 6}),
    'small': (((0, 0), (7, .6), (6.4, 8.5), (-.4, 8)), {0: 4}),
}
TOPS = 3.3, 6.15


class OpenLand(unittest.TestCase):
    """What a house leaves of its lot lies at the road or in the sun, and not in the middle of the
    block: behind it is a way to pass."""
    def test_a_deep_lot_is_open_in_front_and_not_behind(self):
        for north in ((0., 1.), (1., 0.)):
            for depth in (16., 18.):
                for seed in range(6):
                    lot = Lot(((0, 0), (9.5, 0), (9.5, depth), (0, depth)), {0: 5}, north)
                    house = house_on_lot(lot, TOPS, LotLimits(coverage=.45), seed)[0]
                    front, behind = min(p[1] for p in house), depth-max(p[1] for p in house)
                    self.assertGreater(front, behind, (north, depth, seed))


class SmallLots(unittest.TestCase):
    """Where land is scarce a house takes what it may, and is never a mere strip of one."""
    LOTS = {
        'along a lane': (((0, 0), (15.3, 0), (15.3, 6.2), (0, 6.2)), {0: 2.7}),
        'corner of two lanes': (((0, 0), (1.5, -1.3), (13.8, -1.3), (13.8, 4.8), (0, 4.8)), {0: 2.7, 1: 2.7, 4: 2.7}),
        'across a lane': (((0, 0), (6.3, 0), (6.3, 13), (0, 13)), {0: 2.7}),
        'wedge': (((0, 0), (4.6, 0), (6.8, 9.5), (-2, 9.5)), {0: 6, 3: 2.7}),
    }

    def test_houses_are_as_wide_as_people_build_them(self):
        for name, (points, roads) in self.LOTS.items():
            for seed in range(8):
                lot = Lot(points, roads)
                ground = Polygon(house_on_lot(lot, TOPS, LotLimits(coverage=.5), seed)[0])
                box = list(ground.minimum_rotated_rectangle.exterior.coords)
                wide = min(math.dist(*box[k:k+2]) for k in (0, 1))
                self.assertGreater(wide, 3.63, (name, seed))
                self.assertGreater(ground.area, .38*Polygon(points).area, (name, seed))

    def test_a_strip_that_was_planned_once_is_not_kept(self):
        lot = Lot(*self.LOTS['along a lane'])
        strip = ((1, 3.9), (12.5, 3.9), (12.5, 5.5), (1, 5.5))
        storeys, _ = plan_on_lot(lot, TOPS, LotLimits(coverage=.5), 0, (lot, (strip, strip)))
        self.assertGreater(Polygon(storeys[0]).area, 2*Polygon(strip).area)


class Houses(unittest.TestCase):
    def assert_fits(self, lot, storeys, limits=LotLimits()):
        whole = Polygon(lot.points)
        below = whole
        ground = Polygon(storeys[0])
        for outline, top in zip(storeys, TOPS):
            house = Polygon(outline)
            self.assertTrue(house.is_valid and house.exterior.is_ccw)
            self.assertLess(house.difference(below).area, 1e-6)
            below = house
            ring = lot.points
            for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
                distance = LineString((a, b)).distance(house)
                road = lot.roads.get(i)
                self.assertGreater(distance, (limits.road_gap if road else limits.gap)-1e-6)
                if road:
                    # The far side of the road counts as further away by as much as the house stands back, eaves included.
                    back = max(LineString((a, b)).distance(ground)-limits.eaves, 0.)
                    self.assertLessEqual(top, limits.road_slant*(distance+road+back)+1e-6)
        self.assertLess(Polygon(storeys[0]).area, (limits.coverage+limits.corner*(len(lot.roads) > 1))*1.35*whole.area)
        self.assertTrue(within_slants(lot, [(*p, z) for o, z in zip(storeys, TOPS) for p in o]))

    def test_lots_of_many_shapes(self):
        for name, (points, roads) in LOTS.items():
            for seed in (0, 1):
                with self.subTest(name=name, seed=seed):
                    lot = Lot(points, roads)
                    storeys = house_on_lot(lot, TOPS, seed=seed)
                    self.assertEqual(len(storeys), 2)
                    self.assertEqual(storeys, house_on_lot(lot, TOPS, seed=seed))
                    self.assert_fits(lot, storeys)

    def test_the_house_follows_the_lot(self):
        shapes = {name: house_on_lot(Lot(*LOTS[name]), TOPS)[0] for name in LOTS}
        def slanting(outline):
            turns = [math.atan2(b[1]-a[1], b[0]-a[0]) % (math.pi/2) for a, b in zip(outline, outline[1:]+outline[:1])]
            return max(min(abs(t-turns[0]), math.pi/2-abs(t-turns[0])) for t in turns) > .05
        self.assertFalse(slanting(shapes['square']))
        self.assertTrue(slanting(shapes['triangle']))
        self.assertTrue(slanting(shapes['corner']))
        # The rear part of a flag lot carries the house, not its access.
        self.assertGreater(min(y for _, y in shapes['flag']), 11)
        # It may lie on either side.
        points, widths = LOTS['flag']
        other, _ = house_on_lot(Lot([(13-x, y) for x, y in points[::-1]], {4: widths[0]}), TOPS)
        self.assertGreater(min(y for _, y in other), 11)
        self.assertGreater(Polygon(other).area, .8*Polygon(shapes['flag']).area)

    def test_small_edits_keep_the_house(self):
        def likeness(a, b):
            a, b = Polygon(a[0]), Polygon(b[0])
            return a.intersection(b).area/a.union(b).area
        rng = random.Random(2)
        for name, (points, roads) in LOTS.items():
            with self.subTest(name=name):
                lot = Lot(points, roads)
                storeys, plan = plan_on_lot(lot, TOPS)
                self.assertEqual(plan, (lot, storeys))
                self.assertEqual(plan_on_lot(lot, TOPS, plan=plan), (storeys, plan))
                moved = points
                for _ in range(8):
                    moved = [(x+rng.uniform(-.07, .07), y+rng.uniform(-.07, .07)) for x, y in moved]
                    edited = Lot(moved, roads)
                    house, kept = plan_on_lot(edited, TOPS, plan=plan)
                    self.assertIs(kept, plan)
                    self.assertGreater(likeness(storeys, house), .75)
                    self.assert_fits(edited, house)
                # Undoing the edits brings the first house back.
                self.assertEqual(plan_on_lot(lot, TOPS, plan=plan)[0], storeys)

    def test_a_large_edit_plans_a_new_house(self):
        family = LotLimits(ground=(75., 85.))
        plan = plan_on_lot(Lot(*LOTS['narrow']), TOPS, family)[1]
        wide = Lot(((0, 0), (12, 0), (12, 16), (0, 16)), {0: 4})
        storeys, new = plan_on_lot(wide, TOPS, family, plan=plan)
        self.assertEqual(new, (wide, storeys))
        self.assertGreater(Polygon(storeys[0]).area, 1.3*Polygon(plan[1][0]).area)

    def test_the_plan_keeps_the_roof(self):
        building = town(random.Random(5), 1, 1)['buildings'][0]
        building = plan_house(building)
        building_roofs(building)
        plan = building['plan']
        points = [(x+.03, y) if i == 1 else (x, y) for i, (x, y) in enumerate(building['lot']['points'])]
        edited = {k: v for k, v in building.items() if k != 'storeys'} | {'lot': {**building['lot'], 'points': points}}
        edited['roofs'] = building['roofs'][:]
        edited = plan_house(edited)
        roof = plan['roof']
        building_roofs(edited)
        self.assertIs(edited['plan'], plan)
        # The same plan read back from the report.
        again = plan_house(json.loads(json.dumps({**edited, 'plan': plan})))
        self.assertEqual(again['storeys'], edited['storeys'])
        self.assertEqual(plan['roof'], roof)

    def test_slant_planes(self):
        lot = Lot(*LOTS['square'])
        # North: 5 m on the boundary and 1.25 m more for every metre to the south.
        self.assertTrue(within_slants(lot, [(5, 11.5, 6.24)]))
        self.assertFalse(within_slants(lot, [(5, 11.5, 6.26)]))
        # Road: 1.25 times the distance to its far side, which moves away as far as the house stands back.
        self.assertTrue(within_slants(lot, [(5, 1, 8.74)]))
        self.assertFalse(within_slants(lot, [(5, 1, 8.76)]))
        self.assertTrue(within_slants(lot, [(5, 0, 3), (5, 1, 7.49)]))
        self.assertFalse(within_slants(lot, [(5, 0, 3), (5, 1, 7.51)]))
        # The rear lot is not limited by edges that lie beside it.
        self.assertTrue(within_slants(Lot(*LOTS['flag']), [(6, 14, 9)]))

    def test_refusals(self):
        with self.assertRaisesRegex(UnsupportedRoofError, 'no house fits'):
            house_on_lot(Lot(((0, 0), (4, 0), (4, 4), (0, 4)), {0: 4}))
        with self.assertRaisesRegex(ValueError, 'counterclockwise'):
            Lot(((0, 0), (0, 9), (9, 9), (9, 0)), {0: 4})
        with self.assertRaisesRegex(ValueError, 'road'):
            Lot(((0, 0), (9, 0), (9, 9), (0, 9)), {})

    def test_roofs_stay_over_their_lot(self):
        buildings = town(random.Random(5), 1, 2)['buildings']
        self.assertGreater(len(buildings), 12)
        for building in buildings:
            with self.subTest(name=building['name']):
                building = plan_house(building)
                whole = Polygon(building['lot']['points'])
                for _, result in building_roofs(building):
                    for v in result.spec.vertices:
                        x, y = (a+b for a, b in zip(v[:2], result.spec.location))
                        self.assertTrue(whole.covers(Point(x, y)))


class Layout(unittest.TestCase):
    def test_lots_do_not_overlap(self):
        for seed in range(6):
            lots = [Polygon(l['points']) for l in town(random.Random(seed), 2, 2)['lots']]
            self.assertTrue(all(p.is_valid and p.exterior.is_ccw for p in lots))
            for i, p in enumerate(lots):
                self.assertLess(sum(p.intersection(q).area for q in lots[:i]), 1e-3)


class Notches(unittest.TestCase):
    def test_rows_of_cells_find_what_single_cells_find(self):
        rng = random.Random(4)
        for _ in range(40):
            rows = [sum((rng.random() < .93) << x for x in range(14)) for _ in range(12)]

            def free(x, y, w, d):
                return all(rows[j] >> i & 1 for j in range(y, y+d) for i in range(x, x+w))

            def starts(y, w, d):
                return sum(free(x, y, w, d) << x for x in range(14-w+1))
            w, d = rng.randint(5, 9), rng.randint(4, 8)
            notches = _notches(w, d, 1, 1., w*d*.8, -math.inf)
            for y in range(12-d+1):
                found = {(x, *n[1:]) for mask, n in _without_corner(starts, y, w, d, notches) for x in range(14) if mask >> x & 1}
                single = {(x, cw, cd, right, top) for x in range(14-w+1) for group in notches.values() for _, cw, cd in group
                          for right in (0, 1) for top in (0, 1)
                          if free(x+(0 if right else cw), y+(d-cd if top else 0), w-cw, cd) and free(x, y+(0 if top else cd), w, d-cd)}
                self.assertEqual(found, single)


if __name__ == '__main__':
    unittest.main()
