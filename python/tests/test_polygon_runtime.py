# SPDX-License-Identifier: GPL-3.0-or-later
"""The runtime publisher consumes explicit whole-polygon models upstream."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'addon'))
from roof_generator.core.footprint import analyze
from roof_generator.core.polygon_roof import PolygonRoof,topology
from roof_generator.core.wavefront import wavefront,WavefrontBudget
from roof_generator.core.solve import problem,solve
from roof_generator.core.errors import UnsupportedRoofError


class PolygonRuntime(unittest.TestCase):
    def test_models_reuse_the_same_immutable_layout_as_end_recommendations(self):
        from roof_generator.core import polygon_generation as producer
        from roof_generator.core.generation import GenerationSettings
        from python.inspect_architectural_parts import fixture

        with patch.object(producer, 'member_layout', wraps=producer.member_layout) as layouts:
            pool = producer.candidates(analyze(fixture('grid_20')['footprint']), GenerationSettings())
        self.assertEqual(len(pool.valid), 8)
        self.assertEqual(layouts.call_count, len(pool.interpretation.guides))

    def test_explicit_polygon_model_keeps_graph_fixed_through_pitch_and_height(self):
        fp=analyze([(0,0),(12,0),(12,6),(0,6)])
        data=wavefront(fp)
        caps=tuple(s.eaves[0] for s in data.slopes if len(s.loop)==3)
        model=PolygonRoof(fp,caps)
        graph=topology(model)
        with self.assertRaises(TypeError):topology(fp)
        for pitch in (.2,.5,.8):
            mesh=solve(graph,problem(graph,pitch,2/fp.frame.scale))
            self.assertIs(mesh.graph,graph)
            self.assertEqual(mesh.faces,tuple(f.loop for f in graph.faces))
            self.assertEqual(sum(e.kind=='valley' for e in graph.edges),0)
        self.assertEqual(len(graph.faces),2)
        self.assertEqual(model.inspect()['regions'],[fp.vertices])
        self.assertEqual({v.cells for v in graph.vertices},{(0,)})

    def test_shared_event_requires_explicit_compatible_ends_without_automatic_hip_repair(self):
        fp=analyze([(0,0),(10,0),(10,10),(0,10)])
        for ends in ((0,2),(1,3)):
            graph=topology(PolygonRoof(fp,ends))
            self.assertEqual(sum(e.kind=='ridge' for e in graph.edges),1)
            self.assertEqual(sum(e.kind=='hip' for e in graph.edges),0)
            self.assertIs(solve(graph,problem(graph)).graph,graph)
        # Two adjacent ends stay two ends: neither is turned back into a hip.
        graph=topology(PolygonRoof(fp,(0,1)))
        self.assertEqual({f.support for f in graph.faces},{2,3})
        mesh=solve(graph,problem(graph,.5))
        # The corner between the two walls is the high point, not an eave corner.
        self.assertEqual([round(p[2]*fp.frame.scale,9) for p in mesh.vertices],[0,5,0,0])
        with self.assertRaises(UnsupportedRoofError):PolygonRoof(fp,())

    def test_budget_stops_and_threaded_incidence_is_deterministic(self):
        fp=analyze([(0,0),(12,0),(12,6),(0,6)])
        with self.assertRaises(WavefrontBudget):wavefront(fp,max_work=1)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results=list(executor.map(lambda _:wavefront(fp),range(8)))
        self.assertTrue(all(result==results[0] for result in results))


if __name__=='__main__':unittest.main()
