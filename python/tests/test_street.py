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
from street.plan import NORTH, house_on, place_of
from street.rooms import plan_rooms
from street.styles import style_of

SUN = -NORTH[0], -NORTH[1]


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
        for ground in (True, False):
            rooms = plan_rooms(outline, ground, SUN, (0, -1), chance('test', ground))
            shapes = [Polygon(r.outline) for r in rooms]
            self.assertAlmostEqual(sum(s.area for s in shapes), Polygon(outline).area, places=6)
            for i, s in enumerate(shapes):
                self.assertLess(sum(s.intersection(o).area for o in shapes[:i]), 1e-6)
            for room in rooms:
                if room.kind in ('living', 'bedroom', 'entrance'):
                    self.assertTrue(room.walls, room.kind)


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
                cls.houses.append(house_on(place, 1978, 2025))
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
        again = house_on(self.places[0], 1978, 2025)
        self.assertEqual(again.parts.faces, self.houses[0].parts.faces)

    def test_a_small_edit_keeps_house_and_style(self):
        for place, house in zip(self.places[:3], self.houses):
            moved = [(x+.06*math.cos(i), y+.06*math.sin(i)) for i, (x, y) in enumerate(place.points)]
            new = house_on(replace(place, points=moved), 1978, 2025, house.plan)
            self.assertEqual((new.year, new.roof), (house.year, house.roof))
            self.assertEqual({k for k in new.parts.faces if k[0] in ('mortar', 'siding')},
                             {k for k in house.parts.faces if k[0] in ('mortar', 'siding')})
            a, b = Polygon(new.storeys[0]), Polygon(house.storeys[0])
            self.assertGreater(a.intersection(b).area/a.union(b).area, .85)


class Styles(unittest.TestCase):
    def test_every_period_has_a_style(self):
        for year in range(1970, 2026):
            for seed in range(4):
                style = style_of(year, seed)
                self.assertLessEqual(0, style.grime)
                self.assertTrue(style.walls[1].startswith('#'))


if __name__ == '__main__':
    unittest.main()
