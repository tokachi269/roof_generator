# SPDX-License-Identifier: GPL-3.0-or-later
"""Fences and gates at the road: varied, inside their stretch and open where one walks."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import chance
from street.fences import GROUND, Front, fence, front_of, gate, lean, leaning, planks
from street.parts import Parts, Wall
from street.styles import style_of


class Fronts(unittest.TestCase):
    def fronts(self, first, last, count):
        for i in range(count):
            key, year = f'front/{i}', first+i % (last-first)
            style = style_of(year, key, key, .5)
            yield key, style, front_of(year, style, chance(key, 'front'))

    def test_every_period_closes_its_lots_in_several_ways(self):
        for first, last in ((1955, 1971), (1971, 1988), (1988, 2001), (2001, 2026)):
            fronts = [f for *_, f in self.fronts(first, last, 200)]
            self.assertGreaterEqual(len({(f.base, f.top) for f in fronts}), 6, first)
            self.assertGreaterEqual(len({f.gate for f in fronts}), 4, first)

    def test_a_fence_fills_its_stretch_only(self):
        w = Wall((0., 0.), (8., 0.))
        for key, style, front in self.fronts(1955, 2026, 250):
            parts = Parts()
            fence(parts, w, 1., 6., front, style.worn, -.075, chance(key, 'posts'))
            points = [p for corners, _ in parts.faces.values() for p in corners]
            along, off = [p[0] for p in points], [p[1]*w.n[1] for p in points]
            self.assertTrue(.93 < min(along) < 1.05 and 5.95 < max(along) < 6.07, (key, front, min(along), max(along)))
            self.assertTrue(-.24 < min(off) and max(off) < .03, (key, front, min(off), max(off)))

    def test_the_post_stands_beside_the_way_where_the_fence_stops(self):
        w = Wall((0., 0.), (10., 0.))
        for key, style, front in self.fronts(1955, 2026, 250):
            for room in ([3., 0.], [0., 3.], [2., 2.]):
                parts = Parts()
                taken = gate(parts, w, 4., 5.3, front, style.worn, chance(key, 'gate'), room)
                along = [p[0] for corners, _ in parts.faces.values() for p in corners]
                self.assertTrue(4.-room[0]-.05 < min(along) and max(along) < 5.3+room[1]+.05, (key, front, room))
                if front.post in ('pole', 'sleeve'):
                    self.assertTrue(taken[0] > .3 or taken[1] > .3, (key, front))
                    self.assertTrue(all(t <= r for t, r in zip(taken, room)), (key, front, room))

    def test_nobody_slips_through_beside_a_closed_gate(self):
        w, a, b = Wall((0., 0.), (10., 0.)), 4., 5.3
        for key, style, front in self.fronts(1955, 2026, 250):
            for room in ([3., 0.], [0., 3.], [2., 2.], [.4, 0.], [0., 0.]) if front.gate else ():
                parts = Parts()
                taken = gate(parts, w, a, b, front, style.worn, chance(key, 'gate'), room)
                for start, end in ((a-room[0], a-taken[0]), (b+taken[1], b+room[1])):
                    fence(parts, w, start, end, front, style.worn, -.075, chance(key, 'posts'))
                spans = []
                for corners, faces in parts.faces.values():
                    for face in faces:
                        low, high = (f(corners[i][2] for i in face) for f in (min, max))
                        if low < .95 and high > .4:
                            spans.append([f(corners[i][0] for i in face) for f in (min, max)])
                at = a-room[0]
                for start, end in sorted(spans):
                    self.assertLess(start-at, .14, (key, front, room, at))
                    at = max(at, end)
                self.assertGreater(at, b+room[1]-.14, (key, front, room))
                self.assertTrue(a-room[0]-.05 < min(s for s, _ in spans) and at < b+room[1]+.05, (key, front, room))


class Leaning(unittest.TestCase):
    """Years move posts and panels a little, and nothing comes apart by it."""
    def built(self, make, worn, key):
        w, parts = Wall((0., 0.), (9., 0.)), Parts()
        make(parts, w, worn, chance(key, 'posts'))
        return [p for points, _ in parts.faces.values() for p in points]

    def test_old_fences_lean_more_than_new_ones_and_all_by_less_than_a_degree(self):
        mesh = Front('', 0., '', 'mesh', '#444444', 1.5, '', '', False, '')
        for make in (lambda p, w, worn, r: fence(p, w, 0., 9., mesh, worn, -.075, r), planks):
            far = {}
            for worn in (0., 1.):
                for i in range(40):
                    flat, real = self.built(make, 0., i), self.built(make, worn, i)
                    self.assertEqual(real, self.built(make, worn, i))
                    far[worn] = max(far.get(worn, 0.), max(math.dist(p, q) for p, q in zip(flat, real)))
            # Seven millimetres a metre are .4 of a degree.
            self.assertLess(far[0.], .002)
            self.assertTrue(.004 < far[1.] < .025, far)
        self.assertLess(max(math.hypot(*lean(1., chance(i, 'corner'))) for i in range(500)), math.tan(math.radians(.6)))

    def test_what_meets_at_a_corner_leans_together(self):
        a, b, c = (0., 0.), (6., 0.), (6., 5.)
        first, second = leaning(Wall(a, b), (.01, .002), (-.004, .009)), leaning(Wall(b, c), (-.004, .009), (0., 0.))
        for p, q in zip(first((6., 0., 1.4)), second((6., 0., 1.4))):
            self.assertAlmostEqual(p, q)
        self.assertEqual(first((3., 0., GROUND)), (3., 0., GROUND))


if __name__ == '__main__':
    unittest.main()
