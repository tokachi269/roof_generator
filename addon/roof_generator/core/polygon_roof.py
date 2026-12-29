# SPDX-License-Identifier: GPL-3.0-or-later
"""Complete global roof incidence from resolved exterior intent; no Cell primitives."""
from collections import defaultdict
from dataclasses import dataclass
import math
from . import graph as graph_api
from .footprint import Footprint
from .errors import UnsupportedRoofError
from .roof_intent import opposed_supports
from .wavefront import wavefront


@dataclass(frozen=True)
class PolygonRoof:
    """Resolved continuous roof model on the actual whole polygon support.

    Every exterior edge is explicitly an eave or a gable end; the edges against a
    higher storey are walls. A roof leaning on a wall needs no gable end. There are no
    internal Cell caps or partition-derived junction obligations. Rectangle
    interpretations may guide these ends, but are not independent roof parts.
    """
    footprint: Footprint
    gable_edges: tuple[int, ...]
    roof_type: str = 'gable'

    def __post_init__(self):
        n = len(self.footprint.vertices)
        if self.roof_type not in ('gable','hip') or \
           (self.roof_type == 'gable' and not self.gable_edges and not self.footprint.walls) or \
           (self.roof_type == 'hip' and self.gable_edges) or \
           tuple(sorted(set(self.gable_edges))) != self.gable_edges or \
           set(self.gable_edges) & set(self.footprint.walls) or \
           any(isinstance(e,bool) or not isinstance(e,int) or not 0<=e<n for e in self.gable_edges):
            raise UnsupportedRoofError('polygon roof requires explicit gable ends or all-eave hip intent')

    def role(self, edge):
        return ('gable' if edge in self.gable_edges else
                'wall' if edge in self.footprint.walls else 'eave')

    def inspect(self):
        return {'model':('continuous polygon roof with terminal gable ends' if self.roof_type=='gable'
                         else 'continuous polygon roof with all-eave hip intent'),
                'regions':[self.footprint.vertices],
                'ends':[{'edge':e,'shape':self.role(e)}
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
    faces = [graph_api.RoofFace(s.loop, (0,), s.eaves, s.support, s.wall_slope) for s in roof.slopes]
    roles = tuple('corner' if i < n else 'ridge_end' if i in roof.boundary else 'junction'
                  for i in range(len(roof.points)))
    owners = defaultdict(list)
    for face in faces:
        for a, b in zip(face.loop, face.loop[1:]+face.loop[:1]):
            owners[tuple(sorted((a, b)))].append((_inward(fp, face), a, b))
    semantics = {pair: _meaning(structure, roof, pair, items) for pair, items in owners.items()}
    return graph_api.make_graph(fp.vertices, fp.source_edges, roof.points, roof.boundary, roles,
                                faces, semantics, structure.roof_type, fp.following)


def _meaning(structure, roof, pair, owners):
    fp, points = structure.footprint, roof.points
    if len(owners) == 1:
        span = graph_api.boundary_span(fp.vertices, fp.source_edges,
                                       *(roof.boundary[v] for v in pair), fp.following)
        role = structure.role(span.edge)
        return 'gable_end' if role == 'gable' else role
    if len(owners) != 2:
        raise UnsupportedRoofError('roof has nonmanifold face incidence')
    (p, a, b), (q, _, _) = owners
    if abs(p[0]*q[0]+p[1]*q[1]+1) < 1e-8:
        return 'ridge'
    if math.dist(p, q) < 1e-8:
        return 'seam'
    # The first face lies to the left of a -> b, so the inward normals decide
    # whether its slope rises toward this crease or falls into it.
    dx, dy = points[b][0]-points[a][0], points[b][1]-points[a][1]
    return 'hip' if (q[0]-p[0])*(-dy)+(q[1]-p[1])*dx > 0 else 'valley'


def _inward(fp, face):
    if face.wall_slope is not None:
        return face.wall_slope.inward
    a, b = fp.vertices[face.support], fp.vertices[fp.following[face.support]]
    size = math.dist(a, b)
    return -(b[1]-a[1])/size, (b[0]-a[0])/size
