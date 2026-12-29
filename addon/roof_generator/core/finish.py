# SPDX-License-Identifier: GPL-3.0-or-later
"""Roof body around a finished roof surface: overhang, thickness, ridge caps, walls.

The solved surface becomes the underside of the covering. Every exterior edge line
moves outward by its overhang and the planes simply continue, so the slopes, their
ridges and their valleys stay the ones that were solved. Nothing here selects a
roof or changes its topology.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

from .errors import UnsupportedRoofError
from .footprint import _intersects, area
from .solve import _spring

# Order of the material of every part.
PARTS = ('covering', 'trim', 'ridge', 'gable')
# Levels of detail: everything, without ridge caps, covering and gables only. The
# last one is also a light surface for collision.
LEVELS = 3
# Nearly parallel edges with different overhangs get a step instead of a point
# further away than this many overhangs.
STEP = 4.


@dataclass(frozen=True)
class RoofFinish:
    """Lengths in the units of the footprint.

    The defaults are those of an ordinary slate or metal roof with flat ridge
    flashing. A tiled roof has a higher ridge cap and wider overhangs.
    """
    eave_overhang: float = .45
    verge_overhang: float = .3
    thickness: float = .1
    ridge_width: float = .24
    ridge_height: float = .04
    gable_walls: bool = True

    def __post_init__(self):
        lengths = (self.eave_overhang, self.verge_overhang, self.ridge_width, self.ridge_height)
        if any(not math.isfinite(x) or x < 0 for x in (*lengths, self.thickness)) or not self.thickness:
            raise ValueError('finish lengths must be finite and not negative, the thickness positive')


@dataclass(frozen=True)
class RoofBody:
    """Faces of one roof in footprint coordinates; UVs in the same length unit."""
    vertices: tuple[tuple[float, float, float], ...]
    faces: tuple[tuple[int, ...], ...]
    parts: tuple[int, ...]
    uvs: tuple[tuple[tuple[float, float], ...], ...]
    # Share of the requested overhang for which the outline has room.
    overhang: float


def finish_roof(roof, finish=RoofFinish()):
    """Body of a generated roof with the largest overhang its outline has room for."""
    return finish_levels(roof, finish, 1)[0]


def finish_levels(roof, finish=RoofFinish(), count=LEVELS):
    """The first ``count`` levels of detail of one roof body, finest first."""
    for tenth in range(10, -1, -1):
        body = _Body(roof, finish, tenth/10)
        if body.fits():
            return tuple(body.build(level) for level in range(count))
    raise UnsupportedRoofError('the roof outline is too small for a covering')


@dataclass(frozen=True)
class _Plane:
    point: tuple[float, float]
    height: float
    inward: tuple[float, float]
    pitch: float

    def z(self, p):
        return self.height+self.pitch*((p[0]-self.point[0])*self.inward[0]+(p[1]-self.point[1])*self.inward[1])


class _Body:
    def __init__(self, roof, finish, share):
        self.fp = roof.generation.footprint
        self.graph = roof.mesh.graph
        self.points = roof.mesh.vertices
        self.finish = finish
        self.share = share
        self.scale = self.fp.frame.scale
        self.planes = _planes(roof)
        self.kinds = {e.vertices: e.kind for e in self.graph.edges}
        self.outline = {e.vertices: e.boundary.edge for e in self.graph.edges if e.boundary is not None}
        self.owner = {}
        for i, face in enumerate(self.graph.faces):
            for a, b in zip(face.loop, face.loop[1:]+face.loop[:1]):
                self.owner[a, b] = i
        self.lines = {}
        for (a, b), index in self.owner.items():
            line = self.line(a, b, index)
            if line is not None:
                self.lines[a, b] = line
        # Moved points of every vertex on a free edge: where the edge before it
        # ends, and where the edge after it starts.
        before = {b: (a, b) for a, b in self.lines}
        after = {a: (a, b) for a, b in self.lines}
        self.moved = {v: self.move(v, before.get(v), after.get(v)) for v in {*before, *after}}

    def line(self, a, b, index):
        """Outward normal and overhang of a free edge of a slope, or None."""
        if self.graph.faces[index].upright:
            return None
        kind = self.kinds[tuple(sorted((a, b)))]
        p, q = self.points[a], self.points[b]
        if kind == 'verge':
            upright = self.graph.faces[self.owner[b, a]].start
            # The gable must stand clear above the slope below it.
            reach = min(self.finish.verge_overhang/self.scale, .8*upright.rise)*self.share
            return tuple(-x for x in upright.inward), reach
        edge = self.outline.get(tuple(sorted((a, b))))
        if edge is None:
            return None
        p, q = self.fp.vertices[edge], self.fp.vertices[self.fp.following[edge]]
        size = math.dist(p, q)
        normal = ((q[1]-p[1])/size, (p[0]-q[0])/size)
        roles = {k for pair, k in self.kinds.items() if self.outline.get(pair) == edge}
        reach = (0. if kind == 'wall' else self.finish.verge_overhang if 'gable_end' in roles
                 else self.finish.eave_overhang)
        return normal, reach/self.scale*self.share

    def move(self, v, before, after):
        p = self.points[v][:2]
        if before is None or after is None:
            # A verge ends on the slope below: follow the level line of its slope.
            pair = before or after
            normal, reach = self.lines[pair]
            x, y = self.planes[self.owner[pair]].inward
            level = (-y, x) if -y*normal[0]+x*normal[1] > 0 else (y, -x)
            step = reach/(level[0]*normal[0]+level[1]*normal[1])
            q = p[0]+step*level[0], p[1]+step*level[1]
            return (p, q) if before is None else (q, p)
        (m, r), (n, s) = self.lines[before], self.lines[after]
        turn = m[0]*n[1]-m[1]*n[0]
        if self.outline.get(tuple(sorted(before))) != self.outline.get(tuple(sorted(after))) or \
                self.outline.get(tuple(sorted(before))) is None and abs(turn) > 1e-9:
            if abs(r-s) <= 1e-12 and m[0]*n[0]+m[1]*n[1] > -.5:
                k = r/(1+m[0]*n[0]+m[1]*n[1])
                q = p[0]+k*(m[0]+n[0]), p[1]+k*(m[1]+n[1])
                return q, q
            if abs(turn) > 1e-9:
                q = p[0]+(r*n[1]-s*m[1])/turn, p[1]+(s*m[0]-r*n[0])/turn
                if math.dist(p, q) <= STEP*max(r, s) or not max(r, s):
                    return q, q
            return tuple((p[0]+d*k[0], p[1]+d*k[1]) for k, d in ((m, r), (n, s)))
        # Along one line the crease between the two slopes runs on.
        first, second = self.planes[self.owner[before]], self.planes[self.owner[after]]
        along = -m[1], m[0]
        q = p[0]+r*m[0], p[1]+r*m[1]
        slip = sum((first.pitch*first.inward[k]-second.pitch*second.inward[k])*along[k] for k in (0, 1))
        if abs(slip) > 1e-9:
            t = (second.z(q)-first.z(q))/slip
            q = q[0]+t*along[0], q[1]+t*along[1]
        return q, q

    def fits(self):
        """Every free edge keeps its direction and no two of them cross."""
        edges = []
        for a, b in self.lines:
            p, q = self.moved[a][1], self.moved[b][0]
            u = self.points[b][0]-self.points[a][0], self.points[b][1]-self.points[a][1]
            if (q[0]-p[0])*u[0]+(q[1]-p[1])*u[1] <= 1e-6*(u[0]**2+u[1]**2):
                return False
            if self.kinds[tuple(sorted((a, b)))] != 'verge':
                edges.append((p, q))
        for v, (p, q) in self.moved.items():
            if math.dist(p, q) > 1e-9 and self.graph.vertices[v].boundary is not None:
                edges.append((p, q))
        for i, (a, b) in enumerate(edges):
            for c, d in edges[:i]:
                if min(math.dist(p, q) for p in (a, b) for q in (c, d)) > 1e-9 and _intersects(a, b, c, d):
                    return False
        return True

    def build(self, level):
        self.vertices, self.faces, self.parts, self.uvs = [], [], [], []
        self.ids = {}
        for index, face in enumerate(self.graph.faces):
            if face.upright:
                if self.finish.gable_walls:
                    self.wall([self.points[v] for v in face.loop])
            else:
                self.cover(index, face)
        if level < 2:
            for a, b in self.lines:
                self.edge(a, b)
        if level < 1 and self.finish.ridge_height and self.finish.ridge_width:
            for pair, kind in self.kinds.items():
                if kind in ('ridge', 'hip'):
                    self.cap(*pair)
        if self.finish.gable_walls:
            self.gables()
        world = self.fp.frame.world_xyz
        return RoofBody(tuple(world(p) for p in self.vertices), tuple(self.faces), tuple(self.parts),
                        tuple(self.uvs), self.share)

    def add(self, part, points, uvs):
        """One face; points at one place in one part are one vertex."""
        loop, shown = [], []
        for p, uv in zip(points, uvs):
            key = part, *(round(x, 9) for x in p)
            if key not in self.ids:
                self.ids[key] = len(self.vertices)
                self.vertices.append(tuple(p))
            if self.ids[key] not in loop:
                loop.append(self.ids[key])
                shown.append(tuple(x*self.scale for x in uv))
        if len(loop) >= 3:
            self.faces.append(tuple(loop))
            self.parts.append(PARTS.index(part))
            self.uvs.append(tuple(shown))

    def raised(self, p, plane):
        return p[0], p[1], plane.z(p)+self.finish.thickness/self.scale

    def cover(self, index, face):
        plane = self.planes[index]
        points = []
        for i, v in enumerate(face.loop):
            before, after = (face.loop[i-1], v), (v, face.loop[(i+1) % len(face.loop)])
            if v not in self.moved:
                points.append(self.points[v][:2])
                continue
            start, end = self.moved[v]
            on = [before in self.lines, after in self.lines]
            if self.graph.vertices[v].boundary is None:
                # The slope below a gable keeps its place, those above it move.
                points += [start, end] if any(on) else [self.points[v][:2]]
            else:
                # The crease between two slopes ends at the wall, not at the step.
                points += [start if on[0] else self.home(v), end if on[1] else self.home(v)]
        (x, y), slope = plane.inward, math.sqrt(1+plane.pitch**2)
        low = min(p[0]*x+p[1]*y for p in points)
        self.add('covering', [self.raised(p, plane) for p in points],
                 [(p[0]*y-p[1]*x, (p[0]*x+p[1]*y-low)*slope) for p in points])

    def home(self, v):
        """End of a crease: the moved point, or the nearer one beside a step."""
        p = self.points[v][:2]
        return min(self.moved.get(v, (p,)), key=lambda q: math.dist(p, q))

    def edge(self, a, b):
        """Side of the covering and the underside of its overhang."""
        kind, plane = self.kinds[tuple(sorted((a, b)))], self.planes[self.owner[a, b]]
        p, q = self.points[a][:2], self.points[b][:2]
        start, end = self.moved[a][1], self.moved[b][0]
        if kind == 'wall':
            # Only what reaches past the higher storey is visible.
            for u, v in ((start, p), (q, end)):
                if (v[0]-u[0])*(q[0]-p[0])+(v[1]-u[1])*(q[1]-p[1]) > 1e-12:
                    self.side(u, v, plane)
            return
        self.side(start, end, plane)
        for v, first, second in ((a, p, start), (b, end, q)):
            if self.graph.vertices[v].boundary is None and len(set(self.moved[v])) == 2:
                self.side(first, second, plane)
        lower = [(*u, plane.z(u)) for u in (p, q, end, start)]
        self.add('trim', lower, [u[:2] for u in lower])

    def side(self, p, q, plane):
        t = self.finish.thickness/self.scale
        length = math.dist(p, q)
        self.add('trim', [(*p, plane.z(p)), (*q, plane.z(q)), (*q, plane.z(q)+t), (*p, plane.z(p)+t)],
                 [(0., 0.), (length, 0.), (length, t), (0., t)])

    def cap(self, a, b):
        """Straight ridge cap over the crease between two slopes."""
        planes = [self.planes[self.owner[a, b]], self.planes[self.owner[b, a]]]
        ends = [self.home(v) for v in (a, b)]
        length = math.dist(*ends)
        if length < 1e-9:
            return
        half, high = self.finish.ridge_width/2/self.scale, self.finish.ridge_height/self.scale
        u = tuple((ends[1][k]-ends[0][k])/length for k in (0, 1))
        left = -u[1], u[0]
        # A level cap runs over the ends of the hip caps that meet it.
        level = self.kinds[tuple(sorted((a, b)))] == 'ridge'
        reach = [half if level and v not in self.moved else 0. for v in (a, b)]
        ends = [tuple(ends[0][k]-reach[0]*u[k] for k in (0, 1)), tuple(ends[1][k]+reach[1]*u[k] for k in (0, 1))]
        crease = [self.raised(p, planes[0])[2] for p in ends]
        sections = []
        for p, z in zip(ends, crease):
            sides = [tuple(p[k]+s*half*left[k] for k in (0, 1)) for s in (1, -1)]
            low = [min(z, self.raised(q, plane)[2]) for q, plane in zip(sides, planes)]
            top = [tuple(p[k]+s*.7*half*left[k] for k in (0, 1)) for s in (-1, 1)]
            sections.append([(*sides[0], low[0]), (*sides[1], low[1]),
                             *((*q, z+high) for q in top)])
        first, second = sections
        self.add('ridge', first, [(p[0], p[1]) for p in ((-half, 0.), (half, 0.), (.7*half, high), (-.7*half, high))])
        self.add('ridge', second[::-1], [(-.7*half, high), (.7*half, high), (half, 0.), (-half, 0.)])
        across = 0.
        for i, j in ((1, 2), (2, 3), (3, 0)):
            width = math.dist(first[i], first[j])
            self.add('ridge', [first[i], second[i], second[j], first[j]],
                     [(0., across), (length, across), (length, across+width), (0., across+width)])
            across += width

    def gables(self):
        """Close every part of the outline that lies above the eaves."""
        base = min(p[2] for p in self.points)
        chains = defaultdict(list)
        for (a, b) in self.lines:
            pair = tuple(sorted((a, b)))
            if self.kinds[pair] not in ('wall', 'verge'):
                chains[self.outline[pair]].append((a, b))
        for edge, pairs in chains.items():
            p, q = self.fp.vertices[edge], self.fp.vertices[self.fp.following[edge]]
            along = q[0]-p[0], q[1]-p[1]
            pairs.sort(key=lambda e: self.points[e[0]][0]*along[0]+self.points[e[0]][1]*along[1])
            top = [self.points[v] for v in (pairs[0][0], *(b for _, b in pairs))]
            if max(u[2] for u in top)-base > 1e-9:
                self.wall([(*top[0][:2], base), (*top[-1][:2], base), *reversed(top)])

    def wall(self, points):
        (x, y, _), (u, v, _) = points[0], points[1]
        size = math.hypot(u-x, v-y)
        base = min(p[2] for p in self.points)
        self.add('gable', points, [(((p[0]-x)*(u-x)+(p[1]-y)*(v-y))/size, p[2]-base) for p in points])


def _planes(roof):
    """Plane of every slope, exactly as it was declared to the solver."""
    graph, mesh = roof.mesh.graph, roof.mesh
    planes = {face: _Plane(origin[:2], origin[2], inward, pitch)
              for face, origin, inward, pitch in roof.generation.geometry_problem.slope_constraints}
    for i, face in enumerate(graph.faces):
        if i in planes or face.upright:
            continue
        low = min((mesh.vertices[v] for v in face.loop), key=lambda p: p[2])
        if graph.roof_type == 'flat':
            a, b = graph.outline[0], graph.outline[graph.following[0]]
            size = math.dist(a, b)
            planes[i] = _Plane(low[:2], low[2], (-(b[1]-a[1])/size, (b[0]-a[0])/size), 0.)
        else:
            planes[i] = _Plane(low[:2], low[2], _spring(graph, face)[1], roof.generation.settings.pitch)
    return planes
