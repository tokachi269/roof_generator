# SPDX-License-Identifier: GPL-3.0-or-later
"""Land without a house that is not parking: what its owner does with it, or no longer does."""
import math

from .fences import GROUND
from .foot import within
from .parts import Wall
from .planting import WIDE, WILD, grown, on_soil

GRASSES = 'weed', 'weed', 'weed', 'weed', 'weed', 'weed', 'dandelion', 'plantain'
STEEL = '#8a8f8b', '#a39a86', '#7f8f80', '#8c6a55'


def wasteland(parts, props, ring, walls, place, district, r):
    """One of four: cut now and then, left to the weeds, kept down below a black sheet, or a
    vegetable garden until somebody builds."""
    pick = r.random()
    behind = [w for i, w in enumerate(walls) if i not in place.roads]
    front = walls[place.front]
    for i in place.roads:
        # A row of kerbstones holds the ground above the road.
        for k in range(max(1, round(walls[i].length/.6))):
            long = walls[i].length/max(1, round(walls[i].length/.6))
            parts.box(('concrete', '#a09d95', .8), walls[i], (long*k+.004, long*(k+1)-.004), (-.12, -.01), (0, GROUND+.03))
    if pick < .3:
        _scattered(props, ring, 7., r, GRASSES, .9)
    elif pick < .6:
        _overgrown(props, ring, r)
        if r.random() < .6:
            _shack(parts, ring, behind, r)
    elif pick < .78:
        _sheet(parts, props, ring, walls, [walls[i] for i in place.roads], r)
    else:
        _vegetables(parts, props, ring, front, r)
        _shack(parts, ring, behind, r, 1.7, 1.4)
    on_soil(props, behind, lambda p: within(ring, p), GROUND, 2., r, WILD, .8)
    if pick < .6 and r.random() < .5:
        _left(parts, ring, behind, r)


def _spots(ring, count, r):
    x, y = [p[0] for p in ring], [p[1] for p in ring]
    return [p for p in ((r.uniform(min(x), max(x)), r.uniform(min(y), max(y))) for _ in range(count)) if within(ring, p)]


def _scattered(props, ring, per, r, kinds, size):
    x, y = [p[0] for p in ring], [p[1] for p in ring]
    for p in _spots(ring, int((max(x)-min(x))*(max(y)-min(y))*per), r):
        kind = r.choice(kinds)
        props.append(grown(kind, p, GROUND, size*r.uniform(.6, 1.7) if kind == 'weed' else size*r.uniform(.35, .75), r))


def _overgrown(props, ring, r):
    """Each kind spreads from where it began, and the tall ones shade out the rest."""
    x, y = [p[0] for p in ring], [p[1] for p in ring]
    land = (max(x)-min(x))*(max(y)-min(y))
    taken = []
    for kind, share, per in (('miscanthus', .1, 5), ('goldenrod', .1, 9), ('bindweed', .1, 4), ('horseweed', .08, 12)):
        for p in _spots(ring, max(1, int(land*share/3)), r):
            for _ in range(per):
                q = p[0]+r.gauss(0, .8), p[1]+r.gauss(0, .8)
                size = r.uniform(.6, 1.2)
                if within(ring, q) and all(math.dist(q, s) > .5*(half+WIDE[kind]*size/2) for s, half in taken):
                    taken.append((q, WIDE[kind]*size/2))
                    props.append(grown(kind, q, GROUND, size, r))
    _scattered(props, ring, 9., r, GRASSES, 1.2)


def _sheet(parts, props, ring, walls, kerbs, r):
    """Black cloth in lengths of two metres, pinned down; weeds find the seams and the tears."""
    w = max(walls, key=lambda w: w.length)
    deep = max((p[0]-w.a[0])*-w.n[0]+(p[1]-w.a[1])*-w.n[1] for p in ring)
    step = .5

    def on_ground(p):
        return within(ring, p) and all((p[0]-v.a[0])*v.n[0]+(p[1]-v.a[1])*v.n[1] < -.125 for v in kerbs)
    for lane in range(int(deep/2)+1):
        rows = []
        for k in range(int(w.length/step)+1):
            row = [w.point(step*k, -(.12+2*lane+.5*j), 0)[:2] for j in range(5)]
            if not all(map(on_ground, row)):
                if len(rows) > 1:
                    _length(parts, rows, lane)
                rows = []
                continue
            # The wind has lifted it a little between the pins.
            rows.append([(*p, GROUND+.012+.003*(lane % 2)+(r.uniform(.0, .035) if j % 4 else .004)) for j, p in enumerate(row)])
        if len(rows) > 1:
            _length(parts, rows, lane)
        for k in range(int(w.length/.9)):
            p = w.point(.4+.9*k, -(.17+2*lane), 0)[:2]
            if on_ground(p):
                parts.tube(('plastic', '#2f3a34'), [(*p, GROUND+.03), (*p, GROUND+.036)], .03, 10)
            if r.random() < .3:
                q = w.point(.9*k+r.random(), -(.1+2*lane), 0)[:2]
                if within(ring, q):
                    props.append(grown(r.choice(WILD[:5]), q, GROUND, r.uniform(.5, 1.2), r))


def _length(parts, rows, lane):
    parts.slab(('cloth', '#33352f'), rows, (0., 0., -.003))


def _vegetables(parts, props, ring, front, r):
    """Ridges side by side, some below black film, some with poles; a path of earth between them."""
    kinds = (('hydrangea', .42, .5), ('fern', .7, .4), ('lilyturf', 1.1, .22), ('aucuba', .45, .45), ('goldenrod', .55, .4), ('', 0., 1.))
    lines, poles = int((front.length-1.4)/1.15), 0
    for k in range(lines):
        u, kind = .9+1.15*k, r.choice(kinds if poles < 2 else kinds[:4])
        poles += kind[0] == 'goldenrod'
        n, runs = .9, []
        while n < 25. and all(within(ring, front.point(u+s, -n-.5, 0)[:2]) for s in (-.4, .4)):
            n += .5
        if n < 2.5:
            continue
        end, film = n-.6, r.random() < .4
        section = [(-.36, 0.), (-.24, .13), (0., .16), (.24, .13), (.36, 0.)]
        rows = [[front.point(u+s, -m, GROUND-.005+h*q) for s, h in section] for m, q in ((.9, .0), (1.05, 1.), *((1.05+(end-1.2)*t/4, 1.) for t in range(1, 4)), (end-.15, 1.), (end, 0.))]
        parts.surface(('plastic', '#2c2d2c', .5) if film else ('soil', 'tilled'), [(a[j], a[j+1], b[j+1], b[j]) for a, b in zip(rows, rows[1:]) for j in range(4)], (0, 0, 1))
        name, size, step = kind
        m = 1.2
        while name and m < end-.2:
            if r.random() < .93:
                props.append(grown(name, front.point(u+r.uniform(-.04, .04), -m, 0)[:2], GROUND+.13, size, r))
            m += step
        if name == 'goldenrod':
            # Tomatoes and beans climb poles tied to a bar.
            m = 1.2
            while m < end-.1:
                a, b = front.point(u-.22, -m, GROUND+.05), front.point(u+.03, -m, GROUND+1.75)
                parts.tube(('plastic', '#4f7a55'), [a, b], .008, 6)
                parts.tube(('plastic', '#4f7a55'), [front.point(u+.22, -m, GROUND+.05), front.point(u-.03, -m, GROUND+1.75)], .008, 6)
                m += .8
            parts.tube(('plastic', '#4f7a55'), [front.point(u, -1.1, GROUND+1.66), front.point(u, -end+.1, GROUND+1.66)], .008, 6)


def _room_for(ring, walls, wide, deep, r, taken=()):
    """A place against a boundary: (wall, start)."""
    for w in r.sample(walls, len(walls)):
        starts = [.5+.4*k for k in range(int((w.length-wide-1.)/.4)+1)] if w.length > wide+1. else []
        for u in r.sample(starts, len(starts)):
            if all(within(ring, w.point(u+x, -y, 0)[:2]) for x in (0, wide/2, wide) for y in (.3, .3+deep/2, .5+deep)):
                return w, u
    return None


def _shack(parts, ring, walls, r, wide=2.6, deep=1.9):
    """Posts and rusty sheets under a roof that leans, for tools and what may still be of use."""
    found = _room_for(ring, walls, wide, deep, r)
    if not found:
        return
    w, u = found
    tone, high = r.choice(STEEL), r.uniform(1.85, 2.1)
    inner = Wall(w.point(u+wide, -.3, 0)[:2], w.point(u, -.3, 0)[:2])
    corner = [inner.point(x, n, 0)[:2] for x, n in ((0, deep), (0, 0), (wide, 0), (wide, deep))]
    sides = [Wall(a, b) for a, b in zip(corner, corner[1:])]
    for side, sheet in zip(sides, (tone, r.choice(STEEL), tone)):
        parts.box(('tin', sheet, .9), side, (0, side.length), (-.02, .0), (GROUND+.04, GROUND+high-.12))
    for x in (.04, wide/2, wide-.12):
        parts.box(('door', '#6f5d49'), inner, (x, x+.08), (deep-.08, deep), (GROUND, GROUND+high-.04))
    parts.box(('door', '#6f5d49'), inner, (0, wide), (deep-.08, deep), (GROUND+high-.12, GROUND+high-.04))
    # Half of the front is closed with boards.
    for k in range(int(wide/2/.16)):
        parts.box(('door', r.choice(('#7f6c55', '#8a7862', '#6f5d49'))), inner, (.05+.16*k, .2+.16*k), (deep, deep+.018), (GROUND+.03, GROUND+high-.14-r.uniform(0, .06)))
    rows = [[inner.point(x, n, GROUND+high+.06-.09*n+.012*math.cos(2*math.pi*x/.19)) for x in (-.15+(wide+.3)*k/60 for k in range(61))] for n in (-.12, deep+.3)]
    parts.slab(('tin', r.choice(STEEL), 1.), rows, (0., 0., -.004))
    for x, n in ((.3, .4), (wide-.7, .5), (wide/2, deep-.2)):
        z = GROUND+high+.075-.09*n
        parts.box(('concrete', '#8f8d86', .8), inner, (x, x+.39), (n, n+.19), (z, z+.1))
    # Within: a stack of crates.
    for k in range(r.randint(2, 4)):
        parts.box(('plastic', r.choice(('#4a6f9a', '#b58a3c', '#8a4a40', '#5f7f66')), .4), inner, (wide/2+.25+.02*(k % 2), wide/2+.75+.02*(k % 2)), (.2, .55), (GROUND+.31*k, GROUND+.3+.31*k))


def _left(parts, ring, walls, r):
    """What a builder forgot: a stack of blocks or a bundle of pipes."""
    found = _room_for(ring, walls, 1.7, .7, r)
    if not found:
        return
    w, u = found
    if r.random() < .5:
        for z in range(3):
            for k in range(4-z):
                parts.box(('concrete', '#96948c', .8), w, (u+.41*k+.05*z, u+.41*k+.39+.05*z), (-.5, -.31), (GROUND+.195*z, GROUND+.19+.195*z))
    else:
        for z in range(3):
            for k in range(6-z):
                n = -.35-.06*k-.03*z
                parts.tube(('metal', '#8a6f5a', .8), [w.point(u+.03*((k*7+z) % 5), n, GROUND+.03+.052*z), w.point(u+1.6, n, GROUND+.03+.052*z)], .03, 10)
