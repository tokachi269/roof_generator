# SPDX-License-Identifier: GPL-3.0-or-later
"""What lies on the roofs and hangs on the walls keeps to what carries it."""
import python
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street.drops import attachments
from street.parts import Parts, Wall
from street.roofing import JAPANESE, SPANISH, Slope, _cover, _seams, _slabs, _tiles

SLOPES = {
    'rectangle': [(0, 0, 3), (8, 0, 3), (8, 4, 5), (0, 4, 5)],
    'triangle': [(0, 0, 3), (8, 0, 3), (4, 4, 5)],
    'turned': [(0, 0, 3), (6, 3, 3), (4.5, 6, 4.2), (.5, 4, 4.2)],
    'stepped': [(0, 0, 3), (5, 0, 3), (5, 1, 3.5), (8, 1, 3.5), (8, 4, 5), (0, 4, 5)],
}


def plan_area(ring):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(ring, ring[1:]+ring[:1])))/2


class Courses(unittest.TestCase):
    def cover(self, draw, *more):
        for name, ring in SLOPES.items():
            parts, slope = Parts(), Slope(ring)
            draw(parts, slope, *more, ('skin', ''))
            points, faces = parts.faces['skin', '']
            yield name, slope, points, [[points[i] for i in f] for f in faces]

    def test_what_ends_a_slope_is_named_apart_from_its_courses(self):
        """From afar one face takes the place of the courses; ridge and verge stay as they are."""
        style = SimpleNamespace(roof=('tile', '#56595c'), grime=.2, trim='#ffffff', year=1985, walls=('mortar', '#ffffff'))
        parts = Parts()
        slopes = [Slope([(0, 0, 3), (8, 0, 3), (8, 3, 4.5), (0, 3, 4.5)]), Slope([(0, 3, 4.5), (8, 3, 4.5), (8, 6, 3), (0, 6, 3)])]
        _cover(parts, slopes, style)
        courses, edges = (max(z for *_, z in parts.faces[('kawara', '#56595c', .2, *more)][0]) for more in ((), ('edge',)))
        self.assertLess(courses, 4.6)
        self.assertGreater(edges, 4.65)

    def test_courses_cover_the_slope_and_stay_on_it(self):
        def dot(a, b):
            return sum(x*y for x, y in zip(a, b))
        # The joints between slabs take one part in a hundred.
        for draw, more, open_share in ((_tiles, (JAPANESE,), 0.), (_tiles, (SPANISH,), 0.), (_slabs, (), .011)):
            for name, slope, points, faces in self.cover(draw, *more):
                lying = sum(plan_area([(dot(p, slope.along), dot(p, slope.up)) for p in f]) for f in faces)
                self.assertAlmostEqual(lying/plan_area(slope.flat), 1.-open_share, delta=.004, msg=name)
                self.assertTrue(all(-.02 < dot(p, slope.n)-slope.off < .13 for p in points), name)

    def test_seams_run_up_the_slope(self):
        for _, slope, points, faces in self.cover(_seams):
            self.assertGreater(len(faces), 8)
            self.assertTrue(all(-.001 < sum(x*y for x, y in zip(p, slope.n))-slope.off < .04 for p in points))


class Entries(unittest.TestCase):
    def test_lines_arrive_beside_windows(self):
        ring = (0, 0), (8, 0), (8, 6), (0, 6)
        south = Wall((0, 0), (8, 0))
        spots = attachments(ring, 5.65, [(south, 2.8, 5.4)])
        on = [s for s in spots if abs(s.arc-math.pi) < 1e-9 and s.point[1] < 0]
        self.assertEqual(len(on), 1)
        self.assertFalse(2.7 < on[0].point[0] < 5.5)
        self.assertGreater(on[0].point[0], 2.)
        # Without room for a line between windows only the corners are left.
        full = attachments(ring, 5.65, [(south, .1, 3.9), (south, 4., 7.9)])
        self.assertFalse([s for s in full if abs(s.arc-math.pi) < 1e-9 and s.point[1] < 0])


if __name__ == '__main__':
    unittest.main()
