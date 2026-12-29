# SPDX-License-Identifier: GPL-3.0-or-later
"""Rooms of a storey: the reason behind every window.

The outline is cut again and again along its grid. Of many random plans the best one
stays: big sunny living room, entrance at the road, wet rooms outside but not in front.
"""
from dataclasses import dataclass, field
import math

from roof_generator.core.footprint import area

from .parts import Wall

GROUND = ('living', 40), ('entrance', 7), ('stairs', 5), ('bath', 5), ('wash', 5), ('toilet', 2.6)
UPPER = ('bedroom', 22), ('bedroom', 17), ('bedroom', 13), ('stairs', 5), ('toilet', 2.6)
# Narrow houses of three storeys live on the middle one.
LOW = ('bedroom', 11), ('entrance', 6), ('stairs', 5), ('bath', 4.5), ('wash', 4), ('toilet', 2)
MIDDLE = ('living', 34), ('stairs', 5), ('toilet', 2.2)
PLANS = 1200


@dataclass
class Room:
    kind: str
    outline: tuple
    # Outer walls: index of the outline edge, start and end along it.
    walls: list = field(default_factory=list)


def program_of(storey, count, size):
    """Rooms of a storey of the given floor area in a house of ``count`` storeys."""
    if count == 3 and storey < 2:
        return (LOW, MIDDLE)[storey]
    if storey:
        return UPPER if size >= 42 else UPPER[:1]+UPPER[2:]
    return (*GROUND, ('tatami', 11)) if size > 52 else GROUND


def plan_rooms(outline, program, sun, road, rng, stairs=None):
    """``sun`` and ``road`` are the directions from the house to both."""
    walls = [Wall(a, b) for a, b in zip(outline, outline[1:]+outline[:1])]
    axis = max(walls, key=lambda w: w.length).u
    best = None
    for _ in range(PLANS):
        rooms = [Room(k, p, _outer(p, walls)) for k, p in _cut(outline, program, axis, rng)]
        score = sum(_score(r, walls, axis, sun, road) for r in rooms)
        if stairs:
            score -= .8*math.dist(_middle(next(r for r in rooms if r.kind == 'stairs').outline), stairs)
        if best is None or score > best[0]:
            best = score, rooms
    return best[1]


def _middle(ring):
    return sum(p[0] for p in ring)/len(ring), sum(p[1] for p in ring)/len(ring)


def _cut(ring, program, axis, rng):
    if len(program) == 1:
        return [(program[0][0], ring)]
    program = rng.sample(program, len(program))
    k = rng.randint(1, len(program)-1)
    share = sum(a for _, a in program[:k])/sum(a for _, a in program)
    d = axis if rng.random() < .5 else (-axis[1], axis[0])
    values = [p[0]*d[0]+p[1]*d[1] for p in ring]
    low, high, whole = min(values), max(values), area(ring)
    below, above = 0., 1.
    for _ in range(5):
        middle = low+(high-low)*(share-below)/(above-below)
        part = area(_half(ring, d, middle))/whole
        if abs(part-share) < .01:
            break
        if part < share:
            low, below = middle, part
        else:
            high, above = middle, part
    return (_cut(_half(ring, d, middle), program[:k], axis, rng)
            + _cut(_half(ring, (-d[0], -d[1]), -middle), program[k:], axis, rng))


def _half(ring, d, limit):
    result = []
    for p, q in zip(ring, ring[1:]+ring[:1]):
        s, t = p[0]*d[0]+p[1]*d[1]-limit, q[0]*d[0]+q[1]*d[1]-limit
        if s <= 0:
            result.append(p)
        if s*t < 0:
            f = s/(s-t)
            result.append((p[0]+f*(q[0]-p[0]), p[1]+f*(q[1]-p[1])))
    return tuple(result) or ring


def _outer(ring, walls):
    found = []
    for p, q in zip(ring, ring[1:]+ring[:1]):
        for i, w in enumerate(walls):
            s, t = (((r[0]-w.a[0])*w.u[0]+(r[1]-w.a[1])*w.u[1], (r[0]-w.a[0])*w.n[0]+(r[1]-w.a[1])*w.n[1]) for r in (p, q))
            if abs(s[1]) < 1e-6 and abs(t[1]) < 1e-6 and t[0]-s[0] > .3:
                found.append((i, s[0], t[0]))
    return found


def _score(room, walls, axis, sun, road):
    x = [p[0]*axis[0]+p[1]*axis[1] for p in room.outline]
    y = [p[1]*axis[0]-p[0]*axis[1] for p in room.outline]
    long, short = sorted((max(x)-min(x), max(y)-min(y)), reverse=True)
    narrow = {'living': 3.2, 'bedroom': 2.4, 'tatami': 2.4, 'bath': 1.5, 'entrance': 1.5}.get(room.kind, .85)
    score = -2*max(0., long/max(short, .1)-1.7)-4*max(0., narrow-short)

    def side(direction):
        return max((min(b-a, 4.)*(walls[i].n[0]*direction[0]+walls[i].n[1]*direction[1]) for i, a, b in room.walls), default=-4.)
    if room.kind in ('living', 'tatami', 'bedroom'):
        score += (2.2 if room.kind == 'living' else .8)*side(sun)+(0 if room.walls else -9)
    elif room.kind == 'entrance':
        score += 4*min(side(road), 1.7)
    elif room.kind != 'stairs':
        score += (1 if room.walls else -5)-.6*max(side(sun), 0.)-.4*max(side(road), 0.)
    return score
