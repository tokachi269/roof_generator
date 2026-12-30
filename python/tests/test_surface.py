# SPDX-License-Identifier: GPL-3.0-or-later
"""Closed things look outwards, corners meet, and patterns begin where their wall does."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from street.fences import blocks
from street.parts import Parts, Wall, mitred
from street.surface import Faces, laid, rises, sizes


def volume(parts, material):
    """Six times the enclosed volume: positive where the faces look outwards."""
    points, faces = parts.faces[material]
    return sum(float(np.dot(points[f[0]], np.cross(points[f[k]], points[f[k+1]]))) for f in faces for k in range(1, len(f)-1))


class Shapes(unittest.TestCase):
    wall = Wall((3., 1.), (7., 4.))

    def test_boxes_prisms_and_slabs_look_outwards(self):
        parts, w = Parts(), self.wall
        parts.box('box', w, (1., .5), (-.2, .1), (2., 1.))
        self.assertAlmostEqual(volume(parts, 'box')/6, .5*.3*1., places=6)
        for turn in (1, -1):
            parts.prism(('prism', turn), [w.point(*p) for p in ((0, 0, 0), (1, 0, 0), (0, 0, 1))][::turn], (w.n[0], w.n[1], 0.))
            self.assertAlmostEqual(volume(parts, ('prism', turn))/6, .5, places=6)
        parts.slab('slab', [[w.point(u, n, 1.) for u in (0, 1, 2)] for n in (0, 1)], (0, 0, -.1))
        self.assertAlmostEqual(volume(parts, 'slab')/6, .2, places=6)

    def test_the_reveal_of_an_opening_looks_into_it(self):
        parts, w = Parts(), self.wall
        parts.wall('wall', w, (0., 3.), [((1., 2.), (1., 2.))])
        middle, seen = w.point(1.5, -.045, 1.5), 0
        points, faces = parts.faces['wall']
        for f in faces:
            ring = [np.array(points[i]) for i in f]
            n = np.cross(ring[1]-ring[0], ring[2]-ring[0])
            if abs(n @ (*w.n, 0.)) < 1e-6*np.linalg.norm(n):
                seen += 1
                self.assertGreater(n @ (np.array(middle)-ring[0]), 0.)
        self.assertEqual(seen, 4)

    def test_walls_that_join_leave_no_gap_at_the_corner(self):
        ring = [(0., 0.), (6., 0.), (7., 5.), (0., 5.)]
        walls = mitred(ring, [True]*4, [True]*4)
        for w, v in zip(walls, walls[1:]+walls[:1]):
            parts = Parts()
            parts.box('w', w, (0., w.length), (-.2, -.05), (0., 1.))
            parts.box('v', v, (0., v.length), (-.2, -.05), (0., 1.))
            first, second = ({tuple(round(x, 5) for x in p) for p in parts.faces[k][0]} for k in 'wv')
            self.assertEqual(len(first & second), 4)

    def test_rust_begins_at_the_lower_edge_of_a_sheet_and_not_at_each_of_its_folds(self):
        from street.windows import _ribbed
        parts = Parts()
        _ribbed(parts, self.wall, 'tin', 0., 1.8, 1., 3., .05)
        parts.box('tin', self.wall, (3., 3.5), (0., .1), (2., 2.5))
        faces = Faces(*parts.faces['tin'])
        up, high = rises(faces), faces.at[:, 2]
        folded = (faces.at[:, 0]-3.) < 2.
        self.assertGreater(up[folded & (high > 2.)].min(), .9)
        self.assertLess(up[~folded & (high < 2.01) & (up < 9.)].max(), .01)

    def test_a_pattern_begins_where_its_wall_does(self):
        parts, w = Parts(), self.wall
        parts.box('tiles', w, (.3, 1.2), (0., .6), (0., .2))
        places = laid(parts, 'tiles')
        points, faces = parts.faces['tiles']
        for (u, v), p in zip(places, (points[i] for f in faces for i in f)):
            along = (p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1]
            out = (p[0]-w.a[0])*w.n[0]+(p[1]-w.a[1])*w.n[1]
            self.assertTrue(any(abs(abs(u)-abs(x)) < 1e-6 or abs(u-x) < 1e-6 for x in (along, out, p[2])), (u, p))

    def test_holes_of_blocks_keep_to_the_joints(self):
        parts, w = Parts(), Wall((0., 0.), (6., 0.))
        blocks(parts, ('block', '#a3a199', .5), w, 0., 6., -.075, 6, 'rings')
        points, faces = parts.faces['block', '#a3a199', .5]
        # The sides of the holes run through the wall, away from its ends and its top.
        holes = [f for f in faces if max(points[i][1] for i in f)-min(points[i][1] for i in f) > .05 and .1 < points[f[0]][0] < 5.9
                 and max(points[i][0] for i in f)-min(points[i][0] for i in f) < .39]
        self.assertTrue(holes)
        for f in holes:
            # Each hole belongs to one block: 40 cm by 20 cm, the first course from 7 cm.
            for axis, size, first in ((0, .4, 0.), (2, .2, .07)):
                low, high = min(points[i][axis] for i in f), max(points[i][axis] for i in f)
                k = int((low-first)/size+1e-6)
                self.assertLessEqual(high, first+(k+1)*size+1e-6)

    def test_things_know_how_wide_they_are(self):
        parts, w = Parts(), Wall((0., 0.), (6., 0.))
        parts.box('bar', w, (0., 4.), (0., .02), (0., .02))
        parts.wall('wall', w, (0., 3.))
        found = sizes(parts)
        self.assertLess(max(found['bar']), .05)
        self.assertGreater(min(found['wall']), .5)


if __name__ == '__main__':
    unittest.main()
