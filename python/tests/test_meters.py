# SPDX-License-Identifier: GPL-3.0-or-later
"""Meters and machines keep to the place the house gave them."""
import python
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import roadside
from street.appliances import bottles, cooler, heater, tank
from street.district import DISTRICTS
from street.meters import electric, gas, water
from street.parts import Parts, Wall, within
from street.plan import house_on
from tests.test_street import PLACES

WALL = Wall((0., 0.), (10., 0.))


def corners(parts, *kinds):
    """(along the wall, before it, height) of all corners."""
    return [(x, -y, z) for key, (own, faces) in parts.faces.items() if not kinds or key[0] in kinds for f in faces for x, y, z in (own[i] for i in f)]


def normal(ring):
    return [sum((p[(k+1) % 3]-q[(k+1) % 3])*(p[(k+2) % 3]+q[(k+2) % 3]) for p, q in zip(ring, ring[1:]+ring[:1])) for k in range(3)]


class Shapes(unittest.TestCase):
    def test_everything_stays_in_the_room_that_is_kept_for_it(self):
        """As wide, as deep and as high as ``equipment.py`` looks for and fills."""
        drawn = {
            'electric': (lambda p, y, r: electric(p, WALL, 5., 2.04, y, .3, r), .135, .16, 1.44, 2.06),
            'gas': (lambda p, y, r: gas(p, WALL, 5., .95, r, .3), .22, .22, 0., 1.15),
            'heater': (lambda p, y, r: heater(p, WALL, 5., y, .3, r), .26, .34, 0., 1.76),
            'bottles': (lambda p, y, r: bottles(p, WALL, 5., r, .3), .45, .46, 0., 1.71),
            'tank': (lambda p, y, r: tank(p, WALL, 5., y, .3, r), .9, .81, 0., 2.05),
            'cooler': (lambda p, y, r: cooler(p, WALL, 5., 0., r), .46, .53, 0., .7),
        }
        for name, (draw, half, deep, low, high) in drawn.items():
            for k in range(40):
                parts = Parts()
                draw(parts, 1965+1.5*k, Random(k))
                for u, n, z in corners(parts):
                    self.assertTrue(abs(u-5.) < half and -.03 < n < deep and low-.001 < z < high, (name, k, u, n, z))

    def test_a_case_is_closed_but_for_its_hole(self):
        parts, skin = Parts(), ('plastic', '#808080')
        parts.case(skin, WALL, (4., 4.2), (0., .14), (1., 1.4), .035, .018, ((4.04, 4.16), (1.1, 1.3), .018, .06))
        own, faces = parts.faces[skin]
        edges = {}
        for f in faces:
            ring = [tuple(round(x, 5) for x in own[i]) for i in f]
            for p, q in zip(ring, ring[1:]+ring[:1]):
                edges[p, q] = edges.get((p, q), 0)+1
            n, middle = normal(ring), [sum(p[k] for p in ring)/len(ring) for k in range(3)]
            inside = -middle[1] < .1401 and abs(middle[0]-4.1) < .0601 and abs(middle[2]-1.2) < .1001 and len(f) == 4
            away = sum(a*(b-c) for a, b, c in zip(n, middle, (4.1, -.07, 1.2)))
            # Outside it looks outwards, and the sides of the hole look into it.
            self.assertTrue(away < 0 if inside and abs(n[1]) < 1e-9 else away > 0, middle)
        open_ = [(p, q) for p, q in edges if (q, p) not in edges]
        self.assertTrue(open_ and all(abs(-p[1]-.08) < 1e-6 for e in open_ for p in e), open_[:3])
        self.assertEqual(max(edges.values()), 1)

    def test_the_lid_is_read_from_the_side_of_the_road_or_from_the_house(self):
        for k in range(20):
            parts = Parts()
            water(parts, WALL, 5., -.9, .12, Random(k))
            for u, n, z in corners(parts):
                self.assertTrue(abs(u-5.) < .24 and -1.06 < n < -.5 and .08 < z < .14, (k, u, n, z))


class Lots(unittest.TestCase):
    def test_nothing_lies_over_the_water_meter(self):
        lids, count = [], 0
        draw = water

        def watched(parts, w, u, n, top, r):
            lids.append(([w.point(u+x, n+y, 0)[:2] for x, y in ((-.15, -.08), (.15, -.08), (.15, .08), (-.15, .08))], top))
            return draw(parts, w, u, n, top, r)
        with mock.patch.object(roadside, 'water', watched):
            for place in PLACES:
                for k in range(3):
                    lids.clear()
                    house = house_on(replace(place, key=f'{place.key} {k}'), DISTRICTS['suburb'])
                    self.assertLess(len(lids), 2)
                    for spot, top in lids:
                        count += 1
                        for key, (own, faces) in house.parts.faces.items():
                            # A car may stand over it.
                            if key[0] in ('car', 'car glass', 'headlamp', 'tyre', 'mirror'):
                                continue
                            for f in faces:
                                ring = [own[i] for i in f]
                                if top+.02 < max(p[2] for p in ring) < top+.3:
                                    flat = [p[:2] for p in ring]
                                    self.assertFalse(any(within(flat, p) for p in spot), (house.place.key, key, spot))
                        self.assertFalse([p for p in house.props if within(spot, p[1:3])])
        self.assertGreater(count, .8*3*len(PLACES))


if __name__ == '__main__':
    unittest.main()
