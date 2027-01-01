# SPDX-License-Identifier: GPL-3.0-or-later
"""Division of a block into lots.

Every cut leaves an edge at a right angle and ends at the next edge it meets. All cuts
compete by one estimate of how well both parts can become lots, until each part is one.
A block first falls into holdings, whose owners divided for lots of different sizes.

A plan holds the cuts by the places where they start and end: so many metres from the
nearer end of a road, or a share of an earlier cut. A third entry says that the cut turns
once, at a right angle to both: it goes round a lot at the road, and the lot behind keeps a
strip to get there. On an edited block the same cuts are
drawn again, so the lots follow the roads. The block is only divided anew when one of
its lots is no longer fit to build on.
"""
from dataclasses import dataclass, replace
import math

from . import chance
from .blocks import Side, area, length


@dataclass(frozen=True)
class Wanted:
    """What builders divide for, in metres and square metres."""
    lot: float = 125.
    front: float = 7.6
    # A lot needs two metres at a road by law, a car needs more.
    access: float = 2.5
    trials: int = 5
    # How much the lots of different owners differ: deviation of the logarithm of the size.
    spread: float = 0.
    # Land much larger than usual was later sold in two, unless a part came out smaller than this.
    smallest: float = math.inf
    usual: float = math.inf
    # Owners who sold cheap lots behind others, as a share, and what this owner thinks such a lot is worse by.
    rear: float = 0.
    behind: float = None

    def of(self, share):
        """The same for lots of another size; a narrower front takes no house."""
        return replace(self, lot=self.lot*share, front=max(self.front*math.sqrt(share), min(self.front, NARROWEST)), spread=0.)


# Four modules of 910 mm and the gaps to the neighbours.
NARROWEST = 4.6
# How wide such a strip is: two metres by law, and nowadays enough for a car.
STRIP = 2.5, 3.1
# How wide the front of two lots is that lie one behind the other.
PAIR = STRIP[0]+NARROWEST, 13.
# What a lot behind another is worse than one at the road; for who wanted cheap lots it is better.
BEHIND, CHEAP = .8, -1.5
# A holding was large enough for this many ordinary lots.
HOLDING = 6
# Deviations from the usual size. What is much larger was sold in parts long ago.
FURTHEST = 1.2
# Land from this many times the usual size on was sold in two when its first owner had gone.
PARTED = 1.35


@dataclass(frozen=True)
class Lot:
    key: str
    ring: tuple     # of Side


def divide(ring, key, wanted=Wanted(), plan=None):
    """Lots of a block and the plan to pass on after the next edit."""
    if plan:
        lots = _again(ring, plan, wanted)
        if lots:
            return lots, plan
    best = None
    for trial in range(wanted.trials):
        r = chance(key, f'division {trial}')
        tree, cost = _tree(ring, wanted.of(r.uniform(.94, 1.06)) if not wanted.spread else wanted, r, [0])
        if best is None or cost < best[0]:
            best = cost, tree
    plan = {'key': key, 'cuts': _cuts(best[1]), 'ends': [[name, *ends] for name, ends in _ends(ring).items()],
            'areas': [area(leaf) for leaf in _leaves(best[1])]}
    return [Lot(f'{key}/{i}', leaf) for i, leaf in enumerate(_leaves(best[1]))], plan


def _leaves(tree):
    return [tree[0]] if tree[1] is None else _leaves(tree[2])+_leaves(tree[3])


def _cuts(tree):
    """Depth first: (start, end) of the cut, or None for a lot."""
    return [None] if tree[1] is None else [tree[1], *_cuts(tree[2]), *_cuts(tree[3])]


def _tree(ring, wanted, r, count):
    """The divided part and the cost of its lots."""
    if wanted.behind is None and area(ring) < HOLDING*wanted.lot:
        share = math.exp(wanted.spread*max(-FURTHEST, min(r.gauss(0., 1.), FURTHEST))) if wanted.spread else 1.
        wanted = replace(wanted.of(share), behind=CHEAP if r.random() < wanted.rear else BEHIND)
    size = wanted.lot
    if round(area(ring)/size) < 2 and area(ring) < 1.6*size:
        if not max(PARTED*wanted.usual, 2*wanted.smallest) < area(ring):
            return (ring, None), _cost(ring, wanted, 1)
        wanted = replace(wanted.of(area(ring)/2/size), usual=math.inf)
        size = wanted.lot
    best = None
    step = 1. if area(ring) < 6*size else 2.
    for i in range(len(ring)):
        long = length(ring, i)
        a, b = ring[i].a, ring[(i+1) % len(ring)].a
        n = max(0, int(long/step))
        for k in range(n):
            t = (k+r.uniform(.3, .7))/n
            u = (b[0]-a[0])/long, (b[1]-a[1])/long
            p = a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1])
            found = _meet(ring, i, p, (-u[1], u[0]))
            if not found:
                continue
            for j, v in {found, _leaning(ring, i, p, u, *found)}:
                parts = _split(ring, i, t, j, v, ('cut', count[0]))
                # No part may be cut off from the roads.
                if min(map(area, parts)) < .5*size or any(max(_fronts(part).values(), default=0.) < wanted.access for part in parts):
                    continue
                cost = sum(_cost(part, wanted) for part in parts)+r.uniform(0, .25)
                if best is None or cost < best[0]:
                    best = cost, i, t, j, v, None, parts
    for i, t, j, v, corner in _round(ring, size, r):
        parts = _split(ring, i, t, j, v, ('cut', count[0]), corner)
        if min(map(area, parts)) < .6*size or any(max(_fronts(part).values(), default=0.) < wanted.access for part in parts):
            continue
        # What counts behind is the land without the strip.
        rear, ahead = sorted(parts, key=lambda part: max(_fronts(part).values()))
        strip = max(_fronts(rear).values())*math.dist(_at(ring, i, t), corner)
        short = min(math.dist(corner, _at(ring, j, v)), (area(rear)-strip)/length(ring, i))
        cost = _cost(ahead, wanted)+wanted.behind+3*((area(rear)-strip)/size-1)**2+2.5*max(0., 1-short/wanted.front)**1.5+r.uniform(0, .25)
        if best is None or cost < best[0]:
            best = cost, i, t, j, v, corner, parts
    # A deep block may only hold lots that are larger than wanted, or strips.
    if best is None or best[0] > _cost(ring, wanted, 1):
        return (ring, None), _cost(ring, wanted, 1)
    _, i, t, j, v, corner, parts = best
    count[0] += 1
    cut = (_place(ring, i, t), _place(ring, j, v), *(['turns'] if corner else []))
    (first, a), (second, b) = (_tree(part, wanted, r, count) for part in parts)
    return (ring, cut, first, second), a+b


def _round(ring, size, r):
    """Cuts that leave a strip along one side of the front and turn behind the lot at the road."""
    if area(ring) > 4.5*size:
        return
    for i, side in enumerate(ring):
        long = length(ring, i)
        if not side.road or side.name[0] == 'corner' or long < STRIP[0]+NARROWEST:
            continue
        wide = r.uniform(STRIP[0], min(STRIP[1], long-NARROWEST))
        for j, t in (((i+1) % len(ring), wide/long), (i-1, 1-wide/long)):
            j %= len(ring)
            deep = length(ring, j)
            for k in range(8, int(deep)-7):
                v = (k+r.uniform(-.3, .3))/deep
                v = v if j == (i+1) % len(ring) else 1-v
                corner = _corner(ring, i, t, j, v)
                if corner and _inside(ring, corner):
                    yield i, t, j, v, corner


def _corner(ring, i, t, j, v):
    """Where lines at right angles to two edges, from places on them, meet inside."""
    (p, d), (q, e) = ((_at(ring, k, x), (-(b[1]-a[1])/length(ring, k), (b[0]-a[0])/length(ring, k)))
                      for k, x, a, b in ((k, x, ring[k].a, ring[(k+1) % len(ring)].a) for k, x in ((i, t), (j, v))))
    turn = d[0]*e[1]-d[1]*e[0]
    if abs(turn) < .5:
        return None
    s = ((q[0]-p[0])*e[1]-(q[1]-p[1])*e[0])/turn
    o = ((q[0]-p[0])*d[1]-(q[1]-p[1])*d[0])/turn
    return (p[0]+s*d[0], p[1]+s*d[1]) if s > 1. and o > 1. else None


def _inside(ring, p, near=1.5):
    """Within the outline and not close to it."""
    odd = False
    for s, o in zip(ring, (*ring[1:], ring[0])):
        a, b = s.a, o.a
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
            odd = not odd
        long = math.dist(a, b) or 1.
        u = min(max(((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/long**2, 0.), 1.)
        if math.dist(p, (a[0]+u*(b[0]-a[0]), a[1]+u*(b[1]-a[1]))) < near:
            return False
    return odd


def _at(ring, k, x):
    a, b = ring[k].a, ring[(k+1) % len(ring)].a
    return a[0]+x*(b[0]-a[0]), a[1]+x*(b[1]-a[1])


def _place(ring, i, t):
    side = ring[i]
    return side.name, side.s[0]+t*(side.s[1]-side.s[0])


def _meet(ring, i, p, d):
    """Where a line from p on edge i next meets the outline: edge and share of it."""
    best = None
    for j in range(len(ring)):
        if j == i:
            continue
        a, b = ring[j].a, ring[(j+1) % len(ring)].a
        e = b[0]-a[0], b[1]-a[1]
        turn = d[0]*e[1]-d[1]*e[0]
        if abs(turn) < 1e-9:
            continue
        t = ((a[0]-p[0])*e[1]-(a[1]-p[1])*e[0])/turn
        s = ((a[0]-p[0])*d[1]-(a[1]-p[1])*d[0])/turn
        if t > 1e-6 and 0 <= s <= 1 and (best is None or t < best[0]):
            best = t, j, s
    return best[1:] if best else None


def _leaning(ring, i, p, u, j, v):
    """The same cut turned halfway to the right angle at its other end."""
    a, b = ring[j].a, ring[(j+1) % len(ring)].a
    long = length(ring, j)
    w = (a[0]-b[0])/long, (a[1]-b[1])/long
    d = -u[1]-w[1], u[0]+w[0]
    if w[0]*u[0]+w[1]*u[1] < .8:
        return j, v
    return _meet(ring, i, p, d) or (j, v)


def _split(ring, i, t, j, v, name, corner=None):
    p, q = _at(ring, i, t), _at(ring, j, v)
    turn = math.dist(p, corner)/(math.dist(p, corner)+math.dist(corner, q)) if corner else 0.

    def part(i, t, j, v, back):
        """From a place on edge i round to one on edge j, and straight back."""
        n, sides = len(ring), []
        mid = _place(ring, i, t)[1]
        k, start = i, Side(_at(ring, i, t), ring[i].name, (mid, ring[i].s[1]), ring[i].road, ring[i].ground)
        while True:
            sides.append(start)
            k = (k+1) % n
            start = ring[k]
            if k == j:
                break
        sides.append(Side(start.a, start.name, (start.s[0], _place(ring, j, v)[1]), start.road, start.ground))
        if corner:
            sides.append(Side(_at(ring, j, v), name, (back[0], turn)))
            sides.append(Side(corner, name, (turn, back[1])))
        else:
            sides.append(Side(_at(ring, j, v), name, back))
        return tuple(s for m, s in enumerate(sides) if math.dist(s.a, sides[(m+1) % len(sides)].a) > .02)
    return part(i, t, j, v, (1., 0.)), part(j, v, i, t, (0., 1.))


def _fronts(ring):
    """Lengths at each road, the corner cuts apart."""
    result = {}
    for i, side in enumerate(ring):
        if side.road and side.name[0] != 'corner':
            result[side.name] = result.get(side.name, 0.)+length(ring, i)
    return result


def _cost(ring, wanted, n=None):
    """Zero for ideal lots; grows with every lot that the part can only hold badly."""
    whole, size = area(ring), wanted.lot
    n = n or max(1, round(whole/size))
    fronts = _fronts(ring)
    front = sum(fronts.values())/n if n > 1 else max(fronts.values(), default=0.)
    pairs = wanted.behind is not None and wanted.behind < 0
    cost = 0.
    if pairs and n > 1 and PAIR[0] <= 2*size*sum(fronts.values())/whole <= PAIR[1]:
        # Half of the lots lie behind the others.
        front *= n/(n-n//2)
        cost = n//2*wanted.behind
    elif pairs and n == 1 and wanted.access <= front <= STRIP[1]+.01:
        cost, front = wanted.behind, wanted.front
    cost += n*(30 if front < wanted.access else 0)+n*2.5*max(0., 1-front/wanted.front)**1.5
    # How far the part is from a rectangle along its longest edge.
    i = max(range(len(ring)), key=lambda i: length(ring, i))
    a, b = ring[i].a, ring[(i+1) % len(ring)].a
    u = (b[0]-a[0])/length(ring, i), (b[1]-a[1])/length(ring, i)
    x = [s.a[0]*u[0]+s.a[1]*u[1] for s in ring]
    y = [s.a[1]*u[0]-s.a[0]*u[1] for s in ring]
    wide, deep = sorted((max(x)-min(x), max(y)-min(y)))
    cost += 4*(1-whole/(wide*deep))
    if n == 1:
        # Somewhat longer than the wanted lot is still a good shape.
        cost += 3*(whole/size-1)**2+3*max(0., deep/wide-1.3*wanted.lot/wanted.front**2)
        cost += .5*sum(.02 < length(ring, i) < 1.2 and not ring[i].road for i in range(len(ring)))
    else:
        cost += 2*n*max(0., 1-wide/6.5)
    return cost


def _ends(ring):
    """How far each road runs along the block, to measure from its nearer end."""
    result = {}
    for side in ring:
        low, high = sorted(side.s)
        a, b = result.get(side.name, (low, high))
        result[side.name] = min(a, low), max(b, high)
    return result


def _again(ring, plan, wanted):
    """The lots of the plan on the edited block, or nothing when one is spoilt."""
    now, cuts, leaves = _ends(ring), iter(plan['cuts']), []
    old = {tuple(name): (a, b) for name, a, b in plan['ends']}

    def find(part, place):
        name, s = tuple(place[0]), place[1]
        if name[0] != 'cut':
            if name not in now or name not in old:
                return None
            (a, b), (c, d) = old[name], now[name]
            s = c+(s-a) if s-a < b-s else d-(b-s)
            s = min(max(s, c), d)
        for i, side in enumerate(part):
            low, high = sorted(side.s)
            if side.name == name and low-1e-9 <= s <= high+1e-9 and high > low:
                return i, (s-side.s[0])/(side.s[1]-side.s[0])
        return None

    count = [0]
    def follow(part):
        cut = next(cuts)
        if cut is None:
            leaves.append(part)
            return True
        first, second = (find(part, place) for place in cut[:2])
        if not first or not second or first[0] == second[0]:
            return False
        corner = _corner(part, *first, *second) if cut[2:] else None
        if cut[2:] and not (corner and _inside(part, corner, .5)):
            return False
        parts = _split(part, *first, *second, ('cut', count[0]), corner)
        count[0] += 1
        return all(follow(p) for p in parts)

    if not follow(tuple(ring)):
        return None
    for leaf, before in zip(leaves, plan['areas']):
        if not .7*before < area(leaf) < 1.45*before or max(_fronts(leaf).values(), default=0) < min(wanted.access, 2.):
            return None
    return [Lot(f"{plan['key']}/{i}", leaf) for i, leaf in enumerate(leaves)]
