# SPDX-License-Identifier: GPL-3.0-or-later
"""Poles along the streets and the drops from their lines to the houses."""
import python
import json
import math
import sys
from types import SimpleNamespace
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street.drops import OVER_ROAD, OWN_POLE, Pole, _distance, attachments, connect, poles, stands
from street.parts import Wall
from street.poles import LONGEST, SHORTEST, routes

FIXTURES = Path(__file__).parent/'fixtures'


def roads(name):
    return json.loads((FIXTURES/f'{name}.json').read_text(encoding='utf-8'))


class Poles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roads = roads('roads')
        cls.openings = [(e['segment'], e['side'], a, a+3., 'car') for e in cls.roads['edges']
                        for a in range(4, int(e['along'][-1])-4, 9)]
        cls.routes = routes(cls.roads, cls.openings, 1)

    def test_poles_stand_clear_of_driveways(self):
        stands = [s for r in self.routes for s in r['stands']]
        self.assertGreater(len(stands), 30)
        for road, side, at in stands:
            self.assertFalse(any((road, side) == o[:2] and o[2] < at < o[3] for o in self.openings))

    def test_every_street_has_lines_of_ordinary_spans(self):
        served = {i for r in self.routes for i in r['roads']}
        self.assertEqual(served, {s['id'] for s in self.roads['segments']})
        for r in self.routes:
            for a, b in zip(r['points'], r['points'][1:]):
                self.assertTrue(SHORTEST-5. < math.dist(a, b) < LONGEST+5.)

    def test_the_lines_are_one_net(self):
        groups = []
        for r in self.routes:
            here = set(map(tuple, r['points']))
            touching = [g for g in groups if g & here]
            groups = [g for g in groups if not g & here]+[here.union(*touching)]
        self.assertEqual(len(groups), 1)

    def test_poles_stay_when_the_roads_move_a_little(self):
        again = routes(roads('roads_moved'), self.openings, 1, self.routes)
        old = [s for r in self.routes for s in r['stands']]
        new = [s for r in again for s in r['stands']]
        same = [s for s in new if any(s[:2] == o[:2] and abs(s[2]-o[2]) < 1.01 for o in old)]
        self.assertGreater(len(same), .9*len(old))


def home(key, x, y, street=1, size=8.):
    """A square house on a lot with its street to the south."""
    ring = (x, y), (x+size, y), (x+size, y+size), (x, y+size)
    place = SimpleNamespace(key=key, street=street, points=[(x-1, y-3), (x+size+1, y-3), (x+size+1, y+size+1), (x-1, y+size+1)])
    return SimpleNamespace(place=place, storeys=(ring, ring), attachments=attachments(ring, 5.65), meter=(x+2., y-.03, 5.65), stands=[], year=1970)


def pole(x, y, street=1):
    return Pole((x, y, 0.), frozenset([street]), ((x, y+.2, 8.8),), ((x+1., y+.2, 6.3),))


class Drops(unittest.TestCase):
    def test_a_corner_takes_lines_from_three_quarters_of_a_turn(self):
        spots = attachments(((0, 0), (8, 0), (8, 5), (4, 5), (4, 9), (0, 9)), 5.)
        corners = [s for s in spots if s.arc > 4.]
        self.assertEqual(len(corners), 5)        # none at the inner corner
        self.assertAlmostEqual(corners[0].heading, -.75*math.pi)
        self.assertTrue(all(abs(s.arc-math.pi) < 1e-9 for s in spots if s not in corners))

    def test_a_drop_never_passes_a_house(self):
        houses = [home(f'{i}', 10.*i, 5.*(i % 2)) for i in range(6)]
        drops, refused = connect(houses, [pole(2, -6), pole(31, -6), pole(58, -6)])
        self.assertEqual((len(drops), refused), (6, []))
        for house in houses:
            for line in drops[house.place.key]['lines']:
                a, b = line[0][:2], line[-1][:2]
                self.assertGreater(min(_distance(a, b, h.storeys[-1]) for h in houses if h is not house), .39)
                self.assertGreater(_distance(a, b, house.storeys[-1]), .03)

    def test_the_street_at_the_door_comes_first(self):
        house = home('a', 0, 0, street=1)
        near, far = pole(4, 12, street=2), pole(20, -6, street=1)
        self.assertEqual(connect([house], [near, far])[0]['a']['pole'], list(far.point))
        self.assertEqual(connect([house], [near])[0]['a']['pole'], list(near.point))

    def test_without_a_line_in_reach_the_house_is_named(self):
        drops, refused = connect([home('a', 0, 0)], [pole(80, 0)])
        self.assertEqual(drops, {})
        self.assertIn('lot a', refused[0])

    def test_a_low_line_over_the_road_is_refused(self):
        house = home('a', 0, 0)
        house.attachments = attachments(house.storeys[-1], 2.8)
        low = Pole((4., -12., 0.), frozenset([1]), ((4., -12., OVER_ROAD-.5),), ())
        self.assertEqual(connect([house], [low])[0], {})

    def test_a_house_no_line_reaches_has_a_pole_on_its_lot(self):
        low = home('low', 0, 0)
        low.storeys, low.attachments = low.storeys[:1], attachments(low.storeys[0], 2.8)
        low.stands = stands(Wall(*low.place.points[:2]), [('parking', 0., 3., 5.), ('garden', 3., 10., 3.)], low.storeys, [])
        street = pole(4., -12.)
        drop = connect([low], [street])[0]['low']
        end = drop['lines'][0][-1]
        self.assertAlmostEqual(end[2], OWN_POLE)
        self.assertTrue(-1 < end[0] < 9 and -3 < end[1] < 0, 'on the lot, before the house')
        self.assertGreater(end[0], 2.1, 'not in the driveway')
        self.assertGreater(_distance(end[:2], (end[0]+.01, end[1]), low.storeys[0]), .8, 'before the eaves')
        self.assertTrue(all(z >= OVER_ROAD for x, y, z in drop['lines'][0] if y < -3))
        self.assertNotIn('attachment', drop)
        # It stays where it is, and a house within reach has none.
        self.assertEqual(connect([low], [street], {'low': drop})[0]['low'], drop)
        high = home('high', 0, 0)
        high.stands = low.stands
        self.assertNotIn('own', connect([high], [street])[0]['high'])

    def test_a_drop_stays_at_its_pole_until_another_is_clearly_nearer(self):
        house = home('a', 0, 0)
        left, right = pole(-4, -6), pole(12.5, -6)
        first = connect([house], [left, right])[0]
        used, other = (left, right) if first['a']['pole'][0] < 0 else (right, left)
        nearer = pole(other.point[0]*.9, -6)
        kept = connect([house], [used, nearer], first)[0]
        self.assertEqual(kept['a']['pole'], first['a']['pole'])

    def test_line_ends_belong_to_the_pole_beside_them(self):
        wires = {'version': 1, 'cables': [
            {'kind': 102, 'points': [[0, .2, 8.8], [15, .2, 8.4], [29.9, .2, 8.8]]},
            {'kind': 101, 'points': [[0, .5, 11.], [30, .5, 11.]]}]}
        found = poles([{'roads': [7], 'points': [[0, 0, 0], [30, 0, 0]]}], wires)
        self.assertEqual([(p.point, p.streets, len(p.power)) for p in found],
                         [((0, 0, 0), frozenset([7]), 1), ((30, 0, 0), frozenset([7]), 1)])
        with self.assertRaises(ValueError):
            poles([], {**wires, 'version': 2})


if __name__ == '__main__':
    unittest.main()
