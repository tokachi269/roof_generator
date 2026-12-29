# SPDX-License-Identifier: GPL-3.0-or-later
"""Actual direction, incidence and independent plane/projection proofs."""
import python
import json
import itertools
import math
import random
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from roof_generator.core.footprint import analyze
from roof_generator.core.generation import generate_roof, GenerationSettings
from roof_generator.core.polygon_roof import PolygonRoof, topology
from roof_generator.core.wavefront import wavefront
from roof_generator.core.roof_intent import cap_domain, terminal_configurations
from roof_generator.core.solve import problem, solve
from roof_generator.core.errors import UnsupportedRoofError
from roof_generator.mesh_input import generate_footprint_mesh


def acceptance(name):
    rows=json.loads((Path(__file__).parent/'fixtures/roof_acceptance.json').read_text())
    return next(r['footprint'] for r in rows if r['name']==name)


def witness(test, graph, mesh, *, pitch=.5, eave=0.):
    """Independent plane distances, SVD, projection union and Euler incidence."""
    points=np.asarray(mesh.vertices)
    outline=np.asarray(graph.outline)
    projected=[]
    test.assertEqual(len(points)-len(graph.edges)+len(graph.faces),1)
    for face in graph.faces:
        xyz=points[list(face.loop)]
        origin=outline[face.support if face.support is not None else face.eaves[0]]
        support=face.support if face.support is not None else face.eaves[0]
        direction=outline[(support+1)%len(outline)]-origin
        inward=np.array([-direction[1],direction[0]])/np.linalg.norm(direction)
        np.testing.assert_allclose(xyz[:,2],eave+pitch*((xyz[:,:2]-origin)@inward),atol=1e-9)
        test.assertLess(np.linalg.svd(xyz-xyz.mean(axis=0),compute_uv=False)[-1],1e-9)
        projected.append(Polygon(xyz[:,:2]))
    test.assertLess(unary_union(projected).symmetric_difference(Polygon(outline)).area,1e-10)
    test.assertLess(abs(sum(p.area for p in projected)-Polygon(outline).area),1e-10)
    test.assertEqual(mesh.faces,tuple(f.loop for f in graph.faces))


class PolygonAngles(unittest.TestCase):
    def test_all_eave_hip_does_not_require_rectangles_or_parallel_supports(self):
        cases=[acceptance(n) for n in ('parallelogram','trapezoid','general_convex_quad','oblique_L')]
        cases.extend([[(0,0),(8,0),(2,6)],[(0,0),(10,0),(12,3),(8,7),(0,5)]])
        for raw in cases:
            with self.subTest(raw=raw), patch('roof_generator.core.generation.candidates',
                                             side_effect=AssertionError('rectangle partition')):
                result=generate_roof(raw,GenerationSettings('hip',pitch=.7,eave_height=2))
                generation=result.generation
                witness(self,result.mesh.graph,result.mesh,pitch=.7,eave=2/generation.footprint.frame.scale)
                self.assertEqual(generation.selected.architecture.gable_edges,())
                self.assertTrue(all(e.kind=='eave' for e in result.mesh.graph.edges if e.boundary))
                self.assertEqual(len(generation.candidates.valid),1)

    def test_square_polygon_junction_gets_its_height_from_planes(self):
        fp=analyze(((0,0),(10,0),(10,10),(0,10)))
        graph=topology(PolygonRoof(fp,(),'hip'))
        mesh=solve(graph,problem(graph))
        witness(self,graph,mesh)
        self.assertAlmostEqual(max(p[2] for p in mesh.vertices)*fp.frame.scale,2.5)
        self.assertEqual(len(graph.faces),4)
        self.assertEqual(sum(e.kind=='hip' for e in graph.edges),4)

    def test_terminal_gable_uses_opposed_supports_without_right_angles(self):
        for name in ('parallelogram','trapezoid','oblique_L'):
            fp=analyze(acceptance(name)); incidence=wavefront(fp)
            available,_,blocked=cap_domain(fp,incidence)
            ends=tuple(e for e in available if e not in blocked)
            graph=topology(PolygonRoof(fp,ends))
            mesh=solve(graph,problem(graph))
            witness(self,graph,mesh)
            self.assertTrue(ends)
            self.assertFalse(fp.orthogonal)
            self.assertEqual(sum(e.kind=='gable_end' for e in graph.edges),2*len(ends))

    def test_failed_event_never_retries_quad_or_changes_roof_type(self):
        with patch('roof_generator.core.wavefront._Front.link',side_effect=UnsupportedRoofError('unresolved polygon roof event')):
            with self.assertRaisesRegex(UnsupportedRoofError,'unresolved polygon roof event'):
                generate_roof(acceptance('trapezoid'),GenerationSettings('hip'))

    def test_cap_compatibility_matches_independent_exhaustive_sets(self):
        rng=random.Random(51)
        for count in range(1,8):
            for _ in range(12):
                conflicts=tuple(pair for pair in itertools.combinations(range(count),2) if rng.random()<.35)
                blocked={v for v in range(count) if rng.random()<.15}
                feasible=[]
                for size in range(1,count+1):
                    for group in itertools.combinations(range(count),size):
                        if set(group)&blocked or any(a in group and b in group for a,b in conflicts):continue
                        feasible.append(frozenset(group))
                expected={g for g in feasible if not any(g<h for h in feasible)}
                pool=terminal_configurations(tuple(range(count)),conflicts,tuple(blocked))
                self.assertTrue(pool.complete)
                self.assertEqual({frozenset(c.selected) for c in pool.configurations},expected)
        # Square cap conflicts retain both opposite end sets; no prefix on budget.
        conflicts=((0,1),(1,2),(2,3),(0,3))
        for budget in ({'max_work':1},{'max_candidates':1}):
            pool=terminal_configurations((0,1,2,3),conflicts,**budget)
            self.assertFalse(pool.complete);self.assertEqual(pool.configurations,())

    def test_nonorthogonal_compound_is_seeded_and_transform_equivariant(self):
        raw=np.asarray(acceptance('oblique_L'))
        for kind in ('gable','hip'):
            settings=GenerationSettings(kind,seed=17,pitch=.7,eave_height=2)
            base=generate_roof(raw,settings)
            witness(self,base.mesh.graph,base.mesh,pitch=.7,eave=2/base.generation.footprint.frame.scale)
            world=sorted(tuple(np.round(base.generation.footprint.frame.world_xyz(p),8)) for p in base.mesh.vertices)
            angle=.531;rotation=np.array(((math.cos(angle),-math.sin(angle)),(math.sin(angle),math.cos(angle))))
            variants=[raw[::-1],np.roll(raw,3,axis=0),np.array([p for a,b in zip(raw,np.roll(raw,-1,axis=0))
                                                            for p in (a,(a+b)/2)])]
            for variant in variants:
                result=generate_roof(variant@rotation.T+[31,-21],GenerationSettings(
                    kind,seed=17,pitch=.7,eave_height=2,reference_direction=tuple(rotation@[1,0])))
                actual=[]
                for p in result.mesh.vertices:
                    xyz=result.generation.footprint.frame.world_xyz(p)
                    actual.append(tuple(np.round((*((np.array(xyz[:2])-[31,-21])@rotation),xyz[2]),8)))
                self.assertEqual(sorted(actual),world)
                self.assertEqual(result.generation.selected.id,base.generation.selected.id)
                self.assertEqual(result.mesh.graph.inspect()['features'],base.mesh.graph.inspect()['features'])
        domain=base.generation.interpretation.terminal_domain
        self.assertIsNone(domain)  # hip has no terminal selection domain
        domain=generate_roof(raw).generation.interpretation.terminal_domain
        self.assertEqual(len(domain.triangular_caps),2)
        # An edge between parallel neighbors is no end when they do not face it.
        self.assertTrue(set(domain.opposed_edges)-set(domain.triangular_caps))
        self.assertEqual(set(domain.blocked_caps)&set(domain.opposed_edges),set())

    def test_nonparallel_cap_and_all_eave_fallback_are_rejected_for_gable(self):
        # The sides of these ends lie 27 degrees apart.
        fp=analyze(((0,0),(12,0),(12,9),(0,3)));incidence=wavefront(fp)
        available,_,blocked=cap_domain(fp,incidence)
        edge=next(e for e in available if e in blocked)
        with self.assertRaisesRegex(UnsupportedRoofError,'opposed slope supports'):
            topology(PolygonRoof(fp,(edge,)))
        # A gable request does not become the otherwise supported triangular hip.
        with self.assertRaisesRegex(UnsupportedRoofError,'no opposed-support terminal'):
            generate_roof(((0,0),(8,0),(2,6)))

    def test_oblique_branch_keeps_two_ridges_and_two_valleys(self):
        points=((0,0),(18,0),(19.6,4),(12.6,4),(16.2,13),(12.2,13),(8.6,4),(1.6,4))
        result=generate_roof(points)
        self.assertFalse(result.generation.footprint.orthogonal)
        self.assertEqual(result.mesh.graph.inspect()['features'],
                         {'eave':5,'gable_end':6,'valley':2,'ridge':2})
        witness(self,result.mesh.graph,result.mesh)
        self.assertEqual(len(result.generation.selected.architecture.gable_edges),3)

    def test_float32_branch_uses_actual_planes_without_shape_rectification(self):
        points=np.asarray(((0,0),(18,0),(19.6,4),(12.6,4),(16.2,13),
                           (12.2,13),(8.6,4),(1.6,4)),dtype=np.float32)
        for kind in ('gable','hip'):
            result=generate_footprint_mesh(tuple((float(x),float(y),0.) for x,y in points),
                                          (tuple(range(8)),),GenerationSettings(kind))
            roof=result.roof
            witness(self,roof.mesh.graph,roof.mesh)
            self.assertFalse(roof.generation.footprint.orthogonal)
            self.assertEqual(sum(e.kind=='valley' for e in roof.mesh.graph.edges),2)
            # Core projection covers the actual quantized boundary, not an ideal T.
            self.assertLess(unary_union([Polygon(np.asarray(result.spec.vertices)[list(f),:2])
                                         for f in result.spec.faces]).symmetric_difference(Polygon(points)).area,1e-8)

    def test_eaves_that_converge_a_little_keep_their_angle_below_one_ridge(self):
        # The footprint stays as it is; the ridge between the eaves slopes a little.
        points=((0,0),(12,0),(12,4.6),(6,4.3),(6,8),(0,8))
        fp=analyze(points)
        available,_,blocked=cap_domain(fp,wavefront(fp))
        self.assertTrue(set(available)-set(blocked))
        roof=generate_roof(points)
        witness(self,roof.mesh.graph,roof.mesh)
        self.assertIn('ridge',roof.mesh.graph.inspect()['features'])
        self.assertIn('gable_end',roof.mesh.graph.inspect()['features'])

    def test_developer_inspection_uses_the_canonical_oblique_model(self):
        from python.inspect_roof import inspect
        from python.inspect_architectural_parts import fixture
        for kind in ('gable','hip'):
            data,pool=inspect(fixture('oblique_L'),17,kind)
            self.assertEqual(data['status'],'mesh')
            self.assertEqual(data['selected'],generate_roof(acceptance('oblique_L'),
                             GenerationSettings(kind,seed=17)).generation.selected.id)
            self.assertTrue(pool.valid)


if __name__=='__main__':unittest.main()
