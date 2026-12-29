# SPDX-License-Identifier: GPL-3.0-or-later
"""Roofs of buildings whose storeys have different outlines."""
import python
import math
import random
import unittest

from shapely.geometry import Polygon

from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.footprint import analyze_rings, area
from roof_generator.core.generation import GenerationSettings, generate, generate_roof
from roof_generator.core.solve import _spring
from roof_generator.core.storeys import Storey, generate_storeys, open_areas
from roof_generator.mesh_input import StoreyMesh, generate_storey_meshes
from python.tests.test_wavefront import carved


def box(x, y, width, depth):
    return ((x, y), (x+width, y), (x+width, y+depth), (x, y+depth))


def moved(points, x, y, angle=0.):
    c, s = math.cos(angle), math.sin(angle)
    return tuple((c*px-s*py+x, s*px+c*py+y) for px, py in points)


def lean(rings, walls, kind='hip'):
    return generate(analyze_rings(rings, walls), GenerationSettings(kind))


def kinds(roof):
    return roof.mesh.graph.inspect()['features']


class StoreyRoofs(unittest.TestCase):
    def assert_roof(self, roof, expected_area):
        graph, vertices = roof.mesh.graph, roof.mesh.vertices
        scale = roof.generation.footprint.frame.scale
        covered = sum(area([vertices[v][:2] for v in f.loop]) for f in graph.faces)*scale**2
        self.assertAlmostEqual(covered, expected_area, delta=1e-6*max(1, expected_area))
        for edge in graph.edges:
            if edge.kind != 'wall':
                continue
            # Water that runs toward a wall must run on along it.
            face = graph.faces[edge.faces[0]]
            k = face.loop.index(edge.vertices[0])
            a, b = edge.vertices if face.loop[(k+1) % len(face.loop)] == edge.vertices[1] else edge.vertices[::-1]
            dx, dy, dz = (vertices[b][i]-vertices[a][i] for i in range(3))
            run = math.hypot(dx, dy)
            inward = _spring(graph, face)[1]
            if (inward[0]*-dy+inward[1]*dx)/run > 1e-9:
                self.assertGreater(abs(dz)/run, .1)

    def test_storey_in_the_middle_gets_a_roof_on_all_four_sides(self):
        for kind in ('gable', 'hip'):
            roof = lean((box(0, 0, 10, 8), box(2, 2, 6, 4)[::-1]), range(4, 8), kind)
            self.assertEqual(kinds(roof), {'eave': 4, 'hip': 4, 'wall': 4})
            self.assert_roof(roof, 56)

    def test_single_side_is_one_slope_with_gable_ends(self):
        roof = lean((box(0, 0, 10, 2),), [2], 'gable')
        self.assertEqual(kinds(roof), {'eave': 1, 'gable_end': 2, 'wall': 1})
        # A deep part turns its ridge toward the wall; the ridge halves both ends.
        roof = lean((box(0, 0, 4, 7),), [2], 'gable')
        self.assertEqual(kinds(roof), {'eave': 2, 'gable_end': 2, 'ridge': 1, 'wall': 2})

    def test_wall_that_ends_on_a_straight_side_drains_through_a_valley(self):
        roof = lean((((0, 0), (5, 0), (5, 5), (5, 10), (0, 10)),), [1])
        self.assertEqual(kinds(roof)['valley'], 1)
        self.assertEqual(sum(f.start is not None for f in roof.mesh.graph.faces), 1)
        self.assert_roof(roof, 50)

    def test_slope_around_a_small_storey_is_cut_into_faces_without_holes(self):
        roof = lean((box(0, 0, 30, 16), box(12, 2, 3, 3)[::-1]), range(4, 8))
        self.assertEqual(kinds(roof)['seam'], 2)
        self.assert_roof(roof, 30*16-9)

    def test_storey_touching_an_inner_corner_of_the_lower_outline(self):
        lower = ((0, 0), (10, 0), (10, 5), (5, 5), (5, 10), (0, 10))
        parts = open_areas((Storey(lower, 0), Storey(box(1, 1, 4, 4), 3)), 0)
        self.assertEqual(len(parts), 1)
        self.assert_roof(lean(parts[0].rings, parts[0].walls), 75-16)

    def test_random_storeys(self):
        rng = random.Random(5)
        built = 0
        for index in range(90):
            lower = carved(rng, rng.randint(3, 7), rng.randint(3, 6), rng.randint(0, 9))
            upper = moved(carved(rng, rng.randint(2, 4), rng.randint(2, 4), rng.randint(0, 4)),
                          rng.randint(-1, 4)+(index % 3 == 1)*.5, rng.randint(-1, 4),
                          rng.choice((.3, math.pi/4)) if index % 3 == 2 else 0.)
            storeys = Storey(lower, 0), Storey(upper, 100)
            parts = open_areas(storeys, 0)
            with self.subTest(lower=lower, upper=upper):
                self.assertAlmostEqual(sum(area(r) for p in parts for r in p.rings),
                                       Polygon(lower).difference(Polygon(upper)).area, delta=1e-6)
                for part in parts:
                    if len(part.walls) == sum(map(len, part.rings)):
                        continue
                    for kind in ('gable', 'hip'):
                        self.assert_roof(lean(part.rings, part.walls, kind), sum(map(area, part.rings)))
                        built += 1
        self.assertGreater(built, 150)

    def test_building_has_one_roof_per_open_part(self):
        ground = box(0, 0, 12, 8)
        roofs = generate_storeys((Storey(ground, 3), Storey(box(3, 0, 6, 8), 6)))
        self.assertEqual([r.storey for r in roofs], [0, 0, 1])
        # A storey that is covered completely has no roof of its own.
        self.assertEqual([r.storey for r in generate_storeys((Storey(ground, 3), Storey(ground, 6)))], [1])
        # Without a higher storey the result is the ordinary roof.
        alone, = generate_storeys((Storey(ground, 3),))
        self.assertEqual(alone.roof.mesh, generate_roof(ground).mesh)

    def test_storey_stands_on_the_one_directly_below(self):
        # The top overhangs the middle storey, but the ground roof runs under it.
        storeys = (Storey(box(0, 0, 12, 8), 3), Storey(box(4, 0, 4, 8), 6), Storey(box(3, 0, 6, 8), 9))
        self.assertAlmostEqual(sum(area(p.rings[0]) for p in open_areas(storeys, 0)), 64)

    def test_lower_roof_must_stay_below_the_upper_eaves(self):
        ground, upper = box(0, 0, 12, 8), box(0, 0, 4, 8)
        with self.assertRaisesRegex(UnsupportedRoofError, 'use a lower pitch'):
            generate_storeys((Storey(ground, 3), Storey(upper, 4)))
        roofs = generate_storeys((Storey(ground, 3, lower_pitch=.2), Storey(upper, 4)))
        self.assertEqual(len(roofs), 2)

    def test_unclear_buildings_are_refused(self):
        with self.assertRaisesRegex(UnsupportedRoofError, 'same height'):
            generate_storeys((Storey(box(0, 0, 5, 5), 3), Storey(box(2, 2, 5, 5), 3)))
        ring = box(0, 0, 9, 9)[::-1]
        with self.assertRaisesRegex(UnsupportedRoofError, 'no eave to drain to'):
            lean((ring[::-1],), range(4))
        with self.assertRaisesRegex(UnsupportedRoofError, 'falls away from all walls'):
            lean((ring[::-1], box(3, 3, 3, 3)[::-1]), range(4, 8), 'shed')

    def test_meshes_share_one_building_frame(self):
        def world(points, z):
            # Tilted placement: the building's own up is not the world's z.
            c, s = math.cos(.4), math.sin(.4)
            return tuple((c*x+s*z+7, y-3, -s*x+c*z+2) for x, y in points), ((0, 1, 2, 3),)
        up = math.sin(.4), 0, math.cos(.4)
        lower = StoreyMesh(*world(box(0, 0, 10, 8), 3), normal_hint=up)
        upper = StoreyMesh(*world(box(2, 2, 6, 4)[::-1], 6), normal_hint=up)

        def heights(order):
            result = {}
            for r in generate_storey_meshes(order):
                spec = r.spec
                points = [tuple(a+b for a, b in zip(p, spec.location)) for p in spec.vertices]
                height = [sum((q-o)*n for q, o, n in zip(p, (7, -3, 2), up)) for p in points]
                result[order[r.storey]] = height
                self.assertEqual(set(spec.edge_features),
                                 {tuple(sorted(e)) for f in spec.faces for e in zip(f, f[1:]+f[:1])})
            return result
        first, second = heights((lower, upper)), heights((upper, lower))
        for source, low, high in ((lower, 3, 4), (upper, 6, 7)):
            for found in (first, second):
                self.assertAlmostEqual(min(found[source]), low)
                self.assertAlmostEqual(max(found[source]), high)


if __name__ == '__main__':
    unittest.main()
