# SPDX-License-Identifier: GPL-3.0-or-later
"""Plants keep their look when most of their leaves are left out, and stand as wide as they say."""
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from street.openland import CROPS, PLOT, vegetables
from street.parts import Parts, Wall
from street.planting import SHAPES, WIDE
from street.plants import KINDS, outline, plant


class Plants(unittest.TestCase):
    def test_every_kind_says_how_wide_it_grows(self):
        self.assertEqual(set(KINDS), set(WIDE))
        for kind in KINDS:
            wide = sum(plant(f'{kind} {k}').width for k in range(SHAPES))/SHAPES
            if kind not in ('dandelion', 'plantain', 'agave', 'yucca'):     # these are measured to the tips of their leaves
                self.assertAlmostEqual(wide/WIDE[kind], 1., delta=.12, msg=kind)

    def test_a_tenth_of_the_leaves_shows_the_whole_plant(self):
        for kind in KINDS:
            for leaves in plant(f'{kind} 0').leaves:
                n = len(leaves.at)
                if n < 1000:
                    continue
                few = leaves.at[:n//10]
                for q in (.05, .5, .95):
                    off = np.abs(np.quantile(few, q, axis=0)-np.quantile(leaves.at, q, axis=0))
                    self.assertLess(off.max(), .12*max(np.ptp(leaves.at, axis=0)), kind)
                self.assertLess(np.abs(few.mean(0)-leaves.at.mean(0)).max(), .06*max(np.ptp(leaves.at, axis=0)), kind)

    def test_fewer_leaves_cover_as_much(self):
        def cover(sides):
            return sum(np.linalg.norm(np.cross(s[:, 1]-s[:, 0], s[:, 2]-s[:, 0]), axis=1).sum() for s in sides)
        leaves = plant('camellia 0').leaves[0]
        self.assertAlmostEqual(cover(outline(leaves, .1))/cover(outline(leaves)), 1., delta=.1)

    def test_shoots_come_at_the_outside_that_gets_light(self):
        leaves = plant('red hedge 0').leaves[0]
        red = leaves.color[:, 0] > 1.25*leaves.color[:, 1]
        top = leaves.at[:, 2] > 1.3
        self.assertGreater(red[top].mean(), 3*red[~top].mean())
        self.assertLess(red.mean(), .3)

    def test_a_plant_is_the_same_each_time(self):
        from street import plants
        first = plant('maple 1').leaves[0].at.copy()
        plants._grown.pop('maple 1')
        self.assertTrue(np.array_equal(first, plant('maple 1').leaves[0].at))

    def test_unknown_plants_are_refused(self):
        for name in ('shrub', 'azalea', 'oak x'):
            with self.assertRaises(KeyError):
                plant(name)


class Vegetables(unittest.TestCase):
    def test_a_plot_is_a_few_short_ridges_with_crops_inside_it(self):
        fence, kinds = Wall((10., 0.), (0., 0.)), set()
        for seed in range(30):
            r = random.Random(seed)
            wide, deep = (r.uniform(*size) for size in PLOT)
            parts, props = Parts(), []
            vegetables(parts, props, fence, 2., wide, deep, r)
            points = [fence_side(fence, p) for own, _ in parts.faces.values() for p in own]
            self.assertTrue(all(1.85 < u < 2.15+wide and .1 < n < .5+deep for u, n in points), seed)
            self.assertTrue(all(2. < u < 2.+wide and .3 < n < .3+deep for u, n in (fence_side(fence, p[1:3]) for p in props)), seed)
            self.assertLess(max(p[2] for own, _ in parts.faces.values() for p in own), 1.9)
            kinds |= {name.split()[0] for name, *_ in props}
        self.assertEqual(kinds, {name for name, *_ in CROPS if name})


def fence_side(w, p):
    """Along a boundary and how far into the lot."""
    return (p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1], -(p[0]-w.a[0])*w.n[0]-(p[1]-w.a[1])*w.n[1]


if __name__ == '__main__':
    unittest.main()
