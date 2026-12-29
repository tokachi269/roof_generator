# SPDX-License-Identifier: GPL-3.0-or-later
"""Complete global roof incidence from resolved exterior intent; no Cell primitives."""
from collections import defaultdict
from dataclasses import dataclass
import math
from . import graph as graph_api
from .footprint import Footprint
from .errors import UnsupportedRoofError
from .provenance import BoundaryPoint
from .roof_intent import CONVERGENCE, opposed_supports
from .roof_types import ROOF_TYPES
from .wavefront import TOUCH, rings, wavefront, without_holes


@dataclass(frozen=True)
class PolygonRoof:
    """Resolved continuous roof model on the actual whole polygon support.

    ``gable_edges`` are the selected ends; every other exterior edge is an eave, or
    the wall of a higher storey. A roof leaning on a wall needs no selected end.
    ``changes`` gives the horizontal run at which a selected end starts or stops
    being a gable, ``fold`` the run at which all slopes change their pitch. A roof
    of one plane has the direction in which it ``climbs`` instead of ends.
    There are no internal Cell caps or partition-derived junction obligations.
    Rectangle interpretations may guide the ends, but are not independent parts.
    """
    footprint: Footprint
    gable_edges: tuple[int, ...]
    roof_type: str = 'gable'
    changes: tuple[tuple[int, float], ...] = ()
    fold: float | None = None
    climbs: tuple[float, float] | None = None

    def __post_init__(self):
        n = len(self.footprint.vertices)
        kind = ROOF_TYPES.get(self.roof_type)
        if kind is None or \
           (kind.ends and not self.gable_edges and not self.footprint.walls) or \
           (not kind.ends and self.gable_edges) or \
           tuple(sorted(set(self.gable_edges))) != self.gable_edges or \
           set(self.gable_edges) & set(self.footprint.walls) or \
           any(isinstance(e,bool) or not isinstance(e,int) or not 0<=e<n for e in self.gable_edges):
            raise UnsupportedRoofError('polygon roof requires explicit gable ends or all-eave hip intent')
        if tuple(e for e, _ in self.changes) != (self.gable_edges if kind.changes else ()) or \
           (self.fold is None) == kind.fold or (self.climbs is None) != (self.roof_type != 'shed'):
            raise UnsupportedRoofError('polygon roof does not declare what its type changes')

    def role(self, edge):
        """What an exterior edge is where the roof starts."""
        if edge in self.footprint.walls:
            return 'wall'
        if self.climbs is not None:
            x, y = _across(self.footprint, edge)
            along = x*self.climbs[0]+y*self.climbs[1]
            return 'eave' if along > math.sqrt(.5)-1e-9 else 'crest' if along < 1e-9-math.sqrt(.5) else 'gable_end'
        gable = edge in self.gable_edges and ROOF_TYPES[self.roof_type].gable_first
        return 'gable_end' if gable else 'eave'

    def inspect(self):
        return {'model':('continuous polygon roof with terminal gable ends' if self.gable_edges
                         else 'continuous polygon roof with all-eave hip intent'
                         if not ROOF_TYPES[self.roof_type].plane else 'one plane over the whole polygon'),
                'regions':[self.footprint.vertices],
                'ends':[{'edge':e,'kind':self.role(e)}
                        for e in range(len(self.footprint.vertices))],
                'authority':'polygon support and resolved exterior ends; no Cell roof primitives'}


def topology(structure, *, max_work=65536):
    """Graph of the roof whose edge roles are declared by the model."""
    if not isinstance(structure, PolygonRoof):
        raise TypeError('polygon topology requires a resolved PolygonRoof model')
    fp = structure.footprint
    kind = ROOF_TYPES[structure.roof_type]
    if kind.plane:
        return _plane(structure)
    if not all(opposed_supports(fp, edge) for edge in structure.gable_edges):
        raise UnsupportedRoofError('gable end is not bounded by opposed slope supports')
    roof = wavefront(fp, structure.gable_edges if kind.gable_first else (),
                     changes=structure.changes, fold=structure.fold, max_work=max_work)
    n = len(fp.vertices)
    faces = [graph_api.RoofFace(s.loop, (0,), s.eaves, s.support, s.start) for s in roof.slopes]
    roles = tuple('corner' if i < n else 'ridge_end' if i in roof.boundary else 'junction'
                  for i in range(len(roof.points)))
    return _graph(structure, roof.points, roof.boundary, roles, faces)


def _plane(structure):
    """One plane; only an outline around a storey needs more than one face."""
    fp = structure.footprint
    points = fp.vertices
    if structure.climbs is None:
        start = None
    else:
        x, y = structure.climbs
        # The lowest corner lies at the height of the eaves.
        start = graph_api.FaceStart(min(points, key=lambda p: p[0]*x+p[1]*y), (x, y), 0.)
    faces = []
    for loop in without_holes(rings(fp.following), points):
        eaves = tuple(sorted(a for a, b in zip(loop, loop[1:]+loop[:1])
                             if b == fp.following[a] and structure.role(a) == 'eave'))
        faces.append(graph_api.RoofFace(loop, (0,), eaves, None, start))
    corners = {i: BoundaryPoint(i, 0.) for i in range(len(points))}
    return _graph(structure, points, corners, ('corner',)*len(points), faces)


def _graph(structure, points, boundary, roles, faces):
    fp = structure.footprint
    owners = defaultdict(list)
    for face in faces:
        for a, b in zip(face.loop, face.loop[1:]+face.loop[:1]):
            owners[tuple(sorted((a, b)))].append((face, a, b))
    semantics = {pair: _meaning(structure, points, boundary, pair, items) for pair, items in owners.items()}
    return graph_api.make_graph(fp.vertices, fp.source_edges, points, boundary, roles,
                                faces, semantics, structure.roof_type, fp.following)


def _meaning(structure, points, boundary, pair, owners):
    fp = structure.footprint
    if len(owners) == 1:
        span = graph_api.boundary_span(fp.vertices, fp.source_edges,
                                       *(boundary[v] for v in pair), fp.following)
        role = structure.role(span.edge)
        face = owners[0][0]
        # Where the end of a half-hip starts to climb it has an eave of its own.
        if role == 'gable_end' and structure.changes and \
                math.dist(_inward(fp, face), _across(fp, span.edge)) < 1e-6:
            return 'eave'
        return role
    if len(owners) != 2:
        raise UnsupportedRoofError('roof has nonmanifold face incidence')
    (first, a, b), (second, _, _) = owners
    if structure.roof_type == 'flat':
        return 'seam'
    p, q = _inward(fp, first), _inward(fp, second)
    if first.upright or second.upright:
        return 'gable_foot' if math.dist(p, q) < 1e-6 else 'verge'
    if math.dist(p, (-q[0], -q[1])) <= CONVERGENCE:
        return 'ridge'
    if math.dist(p, q) < 1e-8:
        below = [structure.fold is not None and (0. if f.start is None else f.start.rise) < structure.fold-TOUCH
                 for f in (first, second)]
        return 'fold' if below[0] != below[1] else 'seam'
    # The first face lies to the left of a -> b, so the inward normals decide
    # whether its slope rises toward this crease or falls into it.
    dx, dy = points[b][0]-points[a][0], points[b][1]-points[a][1]
    return 'hip' if (q[0]-p[0])*(-dy)+(q[1]-p[1])*dx > 0 else 'valley'


def _inward(fp, face):
    return face.start.inward if face.start is not None else _across(fp, face.support)


def _across(fp, edge):
    """Unit normal of an exterior edge, pointing onto the roof."""
    a, b = fp.vertices[edge], fp.vertices[fp.following[edge]]
    size = math.dist(a, b)
    return -(b[1]-a[1])/size, (b[0]-a[0])/size
