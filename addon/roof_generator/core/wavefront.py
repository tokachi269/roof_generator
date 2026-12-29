# SPDX-License-Identifier: GPL-3.0-or-later
"""Roof incidence from the role of every exterior edge.

Every edge line moves inward together: an eave at unit speed, a gable end not at
all. The front is a set of closed cycles of moving fragments. Whenever fragments
touch, one operation applies to the whole front, whatever caused the contact:

1. cut every fragment at every point lying on it;
2. remove intervals where two fragments meet face to face (they form a ridge);
3. reconnect the remaining intervals at each point around the kept interior.

A slope is the area its edge line has swept, so it always reaches its own eave.
There is no separate collapse, split or gable case, and no outline name.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

from .errors import UnsupportedRoofError, GenerationIssue
from .footprint import EPS
from .provenance import BoundaryPoint

# Positions closer than this are one point, in perimeter-normalized units.
TOUCH = 8 * EPS


class WavefrontBudget(UnsupportedRoofError):
    """An unfinished incidence search must never supply a selectable prefix."""


def _event(message):
    return UnsupportedRoofError('unresolved polygon roof event: '+message,
                                issues=(GenerationIssue('topology', 'wavefront_event'),))


@dataclass(frozen=True)
class Slope:
    loop: tuple[int, ...]
    eaves: tuple[int, ...]


@dataclass(frozen=True)
class Wavefront:
    points: tuple[tuple[float, float], ...]
    slopes: tuple[Slope, ...]
    # Location of every point on the outline; corners come first, in order.
    boundary: dict[int, BoundaryPoint]
    work: int


@dataclass(frozen=True)
class Support:
    """One moving line. Edges on the same line with the same role share it."""
    normal: tuple[float, float]
    offset: float
    speed: float
    edges: tuple[int, ...]

    @property
    def direction(self):
        return self.normal[1], -self.normal[0]


@dataclass(frozen=True, eq=False)
class Corner:
    """Meeting point of two consecutive fragments since its last contact."""
    before: int
    after: int
    node: int
    start: tuple[float, float]
    time: float
    velocity: tuple[float, float]

    def at(self, time):
        t = time-self.time
        return self.start[0]+t*self.velocity[0], self.start[1]+t*self.velocity[1]


def wavefront(fp, gable_edges=(), *, max_work=65536):
    if max_work < 1:
        raise ValueError('positive wavefront work budget required')
    return _Front(fp, frozenset(gable_edges), max_work).run()


class _Front:
    def __init__(self, fp, gables, max_work):
        self.outline = fp.vertices
        self.gables = gables
        self.max_work = max_work
        self.work = 0
        self.nodes = list(fp.vertices)
        self.supports, owner = _supports(fp.vertices, gables)
        # Oriented patch border per support, interior on the left.
        self.borders = defaultdict(set)
        n = len(fp.vertices)
        for i in range(n):
            self.border(owner[i], i, (i+1) % n)
        # A cycle lists corners; fragment i runs from corner i to corner i+1.
        self.cycles = [[self.corner(owner[i-1], owner[i], i, 0.) for i in range(n)]]

    def corner(self, before, after, node, time):
        f, g = self.supports[before], self.supports[after]
        dot = f.normal[0]*g.normal[0]+f.normal[1]*g.normal[1]
        if f.speed == g.speed and dot > -.5:
            # Well conditioned even for almost collinear neighbors.
            k = f.speed/(1+dot)
            velocity = (k*(f.normal[0]+g.normal[0]), k*(f.normal[1]+g.normal[1]))
        else:
            det = _cross(f.normal, g.normal)
            if abs(det) < 1e-12:
                raise _event('parallel fragments remain connected')
            velocity = ((f.speed*g.normal[1]-g.speed*f.normal[1])/det,
                        (g.speed*f.normal[0]-f.speed*g.normal[0])/det)
        return Corner(before, after, node, self.nodes[node], time, velocity)

    def border(self, support, a, b):
        if a == b:
            return
        edges = self.borders[support]
        if (b, a) in edges:
            edges.remove((b, a))
        elif (a, b) in edges:
            raise _event('slope border is used twice')
        else:
            edges.add((a, b))

    def run(self):
        time = 0.
        while self.cycles:
            time = self.next_contact(time)
            self.resolve(time)
        return self.result()

    def tick(self, amount):
        self.work += amount
        if self.work > self.max_work:
            raise WavefrontBudget('roof wavefront work budget exhausted',
                                  issues=(GenerationIssue('topology', 'wavefront_incomplete'),))

    def next_contact(self, now):
        fragments = []
        reflex = []
        for cycle in self.cycles:
            places = [c.at(now) for c in cycle]
            for i, corner in enumerate(cycle):
                j = (i+1) % len(cycle)
                fragments.append((self.supports[corner.after], places[i], corner, places[j], cycle[j]))
                if _cross(self.supports[corner.before].direction, self.supports[corner.after].direction) < 0:
                    reflex.append((places[i], corner))
        self.tick(len(fragments))
        best = math.inf
        for support, p, a, q, b in fragments:
            dx, dy = support.direction
            length = (q[0]-p[0])*dx+(q[1]-p[1])*dy
            rate = (b.velocity[0]-a.velocity[0])*dx+(b.velocity[1]-a.velocity[1])*dy
            if rate < 0 and length < -rate*best:
                best = max(0., length/-rate)
        # Only a corner pointing into the interior can reach a fragment before
        # the fragments next to it vanish.
        for place, corner in reflex:
            for support, p, a, q, b in fragments:
                if a is corner or b is corner:
                    continue
                nx, ny = support.normal
                gap = nx*place[0]+ny*place[1]-support.offset-support.speed*now
                rate = nx*corner.velocity[0]+ny*corner.velocity[1]-support.speed
                if gap <= TOUCH or rate >= 0 or gap >= -rate*best:
                    continue
                t = gap/-rate
                x, y = place[0]+t*corner.velocity[0], place[1]+t*corner.velocity[1]
                dx, dy = support.direction
                lo = (x-p[0]-t*a.velocity[0])*dx+(y-p[1]-t*a.velocity[1])*dy
                hi = (q[0]+t*b.velocity[0]-x)*dx+(q[1]+t*b.velocity[1]-y)*dy
                if lo >= -TOUCH and hi >= -TOUCH:
                    best = t
        if best == math.inf:
            raise UnsupportedRoofError('gable ends leave part of the footprint without a slope',
                                       issues=(GenerationIssue('topology', 'unsloped_region'),))
        return now+best

    def resolve(self, time):
        places = []
        members = []

        def locate(p):
            for i, q in enumerate(places):
                if abs(p[0]-q[0]) <= TOUCH and math.dist(p, q) <= TOUCH:
                    return i
            places.append(p)
            members.append([])
            return len(places)-1

        cycles = []
        for cycle in self.cycles:
            spots = [locate(c.at(time)) for c in cycle]
            for spot, corner in zip(spots, cycle):
                members[spot].append(corner)
            cycles.append([(cycle[i].after, spots[i], spots[(i+1) % len(spots)]) for i in range(len(spots))])
        touched = {i for i, corners in enumerate(members) if len(corners) > 1}
        intervals = {}
        for cycle in cycles:
            for support, a, b in cycle:
                if a == b:
                    continue
                chain = [a, *self.between(support, a, b, places), b]
                touched.update(chain[1:-1])
                for pair in zip(chain, chain[1:]):
                    if pair in intervals:
                        raise _event('two fragments bound the same interior')
                    intervals[pair] = support
        node = {}

        def register(spot):
            if spot not in node:
                touched.add(spot)
                node[spot] = len(self.nodes)
                self.nodes.append(places[spot])
            return node[spot]

        for a, b in [pair for pair in intervals if pair[0] < pair[1] and pair[::-1] in intervals]:
            self.border(intervals.pop((a, b)), register(b), register(a))
            self.border(intervals.pop((b, a)), register(a), register(b))
        rings = self.link(intervals)
        for ring in rings:
            self.extend_faster(ring, register)
        if not touched:
            raise _event('front contact was not located')
        for spot in sorted(touched):
            end = register(spot)
            for corner in members[spot]:
                self.border(corner.before, corner.node, end)
                self.border(corner.after, end, corner.node)
        self.cycles = []
        for ring in rings:
            turns = [(ring[i-1][0], support, a) for i, (support, a, _) in enumerate(ring)
                     if ring[i-1][0] != support]
            if len(turns) < 3:
                raise _event('front component has no area')
            self.cycles.append([self.corner(before, after, node[spot], time) if spot in touched
                                else members[spot][0] for before, after, spot in turns])

    def between(self, support, a, b, places):
        line = self.supports[support]
        dx, dy = line.direction
        p, q = places[a], places[b]
        # Near-parallel fragments may deviate from their own line by TOUCH.
        length = (q[0]-p[0])*dx+(q[1]-p[1])*dy
        found = []
        for i, r in enumerate(places):
            if i in (a, b):
                continue
            x, y = r[0]-p[0], r[1]-p[1]
            along = x*dx+y*dy
            if 0 < along < length and abs(x*line.normal[0]+y*line.normal[1]) <= TOUCH:
                found.append((along, i))
        return [i for _, i in sorted(found)]

    def link(self, intervals):
        """Join intervals around the interior, which lies on their left."""
        incoming = defaultdict(list)
        outgoing = defaultdict(list)
        for (a, b), support in intervals.items():
            outgoing[a].append((a, b))
            incoming[b].append((a, b))
        following = {}
        for spot, arrivals in incoming.items():
            departures = outgoing[spot]
            if len(arrivals) != len(departures):
                raise _event('front is not closed')
            for pair in arrivals:
                x, y = self.supports[intervals[pair]].direction

                def turn(other):
                    d = self.supports[intervals[other]].direction
                    angle = math.atan2(_cross(d, (-x, -y)), -x*d[0]-y*d[1])
                    return angle if angle > 1e-12 else angle+2*math.pi
                following[pair] = min(departures, key=turn)
        if len(set(following.values())) != len(intervals):
            raise _event('front reconnection is ambiguous')
        rings = []
        while following:
            first = pair = next(iter(following))
            ring = []
            while pair in following:
                ring.append((intervals[pair], *pair))
                pair = following.pop(pair)
            if pair != first:
                raise _event('front reconnection is ambiguous')
            rings.append(ring)
        return rings

    def extend_faster(self, ring, register):
        """A slope continues over a wall that has come into line with it."""
        changed = True
        while changed:
            changed = False
            for i in range(len(ring)):
                for j in (i-1, (i+1) % len(ring)):
                    slow, a, b = ring[i]
                    fast = ring[j][0]
                    f, g = self.supports[fast], self.supports[slow]
                    if f.speed > g.speed and math.dist(f.normal, g.normal) <= 1e-8:
                        self.border(slow, register(b), register(a))
                        self.border(fast, register(a), register(b))
                        ring[i] = fast, a, b
                        changed = True

    def result(self):
        n = len(self.outline)
        boundary = {i: BoundaryPoint(i, 0.) for i in range(n)}
        corners = {}
        for index, support in enumerate(self.supports):
            if support.speed:
                continue
            # A wall is acceptable only on the exterior edge it came from.
            for pair in self.borders[index]:
                edge = self.exterior_edge(support, pair)
                for v in pair:
                    if v < n:
                        continue
                    place = self.on_gable(edge, v)
                    if place.t:
                        boundary[v] = place
                    else:
                        corners[v] = place.edge
        borders = {support: {(corners.get(a, a), corners.get(b, b)) for a, b in self.borders[support]}
                   for support, item in enumerate(self.supports) if item.speed}
        loops = [(support, loop) for support, border in borders.items()
                 for loop in _loops({(a, b) for a, b in border if a != b}, self.nodes)]
        straight = _straight([loop for _, loop in loops], self.nodes, boundary)
        loops = [(support, tuple(v for v in loop if v not in straight)) for support, loop in loops]
        used = [*range(n), *sorted({v for _, loop in loops for v in loop if v >= n})]
        number = {v: i for i, v in enumerate(used)}
        slopes = []
        for support, loop in loops:
            eaves = tuple(sorted(a for a, b in zip(loop, loop[1:]+loop[:1])
                                 if b == (a+1) % n and a in self.supports[support].edges))
            if not eaves:
                raise _event('slope lost its eave')
            start = loop.index(eaves[0])
            slopes.append(Slope(tuple(number[v] for v in loop[start:]+loop[:start]), eaves))
        return Wavefront(tuple(self.nodes[v] for v in used), tuple(sorted(slopes, key=lambda s: s.eaves)),
                         {number[v]: place for v, place in boundary.items() if v in number}, self.work)

    def exterior_edge(self, support, pair):
        n = len(self.outline)
        dx, dy = support.direction
        spots = [self.nodes[v][0]*dx+self.nodes[v][1]*dy for v in pair]
        for edge in support.edges:
            lo, hi = (p[0]*dx+p[1]*dy for p in (self.outline[edge], self.outline[(edge+1) % n]))
            if lo-TOUCH <= min(spots) and max(spots) <= hi+TOUCH:
                return edge
        raise _interior_wall()

    def on_gable(self, edge, v):
        n = len(self.outline)
        p, a, b = self.nodes[v], self.outline[edge], self.outline[(edge+1) % n]
        # Above a corner between two walls the roof simply starts higher.
        for corner, other in ((edge, edge-1), ((edge+1) % n, edge+1)):
            if math.dist(p, self.outline[corner]) <= TOUCH:
                if other % n not in self.gables:
                    raise _interior_wall()
                return BoundaryPoint(corner, 0.)
        t = ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/math.dist(a, b)**2
        self.nodes[v] = (a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1]))
        return BoundaryPoint(edge, t)


def _interior_wall():
    return UnsupportedRoofError('gable end needs a wall inside the footprint',
                                issues=(GenerationIssue('topology', 'interior_wall'),))


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _supports(vertices, gables):
    supports = []
    owner = []
    for i, (a, b) in enumerate(zip(vertices, vertices[1:]+vertices[:1])):
        size = math.dist(a, b)
        normal = (-(b[1]-a[1])/size, (b[0]-a[0])/size)
        offset = normal[0]*a[0]+normal[1]*a[1]
        speed = 0. if i in gables else 1.
        for k, s in enumerate(supports):
            if s.speed == speed and math.dist(s.normal, normal) <= 1e-8 and abs(s.offset-offset) <= TOUCH:
                supports[k] = Support(s.normal, s.offset, speed, (*s.edges, i))
                owner.append(k)
                break
        else:
            owner.append(len(supports))
            supports.append(Support(normal, offset, speed, (i,)))
    return tuple(supports), tuple(owner)


def _loops(border, points):
    outgoing = defaultdict(list)
    for a, b in border:
        outgoing[a].append(b)
    remaining = set(border)
    loops = []
    while remaining:
        first = a, b = min(remaining)
        loop = []
        while (a, b) in remaining:
            remaining.remove((a, b))
            loop.append(a)
            back = points[a][0]-points[b][0], points[a][1]-points[b][1]

            def turn(c):
                d = points[c][0]-points[b][0], points[c][1]-points[b][1]
                angle = math.atan2(_cross(d, back), d[0]*back[0]+d[1]*back[1])
                return angle if angle > 1e-12 else angle+2*math.pi
            if not outgoing[b]:
                raise _event('slope border is open')
            a, b = b, min(outgoing[b], key=turn)
        if (a, b) != first or len(set(loop)) != len(loop):
            raise _event('slope is not one simple region')
        loops.append(tuple(loop))
    return loops


def _straight(loops, points, boundary):
    """Points where nothing but one straight crease passes through."""
    around = defaultdict(list)
    for loop in loops:
        for i, v in enumerate(loop):
            around[v].append(frozenset((loop[i-1], loop[(i+1) % len(loop)])))
    found = set()
    for v, pairs in around.items():
        if v in boundary or len(pairs) != 2 or pairs[0] != pairs[1]:
            continue
        a, b = (tuple(x-y for x, y in zip(points[i], points[v])) for i in pairs[0])
        if abs(_cross(a, b)) <= TOUCH*max(math.hypot(*a), math.hypot(*b)) and a[0]*b[0]+a[1]*b[1] < 0:
            found.add(v)
    return found
