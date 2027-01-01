# SPDX-License-Identifier: GPL-3.0-or-later
"""Land without a house that is not parking: what its owner does with it, or no longer does."""
import math

from .fences import GROUND
from .parts import Wall, within
from .planting import WIDE, WILD, grown, on_soil

GRASSES = 'weed', 'weed', 'weed', 'weed', 'weed', 'weed', 'dandelion', 'plantain'
STEEL = '#8a8f8b', '#a39a86', '#7f8f80', '#8c6a55'


def wasteland(parts, props, ring, walls, place, district, r):
    """One of four: cut now and then, left to the weeds, kept down below a black sheet, or with
    a few ridges of vegetables until somebody builds."""
    pick = r.random()
    behind = [w for i, w in enumerate(walls) if i not in place.roads]
    for i in place.roads:
        # A row of kerbstones holds the ground above the road.
        for k in range(max(1, round(walls[i].length/.6))):
            long = walls[i].length/max(1, round(walls[i].length/.6))
            parts.box(('concrete', '#a09d95', .8), walls[i], (long*k+.004, long*(k+1)-.004), (-.12, -.01), (0, GROUND+.03))
    if pick < .34:
        _scattered(props, ring, 7., r, GRASSES, .9)
    elif pick < .66:
        _overgrown(props, ring, r)
        if r.random() < .6:
            _shack(parts, ring, behind, r)
    elif pick < .9:
        _sheet(parts, props, ring, walls, [walls[i] for i in place.roads], r)
    else:
        wide, deep = (r.uniform(*size) for size in PLOT)
        found = _room_for(ring, behind, wide, deep, r)
        _scattered(props, ring, 6., r, GRASSES, .7)
        if found:
            w, u = found
            plot = [w.point(x, -y, 0)[:2] for x, y in ((u-.15, .1), (u-.15, deep+.5), (u+wide+.15, deep+.5), (u+wide+.15, .1))]
            props[:] = [p for p in props if not within(plot, p[1:3])]
            vegetables(parts, props, w, u, wide, deep, r)
    on_soil(props, behind, lambda p: within(ring, p), GROUND, 2., r, WILD, .8)
    if pick < .66 and r.random() < .5:
        _left(parts, ring, behind, r)


def _spots(ring, count, r):
    x, y = [p[0] for p in ring], [p[1] for p in ring]
    return [p for p in ((r.uniform(min(x), max(x)), r.uniform(min(y), max(y))) for _ in range(count)) if within(ring, p)]


def _scattered(props, ring, per, r, kinds, size):
    """Thick where the first ones took hold, thin where the ground is hard. Each patch has its kind."""
    x, y = [p[0] for p in ring], [p[1] for p in ring]
    land = (max(x)-min(x))*(max(y)-min(y))
    patches = [(p, r.uniform(.5, 1.9), r.choice(kinds)) for p in _spots(ring, max(3, int(land/9)), r)]
    for p in _spots(ring, int(land*per*1.7), r):
        thick, kind = max(((math.exp(-(math.dist(p, q)/far)**2), k) for q, far, k in patches), default=(0., None))
        if r.random() > .12+.88*thick:
            continue
        kind = kind if r.random() < .6*thick else r.choice(kinds)
        props.append(grown(kind, p, GROUND, (.7+.5*thick)*size*(r.uniform(.6, 1.7) if kind == 'weed' else r.uniform(.35, .75)), r))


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


# A family tends so much beside its work: along the boundary, and away from it.
PLOT = (2.3, 4.2), (1.9, 2.9)
RIDGE = .74
CROPS = ('cabbage', .4, 1.4), ('leek', .12, 1.1), ('taro', .55, 1.), ('leek', .1, .9), ('cabbage', .32, 1.1), ('tomato', .48, 1.), ('', 1., 1.)


def vegetables(parts, props, w, u, wide, deep, r):
    """A square of tilled earth at a boundary with a few short ridges side by side, each with one crop,
    some below black film. ``u`` is where it starts along the wall."""
    near, far = .3, .3+deep
    edge = r.random()
    if edge >= .45:
        # Spades leave no straight edge, and the earth runs out over the ground.
        mid, rim = (u+wide/2, (near+far)/2), []
        for a, b in (((u, near), (u+wide, near)), ((u+wide, near), (u+wide, far)), ((u+wide, far), (u, far)), ((u, far), (u, near))):
            count = round(math.dist(a, b)/.22)
            rim += [(a[0]+(b[0]-a[0])*k/count+r.uniform(-.05, .04), a[1]+(b[1]-a[1])*k/count+r.uniform(-.05, .04)) for k in range(count)]
        inner = [(x+(mid[0]-x)*.12, m+(mid[1]-m)*.12) for x, m in rim]
        low, high = ([w.point(x, -m, z) for x, m in ring] for ring, z in ((rim, GROUND-.004), (inner, GROUND+.014)))
        parts.surface(('soil', 'tilled'), [*((low[k-1], low[k], high[k], high[k-1]) for k in range(len(rim))), high], (0, 0, 1))
    else:
        parts.box(('soil', 'tilled'), w, (u, u+wide), (-far, -near), (GROUND-.05, GROUND+.012))
        # Boards or blocks keep the earth in.
        kind, high, thick = (('door', r.choice(('#7f6c55', '#6f5d49', '#8a7862'))), .11, .025) if edge < .25 else (('concrete', '#96948c', .8), .08, .1)
        for a, b, m, n in ((u-thick, u+wide+thick, near-thick, near), (u-thick, u+wide+thick, far, far+thick), (u-thick, u, near, far), (u+wide, u+wide+thick, near, far)):
            parts.box(kind, w, (a, b), (-n, -m), (GROUND-.05, GROUND+high+r.uniform(-.01, .01)))
    lines, staked = int((wide-.1)/RIDGE), False
    first = u+(wide-RIDGE*lines)/2+RIDGE/2
    for k in range(lines):
        name, step, size = r.choice(CROPS[:5] if staked else CROPS)
        at, a, b = first+RIDGE*k+r.uniform(-.03, .03), near+.1+r.uniform(0, .06), far-.1-r.uniform(0, .12)
        film = name and name != 'leek' and r.random() < .35
        section = (-.27, 0.), (-.18, .1), (0., .13), (.18, .1), (.27, 0.)
        ends = (a, 0.), (a+.12, 1.), *((a+.12+(b-a-.24)*t/4, r.uniform(.85, 1.1)) for t in range(1, 4)), (b-.12, 1.), (b, 0.)
        rows = [[w.point(at+s, -m, GROUND+.005+h*q) for s, h in section] for m, q in ends]
        parts.surface(('plastic', '#2c2d2c', .5) if film else ('soil', 'tilled'), [(p[j], p[j+1], q[j+1], q[j]) for p, q in zip(rows, rows[1:]) for j in range(4)], (0, 0, 1))
        grow, m = r.uniform(.6, 1.05), a+.18
        while name and m < b-.12:
            # Some were eaten, and some came to nothing.
            if r.random() < .9:
                props.append(grown(name, w.point(at+r.uniform(-.03, .03), -m, 0)[:2], GROUND+.11, size*grow*r.uniform(.8, 1.1), r))
            m += step*r.uniform(.92, 1.08)
        if name == 'tomato':
            staked, pole = True, ('plastic', '#4f7a55')
            for m in [a+.15+(b-a-.3)*t/3 for t in range(4)]:
                for side in (-.2, .2):
                    parts.tube(pole, [w.point(at+side, -m, GROUND), w.point(at-side*.15, -m+r.uniform(-.03, .03), GROUND+r.uniform(1.5, 1.62))], .007, 6)
            parts.tube(pole, [w.point(at, -a-.02, GROUND+1.43), w.point(at, -b+.02, GROUND+1.45)], .007, 6)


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
