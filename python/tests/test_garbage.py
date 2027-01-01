# SPDX-License-Identifier: GPL-3.0-or-later
"""Garbage places of a street and the small things around a house."""
import python
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import trifles
from street.fences import GROUND
from street.garbage import BAYS, ROADSIDE, has_room, kind_of, station
from street.parts import Parts, Wall


class Garbage(unittest.TestCase):
    def test_every_kind_stands_at_its_place(self):
        """A bay stays in its lot, the others within arm's reach of the fence; footings reach a little below the ground."""
        front = Wall((0., 0.), (12., 0.))
        for kind in (*BAYS, *sorted(set(ROADSIDE))):
            for seed in range(8):
                parts = Parts()
                station(parts, front, 5., kind, random.Random(seed))
                for p in (p for points, _ in parts.faces.values() for p in points):
                    self.assertGreaterEqual(p[2], -.051, (kind, seed))
                    self.assertLess(p[2], 2.3, (kind, seed))
                    self.assertTrue(4.2 < p[0] < 7.2, (kind, seed, p))
                    inward = p[1]-front.a[1]
                    self.assertTrue((-.12 < inward < 1.05) if kind in BAYS else (-.85 < inward < .12), (kind, seed, p))

    def test_what_stands_on_a_pavement_is_as_high_as_it(self):
        front = Wall((0., 0.), (12., 0.))
        for kind in sorted(set(ROADSIDE)):
            low, high = Parts(), Parts()
            station(low, front, 5., kind, random.Random(3))
            station(high, front, 5., kind, random.Random(3), .1)
            for k, (points, _) in low.faces.items():
                for p, q in zip(points, high.faces[k][0]):
                    self.assertAlmostEqual(p[2]+.1, q[2])

    def test_a_bay_with_a_cage_is_closed_while_the_cage_is_folded(self):
        front, seen = Wall((0., 0.), (12., 0.)), set()
        for seed in range(12):
            parts = Parts()
            station(parts, front, 5., 'cage', random.Random(seed))
            net = [p for (kind, *_), (points, _) in parts.faces.items() if kind == 'net' for p in points]
            along, inward = [p[0] for p in net], [p[1] for p in net]
            folded = max(inward)-min(inward) < .1
            seen.add(folded)
            self.assertTrue(min(along) < 5.15 and max(along) > 6.75, seed)
            if folded:
                self.assertLess(max(inward), .15, seed)
        self.assertEqual(seen, {True, False})

    def test_old_streets_and_new_ones_have_their_own_kinds(self):
        old, new = ({kind_of(year, True, True, random.Random(k)) for k in range(300)} for year in (1970, 2015))
        self.assertGreaterEqual(len(old), 5)
        self.assertGreaterEqual(len(new), 4)
        self.assertIn('cabinet', new-old)
        self.assertIn('net', old-new)
        for year in (1970, 2015):
            self.assertFalse(set(BAYS) & {kind_of(year, False, True, random.Random(k)) for k in range(300)})

    def test_nothing_is_in_the_way_on_a_narrow_road(self):
        """Nobody passes a cage in a lane: it stands in the lot, or is folded flat."""
        self.assertFalse(has_room(4., 0.))
        self.assertTrue(has_room(4., .1) and has_room(6., 0.))
        front = Wall((0., 0.), (12., 0.))
        for year in (1970, 2015):
            self.assertLessEqual({kind_of(year, True, False, random.Random(k)) for k in range(300)}, set(BAYS))
        for kind in sorted(set(ROADSIDE)):
            for seed in range(12):
                parts = Parts()
                station(parts, front, 5., kind, random.Random(seed), 0., False)
                self.assertLess(max(-p[1] for points, _ in parts.faces.values() for p in points), .2, (kind, seed))


class Trifles(unittest.TestCase):
    def test_each_keeps_to_the_room_it_asked_for(self):
        wall = Wall((0., 0.), (6., 0.))
        for *_, long, out, high, _, draw in trifles.THINGS:
            for seed in range(12):
                parts = Parts()
                draw(parts, wall, 2., GROUND, None, random.Random(seed))
                self.assertTrue(parts.faces)
                for p in (p for points, _ in parts.faces.values() for p in points):
                    away = (p[0]-wall.a[0])*wall.n[0]+(p[1]-wall.a[1])*wall.n[1]
                    self.assertTrue(1.92 < p[0] < 2.08+long, (draw.__name__, seed, p))
                    self.assertTrue(-1e-6 < away < out+.06, (draw.__name__, seed, away))
                    self.assertTrue(GROUND-.02 < p[2] < GROUND+high+.05, (draw.__name__, seed, p))


if __name__ == '__main__':
    unittest.main()
