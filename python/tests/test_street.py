# SPDX-License-Identifier: GPL-3.0-or-later
"""Houses on their lots: rooms, windows and what an edit of a lot may change."""
import python
from dataclasses import replace
import math
import sys
import unittest
from pathlib import Path

from shapely.geometry import Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import chance, house as builder
from street.house import build_house
from street.blocks import Side
from street.division import Lot
from street.parts import Parts, Wall
from street.plan import NORTH, ground_on, house_on, place_of
from street.district import DISTRICTS, SUMIDA, District, builders, read, renewed, storeys_of, year_of, zones
from street.rooms import plan_rooms, program_of
from street.styles import style_of

SUN = -NORTH[0], -NORTH[1]
DISTRICT = District()


def lot(key, points, roads):
    ring = [Side(p, ('road', i, 'left') if i in roads else ('cut', i), (0., math.dist(p, q)), roads.get(i, 0.))
            for i, (p, q) in enumerate(zip(points, points[1:]+points[:1]))]
    return place_of(Lot(key, tuple(ring)))


PLACES = [
    lot('plain', [(0, 0), (8.6, 0), (8.6, 14.5), (0, 14.5)], {0: 4.}),
    lot('north', [(0, 0), (9.5, 0), (9.2, 13), (-.4, 13)], {2: 4.}),
    lot('corner', [(1.2, 0), (11, .4), (11, 13.5), (0, 13), (0, 1.2)], {0: 6., 3: 4., 4: 6.}),
    lot('bent', [(0, 0), (4, .2), (9, 1.1), (8, 14.6), (-1, 13.8)], {0: 4., 1: 4.}),
]


class Rooms(unittest.TestCase):
    def test_rooms_fill_the_storey(self):
        outline = (0, 0), (8.19, 0), (8.19, 7.28), (0, 7.28)
        for storey, count in ((0, 2), (1, 2), (0, 3), (1, 3), (2, 3)):
            rooms = plan_rooms(outline, program_of(storey, count, 59.6), SUN, (0, -1), chance('test', storey))
            shapes = [Polygon(r.outline) for r in rooms]
            self.assertAlmostEqual(sum(s.area for s in shapes), Polygon(outline).area, places=6)
            for i, s in enumerate(shapes):
                self.assertLess(sum(s.intersection(o).area for o in shapes[:i]), 1e-6)
            for room in rooms:
                if room.kind in ('living', 'bedroom', 'entrance'):
                    self.assertTrue(room.walls, room.kind)


class Water(unittest.TestCase):
    """Dirt starts where water starts to run, so faces name what sheds it."""
    def test_each_face_ends_at_the_edge_above_it(self):
        parts, wall = Parts(), Wall((0, 0), (6, 0))
        parts.wall('wall', wall, (0., 3.), [((1., 2.), (1., 2.)), ((4., 5.), (0., 2.))])
        points, faces = parts.faces['wall']
        front = [[points[i] for i in f] for f in faces if all(abs(points[i][1]) < 1e-9 for i in f)]
        self.assertAlmostEqual(sum(Polygon([(p[0], p[2]) for p in f]).area for f in front), 18-1-2)
        # Only the window has wall below its sill.
        (under, source), = parts.water['wall'].items()
        self.assertEqual((source, max(points[i][2] for i in faces[under])), ((0., True), 1.))

    def test_a_wall_that_goes_on_gets_its_water_from_the_sill_above(self):
        parts, wall = Parts(), Wall((0, 0), (6, 0))
        parts.wall('wall', wall, (0., 3.), sources=[(2., 3., 4., True)])
        self.assertEqual(list(parts.water['wall'].values()), [None, (1., True), None])


class Houses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.places = PLACES
        found = cls.openings = []
        # Watch the openings where they are drawn.
        original = builder.window, builder.door

        def watch(draw):
            def drawn(parts, o, *rest):
                found[-1].append(o)
                return draw(parts, o, *rest)
            return drawn
        builder.window, builder.door = map(watch, original)
        try:
            cls.houses = []
            for place in cls.places:
                found.append([])
                cls.houses.append(house_on(place, DISTRICT))
        finally:
            builder.window, builder.door = original

    def test_openings_lie_apart_on_their_wall(self):
        for house, openings in zip(self.houses, self.openings):
            self.assertEqual(sum(o.kind == 'door' for o in openings), 1)
            self.assertGreaterEqual(len(openings), 7)
            for i, o in enumerate(openings):
                self.assertGreater(o.u-o.width/2, .1)
                self.assertLess(o.u+o.width/2, o.wall.length-.1)
                for p in openings[:i]:
                    if p.wall is o.wall and p.z < o.z+o.height and o.z < p.z+p.height:
                        self.assertGreater(abs(o.u-p.u), (o.width+p.width)/2)

    def test_houses_stay_on_their_lot(self):
        for house in self.houses:
            self.assertTrue(Polygon(house.place.points).contains(Polygon(house.storeys[0])))

    def test_everything_is_repeatable(self):
        again = house_on(self.places[0], DISTRICT)
        self.assertEqual(again.parts.faces, self.houses[0].parts.faces)

    def test_plans_saved_before_they_named_the_street_still_build(self):
        house = self.houses[0]
        saved = {k: v for k, v in house.plan.items() if k != 'street'}
        again = house_on(house.place, DISTRICT, saved)
        self.assertEqual((again.plan, again.year, again.storeys), (house.plan, house.year, house.storeys))

    def test_a_small_edit_keeps_house_and_style(self):
        for place, house in zip(self.places[:3], self.houses):
            moved = [(x+.06*math.cos(i), y+.06*math.sin(i)) for i, (x, y) in enumerate(place.points)]
            new = house_on(replace(place, points=moved), DISTRICT, house.plan)
            self.assertEqual((new.year, new.roof), (house.year, house.roof))
            self.assertEqual({k for k in new.parts.faces if k[0] in ('mortar', 'siding')},
                             {k for k in house.parts.faces if k[0] in ('mortar', 'siding')})
            a, b = Polygon(new.storeys[0]), Polygon(house.storeys[0])
            self.assertGreater(a.intersection(b).area/a.union(b).area, .85)


def spread(faces, kinds):
    return [p for key, (points, _) in faces.items() if key[0] in kinds for p in points]


class Districts(unittest.TestCase):
    """The causes set for an area decide what stands on a lot."""
    @classmethod
    def setUpClass(cls):
        narrow = [(0, 0), (5.4, 0), (5.4, 12.2), (0, 12.2)]
        cls.recent = replace(DISTRICTS['inner'], ages=((2015, 1.),), cars=1., setback=(.5,))
        cls.houses = [house_on(lot(f'narrow {i}', narrow, {0: 4.}), cls.recent) for i in range(4)]

    def test_narrow_lots_near_the_centre_carry_three_storeys(self):
        for house in self.houses:
            self.assertEqual(len(house.storeys), 3)
        size = 125.
        self.assertEqual([storeys_of('a', 2015, size, DISTRICTS[k]) for k in ('suburb', 'estate', 'villas')], [2, 2, 2])
        self.assertLess(storeys_of('a', 1975, 66., DISTRICTS['inner']), 3)

    def test_a_garage_lies_below_the_house(self):
        found = 0
        for house in self.houses:
            for kind, a, b, deep in house.uses:
                if kind == 'parking':
                    found += 1
                    front = min(y for _, y in house.storeys[0])
                    self.assertLess(front, deep-2.)
                    self.assertGreater(deep, 4.4)
                    self.assertGreater(b-a, 2.4)
        self.assertGreater(found, 0)

    def test_nothing_of_a_narrow_house_leaves_the_lot(self):
        for house in self.houses:
            for x, y, z in spread(house.parts.faces, ('mortar', 'siding', 'ribs', 'tiles', 'paint')):
                self.assertGreater(y, -.03)
                self.assertTrue(-.03 < x < 5.43, x)

    def test_lots_without_a_house_get_a_ground(self):
        place = lot('open', [(0, 0), (12, 0), (12, 14), (0, 14)], {0: 4.})
        kinds = set()
        for i in range(6):
            ground = ground_on(replace(place, key=f'open {i}'), DISTRICT)
            kinds.add(ground.kind)
            self.assertTrue(ground.parts.faces)
            self.assertEqual(bool(ground.uses), ground.kind == 'parking')
        self.assertEqual(kinds, {'parking', 'empty'})

    def test_settings_come_from_json(self):
        self.assertEqual(read({'like': 'inner', 'green': .8}), replace(DISTRICTS['inner'], green=.8))
        with self.assertRaises(ValueError):
            read({'colour': 'red'})
        with self.assertRaises(ValueError):
            read({'green': 2})

    def test_a_town_may_hold_several_districts(self):
        town = zones({'like': 'suburb', 'green': .7, 'areas': [{'outline': [[0, 0], [100, 0], [100, 50], [0, 50]], 'like': 'estate'}]})
        self.assertEqual(town.at((50, 20)), DISTRICTS['estate'])
        self.assertEqual(town.at((50, 70)), replace(DISTRICTS['suburb'], green=.7))

    def test_years_follow_the_houses_that_stand(self):
        years = [year_of(i, DISTRICTS['inner']) for i in range(4000)]
        total = sum(n for _, n in SUMIDA)
        for (start, n), end in zip(SUMIDA, [*(y for y, _ in SUMIDA[1:]), 2026]):
            self.assertAlmostEqual(sum(start <= y < end for y in years)/4000, n/total, delta=.025)
        # A street has its own time, the town keeps its shares.
        years = [[year_of(f'{k}/{i}', DISTRICTS['inner'], k) for i in range(20)] for k in range(400)]
        old = [sum(y < 1971 for y in street)/20 for street in years]
        self.assertAlmostEqual(sum(old)/400, SUMIDA[0][1]/total, delta=.03)
        self.assertGreater(sum(x > .4 for x in old), 20)
        with self.assertRaises(ValueError):
            read({'ages': [[1990, 1], [1980, 1]]})

    def test_old_houses_were_renewed_more_often(self):
        def share(year):
            found = [renewed(i, year, DISTRICT) for i in range(1000)]
            self.assertTrue(all(year+12 <= y <= DISTRICT.now for y in found if y))
            return sum(y is not None for y in found)/1000
        self.assertGreater(share(1970), .6)
        self.assertLess(share(1995), .5)
        self.assertEqual(share(2020), 0.)

    def test_without_a_car_nobody_parks(self):
        house = house_on(PLACES[0], replace(DISTRICT, cars=0.))
        self.assertNotIn('parking', [u[0] for u in house.uses])

    def test_rows_share_the_year_and_the_builder(self):
        names = builders('block', 40, DISTRICTS['estate'])
        rows = [n for n in names if n]
        self.assertGreater(len(rows), 25)
        self.assertEqual(names[:20], builders('block', 60, DISTRICTS['estate'])[:20])
        self.assertEqual(builders('block', 9, DISTRICTS['villas']), [None]*9)


class Styles(unittest.TestCase):
    def test_every_period_has_a_style(self):
        for year in range(1970, 2026):
            for seed in range(4):
                style = style_of(year, seed, price=seed/4+.1)
                self.assertLessEqual(0, style.grime)
                self.assertTrue(style.walls[1].startswith('#'))

    def test_paint_cleans_the_walls_but_not_the_garden_wall(self):
        old, painted = style_of(1975, 3), style_of(1975, 3, renewed=2020)
        self.assertLess(painted.grime, old.grime)
        self.assertEqual(painted.worn, old.worn)
        self.assertEqual(painted.door, old.door)


if __name__ == '__main__':
    unittest.main()
