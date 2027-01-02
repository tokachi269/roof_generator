# SPDX-License-Identifier: GPL-3.0-or-later
"""What a lot keeps when it is drawn with fewer faces for a distance."""
import python
import copy
import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street.coarse import COURSES, coarse
from street.district import DISTRICTS
from street.parts import Parts, Wall
from street.plan import house_on
from street.roofing import BEHIND
from tests.test_street import PLACES

LEVELS = .06, .1, .3
METAL = 'metal', '#808080'


def points(parts, *kinds):
    found = [p for key, (own, faces) in parts.faces.items() if not kinds or key[0] in kinds for f in faces for p in (own[j] for j in f)]
    return np.array(found, float).reshape(-1, 3)


def area(ring):
    p = np.array(ring)
    return np.linalg.norm(np.cross(p, np.roll(p, -1, 0)).sum(0))/2


def triangles(parts):
    return sum(len(f)-2 for _, faces in parts.faces.values() for f in faces)


def width_from(parts, side):
    """How wide the faces look from ``side``, where they cover anything."""
    across = np.cross(side, (0., 0., 1.))
    seen = [[np.dot(own[j], across) for j in f] for own, faces in parts.faces.values() for f in faces]
    return max((max(f)-min(f) for f in seen), default=0.)


class Thin(unittest.TestCase):
    """Things are not left out because they are thin."""
    def test_a_pipe_stays_as_long_and_as_wide_from_every_side(self):
        for off in LEVELS:
            parts = Parts()
            parts.tube(METAL, [(0., 0., 0.), (0., 0., 2.), (0., 0., 5.)], .03)
            far = coarse(parts, off)
            self.assertAlmostEqual(np.ptp(points(far)[:, 2]), 5., 6)
            for turn in range(8):
                side = math.cos(turn*math.pi/8), math.sin(turn*math.pi/8), 0.
                self.assertGreater(width_from(far, side), .04, (off, turn))
                self.assertLess(width_from(far, side), .065, (off, turn))
            self.assertLess(triangles(far), triangles(parts)/4)

    def test_a_gutter_and_a_frame_keep_their_place(self):
        wall = Wall((0., 0.), (6., 0.))
        for box in (((0., 6.), (.1, .2), (5., 5.1)), ((1., 1.04), (0., .03), (1., 3.)), ((1., 3.), (0., .05), (1., 1.03))):
            for off in LEVELS:
                parts = Parts()
                parts.box(METAL, wall, *box)
                a, b = points(parts), points(coarse(parts, off))
                self.assertLessEqual(np.abs(a.min(0)-b.min(0)).max(), off, (box, off))
                self.assertLessEqual(np.abs(a.max(0)-b.max(0)).max(), off, (box, off))

    def test_rails_and_posts_are_as_thick_from_the_street_and_from_above(self):
        """However flat they are, and whichever side they turn outwards."""
        wall = Wall((0., 0.), (6., 0.))
        for deep, high in ((.06, .03), (.03, .06), (.04, .04), (.09, .03)):
            for off in LEVELS[:2]:
                parts = Parts()
                parts.box(METAL, wall, (0., 6.), (0., deep), (1., 1.+high))
                parts.box(METAL, wall, (0., 6.), (-9., -8.99), (1., 1.01))
                own, faces = coarse(parts, off).faces[METAL]
                rail = [own[j] for f in faces for j in f if abs(own[j][1]) < 1.]
                self.assertAlmostEqual(np.ptp(rail, 0)[2], high, delta=.005, msg=(deep, high, off))
                if high < deep:
                    self.assertAlmostEqual(np.ptp(rail, 0)[1], deep, delta=.005, msg=(deep, high, off))
        for wide, deep in ((.03, .06), (.03, .03), (.06, .03)):
            parts = Parts()
            for u in (.1, 3., 5.9):
                parts.box(METAL, wall, (u, u+wide), (0., deep), (0., 1.))
            parts.box(METAL, wall, (0., 6.), (-9., -8.95), (0., 1.))
            own, faces = coarse(parts, .1).faces[METAL]
            for u in (.1, 3., 5.9):
                post = [np.ptp([own[j][0] for j in f]) for f in faces if abs(own[f[0]][0]-u) < .2 and abs(own[f[0]][1]) < 1.]
                self.assertAlmostEqual(max(post), wide, delta=.005, msg=(wide, deep, u))

    def test_sides_look_away_from_the_bar(self):
        """Rain and dust go by the way a face looks."""
        wall = Wall((0., 0.), (6., 0.))
        for box in (((1., 1.04), (0., .09), (0., 2.)), ((1., 1.03), (0., .03), (0., 2.)), ((0., 6.), (0., .06), (1., 1.03)), ((0., 6.), (.1, .7), (2., 2.05))):
            parts = Parts()
            parts.box(METAL, wall, *box)
            parts.box(METAL, wall, (0., 6.), (-9., -8.95), (0., 1.))
            middle = np.array(wall.point(sum(box[0])/2, sum(box[1])/2, sum(box[2])/2))
            own, faces = coarse(parts, .1).faces[METAL]
            for f in faces:
                p = np.array([own[j] for j in f])
                if abs(p[:, 1]).max() < 1.:
                    self.assertGreater(np.cross(p[1]-p[0], p[2]-p[1]) @ (p.mean(0)-middle), 0., box)

    def test_a_railing_keeps_its_length_and_how_much_it_covers(self):
        """Also where it goes away from the middle of the lot."""
        wall = Wall((0., 0.), (6., 0.))
        parts = Parts()
        for k in range(51):
            parts.box(METAL, wall, (.1*k, .1*k+.02), (0., .02), (0., 1.))
        for off in LEVELS:
            far = coarse(parts, off)
            own, faces = far.faces[METAL]
            self.assertAlmostEqual(np.ptp(points(far)[:, 0]), 5.02, delta=off*1.5)
            covered = sum(np.ptp([own[j][0] for j in f]) for f in faces)
            self.assertAlmostEqual(covered, 51*.02, delta=.12)

    def test_boards_side_by_side_leave_no_gaps(self):
        wall = Wall((0., 0.), (2., 0.))
        parts = Parts()
        for k in range(5):
            parts.box(METAL, wall, (0., 2.), (0., .04), (.3*k+.004, .3*k+.296))
        for off in (.08, .3):
            own, faces = coarse(parts, off).faces[METAL]
            upright = [f for f in faces if np.ptp([own[j][2] for j in f]) > .1]
            self.assertEqual(len(upright), 1)
            self.assertGreater(np.ptp([own[j][2] for j in upright[0]]), 1.48)

    def test_panels_one_after_the_other_all_stay(self):
        """Nor do they count as side by side where one stands a little amiss."""
        parts = Parts()
        for k in range(5):
            parts.box(METAL, Wall((0., .002*k), (10., .002*k)), (2.*k, 2.*k+1.96), (0., .006), (.5, 1.2))
        for off in LEVELS:
            own, faces = coarse(parts, off).faces[METAL]
            self.assertAlmostEqual(sum(np.ptp([own[j][0] for j in f]) for f in faces if np.ptp([own[j][2] for j in f]) > .6), 5*1.96, delta=.3)

    def test_an_open_case_stays_open(self):
        """What is in it is seen from afar, and a closed one stays closed."""
        wall = Wall((0., 0.), (6., 0.))
        ahead = np.array(wall.point(2., 1., 1.)) - wall.point(2., 0., 1.)
        for hole in (None, ((1.7, 2.3), (.7, 1.3), .29, .05)):
            parts = Parts()
            parts.case(METAL, wall, (1.5, 2.5), (0., .3), (.5, 1.5), hole=hole, steps=7)
            parts.box(('concrete', '#808080'), wall, (0., 6.), (-9., -8.95), (0., 1.))
            for off in LEVELS:
                own, faces = coarse(parts, off).faces[METAL]
                before = 0
                for f in faces:
                    p = np.array([own[j] for j in f])
                    n = np.cross(p-p[0], np.roll(p, -1, 0)-p[0]).sum(0)
                    if n @ ahead > .5*np.linalg.norm(n):
                        q = np.stack((p[:, 0]-wall.point(2., 0., 1.)[0], p[:, 2]-1.), 1)
                        after = np.roll(q, -1, 0)
                        turn = q[:, 0]*after[:, 1]-q[:, 1]*after[:, 0]
                        before += bool((turn > 0).all() or (turn < 0).all())
                self.assertEqual(before, hole is None, (hole, off))
                if hole:
                    # Flat around the hole, which keeps its size.
                    rim = [[own[j] for j in f] for f in faces if max(abs(own[j][1]+.3) for j in f) < .02]
                    self.assertAlmostEqual(sum(map(area, rim)), 1.-math.pi*.3**2, delta=.1, msg=off)

    def test_thin_rings_go_as_what_they_cover(self):
        """A line that curls up is not seen like one that goes on."""
        ring = [(.15*math.cos(t), .15*math.sin(t), 1.) for t in (math.pi*k/8 for k in range(17))]
        for line, seen in ((ring, False), ([(0., 0., 0.), (0., 0., .94)], True)):
            parts = Parts()
            parts.tube(METAL, line, .0025, 4, False)
            self.assertEqual(triangles(coarse(parts, .1)) > 0, seen)

    def test_what_is_small_everywhere_goes(self):
        parts = Parts()
        parts.box(METAL, Wall((0., 0.), (6., 0.)), (1., 1.01), (0., .01), (1., 1.01))
        self.assertEqual(triangles(coarse(parts, .08)), 0)


class Lots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lots = []
        for name in ('inner', 'suburb'):
            for k, place in enumerate(PLACES):
                cls.lots.append(house_on(replace(place, key=f'{place.key} {k}'), DISTRICTS[name]).parts)
        cls.before = copy.deepcopy([p.faces for p in cls.lots])
        cls.far = [[coarse(p, off) for off in LEVELS] for p in cls.lots]

    def every(self):
        for parts, far in zip(self.lots, self.far):
            yield from ((parts, off, each) for off, each in zip(LEVELS, far))

    def test_each_level_is_much_lighter(self):
        for parts, far in zip(self.lots, self.far):
            counts = [triangles(p) for p in (parts, *far)]
            self.assertLess(counts[1], .5*counts[0])
            self.assertTrue(counts[1] > counts[2] > counts[3], counts)

    def test_outline_and_height_stay(self):
        """It reaches as far as every larger face did, and nowhere further than the lot did. The dark
        faces below the tiles are not seen."""
        for parts, off, far in self.every():
            large = np.array([p for key, (own, faces) in parts.faces.items() if key != ('paint', BEHIND) for f in faces
                              for ring in [[own[j] for j in f]] if area(ring) > .2 for p in ring])
            a, b = points(parts), points(far)
            self.assertLessEqual((b.min(0)-large.min(0)).max(), off)
            self.assertLessEqual((large.max(0)-b.max(0)).max(), off)
            self.assertLessEqual((a.min(0)-b.min(0)).max(), .02)
            self.assertLessEqual((b.max(0)-a.max(0)).max(), .02)

    def test_windows_stay_where_they_are(self):
        """The glass of meters and lamps is smaller than what may go, and water in a pot is no window."""
        for parts, off, far in self.every():
            panes = [[own[j] for j in f] for key, (own, faces) in parts.faces.items() if key[0] == 'glass' for f in faces]
            a = np.array([p for pane in panes if np.ptp(pane, 0)[2] > .3 for p in pane])
            b = points(far, 'glass')
            away = np.sqrt(((a[:, None]-b[None])**2).sum(2)).min(1)
            self.assertLessEqual(away.max(), off)

    def test_materials_keep_their_names(self):
        """Except tiles and slates one by one, which become the same colour as a pattern."""
        for parts, off, far in self.every():
            slopes = {key for key, _ in parts.covered}
            self.assertLessEqual(set(far.faces), set(parts.faces) | slopes)
            self.assertLessEqual(slopes, set(far.faces))
            self.assertFalse([key for key in far.faces if key[0] in COURSES and 'edge' not in key])
            for key in set(parts.faces)-set(far.faces):
                if key[0] not in COURSES:
                    own, faces = parts.faces[key]
                    self.assertLessEqual(max(area([own[j] for j in f]) for f in faces), off*off, key)

    def test_patterns_begin_at_the_same_walls(self):
        for parts, off, far in self.every():
            for key, each in far.laid.items():
                walls = [wall for *_, wall in parts.laid[key]]
                count = len(far.faces[key][1])
                end = 0
                for first, many, wall in each:
                    self.assertIn(wall, walls)
                    self.assertGreaterEqual(first, end)
                    end = first+many
                self.assertLessEqual(end, count)

    def test_water_runs_over_the_same_kinds_of_faces(self):
        for parts, off, far in self.every():
            for key, each in far.water.items():
                self.assertLess(max(each), len(far.faces[key][1]))
                self.assertLessEqual(set(map(repr, each.values())), set(map(repr, parts.water[key].values())))

    def test_the_lot_itself_is_left_alone_and_the_answer_is_always_the_same(self):
        for parts, before, far in zip(self.lots, self.before, self.far):
            self.assertEqual(parts.faces, before)
            self.assertEqual(coarse(parts, LEVELS[1]).faces, far[1].faces)


if __name__ == '__main__':
    unittest.main()
