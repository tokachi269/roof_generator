# SPDX-License-Identifier: GPL-3.0-or-later
"""Dutch gable, half-hip, folded and one-plane roofs from the common model."""
import python
import math
import random
import unittest

from shapely.geometry import Point, Polygon

from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.footprint import analyze, analyze_rings, area
from roof_generator.core.generation import GenerationSettings, generate, generate_roof
from roof_generator.core.polygon_roof import PolygonRoof, topology
from roof_generator.core.solve import problem, solve
from python.tests.test_wavefront import carved

RECTANGLE = ((0, 0), (12, 0), (12, 6), (0, 6))


def skewed(points, angle, shear):
    c, s = math.cos(angle), math.sin(angle)
    return tuple((c*x+(shear*c-s)*y, s*x+(shear*s+c)*y) for x, y in points)


def surface(mesh):
    """Height of the roof over a point, from the finished mesh alone."""
    faces = []
    for face in mesh.graph.faces:
        if face.upright:
            continue
        points = [mesh.vertices[v] for v in face.loop]
        x0, y0, z0 = points[0]
        n = [0., 0., 0.]
        for p, q in zip(points, points[1:]+points[:1]):
            u, v = [a-b for a, b in zip(p, points[0])], [a-b for a, b in zip(q, points[0])]
            for k in range(3):
                n[k] += u[(k+1) % 3]*v[(k+2) % 3]-u[(k+2) % 3]*v[(k+1) % 3]
        faces.append((Polygon([p[:2] for p in points]), x0, y0, z0, n))

    def height(x, y):
        for outline, x0, y0, z0, n in faces:
            if outline.distance(Point(x, y)) < 1e-9:
                return z0-(n[0]*(x-x0)+n[1]*(y-y0))/n[2]
        raise AssertionError('the roof does not cover its outline')
    return height


def samples(fp, rng, count):
    outline = Polygon(fp.vertices)
    x0, y0, x1, y1 = outline.bounds
    found = []
    while len(found) < count:
        p = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if outline.buffer(-1e-4).contains(Point(p)):
            found.append(p)
    return found


def features(roof):
    return roof.mesh.graph.inspect()['features']


class RoofTypes(unittest.TestCase):
    def assert_covered(self, roof):
        fp, mesh = roof.generation.footprint, roof.mesh
        covered = sum(area([mesh.vertices[v][:2] for v in f.loop])
                      for f in mesh.graph.faces if not f.upright)
        self.assertAlmostEqual(covered, area(fp.vertices), delta=1e-9)

    def test_rectangle(self):
        expected = {
            'dutch_gable': {'eave': 4, 'hip': 4, 'gable_foot': 2, 'verge': 4, 'ridge': 1},
            'half_hip': {'eave': 4, 'gable_end': 4, 'hip': 4, 'ridge': 1},
            'gambrel': {'eave': 2, 'gable_end': 8, 'fold': 2, 'ridge': 1},
            'mansard': {'eave': 4, 'hip': 8, 'fold': 4, 'ridge': 1},
            'shed': {'eave': 1, 'crest': 1, 'gable_end': 2},
        }
        for kind, edges in expected.items():
            with self.subTest(kind=kind):
                roof = generate_roof(RECTANGLE, GenerationSettings(kind))
                self.assertEqual(features(roof), edges)
                self.assert_covered(roof)

    def test_upright_gable_faces_outward_and_starts_at_the_declared_share(self):
        roof = generate_roof(RECTANGLE, GenerationSettings('dutch_gable', pitch=.5, end_share=.25))
        fp = roof.generation.footprint
        scale = fp.frame.scale
        middle = [sum(p[k] for p in fp.vertices)*scale/4 for k in (0, 1)]
        for face in (f for f in roof.mesh.graph.faces if f.upright):
            points = [[x*scale for x in roof.mesh.vertices[v]] for v in face.loop]
            self.assertAlmostEqual(min(p[2] for p in points), .25*3*.5)
            self.assertAlmostEqual(max(p[2] for p in points), 1.5)
            self.assertLess(sum(face.start.inward[k]*(points[0][k]-middle[k]) for k in (0, 1)), 0)

    def test_random_outlines(self):
        """Compare every type with the plain roof that has the same ends."""
        rng = random.Random(11)
        built = 0
        for index in range(45):
            outline = carved(rng, rng.randint(2, 6), rng.randint(2, 5), rng.randint(0, 8))
            if index % 3 == 2:
                outline = skewed(outline, rng.uniform(0, 3), rng.choice((.2, -.4)))
            fp = analyze(outline)
            points = samples(fp, rng, 12)
            hip = surface(generate(fp, GenerationSettings('hip')).mesh)
            for kind in ('dutch_gable', 'half_hip', 'gambrel', 'mansard', 'shed', 'flat'):
                with self.subTest(outline=outline, kind=kind):
                    settings = GenerationSettings(kind, end_share=rng.uniform(.1, .9),
                                                  fold_share=rng.uniform(.1, .9))
                    try:
                        roof = generate(fp, settings)
                    except UnsupportedRoofError as exc:
                        self.assertIn('terminal gable', str(exc))
                        continue
                    built += 1
                    self.assert_covered(roof)
                    model, height = roof.generation.selected.architecture, surface(roof.mesh)
                    if kind in ('shed', 'flat'):
                        continue
                    plain = hip
                    if model.gable_edges:
                        graph = topology(PolygonRoof(fp, model.gable_edges))
                        plain = surface(solve(graph, problem(graph)))
                    for p in points:
                        if model.fold is not None:
                            # The fold only changes the height over the same plan.
                            run = plain(*p)/.5
                            z = min(run, model.fold)*1.5+max(0., run-model.fold)*.5
                            self.assertAlmostEqual(height(*p), z, delta=1e-7)
                        else:
                            self.assertGreaterEqual(height(*p), hip(*p)-1e-7)
                            self.assertLessEqual(height(*p), plain(*p)+1e-7)
        self.assertGreater(built, 220)

    def test_shed_falls_away_from_walls(self):
        # The wall stands along the low side of the reference direction.
        fp = analyze_rings((RECTANGLE,), [0])
        roof = generate(fp, GenerationSettings('shed'))
        self.assertEqual(features(roof), {'eave': 1, 'wall': 1, 'gable_end': 2})
        wall = next(e for e in roof.mesh.graph.edges if e.kind == 'wall')
        top = max(p[2] for p in roof.mesh.vertices)
        self.assertTrue(all(roof.mesh.vertices[v][2] == top for v in wall.vertices))

    def test_flat_roof_around_a_higher_storey(self):
        fp = analyze_rings((RECTANGLE, ((4, 2), (4, 4), (8, 4), (8, 2))), range(4, 8))
        roof = generate(fp, GenerationSettings('flat', pitch=0))
        self.assertEqual(features(roof), {'eave': 4, 'wall': 4, 'seam': 2})

    def test_gable_inside_the_roof_keeps_clear_of_walls(self):
        # The right end stands next to the wall, so only the left one could change.
        fp = analyze_rings((((0, 0), (8, 0), (8, 3), (0, 3)),), [2])
        self.assertNotIn('verge', features(generate(fp, GenerationSettings('dutch_gable'))))

    def test_half_hip_end_beside_a_wall(self):
        fp = analyze_rings((((0, 0), (8, 0), (8, 3), (0, 3)),), [2])
        roof = generate(fp, GenerationSettings('half_hip'))
        self.assertEqual(features(roof), {'eave': 3, 'gable_end': 2, 'hip': 2, 'wall': 3})
        self.assert_covered(roof)

    def test_settings_are_checked(self):
        for wrong in ({'end_share': 0}, {'fold_share': 1}, {'fold_pitch': 0}, {'roof_type': 'dome'}):
            with self.assertRaises(ValueError):
                GenerationSettings(**wrong)


if __name__ == '__main__':
    unittest.main()
