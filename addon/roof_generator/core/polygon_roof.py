# SPDX-License-Identifier: GPL-3.0-or-later
"""Complete global roof incidence from resolved exterior intent; no Cell primitives."""
from collections import defaultdict
from dataclasses import dataclass
import math
from . import graph as graph_api
from .footprint import Footprint
from .errors import UnsupportedRoofError
from .roof_intent import opposed_supports
from .wavefront import TOUCH, wavefront


@dataclass(frozen=True)
class PolygonRoof:
    """Resolved continuous roof model on the actual whole polygon support.

    Every exterior edge is explicitly an eave or a gable end. There are no
    internal Cell caps or partition-derived junction obligations. Rectangle
    interpretations may guide these ends, but are not independent roof parts.
    """
    footprint: Footprint
    gable_edges: tuple[int, ...]
    roof_type: str = 'gable'

    def __post_init__(self):
        n = len(self.footprint.vertices)
        if self.roof_type not in ('gable','hip') or \
           (self.roof_type == 'gable' and not self.gable_edges) or \
           (self.roof_type == 'hip' and self.gable_edges) or \
           tuple(sorted(set(self.gable_edges))) != self.gable_edges or \
           any(isinstance(e,bool) or not isinstance(e,int) or not 0<=e<n for e in self.gable_edges):
            raise UnsupportedRoofError('polygon roof requires explicit gable ends or all-eave hip intent')

    def inspect(self):
        return {'model':('continuous polygon roof with terminal gable ends' if self.roof_type=='gable'
                         else 'continuous polygon roof with all-eave hip intent'),
                'regions':[self.footprint.vertices],
                'ends':[{'edge':e,'shape':'gable' if e in self.gable_edges else 'eave'}
                        for e in range(len(self.footprint.vertices))],
                'authority':'polygon support and resolved exterior ends; no Cell roof primitives'}


def topology(structure, *, max_work=65536):
    """Graph of the roof whose edge roles are declared by the model."""
    if not isinstance(structure, PolygonRoof):
        raise TypeError('polygon topology requires a resolved PolygonRoof model')
    fp = structure.footprint
    if not all(opposed_supports(fp, edge) for edge in structure.gable_edges):
        raise UnsupportedRoofError('gable end is not bounded by opposed slope supports')
    roof = wavefront(fp, structure.gable_edges, max_work=max_work)
    n = len(fp.vertices)
    faces = [graph_api.RoofFace(s.loop, (0,), s.eaves, s.eaves[0]) for s in roof.slopes]
    roles = tuple('corner' if i < n else 'ridge_end' if i in roof.boundary else 'junction'
                  for i in range(len(roof.points)))
    owners = defaultdict(list)
    for face in faces:
        for a, b in zip(face.loop, face.loop[1:]+face.loop[:1]):
            owners[tuple(sorted((a, b)))].append((face.support, a, b))
    semantics = {pair: _meaning(fp, roof.points, items) for pair, items in owners.items()}
    return graph_api.make_graph(fp.vertices, fp.source_edges, roof.points, roof.boundary, roles,
                                faces, semantics, structure.roof_type)


def _meaning(fp, points, owners):
    support, a, b = owners[0]
    n = len(fp.vertices)
    if len(owners) == 1:
        p, q = fp.vertices[support], fp.vertices[(support+1) % n]
        along = math.dist(p, q)
        off = max(abs((points[v][0]-p[0])*(q[1]-p[1])-(points[v][1]-p[1])*(q[0]-p[0])) for v in (a, b))
        return 'eave' if off <= TOUCH*along else 'gable_end'
    if len(owners) != 2:
        raise UnsupportedRoofError('roof has nonmanifold face incidence')
    p, q = (_inward(fp, item[0]) for item in owners)
    if abs(p[0]*q[0]+p[1]*q[1]+1) < 1e-8:
        return 'ridge'
    # The first face lies to the left of a -> b, so the inward normals decide
    # whether its slope rises toward this crease or falls into it.
    dx, dy = points[b][0]-points[a][0], points[b][1]-points[a][1]
    return 'hip' if (q[0]-p[0])*(-dy)+(q[1]-p[1])*dx > 0 else 'valley'


def _inward(fp, edge):
    a, b = fp.vertices[edge], fp.vertices[(edge+1) % len(fp.vertices)]
    size = math.dist(a, b)
    return -(b[1]-a[1])/size, (b[0]-a[0])/size
