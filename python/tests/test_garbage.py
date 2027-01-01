# SPDX-License-Identifier: GPL-3.0-or-later
"""Garbage places of a street and the small things around a house."""
import python
from collections import Counter
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import trifles
from street.fences import GROUND
from street.garbage import BAYS, FLOOR, GUTTER, KERB, PAVEMENT, ROADSIDE, _bag, _bags, _net, has_room, kind_of, station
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
                    self.assertTrue((-.12 < inward < 1.05) if kind in BAYS else (-.85-KERB < inward < .12), (kind, seed, p))

    def test_what_stands_on_a_pavement_is_as_high_as_it(self):
        front = Wall((0., 0.), (12., 0.))
        for kind in sorted(set(ROADSIDE)):
            low, high = Parts(), Parts()
            station(low, front, 5., kind, random.Random(3))
            station(high, front, 5., kind, random.Random(3), True)
            for k, (points, _) in low.faces.items():
                for p, q in zip(points, high.faces[k][0]):
                    self.assertAlmostEqual(p[2]-GUTTER+PAVEMENT, q[2])

    def test_without_a_pavement_nothing_stands_in_the_kerb(self):
        """It lies along the boundary, ten centimetres wide and high."""
        front = Wall((0., 0.), (12., 0.))
        for kind in sorted(set(ROADSIDE)):
            for outside in (True, False):
                for seed in range(12):
                    parts = Parts()
                    station(parts, front, 5., kind, random.Random(seed), False, outside)
                    near = max(p[1] for points, _ in parts.faces.values() for p in points if p[2] < PAVEMENT)
                    self.assertLess(near, -.1, (kind, outside, seed))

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

    def test_a_bag_is_broad_at_the_bottom_and_uneven_and_closed(self):
        for seed in range(20):
            parts = Parts()
            _bag(parts, (0., 0., 0.), .2, 1., random.Random(seed))
            (points, faces), = parts.faces.values()
            far = [math.hypot(x, y) for x, y, z in points if .05 < z < .15]
            self.assertTrue(.15 < min(far) and .22 < max(far) < .3 and max(far)-min(far) > .03, (seed, min(far), max(far)))
            self.assertTrue(all(math.hypot(x, y) > .08 for x, y, z in points if z < .001), seed)
            self.assertLess(max(z for *_, z in points), .4)
            edges = Counter(frozenset(e) for f in faces for e in zip(f, f[1:]+f[:1]))
            self.assertEqual(set(edges.values()), {2}, seed)

    def test_bags_lie_on_the_floor_or_on_two_that_do(self):
        front, above = Wall((0., 0.), (12., 0.)), 0
        for seed in range(60):
            bags = _bags(Parts(), front, 5., 6.45, -.6, -.34, FLOOR, random.Random(seed))
            for p, low, size, full, _ in bags:
                if low > FLOOR:
                    above += 1
                    below = [z for q, z, s, f, _ in bags if z < low and math.dist(p, q) < .75*(s+size)]
                    self.assertGreater(len(below), 1, seed)
                    self.assertEqual(set(below), {FLOOR}, seed)
        self.assertGreater(above, 20)

    def test_no_bag_comes_through_its_net(self):
        front = Wall((0., 0.), (12., 0.))
        for seed in range(8):
            r, net = random.Random(seed), Parts()
            bags = _bags(Parts(), front, 5., 6.4, .2, .4, 0., r)
            _net(net, front, (4.8, 6.6), (.03, .9), 0., bags, r)
            own, faces = next(v for (kind, *_), v in net.faces.items() if kind == 'net')
            skin, out = [p for *_, points in bags for p in points], 0
            for f in faces:
                a, b, c, d = (own[i] for i in f)
                for p in skin:
                    if min(q[0] for q in (a, b, c, d)) < p[0] < max(q[0] for q in (a, b, c, d)) and min(q[1] for q in (a, b, c, d)) < p[1] < max(q[1] for q in (a, b, c, d)):
                        out += p[2] > max(a[2], b[2], c[2], d[2])+.003
            self.assertLess(out, .01*len(skin), seed)

    def test_a_net_lies_on_its_bags_and_on_the_ground_around_them(self):
        front = Wall((0., 0.), (12., 0.))
        for seed in range(10):
            r, parts, net = random.Random(seed), Parts(), Parts()
            bags = _bags(parts, front, 5., 6.4, .2, .4, 0., r)
            _net(net, front, (4.8, 6.6), (.03, .9), 0., bags, r)
            at = [p for (kind, *_), (points, _) in net.faces.items() if kind == 'net' for p in points]
            for (x, n), low, size, full, _ in bags:
                over = [p for p in at if math.dist(p[:2], front.point(x, n, 0)[:2]) < .5*size]
                self.assertGreater(min(p[2] for p in over), low+1.4*size*full, seed)
            # Around the heap it comes down and lies.
            self.assertLess(sorted(p[2] for p in at)[len(at)//8], .04, seed)
            self.assertGreaterEqual(min(p[2] for p in at), 0.)

    def test_the_net_over_a_full_bay_ends_on_its_floor(self):
        front, full = Wall((0., 0.), (12., 0.)), 0
        for seed in range(30):
            parts = Parts()
            station(parts, front, 5., 'walls', random.Random(seed))
            if any(kind == 'bag' for kind, *_ in parts.faces):
                full += 1
                net = [p for (kind, *_), (points, _) in parts.faces.items() if kind == 'net' for p in points]
                hem = [p for p in net if p[1] < min(q[1] for q in net)+.03]
                self.assertLess(max(p[2] for p in hem), FLOOR+.06, seed)
        self.assertGreater(full, 8)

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
                station(parts, front, 5., kind, random.Random(seed), False, False)
                self.assertLess(max(-p[1] for points, _ in parts.faces.values() for p in points), KERB+.2, (kind, seed))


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
