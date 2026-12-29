# SPDX-License-Identifier: GPL-3.0-or-later
"""The runtime wavefront against the exact kernel and against real outlines."""
import python
from collections import Counter
from fractions import Fraction
import math
import random
import unittest

from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.footprint import analyze
from roof_generator.core.generation import GenerationSettings, generate_roof
from roof_generator.core.wavefront import wavefront
from python.roof_kernel.admissibility import InconsistentIntent
from python.roof_kernel.boundary import BoundaryPath, Line, RoofIntent
from python.roof_kernel.mesh import WallRequired, view
from python.roof_kernel.wavefront import construct
from python.tests.grid_footprints import outline


def area(loop, points):
    return sum(points[a][0]*points[b][1]-points[b][0]*points[a][1]
               for a, b in zip(loop, loop[1:]+loop[:1]))/2


def carved(rng, width, height, removals):
    """Any connected, hole-free shape left after removing outer grid cells."""
    while True:
        cells = {(x, y) for x in range(width) for y in range(height)}
        for _ in range(removals):
            rest = cells-{rng.choice(sorted(cells))}
            try:
                outline(rest)
            except ValueError:
                continue
            cells = rest
        return tuple((float(x), float(y)) for x, y in outline(cells))


def slanted(rng):
    """Star-shaped outline with integer corners and arbitrary edge directions."""
    while True:
        angles = sorted(rng.uniform(0, 2*math.pi) for _ in range(rng.randint(4, 8)))
        points = [(float(round(r*math.cos(t))), float(round(r*math.sin(t))))
                  for t in angles for r in [rng.uniform(5, 14)]]
        try:
            analyze(points)
        except UnsupportedRoofError:
            continue
        return points


def by_eave(front):
    owner = {e: s.eaves[0] for s in front.slopes for e in s.eaves}
    areas = Counter()
    for s in front.slopes:
        areas[s.eaves[0]] += area(s.loop, front.points)
    return owner, areas


def exact(fp, gables):
    """Slope areas from the certified kernel, or its reason for refusing."""
    points = [tuple(Fraction(round(v)) for v in fp.frame.world_xy(p)) for p in fp.vertices]
    path = BoundaryPath(tuple(Line(str(i), a, b) for i, (a, b) in
                              enumerate(zip(points, points[1:]+points[:1]))))
    roles = tuple((str(i), 'GABLE' if i in gables else 'EAVE') for i in range(len(points)))
    try:
        roof = construct(path, RoofIntent(roles))
        view(roof)
    except (InconsistentIntent, WallRequired):
        return None
    xy = [p[:2] for p in roof.coordinates()]
    areas = Counter()
    for patch in roof.patches:
        areas[min(int(s) for s in patch.sources)] += area(patch.loop, xy)/fp.frame.scale**2
    return areas


class RuntimeWavefront(unittest.TestCase):
    def assert_complete(self, fp, front):
        self.assertTrue(all(s.eaves for s in front.slopes))
        areas = [area(s.loop, front.points) for s in front.slopes]
        self.assertGreater(min(areas), 0)
        self.assertAlmostEqual(sum(areas), area(tuple(range(len(fp.vertices))), fp.vertices), delta=1e-10)
        edges = {frozenset(e) for s in front.slopes for e in zip(s.loop, s.loop[1:]+s.loop[:1])}
        self.assertEqual(len(front.points)-len(edges)+len(front.slopes), 1)

    def test_reported_grid_outline_generates_gable_and_hip(self):
        # Release 1.5.0 stopped here: "Can't determine bisector direction".
        cells = {(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (1, 2), (3, 2)}
        for kind in ('gable', 'hip'):
            roof = generate_roof(outline(cells), GenerationSettings(kind))
            self.assertEqual(roof.mesh.graph.roof_type, kind)

    def test_carved_grids_never_stop_on_an_event(self):
        rng = random.Random(3)
        for size in ((5, 4, 8),)*150+((7, 6, 18),)*60+((10, 8, 30),)*20:
            points = carved(rng, *size)
            with self.subTest(points=points):
                fp = analyze(points)
                self.assert_complete(fp, wavefront(fp))

    def test_every_role_assignment_agrees_with_the_exact_kernel(self):
        rng = random.Random(11)
        outcomes = Counter()
        for index in range(45):
            points = carved(rng, 4, 3, 5) if index % 3 == 0 else slanted(rng)
            fp = analyze(points)
            n = len(fp.vertices)
            gables = tuple(rng.sample(range(n), rng.randint(0, max(1, n//3))))
            with self.subTest(points=points, gables=gables):
                expected = exact(fp, gables)
                if expected is None:
                    outcomes['refused'] += 1
                    with self.assertRaises(UnsupportedRoofError):
                        wavefront(fp, gables)
                    continue
                outcomes['built'] += 1
                front = wavefront(fp, gables)
                self.assert_complete(fp, front)
                owner, actual = by_eave(front)
                merged = Counter()
                for edge, value in expected.items():
                    merged[owner[edge]] += value
                self.assertEqual(set(merged), set(actual))
                for edge, value in merged.items():
                    self.assertAlmostEqual(actual[edge], value, delta=1e-10)
        self.assertGreater(min(outcomes['built'], outcomes['refused']), 5)

    def test_wall_between_two_collinear_gables_is_not_accepted(self):
        points = ((2, 1), (2, 2), (3, 2), (3, 3), (4, 3), (4, 4), (1, 4), (1, 1), (0, 1), (0, 0), (4, 0), (4, 1))
        fp = analyze(points)
        gables = [i for i, e in enumerate(fp.source_edges) if e[0] in (6, 7, 10, 11)]
        self.assertEqual(len(gables), 4)
        with self.assertRaisesRegex(UnsupportedRoofError, 'wall inside the footprint'):
            wavefront(fp, gables)


if __name__ == '__main__':
    unittest.main()
