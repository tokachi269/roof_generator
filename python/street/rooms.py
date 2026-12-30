# SPDX-License-Identifier: GPL-3.0-or-later
"""Rooms of a storey: the reason behind every window.

The outline is cut again and again along its grid. Of many random plans the best one
stays: big sunny living room, entrance at the road, wet rooms outside but not in front.
"""
from dataclasses import dataclass, field
import math

from .parts import Wall

GROUND = ('living', 40), ('entrance', 7), ('stairs', 5), ('bath', 5), ('wash', 5), ('toilet', 2.6)
UPPER = ('bedroom', 22), ('bedroom', 17), ('bedroom', 13), ('stairs', 5), ('toilet', 2.6)
# Narrow houses of three storeys live on the middle one.
LOW = ('bedroom', 11), ('entrance', 6), ('stairs', 5), ('bath', 4.5), ('wash', 4), ('toilet', 2)
MIDDLE = ('living', 34), ('stairs', 5), ('toilet', 2.2)
PLANS = 1200
NARROW = {'living': 3.2, 'bedroom': 2.4, 'tatami': 2.4, 'bath': 1.5, 'entrance': 1.5}
DOOR = 1.55, 15.      # the wall a door needs towards the road, and what a plan without it loses
# What a metre of wall towards the sun is worth, up to the length of LONG.
LIGHT, LONG = {'living': 2.2, 'tatami': .8, 'bedroom': .8}, 4.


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
    toward = [(w.n[0]*sun[0]+w.n[1]*sun[1], w.n[0]*road[0]+w.n[1]*road[1]) for w in walls]
    # No room gets more light than one with a long wall on the best side.
    whole = [(i, 0., LONG) for i in range(len(walls))]
    limit = sum(max(_light(kind, whole, toward), 1. if kind not in LIGHT else -math.inf) for kind, _ in program)
    best = None
    for _ in range(PLANS):
        cuts = _draw(program, rng)
        spare = math.inf if best is None else limit-best[0]+1e-6
        found = []
        if _cut(outline, cuts, axis, found, spare) is None:
            continue
        rooms = [Room(kind, ring, _outer(ring, walls)) for kind, ring, _ in found]
        score = sum(form+_light(r.kind, r.walls, toward) for r, (*_, form) in zip(rooms, found))
        if stairs:
            score -= .8*math.dist(_middle(next(r for r in rooms if r.kind == 'stairs').outline), stairs)
        if best is None or score > best[0]:
            best = score, rooms
    return best[1]


def _middle(ring):
    return sum(p[0] for p in ring)/len(ring), sum(p[1] for p in ring)/len(ring)


def _draw(program, rng):
    """One random plan before any room is measured: a kind, or the share below a cut,
    whether it runs across the axis, and the plans of both sides."""
    if len(program) == 1:
        return program[0][0]
    program = rng.sample(program, len(program))
    k = rng.randint(1, len(program)-1)
    share = sum([a for _, a in program[:k]])/sum([a for _, a in program])
    along = rng.random() < .5
    return share, along, _draw(program[:k], rng), _draw(program[k:], rng)


def _cut(ring, plan, axis, found, spare):
    """Add the rooms of a plan to ``found`` as kind, outline and score of the form. Returns what
    is left of ``spare``, or None as soon as bad forms have used it up."""
    if isinstance(plan, str):
        form = _form(plan, ring, axis)
        found.append((plan, ring, form))
        return spare+form if spare+form >= 0 else None
    share, along, first, second = plan
    dx, dy = axis if along else (-axis[1], axis[0])
    values = [x*dx+y*dy for x, y in ring]
    low, high, whole = min(values), max(values), _area(ring)
    below, above = 0., 1.
    for _ in range(5):
        middle = low+(high-low)*(share-below)/(above-below)
        half = _half(ring, [v-middle for v in values])
        part = _area(half)/whole
        if abs(part-share) < .01:
            break
        if part < share:
            low, below = middle, part
        else:
            high, above = middle, part
    spare = _cut(half, first, axis, found, spare)
    return None if spare is None else _cut(_half(ring, [middle-v for v in values]), second, axis, found, spare)


def _area(ring):
    ox, oy = ring[0]
    total = x = y = 0.
    for p in ring[1:]:
        u, v = p[0]-ox, p[1]-oy
        total += x*v-y*u
        x, y = u, v
    return total/2


def _half(ring, depths):
    """The part of the ring whose points have no positive depth."""
    result = []
    p, s = ring[0], depths[0]
    for q, t in zip(ring[1:]+ring[:1], depths[1:]+depths[:1]):
        if s <= 0:
            result.append(p)
        if s*t < 0:
            f = s/(s-t)
            result.append((p[0]+f*(q[0]-p[0]), p[1]+f*(q[1]-p[1])))
        p, s = q, t
    return tuple(result) or ring


def _outer(ring, walls):
    on = [{i for i, w in enumerate(walls) if abs((x-w.a[0])*w.n[0]+(y-w.a[1])*w.n[1]) < 1e-6} for x, y in ring]
    found = []
    for p, q, here, there in zip(ring, ring[1:]+ring[:1], on, on[1:]+on[:1]):
        for i in sorted(here & there):
            w = walls[i]
            s, t = ((r[0]-w.a[0])*w.u[0]+(r[1]-w.a[1])*w.u[1] for r in (p, q))
            if t-s > .3:
                found.append((i, s, t))
    return found


def _form(kind, ring, axis):
    """What it costs a room to be long or narrow, never above zero."""
    ax, ay = axis
    x, y = [p[0]*ax+p[1]*ay for p in ring], [p[1]*ax-p[0]*ay for p in ring]
    short, long = sorted((max(x)-min(x), max(y)-min(y)))
    return -2*max(0., long/max(short, .1)-1.7)-4*max(0., NARROW.get(kind, .85)-short)


def _light(kind, outer, toward):
    """What the outer walls of a room are worth; ``toward`` holds how far each wall faces the
    sun and the road."""
    sun, road = (max((min(b-a, LONG)*toward[i][k] for i, a, b in outer), default=-LONG) for k in (0, 1))
    if kind == 'entrance':
        # Nobody walks around the house to its door; without a wall at the road all else counts less.
        return 4*min(road, 1.7)-(DOOR[1] if road < DOOR[0] else 0.)
    if kind == 'stairs':
        return 0.
    if kind in LIGHT:
        return LIGHT[kind]*sun+(0 if outer else -9)
    return (1 if outer else -5)-.6*max(sun, 0.)-.4*max(road, 0.)
