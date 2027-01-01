# SPDX-License-Identifier: GPL-3.0-or-later
"""Marks of the boundary lie at a corner of their lot, on something that carries them."""
import python
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import markers
from street.parts import Parts, Wall, within

RING = [(0., 0.), (9., 0.), (9., 15.), (0., 15.)]
WALL = ('block', '#a3a199', .8)


def marked(parts, roads=(0,), fenced=(3,)):
    place = SimpleNamespace(key='lot', points=RING, roads=dict.fromkeys(roads, 6.), fenced=list(fenced))
    before = {m: len(points) for m, (points, _) in parts.faces.items()}
    with mock.patch.object(markers, 'SHARE', 2.):
        markers.markers(parts, place)
    return [p for m, (points, _) in parts.faces.items() for p in points[before.get(m, 0):]]


def standing(*boxes):
    parts, front = Parts(), Wall(*RING[:2])
    for material, u, n, z in boxes:
        parts.box(material, front, u, n, z)
    return parts


SOIL = ('soil', 'earth'), (0., 9.), (-15., 0.), (0., .1)
BASE = WALL, (0., 9.), (-.12, 0.), (0., .6)


class Markers(unittest.TestCase):
    def test_a_plate_lies_in_the_corner_on_the_wall(self):
        plate = marked(standing(SOIL, BASE))
        self.assertTrue(plate)
        for p in plate:
            self.assertTrue(within(RING, p[:2]))
            self.assertLess(math.dist(p[:2], RING[0]), .1)
            self.assertAlmostEqual(p[2], .6, delta=.005)

    def test_it_lies_beside_a_post(self):
        post = ('metal', '#333333', .4), (.02, .07), (-.085, -.035), (.6, 1.2)
        plate = marked(standing(SOIL, BASE, post))
        self.assertTrue(plate)
        self.assertGreater(min(p[0] for p in plate), .07)
        self.assertLess(max(p[0] for p in plate), .25)

    def test_a_roof_far_above_leaves_room(self):
        self.assertTrue(marked(standing(SOIL, BASE, (WALL, (0., 3.), (-3., 0.), (2.4, 2.5)))))

    def test_none_where_nothing_carries_it(self):
        high = WALL, (0., 9.), (-.12, 0.), (0., 1.8)
        narrow = WALL, (0., 9.), (-.03, 0.), (0., .6)
        for boxes in ((SOIL,), (SOIL, high), (SOIL, narrow)):
            self.assertEqual(marked(standing(*boxes)), [])

    def test_the_neighbour_marks_a_corner_he_fences(self):
        self.assertEqual(marked(standing(SOIL, BASE), fenced=()), [])
