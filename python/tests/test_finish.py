# SPDX-License-Identifier: GPL-3.0-or-later
"""Roof bodies, their levels of detail, and whole towns from noisy outlines."""
import python
import math
import random
import sys
import unittest
from pathlib import Path

from shapely.geometry import Polygon
from shapely.ops import unary_union

from roof_generator.core.alignment import align
from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.core.finish import LEVELS, PARTS, RoofFinish, finish_levels, finish_roof
from roof_generator.core.footprint import analyze_rings, area
from roof_generator.core.generation import GenerationSettings, generate, generate_roof
from roof_generator.core.roof_types import ROOF_TYPES
from roof_generator.core.storeys import Storey, open_areas, separate_buildings
from roof_generator.mesh_input import StoreyMesh, generate_storey_meshes
from python.tests.test_wavefront import carved

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blender_generate_buildings import building_roofs
from example_town import town

RECTANGLE = ((0, 0), (12, 0), (12, 6), (0, 6))
FINISH = RoofFinish(.6, .3, .1, .3, .1)


def box(x, y, w, d):
    return (x, y), (x+w, y), (x+w, y+d), (x, y+d)


def normal(points):
    n = [0., 0., 0.]
    for p, q in zip(points, points[1:]+points[:1]):
        u, v = [a-b for a, b in zip(p, points[0])], [a-b for a, b in zip(q, points[0])]
        for k in range(3):
            n[k] += u[(k+1) % 3]*v[(k+2) % 3]-u[(k+2) % 3]*v[(k+1) % 3]
    size = math.sqrt(sum(x*x for x in n))
    return size/2, [x/size for x in n]


def part(body, name):
    return [[body.vertices[v] for v in f] for f, p in zip(body.faces, body.parts) if PARTS[p] == name]


class FinishedRoofs(unittest.TestCase):
    def assert_body(self, roof, body, overlaps=False):
        for face, uvs in zip(body.faces, body.uvs):
            points = [body.vertices[v] for v in face]
            size, n = normal(points)
            self.assertGreater(size, 1e-9)
            self.assertLess(max(abs(sum((p[k]-points[0][k])*n[k] for k in range(3))) for p in points), 1e-6)
            self.assertEqual(len(uvs), len(face))
        covers = part(body, 'covering')
        self.assertTrue(all(normal(p)[1][2] > 0 for p in covers))
        polygons = [Polygon([p[:2] for p in points]) for points in covers]
        self.assertTrue(all(p.is_valid for p in polygons))
        whole = unary_union(polygons)
        if not overlaps:
            self.assertAlmostEqual(whole.area, sum(p.area for p in polygons), delta=1e-6*whole.area)
        fp = roof.generation.footprint
        rings, start = [], 0
        while start < len(fp.vertices):
            ring, i = [], start
            while i not in ring:
                ring.append(i)
                i = fp.following[i]
            rings.append([fp.frame.world_xy(fp.vertices[v]) for v in ring])
            start = max(ring)+1
        open_area = Polygon(rings[0], rings[1:])
        self.assertLess(open_area.difference(whole.buffer(1e-6)).area, 1e-5)

    def test_gable_measures(self):
        body = finish_roof(generate_roof(RECTANGLE, GenerationSettings('gable', eave_height=3)), FINISH)
        points = [p for face in part(body, 'covering') for p in face]
        for k, (low, high) in enumerate(((-.3, 12.3), (-.6, 6.6), (3-.3+.1, 3+1.5+.1))):
            self.assertAlmostEqual(min(p[k] for p in points), low)
            self.assertAlmostEqual(max(p[k] for p in points), high)
        # Rows run up the slope from the eaves, in metres on the slope itself.
        rows = [uv[1] for face, p in zip(body.uvs, body.parts) if p == 0 for uv in face]
        self.assertAlmostEqual(min(rows), 0)
        self.assertAlmostEqual(max(rows), 3.6*math.sqrt(1.25))
        walls = part(body, 'gable')
        self.assertEqual([round(normal(w)[0], 9) for w in walls], [4.5, 4.5])
        self.assertTrue(all((normal(w)[1][0] > 0) == (w[0][0] > 6) for w in walls))

    def test_covering_of_equal_overhangs_is_the_wider_outline(self):
        outline = ((0, 0), (14, 0), (14, 6), (6, 6), (6, 11), (0, 11))
        for kind in ('gable', 'hip', 'mansard', 'shed', 'flat'):
            body = finish_roof(generate_roof(outline, GenerationSettings(kind)), RoofFinish(.5, .5))
            covered = unary_union([Polygon([p[:2] for p in f]) for f in part(body, 'covering')])
            self.assertAlmostEqual(covered.symmetric_difference(Polygon(outline).buffer(.5, join_style=2)).area, 0)

    def test_overhang_shrinks_where_the_outline_has_no_room(self):
        notch = ((0, 0), (12, 0), (12, 9), (7, 9), (7, 5), (6, 5), (6, 9), (0, 9))
        body = finish_roof(generate_roof(notch, GenerationSettings('hip')), FINISH)
        self.assertEqual(body.overhang, .8)

    def test_levels_only_leave_parts_out(self):
        roof = generate_roof(RECTANGLE, GenerationSettings('dutch_gable'))
        levels = finish_levels(roof, FINISH)
        self.assertEqual(len(levels), LEVELS)
        self.assertEqual([{PARTS[p] for p in b.parts} for b in levels],
                         [set(PARTS), {'covering', 'trim', 'gable'}, {'covering', 'gable'}])
        for name in ('covering', 'gable'):
            self.assertEqual(part(levels[0], name), part(levels[2], name))

    def test_random_roofs(self):
        rng = random.Random(3)
        built = 0
        for index in range(22):
            lower = [(2*x, 2*y) for x, y in carved(rng, rng.randint(3, 6), rng.randint(3, 5), rng.randint(0, 8))]
            dx, dy = rng.randint(-1, 3)+rng.choice((0, .5)), rng.randint(-1, 3)
            upper = [(2*(x+dx), 2*(y+dy)) for x, y in carved(rng, rng.randint(2, 4), rng.randint(2, 3), rng.randint(0, 3))]
            if index % 2:
                c, s = math.cos(index), math.sin(index)
                lower, upper = ([(c*x+(.3-s)*y, s*x+(c+.2)*y) for x, y in o] for o in (lower, upper))
                if area(lower) < 0 or area(upper) < 8:
                    continue
            for area_ in open_areas((Storey(lower, 0), Storey(upper, 99)), 0):
                fp = analyze_rings(area_.rings, area_.walls)
                for kind in ROOF_TYPES:
                    with self.subTest(rings=area_.rings, walls=area_.walls, kind=kind):
                        try:
                            roof = generate(fp, GenerationSettings(kind))
                        except UnsupportedRoofError:
                            continue
                        self.assert_body(roof, finish_roof(roof), kind == 'dutch_gable')
                        built += 1
        self.assertGreater(built, 120)

    def test_lower_covering_must_pass_below_the_upper_eaves(self):
        def storey(outline, z):
            return StoreyMesh([(x, y, z) for x, y in outline], (tuple(range(4)),),
                              GenerationSettings('hip'), lower_type='shed', lower_pitch=.3)
        sources = storey(box(0, 0, 12, 8), 3), storey(box(0, 2, 12, 6), 3.7)
        self.assertEqual(len(generate_storey_meshes(sources)), 2)
        with self.assertRaisesRegex(UnsupportedRoofError, 'into the eaves above'):
            generate_storey_meshes(sources, FINISH)


class Alignment(unittest.TestCase):
    def test_noise_goes_and_real_angles_stay(self):
        rng = random.Random(2)
        for index in range(60):
            c, s = math.cos(index), math.sin(index)
            clean = [(.91*(c*x-s*y), .91*(s*x+c*y)) for x, y in carved(rng, 6, 5, rng.randint(0, 9))]
            noisy = [(x+rng.uniform(-.002, .002), y+rng.uniform(-.002, .002)) for x, y in clean]
            fixed, = align((noisy,), .01)
            self.assertLess(max(math.dist(p, q) for p, q in zip(noisy, fixed)), .04)
            for a, b, d in zip(fixed, fixed[1:]+fixed[:1], fixed[2:]+fixed[:2]):
                square = (b[0]-a[0])*(d[0]-b[0])+(b[1]-a[1])*(d[1]-b[1])
                self.assertAlmostEqual(square, 0, delta=1e-12)
        slanted = ((0., 0.), (10., .5), (10., 6.), (0., 6.))
        fixed, = align((slanted,), .01)
        self.assertLess(max(math.dist(p, q) for p, q in zip(slanted, fixed)), .02)
        self.assertGreater(fixed[1][1]-fixed[0][1], .45)

    def test_tolerance_zero_changes_nothing(self):
        self.assertEqual(align((((0, 0), (3, .001), (3, 4)),), 0), (((0., 0.), (3., .001), (3., 4.)),))


class Towns(unittest.TestCase):
    def test_outlines_are_grouped_into_buildings(self):
        storeys = [Storey(box(*b), z) for b, z in (
            ((0, 0, 8, 8), 3), ((20, 0, 8, 8), 3), ((1, 1, 5, 5), 6), ((28, 0, 3, 8), 6), ((40, 0, 5, 5), 3))]
        self.assertEqual(separate_buildings(storeys), ((0, 2), (1, 3), (4,)))

    def test_every_house_of_the_example_town_is_built(self):
        buildings = town(random.Random(7), 1, 2)['buildings']
        self.assertGreater(len(buildings), 14)
        for building in buildings:
            with self.subTest(name=building['name']):
                results = building_roofs(building, levels=LEVELS)
                self.assertTrue(results)
                self.assertTrue(all(len(r.levels) == LEVELS-1 for _, r in results))

    def test_unknown_input_is_named(self):
        with self.assertRaisesRegex(ValueError, 'rooftype'):
            building_roofs({'name': 'a', 'rooftype': 'hip', 'storeys': []})


if __name__ == '__main__':
    unittest.main()
