# SPDX-License-Identifier: GPL-3.0-or-later
"""Storeys of a house that fills its lot as far as the limits allow.

Every limit is a distance from the edges of the lot that grows with the height of the
wall: the gap to the neighbor, the space to the road, and the slant planes from the
road and from the north. A house is a rectangle on the building module, a rectangle
without one corner, or a rectangle cut along the limits of slanting lot edges. All of
them are compared by one score. The limits follow common Japanese rules, but this is
no legal check.
"""
from dataclasses import dataclass
from functools import cache
from itertools import combinations_with_replacement
import math
import random

from .errors import UnsupportedRoofError
from .footprint import area

MODULE = .91
SHORTEST_WALL = .9
# In modules: no house is narrower, and no storey above it.
NARROWEST, NARROWEST_ABOVE = 4, 3
# Equal floors that fill less than this share of the wanted area give way to a smaller upper one.
FILLED = .8
CAR = 2.5, 5.
# As far as a house stands back from its road when land is left: behind a car and a way past it,
# or behind a few steps and a bed.
BEHIND_CAR, BEHIND_BED = 6.5, 2.5
# How much the open land is wanted in the sun, against one at the road.
SUNNY = .8


@dataclass(frozen=True)
class Lot:
    """Counterclockwise outline; ``roads`` maps an edge index to the road width."""
    points: tuple
    roads: dict
    north: tuple = (0., 1.)

    def __post_init__(self):
        points = tuple((float(x), float(y)) for x, y in self.points)
        roads = {int(k): float(w) for k, w in dict(self.roads).items()}
        if area(points) <= 0:
            raise ValueError('a lot needs a counterclockwise outline')
        if not roads or any(k not in range(len(points)) or w <= 0 for k, w in roads.items()):
            raise ValueError('a lot needs a road along at least one of its edges')
        size = math.hypot(*self.north)
        object.__setattr__(self, 'points', points)
        object.__setattr__(self, 'roads', roads)
        object.__setattr__(self, 'north', (self.north[0]/size, self.north[1]/size))


@dataclass(frozen=True)
class LotLimits:
    """Lengths in metres, areas as shares of the lot, slants as rise over run."""
    gap: float = .6
    road_gap: float = 1.
    coverage: float = .6
    # More of it where roads meet at a corner of the lot.
    corner: float = .1
    floor_area: float = 1.6
    road_slant: float = 1.25
    north_height: float = 5.
    north_slant: float = 1.25
    # Room that walls below a slant plane leave for their eaves.
    eaves: float = .45
    # Range of the ground floors that people want where the lot is large.
    ground: tuple = (58., 85.)
    # What a place for the car is worth, as a share of the wanted floor area.
    parking: float = .16


@dataclass(frozen=True)
class _Edge:
    start: tuple
    end: tuple
    inward: tuple
    gap: float
    road: float
    toward_north: float

    def depth(self, p):
        return (p[0]-self.start[0])*self.inward[0]+(p[1]-self.start[1])*self.inward[1]


class _Limits:
    """``ground`` is the ground floor below the storey in question, or nothing for one that stands
    above its walls. As far as the whole house stays back from a road, the far side of the road
    counts as that much further away."""
    def __init__(self, lot, limits, ground=None):
        self.lot, self.limits, self.edges = lot, limits, []
        ring = lot.points
        for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
            size = math.dist(a, b)
            inward = (a[1]-b[1])/size, (b[0]-a[0])/size
            road = lot.roads.get(i, 0.)
            self.edges.append(_Edge(a, b, inward, limits.road_gap if road else limits.gap, road,
                                    -inward[0]*lot.north[0]-inward[1]*lot.north[1]))
        self.back = {edge: max(_gap(ground, edge)-limits.eaves, 0.) for edge in self.edges if edge.road} if ground else {}

    def above(self, ground):
        return _Limits(self.lot, self.limits, ground)

    def coverage(self):
        """The share of the lot that may be built on: more at a corner, if much of the outline lies at roads."""
        roads = [e for e in self.edges if e.road]
        at_road, whole = (sum(math.dist(e.start, e.end) for e in edges) for edges in (roads, self.edges))
        turn = min((a.inward[0]*b.inward[0]+a.inward[1]*b.inward[1] for a in roads for b in roads), default=1.)
        return self.limits.coverage+(self.limits.corner if turn < .5 and at_road > whole/3 else 0.)

    def distance(self, edge, height):
        """Smallest distance from the edge of a wall up to the height."""
        need = -math.inf
        if edge.road:
            need = height/self.limits.road_slant-edge.road
            need = need-self.back[edge] if self.back else need/2
        if edge.toward_north > 1e-6:
            run = (height-self.limits.north_height)/self.limits.north_slant
            need = max(need, run*edge.toward_north-edge.road)
        return max(edge.gap, need+self.limits.eaves)

    def allow(self, points):
        """Whether points (x, y, z) of the roofs of a house stay below the slant planes."""
        north, points = self.lot.north, list(points)
        back = {edge: min(_reach(edge.start, edge.end, p[:2]) for p in points) for edge in self.edges if edge.road}
        for x, y, z in points:
            for edge in self.edges:
                if edge.road and z > self.limits.road_slant*(
                        edge.road+back[edge]+_reach(edge.start, edge.end, (x, y)))+1e-6:
                    return False
                if edge.toward_north <= 1e-6:
                    continue
                # The edge limits what stands exactly to the south of it.
                side = [(p[0]-x)*north[1]-(p[1]-y)*north[0] for p in (edge.start, edge.end)]
                run = edge.depth((x, y))/edge.toward_north
                if min(side) < 0 < max(side) and run > -1e-6 and z > self.limits.north_height \
                        + self.limits.north_slant*(run+edge.road/edge.toward_north)+1e-6:
                    return False
        return True


def within_slants(lot, points, limits=LotLimits()):
    return _Limits(lot, limits).allow(points)


def contains(lot, points):
    """Whether points (x, y, ...) of a roof lie over the lot."""
    return all(_inside(lot.points, p) for p in points)


def house_on_lot(lot, elevations=(3.3, 6.15), limits=LotLimits(), seed=0):
    """Outlines of the storeys, lowest first; ``elevations`` are their wall tops.

    The seed varies the wanted size and how much of the ground floor the upper one
    covers, so equal lots do not all get the same house.
    """
    return plan_on_lot(lot, elevations, limits, seed)[0]


def plan_on_lot(lot, elevations=(3.3, 6.15), limits=LotLimits(), seed=0, plan=None):
    """The storeys on the lot, and the plan to pass on after the next edit.

    A plan is the pair of a lot and the storeys that were planned for it. That house
    moves along with the edited lot and gives up a strip where it must. The plan itself
    stays, so many small edits do not add up. It is only replaced when a new house would
    be clearly better.
    """
    rng = random.Random(seed)
    rules = _Limits(lot, limits)
    ground_area = area(lot.points)
    # Who would like more than the lot allows uses nearly all of it.
    wanted = min(ground_area*rules.coverage()*rng.uniform(.94, 1.), rng.uniform(*limits.ground))
    directions = {}
    longest = max(range(len(lot.points)), key=lambda i: math.dist(rules.edges[i].start, rules.edges[i].end))
    for i in (*sorted(lot.roads), longest):
        # A quarter turn gives the same grid.
        x, y = rules.edges[i].inward
        while x <= 1e-9 or y < -1e-9:
            x, y = -y, x
        directions.setdefault((round(x, 6), round(y, 6)), (x, y))
    slots = _car_slots(lot, rules) if limits.parking else []
    kept = _kept_house(rules, *plan, elevations, wanted, slots) if plan else None
    if kept and kept[0] >= wanted*(1+(limits.parking if slots else 0)-KEEP):
        return kept[1], plan
    # Most houses have equal floors. Their ground floor keeps the limits of the top.
    share = 1. if rng.random() < .65 else rng.uniform(.6, .85)
    # Not everybody uses the last strip behind the house.
    back = rng.uniform(.6, 1.)
    found = []
    for height in ((elevations[-1], elevations[0]) if share == 1 else elevations[:1]):
        for x, y in directions.values():
            shape = _best_shape(rules, (y, -x), height, lot.points, wanted, slots)
            if shape:
                found.append(shape)
        if max((f[0] for f in found), default=0.) >= FILLED*wanted:
            break
    if not found and kept:
        return kept[1], plan
    if not found:
        raise UnsupportedRoofError('no house fits on the lot')
    found = [(score, _settled(rules, outline, axis, height, slots, back), axis) for score, outline, axis in found]
    if kept and max(f[0] for f in found) < kept[0]+KEEP*wanted:
        return kept[1], plan
    storeys = [max(found, key=lambda f: f[0])[1:]]
    left = ground_area*limits.floor_area-area(storeys[0][0])
    for height in elevations[1:]:
        below, axis = storeys[-1]
        target = min(area(below)*share, left)
        upper = rules.above(storeys[0][0])
        whole = share == 1 and target >= area(below)-1e-9 and _clear(upper, below, height)
        if not whole:
            above = _best_shape(upper, axis, height, below, target, ())
            if not above:
                break
            below = above[1]
        storeys.append((below, axis))
        left -= area(below)
    storeys = tuple(outline for outline, _ in storeys)
    return storeys, (lot, storeys)


def _settled(rules, outline, axis, height, slots, share):
    """The same house where its open land is of use: at the road and in the sun. What is left behind
    it is a way to pass; ``share`` is how far it goes there."""
    north = rules.lot.north
    roads = [e for e in rules.edges if e.road]
    main = max(roads, key=lambda e: math.dist(e.start, e.end))
    away = main.inward[0]+SUNNY*north[0], main.inward[1]+SUNNY*north[1]
    parts = _convex_parts(outline)

    def car(dx, dy):
        moved = [[(x+dx, y+dy) for x, y in part] for part in parts]
        return any(all(_apart(slot, part) for part in moved) for slot in slots)
    parked, step = car(0., 0.), MODULE/2
    at_road = min(main.depth(p) for p in outline)
    # A car that found its place beside the house needs none before it.
    furthest = max(BEHIND_CAR if parked and at_road >= CAR[1] else BEHIND_BED, at_road)

    def fits(i, j):
        dx, dy = step*(i*axis[0]-j*axis[1]), step*(i*axis[1]+j*axis[0])
        if at_road+dx*main.inward[0]+dy*main.inward[1] > furthest or parked and not car(dx, dy):
            return None
        if not _clear(rules, tuple((x+dx, y+dy) for x, y in outline), height):
            return None
        return dx, dy
    # Step by step, so that the house never jumps over what is in its way.
    seen, edge, best = {(0, 0)}, [(0, 0)], (0., 0., 0.)
    while edge:
        i, j = edge.pop()
        for spot in ((i+1, j), (i-1, j), (i, j+1), (i, j-1)):
            move = None if spot in seen else fits(*spot)
            seen.add(spot)
            if move and move[0]*away[0]+move[1]*away[1] > -step:
                edge.append(spot)
                best = max(best, (round(move[0]*away[0]+move[1]*away[1], 6), *move))
    for part in (share, 1.):
        dx, dy = best[1]*part, best[2]*part
        moved = tuple((x+dx, y+dy) for x, y in outline)
        if _clear(rules, moved, height) and (not parked or car(dx, dy)):
            return moved
    return outline


# A new house replaces the planned one when it is better by this share of the wanted
# floor area.
KEEP = .3


def _kept_house(rules, old_lot, storeys, elevations, wanted, slots):
    """The planned house on the edited lot, with its score, or None."""
    move = _motion(old_lot.points, rules.lot.points)
    storeys = [tuple(move(p) for p in outline) for outline in storeys]
    best = None
    for cost, house in _smaller_houses(storeys):
        if best and cost > best[2]:
            break
        shift = _shift(rules, house, elevations)
        if shift is None:
            continue
        house = tuple(tuple((x+shift[0], y+shift[1]) for x, y in o) for o in house)
        ground = house[0]
        score = _worth(area(ground), wanted, _corner_cost(ground))-cost
        parts = _convex_parts(ground)
        if any(all(_apart(slot, part) for part in parts) for slot in slots):
            score += rules.limits.parking*wanted
        if best is None or score > best[0]:
            best = score, house, cost
    return best


def _motion(old, new):
    """Rigid motion that carries the old lot best onto the new one."""
    if len(old) != len(new) or old == new:
        return lambda p: p
    n = len(old)
    a = sum(p[0] for p in old)/n, sum(p[1] for p in old)/n
    b = sum(p[0] for p in new)/n, sum(p[1] for p in new)/n
    c = s = 0.
    for p, q in zip(old, new):
        px, py, qx, qy = p[0]-a[0], p[1]-a[1], q[0]-b[0], q[1]-b[1]
        c += px*qx+py*qy
        s += px*qy-py*qx
    size = math.hypot(c, s)
    c, s = c/size, s/size
    return lambda p: (b[0]+c*(p[0]-a[0])-s*(p[1]-a[1]), b[1]+s*(p[0]-a[0])+c*(p[1]-a[1]))


def _shift(rules, storeys, elevations):
    """Smallest move of the house that satisfies all limits, up to one module."""
    def fits(dx, dy):
        moved = [tuple((x+dx, y+dy) for x, y in o) for o in storeys]
        there = rules.above(moved[0])
        return all(_clear(there, o, z) for o, z in zip(moved, elevations))
    if fits(0., 0.):
        return 0., 0.
    # Every edge asks for a move of some length along its own direction. The smallest move that
    # satisfies them all goes straight onto one of these lines or to where two of them meet.
    here = rules.above(storeys[0])
    lines = [(*e.inward, far*part) for e in rules.edges
             for far in [max(here.distance(e, z)-min(map(e.depth, o)) for o, z in zip(storeys, elevations))]
             # Away from a road the slant plane gives way as far as the house does.
             for part in ((1., .5) if e.road else (1.,))]
    moves = [(nx*far, ny*far) for nx, ny, far in lines]
    for i, (nx, ny, far) in enumerate(lines):
        for mx, my, other in lines[:i]:
            turn = nx*my-ny*mx
            if abs(turn) > 1e-3:
                moves.append(((far*my-other*ny)/turn, (other*nx-far*mx)/turn))
    # Where a lot turns inward a house may also pass beside the line of an edge.
    moves += [(r*MODULE/10*math.cos(k*math.pi/12), r*MODULE/10*math.sin(k*math.pi/12))
              for r in range(1, 11) for k in range(24)]
    return next((m for m in sorted(moves, key=lambda m: math.hypot(*m)) if math.hypot(*m) <= MODULE+1e-9 and fits(*m)), None)


def _smaller_houses(storeys):
    """The house itself, then houses with walls moved inward by half modules."""
    ground = storeys[0]
    walls = tuple(zip(ground, ground[1:]+ground[:1]))
    for steps in range(5):
        for moved in combinations_with_replacement(walls, steps):
            house = storeys
            for a, b in dict.fromkeys(moved):
                house = [_wall_inward(o, a, b, moved.count((a, b))*MODULE/2) for o in house]
                if None in house:
                    break
            else:
                if _narrowness(house[0]) > (NARROWEST-.5)*MODULE-1e-6:
                    yield .5*steps, house


def _wall_inward(outline, a, b, depth):
    """The outline with everything outside the moved line of the wall a-b cut off."""
    size = math.dist(a, b)
    inward = (a[1]-b[1])/size, (b[0]-a[0])/size
    result = []
    for p, q in zip(outline, outline[1:]+outline[:1]):
        s, t = ((r[0]-a[0])*inward[0]+(r[1]-a[1])*inward[1]-depth for r in (p, q))
        if s >= -1e-9:
            result.append(p)
        if (s > 1e-9 and t < -1e-9) or (s < -1e-9 and t > 1e-9):
            f = s/(s-t)
            result.append((p[0]+f*(q[0]-p[0]), p[1]+f*(q[1]-p[1])))
    if len(result) < 4 or any(math.dist(p, q) < SHORTEST_WALL for p, q in zip(result, result[1:]+result[:1])):
        return None
    return tuple(result)


def _narrowness(outline):
    """How wide an outline is where it is narrowest: between one of its sides and the corner furthest from it."""
    found = []
    for a, b in zip(outline, outline[1:]+outline[:1]):
        away = [((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))/math.dist(a, b) for p in outline]
        if min(away) > -1e-6:
            found.append(max(away))
    return min(found)


def _corner_cost(outline):
    turns = [_turn(*c)/(math.dist(*c[:2])*math.dist(*c[1:])) for c in _triples(outline)]
    return len(outline)-4+(1.5 if any(abs(abs(t)-1) > 1e-3 for t in turns) else 0)


def _convex_parts(outline):
    """An outline with at most one inner corner as convex parts."""
    turns = [_turn(*c) for c in _triples(outline)]
    inner = [i for i, t in enumerate(turns) if t < 0]
    if not inner:
        return (outline,)
    i = inner[0]
    ring = outline[i:]+outline[:i]
    # Extend the wall before the inner corner until it meets the other side.
    p, u = ring[0], (ring[0][0]-ring[-1][0], ring[0][1]-ring[-1][1])
    best = None
    for k in range(1, len(ring)-1):
        a, b = ring[k], ring[k+1]
        v = b[0]-a[0], b[1]-a[1]
        turn = u[0]*v[1]-u[1]*v[0]
        if abs(turn) < 1e-12:
            continue
        t = ((a[0]-p[0])*v[1]-(a[1]-p[1])*v[0])/turn
        f = ((a[0]-p[0])*u[1]-(a[1]-p[1])*u[0])/turn
        if t > 1e-9 and -1e-9 <= f <= 1+1e-9 and (best is None or t < best[0]):
            best = t, k, (p[0]+t*u[0], p[1]+t*u[1])
    _, k, q = best
    return ring[:k+1]+(q,), (p, q)+ring[k+1:]


def _best_shape(rules, axis, height, region, wanted, slots):
    """Best outline with walls along the axis inside the region, with its score."""
    ux, uy = axis
    def local(p): return p[0]*ux+p[1]*uy, p[1]*ux-p[0]*uy
    def world(p): return p[0]*ux-p[1]*uy, p[0]*uy+p[1]*ux
    lot = region is rules.lot.points
    step = MODULE/2 if lot else MODULE
    ring = [local(p) for p in region]
    low = [min(p[k] for p in ring) for k in (0, 1)]
    high = [max(p[k] for p in ring) for k in (0, 1)]
    if lot:
        # Start the grid at the limits, so that the house stands close to them. An edge with land on
        # both sides of its line, as beside the strip to a lot behind, is no such limit.
        for edge in rules.edges:
            if min(map(edge.depth, rules.lot.points)) < -1e-6:
                continue
            normal = local(edge.inward)
            for k in (0, 1):
                if normal[k] > 1-1e-9:
                    low[k] = max(low[k], local(edge.start)[k]+rules.distance(edge, height))
    count = [max(0, int((high[k]-low[k])/step+1e-6)) for k in (0, 1)]
    def corners(x, y, w, d):
        x0, y0 = low[0]+x*step, low[1]+y*step
        return (x0, y0), (x0+w*step, y0), (x0+w*step, y0+d*step), (x0, y0+d*step)
    needs = [(e, rules.distance(e, height)) for e in rules.edges]
    reach = step/math.sqrt(2)
    # An edge matters only to cells that lie near its line.
    lines = [(*e.inward, e.start[0]*e.inward[0]+e.start[1]*e.inward[1], need+reach+1e-6, e.start, e.end, need) for e, need in needs]
    def inside(x, y):
        """2 where a whole cell may be built on, 0 where nothing of it may."""
        cell = tuple(world(p) for p in corners(x, y, 1, 1))
        middle = (cell[0][0]+cell[2][0])/2, (cell[0][1]+cell[2][1])/2
        mx, my = middle
        spare = min([_reach(a, b, middle)-need for nx, ny, at, far, a, b, need in lines
                     if -far < mx*nx+my*ny-at < far], default=math.inf)
        within = _inside(rules.lot.points, middle)
        if spare < -reach or (not within and spare > reach):
            return 0
        clear = within and (spare >= reach or _clear(rules, cell, height))
        return 2 if clear and (lot or _contains(region, cell)) else 1
    cells = [[inside(x, y) for x in range(count[0])] for y in range(count[1])]
    rows = [sum(1 << x for x, c in enumerate(line) if c == 2) for line in cells]
    whole, some = _sums(cells, 2), _sums(cells, 1)
    def room(sums, x, y, w, d):
        return (sums[y+d][x+w]-sums[y][x+w]-sums[y+d][x]+sums[y][x])*step*step
    unit = round(MODULE/step)
    # columns[d][y]: cells free in d rows from y on.
    columns = [[(1 << count[0])-1]*(count[1]+1)]
    for d in range(1, count[1]+1):
        columns.append([columns[-1][y] & rows[y+d-1] for y in range(count[1]-d+1)])
    @cache
    def starts(y, w, d):
        """The columns, as bits, where a free rectangle of w by d cells may begin."""
        free, done = columns[d][y], 1
        while done < w:
            more = min(done, w-done)
            free &= free >> more
            done += more
        return free

    smallest = NARROWEST if lot else NARROWEST_ABOVE
    convex = all(_turn(*c) >= 0 for c in _triples(rules.lot.points))
    parking = rules.limits.parking*wanted if slots else 0.
    planes = list(needs)
    if not lot:
        planes += [(_Edge(a, b, ((a[1]-b[1])/math.dist(a, b), (b[0]-a[0])/math.dist(a, b)), 0., 0., 0.), 0.)
                   for a, b in zip(region, region[1:]+region[:1])]
    # Promising sizes first, so that the others can be left out early.
    sizes = sorted(((w, d) for w in range(smallest*unit, count[0]+1, unit)
                    for d in range(smallest*unit, count[1]+1, unit)
                    if w*d*step*step <= wanted*1.35 and max(w, d) <= 3*min(w, d)),
                   key=lambda s: -_worth(s[0]*s[1]*step*step, wanted, 0))
    best = None
    # The best score so far without the car: no shape below it can win.
    least = -math.inf

    def offer(score, parts, outline):
        nonlocal best, least
        if score <= least:
            return
        outline = tuple(world(p) for p in outline)
        if not lot:
            steps = _steps(region, outline)
            if steps is None:
                return
            score -= 2.*steps
        parts = [[world(p) for p in part] for part in parts]
        if any(all(_apart(slot, part) for part in parts) for slot in slots):
            score += parking
        if best is None or score > best[0]:
            best = score, outline, axis
            least = score-parking

    for w, d in sizes:
        size = w*d*step*step
        for y in range(count[1]-d+1):
            for x in _bits(starts(y, w, d)):
                offer(_worth(size, wanted, 0), (corners(x, y, w, d),), corners(x, y, w, d))
    for w, d in sizes:
        size = w*d*step*step
        if _worth(size-2*MODULE*MODULE, wanted, 2) <= least:
            continue
        notches = _notches(w, d, unit, step, wanted, least)
        for y in range(count[1]-d+1) if notches else ():
            found = _without_corner(starts, y, w, d, notches)
            for x in _bits(_union(mask for mask, _ in found) & ~starts(y, w, d)):
                space = room(whole, x, y, w, d)
                if space >= wanted*.6 and _worth(space, wanted, 2) > least:
                    for mask, notch in found:
                        if mask >> x & 1 and notch[0] > least:
                            offer(notch[0], *_notched(corners, x, y, w, d, notch))
    # A wall may follow a slanting limit where the whole rectangle has no room.
    for w, d in sizes:
        size = w*d*step*step
        # A triangle saves one corner of the score.
        if _worth(min(size, wanted), wanted, .5) <= least:
            continue
        for y in range(0, count[1]-d+1, unit):
            free = starts(y, w, d)
            for x in range(0, count[0]-w+1, unit):
                space = min(size, room(some, x, y, w, d))
                if space < wanted*.6 or _worth(space, wanted, .5) <= least or free >> x & 1:
                    continue
                cut = _cut(rules, [world(p) for p in corners(x, y, w, d)], needs, planes, convex,
                           lambda size, count: _worth(size, wanted, count-2.5) > least)
                if cut and _narrowness(cut) > smallest*MODULE-1e-6 and (lot or _contains(region, cut)):
                    cut = tuple(local(p) for p in cut)
                    # Slanting walls cost more than square ones.
                    offer(_worth(area(cut), wanted, len(cut)-2.5), (cut,), cut)
    return best


def _sums(cells, least):
    """[y][x]: how many cells below and left of a grid point have the value."""
    sums = [[0]*(len(cells[0])+1 if cells else 1)]
    for line in cells:
        total, above = 0, sums[-1]
        sums.append([0])
        for x, c in enumerate(line):
            total += c >= least
            sums[-1].append(above[x+1]+total)
    return sums


def _worth(size, wanted, corners):
    return min(size, wanted)-.3*max(0., size-wanted)-1.2*corners


def _bits(mask):
    """The places of the ones in a number, lowest first."""
    while mask:
        low = mask & -mask
        yield low.bit_length()-1
        mask ^= low


def _union(masks):
    result = 0
    for mask in masks:
        result |= mask
    return result


def _notches(w, d, unit, step, wanted, least):
    """Corners that a rectangle can lose and still win, by depth: score, width, depth."""
    result = {}
    for cd in range(unit, d-2*unit+1, unit):
        for cw in range(2*unit, w-2*unit+1, unit):
            size = (w*d-cw*cd)*step*step
            if size < wanted*.6:
                break
            score = _worth(size, wanted, 2)
            if score > least:
                result.setdefault(cd, []).append((score, cw, cd))
    return result


def _without_corner(starts, y, w, d, notches):
    """Which corners the rectangle may lose to have room, and the columns, as bits, where."""
    found = []
    for cd, group in notches.items():
        for top in (0, 1):
            rest = starts(y+(0 if top else cd), w, d-cd)
            if not rest:
                continue
            row = y+(d-cd if top else 0)
            for score, cw, _ in group:
                beside = starts(row, w-cw, cd)
                for right in (0, 1):
                    mask = rest & (beside if right else beside >> cw)
                    if mask:
                        found.append((mask, (score, cw, cd, right, top)))
    # The first of equal shapes wins.
    return sorted(found, key=lambda f: f[1][1:])


def _notched(corners, x, y, w, d, notch):
    """Both rectangles of the shape, and its outline."""
    _, cw, cd, right, top = notch
    p = corners(x, y, w, d)
    beside = corners(x+(0 if right else cw), y+(d-cd if top else 0), w-cw, cd)
    rest = corners(x, y+(0 if top else cd), w, d-cd)
    k = (3, 2)[right] if top else (0, 1)[right]
    q = corners(x+(w-cw if right else 0), y+(d-cd if top else 0), cw, cd)
    # The notch replaces corner k by its three other corners.
    return (beside, rest), p[:k]+(q[k-1], q[k-2], q[(k+1) % 4])+p[k+1:]


def _cut(rules, ring, needs, planes, convex, promising):
    for edge, need in planes:
        if all(edge.depth(p) >= need-1e-9 for p in ring) or (
                not convex and _gap(ring, edge) >= need-1e-9):
            continue
        cut = []
        for a, b in zip(ring, ring[1:]+ring[:1]):
            s, t = edge.depth(a)-need, edge.depth(b)-need
            if s >= -1e-9:
                cut.append(a)
            if (s > 1e-9 and t < -1e-9) or (s < -1e-9 and t > 1e-9):
                f = s/(s-t)
                cut.append((a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])))
        ring = cut
        if len(ring) < 3:
            return None
    if any(math.dist(a, b) < SHORTEST_WALL for a, b in zip(ring, ring[1:]+ring[:1])):
        return None
    if not promising(area(ring), len(ring)):
        return None
    return tuple(ring) if _apart_from_edges(rules, ring, needs) else None


def _clear(rules, ring, height):
    return _apart_from_edges(rules, ring, [(e, rules.distance(e, height)) for e in rules.edges])


def _apart_from_edges(rules, ring, needs):
    # What lies far enough behind the line of an edge is as far from the edge itself.
    return _inside(rules.lot.points, ring[0]) and all(
        all([e.depth(p) >= need for p in ring]) or _gap(ring, e) >= need-1e-7 for e, need in needs)


def _triples(ring):
    return zip(ring[-1:]+ring[:-1], ring, ring[1:]+ring[:1])


def _turn(a, b, c):
    return (b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])


def _steps(region, outline):
    """How many upper walls step back; None where a step has no room for a roof."""
    count = 0
    for a, b in zip(outline, outline[1:]+outline[:1]):
        size = math.dist(a, b)
        u = (b[0]-a[0])/size, (b[1]-a[1])/size
        stands = False
        for c, d in zip(region, region[1:]+region[:1]):
            along = sorted((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1] for p in (c, d))
            if along[1] < 1e-6 or along[0] > size-1e-6:
                continue
            away = [abs((p[1]-a[1])*u[0]-(p[0]-a[0])*u[1]) for p in (c, d)]
            if max(away) <= 1e-6:
                stands = True
            elif min(away) < SHORTEST_WALL-1e-6 and abs(away[0]-away[1]) < 1e-6:
                return None
        count += not stands
    return count


def _car_slots(lot, rules):
    result = []
    for i in lot.roads:
        edge = rules.edges[i]
        size = math.dist(edge.start, edge.end)
        u = (edge.end[0]-edge.start[0])/size, (edge.end[1]-edge.start[1])/size
        for k in range(int((size-CAR[0])/(MODULE/2))+1):
            t = k*MODULE/2
            slot = [(edge.start[0]+u[0]*s+edge.inward[0]*r, edge.start[1]+u[1]*s+edge.inward[1]*r)
                    for s, r in ((t, .05), (t+CAR[0], .05), (t+CAR[0], CAR[1]), (t, CAR[1]))]
            if _contains(lot.points, slot):
                result.append(slot)
    return result


def _apart(first, second):
    """Whether two convex counterclockwise polygons do not overlap."""
    for one, two in ((first, second), (second, first)):
        for a, b in zip(one, one[1:]+one[:1]):
            if all((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) <= 1e-9 for p in two):
                return True
    return False


def _inside(ring, p):
    odd = False
    for a, b in zip(ring, ring[1:]+ring[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
            odd = not odd
    return odd


def _contains(ring, polygon):
    """Whether a polygon with common boundary parts allowed lies in the ring."""
    middle = sum(p[0] for p in polygon)/len(polygon), sum(p[1] for p in polygon)/len(polygon)
    small = [(p[0]+(middle[0]-p[0])*1e-6, p[1]+(middle[1]-p[1])*1e-6) for p in polygon]
    return _inside(ring, small[0]) and not any(
        _cross(a, b, c, d) for a, b in zip(ring, ring[1:]+ring[:1])
        for c, d in zip(small, small[1:]+small[:1]))


def _cross(a, b, c, d):
    def side(p, q, r): return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return side(a, b, c)*side(a, b, d) < 0 and side(c, d, a)*side(c, d, b) < 0


def _gap(ring, edge):
    """Distance between a polygon outline and an edge of the lot."""
    a, b = edge.start, edge.end
    best = math.inf
    for c, d in zip(ring, tuple(ring[1:])+tuple(ring[:1])):
        if _cross(a, b, c, d):
            return 0.
        best = min(best, _reach(a, b, c), _reach(c, d, a), _reach(c, d, b))
    return best


def _reach(a, b, p):
    u = b[0]-a[0], b[1]-a[1]
    t = ((p[0]-a[0])*u[0]+(p[1]-a[1])*u[1])/(u[0]*u[0]+u[1]*u[1])
    t = max(0., min(1., t))
    return math.hypot(a[0]+t*u[0]-p[0], a[1]+t*u[1]-p[1])
