# SPDX-License-Identifier: GPL-3.0-or-later
"""Roof incidence from the role of every exterior edge.

Every edge line moves inward together: an eave at unit speed, a gable end or the
wall of a higher storey not at all. The front is a set of closed cycles of moving
fragments. Whenever fragments touch, one operation applies to the whole front,
whatever caused the contact:

1. cut every fragment at every point lying on it;
2. remove intervals where two fragments meet face to face (they form a ridge);
3. reconnect the remaining intervals at each point around the kept interior.

A slope is the area its edge line has swept, so it always reaches its own eave.
There is no separate collapse, split or gable case, and no outline name.

An end can change its role on the way: one that stops leaves an upright gable
above the slope it has swept (Dutch gable), one that starts puts a slope on top of
the gable end (half-hip). At a fold all slopes start again with another pitch.

Water must never run toward a higher storey and stay there. Where the front would
leave the end of such a wall behind, a new slope starts at that corner and climbs
along the wall, which puts a valley at the corner. This is the only slope without
an eave.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

from .errors import UnsupportedRoofError, GenerationIssue
from .footprint import EPS, _intersects, area
from .graph import FaceStart
from .provenance import BoundaryPoint

# Positions closer than this are one point, in perimeter-normalized units.
TOUCH = 8 * EPS
# A slope beside a wall must fall along it by at least this share of its pitch.
WALL_FALL = 0.25


class WavefrontBudget(UnsupportedRoofError):
    """An unfinished incidence search must never supply a selectable prefix."""


def _event(message):
    return UnsupportedRoofError('unresolved polygon roof event: '+message,
                                issues=(GenerationIssue('topology', 'wavefront_event'),))


@dataclass(frozen=True)
class Slope:
    loop: tuple[int, ...]
    eaves: tuple[int, ...]
    # The edge that declares the plane, or the start that does so without one.
    support: int | None
    start: FaceStart | None = None


@dataclass(frozen=True)
class Wavefront:
    points: tuple[tuple[float, float], ...]
    slopes: tuple[Slope, ...]
    # Location of every point on the outline; corners come first, in order.
    boundary: dict[int, BoundaryPoint]
    work: int
    # Horizontal run from the eaves to the highest point.
    run: float


@dataclass(frozen=True)
class Support:
    """One moving line. Edges on the same line with the same role share it."""
    normal: tuple[float, float]
    offset: float
    speed: float
    edges: tuple[int, ...]
    wall: bool = False
    start: FaceStart | None = None
    # Run at which an end changes from moving to standing or back.
    change: float | None = None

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


def wavefront(fp, gable_edges=(), *, changes=(), fold=None, max_work=65536):
    """Slopes of the roof. ``changes`` pairs an end with the run at which it starts
    or stops moving; at the run ``fold`` all slopes change their pitch."""
    if max_work < 1:
        raise ValueError('positive wavefront work budget required')
    return _Front(fp, frozenset(gable_edges), dict(changes), fold, max_work).run()


class _Front:
    def __init__(self, fp, gables, changes, fold, max_work):
        self.outline = fp.vertices
        self.following = fp.following
        self.previous = fp.previous
        self.fixed = gables | set(fp.walls)
        self.max_work = max_work
        self.work = 0
        self.nodes = list(fp.vertices)
        self.runs = [0.]*len(self.nodes)
        self.fold = fold
        self.supports, owner = _supports(fp, gables, changes)
        # Supports that a later one has replaced.
        self.replaced = {}
        # Oriented patch border per support, interior on the left.
        self.borders = defaultdict(set)
        # Corners where a slope starts without an eave.
        self.starts = defaultdict(set)
        for i, j in enumerate(self.following):
            self.border(owner[i], i, j)
        # A cycle lists corners; fragment i runs from corner i to corner i+1.
        self.cycles = []
        for ring in rings(self.following):
            turns = [(owner[self.previous[i]], owner[i], i) for i in ring]
            self.cycles.append([c for turn in turns for c in self.corners(*turn, 0.)])

    def corners(self, before, after, node, time):
        """The corner, or the wall slopes that start there and their corners."""
        chain = [before, *self.climb(before, after, node, time), after]
        return [self.corner(a, b, node, time) for a, b in zip(chain, chain[1:])]

    def climb(self, before, after, node, time):
        f, g = self.supports[before], self.supports[after]
        if f.wall and g.speed:
            sign, moving = 1, g
        elif g.wall and f.speed:
            sign, moving = -1, f
        else:
            return ()
        # Away from the wall, past the end that the front has reached.
        wall = f if f.wall else g
        away = tuple(sign*x for x in wall.direction)
        leaving = away[0]*moving.normal[0]+away[1]*moving.normal[1]
        facing = wall.normal[0]*moving.normal[0]+wall.normal[1]*moving.normal[1] < 0
        if leaving < -WALL_FALL or facing and leaving < 0:
            return ()
        # Start climbing along the wall, then turn by right angles at most until
        # the moving slope is near enough to meet the last one in a valley.
        found = []
        inward = (-away[0], -away[1])
        angle = -sign*math.atan2(_cross(inward, moving.normal),
                                 inward[0]*moving.normal[0]+inward[1]*moving.normal[1])
        if angle < 0:
            angle += 2*math.pi
        point = self.nodes[node]
        while True:
            found.append(self.slope_through(FaceStart(point, inward, time)))
            self.starts[found[-1]].add(node)
            if angle <= math.pi/2+math.asin(WALL_FALL)+1e-9:
                return found[::sign]
            angle -= math.pi/2
            inward = (sign*inward[1], -sign*inward[0])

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

    def slope_through(self, start):
        """A slope in the plane of an existing one continues it."""
        offset = start.inward[0]*start.point[0]+start.inward[1]*start.point[1]-start.rise
        for i, s in enumerate(self.supports):
            if s.speed and i not in self.replaced and math.dist(s.normal, start.inward) <= 1e-8 and abs(s.offset-offset) <= TOUCH:
                return i
        self.supports.append(Support(start.inward, offset, 1., (), start=start))
        return len(self.supports)-1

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
        best = min((run-now for run in self.pending()), default=math.inf)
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

    def pending(self):
        """Runs at which a slope of the present front changes."""
        if self.fold is not None:
            yield self.fold
        for cycle in self.cycles:
            for corner in cycle:
                if self.supports[corner.after].change is not None:
                    yield self.supports[corner.after].change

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
                self.runs.append(time)
            return node[spot]

        for a, b in [pair for pair in intervals if pair[0] < pair[1] and pair[::-1] in intervals]:
            self.border(intervals.pop((a, b)), register(b), register(a))
            self.border(intervals.pop((b, a)), register(a), register(b))
        rings = self.link(intervals)
        self.turn(rings, time, register)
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
            self.cycles.append([c for before, after, spot in turns for c in
                                (self.corners(before, after, node[spot], time) if spot in touched
                                 else members[spot])])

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

    def turn(self, rings, time, register):
        """Replace every slope or end that changes at this run."""
        fold = self.fold is not None and self.fold <= time+TOUCH
        if fold:
            self.fold = None
            # Also slopes that have left the front must not be continued.
            self.replaced.update((i, None) for i, s in enumerate(self.supports)
                                 if s.speed and i not in self.replaced)
        for ring in rings:
            for i, (old, a, b) in enumerate(ring):
                s = self.supports[old]
                change = s.change is not None and s.change <= time+TOUCH
                if not change and not (fold and s.speed):
                    continue
                if self.replaced.get(old) is None:
                    speed = 1.-s.speed if change else s.speed
                    place = self.nodes[register(a)]
                    self.supports.append(Support(
                        s.normal, s.offset+(s.speed-speed)*time, speed, (),
                        start=FaceStart(place, s.normal, time, not speed),
                        change=None if change else s.change))
                    self.replaced[old] = len(self.supports)-1
                new = self.replaced[old]
                self.border(old, register(b), register(a))
                self.border(new, register(a), register(b))
                self.starts[new].update((register(a), register(b)))
                ring[i] = new, a, b

    def extend_faster(self, ring, register):
        """A slope continues over a gable end that has come into line with it."""
        changed = True
        while changed:
            changed = False
            for i in range(len(ring)):
                for j in (i-1, (i+1) % len(ring)):
                    slow, a, b = ring[i]
                    fast = ring[j][0]
                    f, g = self.supports[fast], self.supports[slow]
                    if f.speed > g.speed and not g.wall and math.dist(f.normal, g.normal) <= 1e-8:
                        self.border(slow, register(b), register(a))
                        self.border(fast, register(a), register(b))
                        ring[i] = fast, a, b
                        changed = True

    def result(self):
        n = len(self.outline)
        boundary = {i: BoundaryPoint(i, 0.) for i in range(n)}
        # Position on a corner, for the slope that stands on that vertical face.
        # Two corners can share one position where a higher storey touches there.
        corners = defaultdict(dict)
        beside = {(b, a): support for support, border in self.borders.items()
                  if self.supports[support].speed for a, b in border}
        for index, support in enumerate(self.supports):
            if support.speed or support.start:
                continue
            # A vertical face is acceptable only on the edge it came from.
            for pair in self.borders[index]:
                edge = self.source_edge(support, pair)
                for v in pair:
                    if v < n:
                        continue
                    place = self.on_edge(edge, v)
                    if place.t:
                        boundary[v] = place
                    else:
                        corners[v][beside.get(pair)] = place.edge

        def corner_of(support, v):
            found = corners.get(v)
            if not found:
                return v
            if len(set(found.values())) == 1:
                return next(iter(found.values()))
            if support not in found:
                raise _event('slope meets two touching corners')
            return found[support]
        # Every face as seen from outside: a slope from above, a gable from the front.
        front = {}
        loops = []
        for support, item in enumerate(self.supports):
            if not item.speed and not item.start:
                continue
            front[support] = self.nodes if item.speed else self.elevation(item)
            border = {(corner_of(support, a), corner_of(support, b)) for a, b in self.borders[support]}
            loops.extend((support, loop) for loop in _loops({(a, b) for a, b in border if a != b}, front[support]))
        started = {k: {corner_of(k, v) for v in found} for k, found in self.starts.items()}
        for support, loop in loops:
            if area([front[support][v] for v in loop]) > 0 and not started.get(support, set()) & set(loop) and not any(
                    a in self.supports[support].edges and b == self.following[a]
                    for a, b in zip(loop, loop[1:]+loop[:1])):
                raise _event('slope lost its eave')
        straight = _straight([loop for _, loop in loops], self.nodes, boundary)
        faces = defaultdict(list)
        for support, loop in loops:
            faces[support].append(tuple(v for v in loop if v not in straight))
        loops = [(support, loop) for support, found in faces.items() for loop in without_holes(found, front[support])]
        used = [*range(n), *sorted({v for _, loop in loops for v in loop if v >= n})]
        number = {v: i for i, v in enumerate(used)}
        slopes = []
        for support, loop in loops:
            item = self.supports[support]
            eaves = tuple(sorted(a for a, b in zip(loop, loop[1:]+loop[:1])
                                 if a in item.edges and b == self.following[a]))
            start = loop.index(eaves[0] if eaves else min(loop))
            slopes.append(Slope(tuple(number[v] for v in loop[start:]+loop[:start]), eaves,
                                item.edges[0] if item.edges else None, item.start))
        return Wavefront(tuple(self.nodes[v] for v in used),
                         tuple(sorted(slopes, key=lambda s: (s.eaves or (n,), s.loop))),
                         {number[v]: place for v, place in boundary.items() if v in number}, self.work,
                         max(self.runs))

    def elevation(self, support):
        """Points in the plane of an upright gable, the run as their height."""
        dx, dy = support.direction
        return [(x*dx+y*dy, run) for (x, y), run in zip(self.nodes, self.runs)]

    def source_edge(self, support, pair):
        dx, dy = support.direction
        spots = [self.nodes[v][0]*dx+self.nodes[v][1]*dy for v in pair]
        for edge in support.edges:
            lo, hi = (p[0]*dx+p[1]*dy for p in (self.outline[edge], self.outline[self.following[edge]]))
            if lo-TOUCH <= min(spots) and max(spots) <= hi+TOUCH:
                return edge
        raise _interior_wall()

    def on_edge(self, edge, v):
        p, a, b = self.nodes[v], self.outline[edge], self.outline[self.following[edge]]
        # Above a corner between two vertical faces the roof simply starts higher.
        for corner, other in ((edge, self.previous[edge]), (self.following[edge], self.following[edge])):
            if math.dist(p, self.outline[corner]) <= TOUCH:
                if other not in self.fixed:
                    raise _interior_wall()
                return BoundaryPoint(corner, 0.)
        t = ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/math.dist(a, b)**2
        self.nodes[v] = (a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1]))
        return BoundaryPoint(edge, t)


def rings(following):
    """Corners of every ring, in order."""
    remaining = set(range(len(following)))
    found = []
    while remaining:
        i = min(remaining)
        ring = []
        while i in remaining:
            remaining.remove(i)
            ring.append(i)
            i = following[i]
        found.append(tuple(ring))
    return tuple(found)


def _interior_wall():
    return UnsupportedRoofError('gable end needs a wall inside the footprint',
                                issues=(GenerationIssue('topology', 'interior_wall'),))


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _supports(fp, gables, changes):
    supports = []
    owner = []
    for i, j in enumerate(fp.following):
        a, b = fp.vertices[i], fp.vertices[j]
        size = math.dist(a, b)
        normal = (-(b[1]-a[1])/size, (b[0]-a[0])/size)
        offset = normal[0]*a[0]+normal[1]*a[1]
        wall = i in fp.walls
        speed = 0. if wall or i in gables else 1.
        for k, s in enumerate(supports):
            if s.speed == speed and s.wall == wall and s.change == changes.get(i) and \
                    math.dist(s.normal, normal) <= 1e-8 and abs(s.offset-offset) <= TOUCH:
                supports[k] = Support(s.normal, s.offset, speed, (*s.edges, i), wall, change=s.change)
                owner.append(k)
                break
        else:
            owner.append(len(supports))
            supports.append(Support(normal, offset, speed, (i,), wall, change=changes.get(i)))
    return supports, tuple(owner)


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
        if (a, b) != first:
            raise _event('slope is not one simple region')
        # A slope can touch itself at a corner of the storey it surrounds.
        path = []
        for v in loop:
            if v in path:
                k = path.index(v)
                loops.append(tuple(path[k:]))
                del path[k:]
            path.append(v)
        loops.append(tuple(path))
    return loops


def without_holes(loops, points):
    """Cut a slope around a storey into faces along two shortest free seams."""
    size = {loop: area([points[v] for v in loop]) for loop in loops}
    faces = [loop for loop in loops if size[loop] > 0]
    holes = [loop for loop in loops if size[loop] < 0]
    while holes:
        hole = holes.pop()

        def seams():
            for index, face in enumerate(faces):
                for i in face:
                    for j in hole:
                        yield math.dist(points[i], points[j]), index, i, j
        borders = [e for loop in (*faces, *holes, hole) for e in zip(loop, loop[1:]+loop[:1])]
        chosen = []
        for _, index, i, j in sorted(seams()):
            if chosen and (index != chosen[0][0] or i == chosen[0][1] or j == chosen[0][2]):
                continue
            if i == j or all({i, j} & {a, b} and not _runs_along(i, j, a, b, points) or
                   not {i, j} & {a, b} and not _intersects(*(points[v] for v in (i, j, a, b)))
                   for a, b in [*borders, *((c[1], c[2]) for c in chosen)]):
                chosen.append((index, i, j))
                if len(chosen) == 2:
                    break
        if len(chosen) != 2:
            raise _event('slope around a storey has no free seam')
        (index, a, c), (_, b, d) = chosen
        face = faces.pop(index)

        def run(loop, start, end):
            k = loop.index(start)
            turned = loop[k:]+loop[:k]
            return turned[:turned.index(end)+1]
        faces += [tuple(dict.fromkeys(run(face, a, b)+run(hole, d, c))),
                  tuple(dict.fromkeys(run(face, b, a)+run(hole, c, d)))]
    return faces


def _runs_along(i, j, a, b, points):
    """Whether two segments with one common end leave it in one direction."""
    k = i if i in (a, b) else j
    p, q = (tuple(x-y for x, y in zip(points[v], points[k])) for v in (i+j-k, a+b-k))
    return abs(_cross(p, q)) <= TOUCH*max(math.hypot(*p), math.hypot(*q)) and p[0]*q[0]+p[1]*q[1] > 0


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
