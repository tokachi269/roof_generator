# SPDX-License-Identifier: GPL-3.0-or-later
"""What people fix to their house: cooling, gas and water heating, meters, aerial and solar panels."""
from functools import partial
import math

from .fittings import dish, shut
from .parts import Wall, along_wall, carries, covers

# Air conditioners per household of two and more, March 2023: 2.89 (Cabinet Office). They
# stand for the rooms people stay in; the share is set to meet that number.
COOLED = {'living': .95, 'bedroom': .66, 'tatami': .5}


def equipment(parts, floors, rooms, balconies, roofs, style, site, r, tops, entrance, taken):
    """``rooms`` are the kinds of the rooms per storey and their outer walls,
    ``taken`` stretches of the walls at the ground: (wall, middle, half).

    Returns the upper end of the pipe that rises from the electricity meter."""
    walls = floors[0][0]
    facing = sorted(walls, key=lambda w: -(w.n[0]*site.road[0]+w.n[1]*site.road[1]))
    meter = None

    def rise(w, u):
        """The end of the pipe, or of the wall below something in its way."""
        high = tops[0]
        for k in range(1, len(floors)):
            if not shut(floors, k, w, u, .03):
                break
            high = tops[k]
        high -= .5
        return next(z for z in (high-.1*k for k in range(100)) if z < 2.2 or parts.clear(w.before(u-.03, u+.03, .05), 2.04, z))
    spots = []
    for w in facing[:2]:
        u = _free(parts, floors, entrance, w, .12, entrance[1]+1.3 if w is entrance[0] else w.length*.2, (), (1.7, 2.06, .12), partial(rise, w))
        if u is not None:
            spots.append((w, u, rise(w, u)))
    # At the road, but rather where the pipe reaches the top of the wall.
    for w, u, high in sorted(spots, key=lambda s: -s[2])[:1]:
        parts.box(('plastic', '#d8d4c8'), w, (u-.09, u+.09), (0, .11), (1.72, 2.04))
        parts.box(('glass', 'dark'), w, (u-.055, u+.055), (.11, .114), (1.86, 1.98))
        taken.append((w, u, .12))
        meter = w.point(u, .03, high)
        parts.fill(w.before(u-.09, u+.09, .11), 1.72, 2.04)
        parts.fill(w.before(u-.03, u+.03, .05), 2.04, high)
        pipe = 'plastic', '#cfcabd'
        parts.tube(pipe, [w.point(u, .03, 2.04), meter], .014, 8)
        for k in range(int((high-2.2)/.9)+1):
            parts.box(('metal', '#9a9d9b', .3), w, (u-.027, u+.027), (0, .047), (2.14+.9*k, 2.158+.9*k))
        # The line comes in below a small cover.
        parts.box(pipe, w, (u-.03, u+.03), (0, .05), (high-.07, high+.02))
    sides = sorted(walls, key=lambda w: w.n[0]*site.sun[0]+w.n[1]*site.sun[1])
    _hot_water(parts, floors, entrance, sides, facing, style, site, r, taken)
    _cooling(parts, floors, rooms, balconies, style, site, r, tops, entrance, taken)
    _reception(parts, floors, roofs, style, r, tops)
    if r.random() < style.solar:
        _solar(parts, roofs, site.sun)
    return meter


# Of the houses before and after 2001 with waste pipes on the wall; later ones hide them inside.
OUTSIDE = .65, .12


def drains(parts, floors, rooms, balconies, style, site, r, tops, entrance, taken):
    """Pipes that lead waste water from the upper storeys down the wall, and the rain from
    balconies, each where no window is in its way."""
    tone = 'plastic', r.choice(('#a9a79f', '#b9b3a2', '#8d8c86', '#cfc9b9', '#6f5f52')), style.grime

    def down(storey, w, u, high, radius, off):
        """From ``high`` on the wall to the lid of its shaft in the ground."""
        for k in range(storey):
            if not shut(floors, k, w, u, radius+.05) or not any(carries(v, w, u) for v in floors[k][0]):
                return None
        g = next(v for v in floors[0][0] if carries(v, w, u))
        x = along_wall(g, w, u)
        if any(on is g and abs(x-v) < half+radius+.05 for on, v, half in taken) or g is entrance[0] and abs(x-entrance[1]) < 1.2 \
                or not parts.clear(w.before(u-radius-.01, u+radius+.01, off+radius), .03, high):
            return None
        parts.fill(w.before(u-radius-.01, u+radius+.01, off+radius), .03, high)
        taken.append((g, x, radius+.03))
        parts.tube(tone, [w.point(u, off, high), w.point(u, off, .02)], radius, 12)
        for k in range(int((high-.5)/1.2)+1):
            z = .45+1.2*k
            parts.box(('metal', '#9a9c99', style.worn), w, (u-radius-.012, u+radius+.012), (0, off+radius*.6), (z, z+.022))
            # Lengths are glued into sleeves.
            if k % 2:
                parts.tube(tone, [w.point(u, off, z+.3), w.point(u, off, z+.38)], radius+.006, 12)
        c = w.point(u, off+.24, 0)
        parts.tube(('plastic', '#8f918b', .3), [(*c[:2], .1), (*c[:2], .137)], .11, 16)
        return g
    if r.random() < OUTSIDE[style.year >= 2001]:
        for storey in range(1, len(rooms)):
            for kind, outer in rooms[storey]:
                if kind not in ('toilet', 'bath', 'wash'):
                    continue
                for w in sorted(outer, key=lambda w: w.n[0]*site.road[0]+w.n[1]*site.road[1]):
                    spots = [w.length*k/8 for k in range(1, 8)]
                    u = next((u for u in spots if shut(floors, storey, w, u, .1, .5)), None)
                    z = tops[storey-1]+.22
                    if u is not None and down(storey, w, u, z, .05, .085):
                        # It leaves the wall above the floor and breathes above.
                        parts.tube(tone, [w.point(u, 0, z+.04), w.point(u, .085, z+.04), w.point(u, .085, z-.02)], .05, 12)
                        if style.year < 1995 and shut(floors, storey, w, u, .1):
                            parts.tube(tone, [w.point(u, .085, z), w.point(u, .085, tops[storey]-.55)], .024, 10)
                            parts.tube(tone, [w.point(u, .085, tops[storey]-.55), w.point(u, .085, tops[storey]-.49)], .034, 10)
                        break
    for w, a, b, floor in balconies:
        storey = tops.index(floor)+1
        for u in r.sample((a+.14, b-.14), 2):
            v = next((v for v in floors[storey-1][0] if carries(v, w, u)), None)
            if v is not None and down(storey, w, u, floor-.42, .03, .05):
                parts.tube(tone, [w.point(u, .05, floor-.44), w.point(u, .05, floor-.38), w.point(u, .16, floor-.34), w.point(u, .16, floor-.3)], .03, 10)
                break


def _free(parts, floors, entrance, w, half, wanted, taken, size, value=lambda u: 0.):
    """The place on a wall of the ground floor without windows that is next to the wanted one,
    where nothing else fills the ``size`` (from, to, out); the highest ``value`` goes first."""
    spots = [w.length*k/24 for k in range(1, 24)]
    spots = [u for u in spots if half+.1 < u < w.length-half-.1
             and all(abs(u-o.u) > o.reach+half+.06 for o in floors[0][1] if o.wall is w)
             and all(abs(u-v) > half+wide+.06 for on, v, wide in taken if on is w)
             and parts.clear(w.before(u-half, u+half, size[2]), *size[:2])]
    if w is entrance[0]:
        spots = [u for u in spots if abs(u-entrance[1]) > 1.+half]
    return min(spots, key=lambda u: (-value(u), abs(u-wanted)), default=None)


def _hot_water(parts, floors, entrance, sides, facing, style, site, r, taken):
    """A gas heater with its meter or bottles, or the tank of an electric heat pump."""
    if site.gas == 'none':
        for w in sides:
            u = _free(parts, floors, entrance, w, .75, w.length*r.uniform(.3, .7), taken, (.05, 2.05, .8))
            if u is not None and site.own(w.point(u, 0, 0)[:2], w.n) > .95:
                _tank(parts, w, u)
                parts.fill(w.before(u-.75, u-.05, .8), 0., 2.05)
                parts.fill(w.before(u+.05, u+.86, .45), 0., .7)
                taken += [(w, u-.4, .36), (w, u+.45, .42)]
                return
        return
    u = _free(parts, floors, entrance, sides[0], .25, r.uniform(.3, .7)*sides[0].length, taken, (.15, 1.75, .22))
    if u is not None:
        _heater(parts, sides[0], u)
        parts.fill(sides[0].before(u-.23, u+.23, .2), .15, 1.75)
        taken.append((sides[0], u, .25))
    bottles = site.gas == 'bottles'
    half = .42 if bottles else .22
    # Read or changed from outside, so near the road, but hardly ever beside the door.
    for w in (*facing[1:3], facing[0], facing[-1]):
        toward = w.length*(.12 if (w.u[0]*site.road[0]+w.u[1]*site.road[1]) < 0 else .88)
        u = _free(parts, floors, entrance, w, half, toward, taken, (.05, 1.5, .45) if bottles else (.05, .8, .22))
        if u is not None and site.own(w.point(u, 0, 0)[:2], w.n) > (.55 if bottles else .35):
            (_bottles if bottles else _gas_meter)(parts, w, u, r)
            parts.fill(w.before(u-half, u+half, .45 if bottles else .22), .02, 1.5 if bottles else .8)
            taken.append((w, u, half))
            return


def own_pole(parts, a, b, high, of):
    """The small pole on the lot of a house, between ``a`` and ``b`` along its front: the line ends
    ``high`` on it, and the box of the meter turns to the house. Steel has the cable inside."""
    w, m = Wall(tuple(a), tuple(b)), math.dist(a, b)/2
    top = high+.2

    def up(*heights, u=0.):
        return [w.point(m+u, 0., z) for z in heights]
    if of == 'concrete':
        parts.tube(('concrete', '#a7a49b', .6), up(-.1, top), [.085, .06], 14)
        parts.tube(('plastic', '#b9b4a8'), up(1.85, high-.2, u=.095), .02, 8)
        for z in (.5, 1.2, 2.6, 3.6, 4.6):
            parts.tube(('metal', '#8f9291', .5), up(z-.012, z+.012), .09-.0045*z, 14)
    else:
        parts.tube(('metal', '#8d8f8c', .2), up(-.1, top), .057, 14)
        parts.tube(('metal', '#6f716f', .2), up(top, top+.03), [.062, .05], 14)
        parts.tube(('concrete', '#a7a49b', .3), up(-.05, .05), [.16, .14], 14)
    parts.box(('plastic', '#cfcabd'), w, (0., 2*m), (-.2, -.05), (1.5, 1.9))


def _gas_meter(parts, w, u, r):
    """The meter hangs between two pipes that come out of the ground and lead into the wall."""
    pipe, body = ('plastic', r.choice(('#c9b98a', '#b9b4a4', '#d3ccb8'))), ('plastic', '#c6c4bb')
    parts.box(body, w, (u-.1, u+.1), (.07, .2), (.42, .64))
    parts.box(('plastic', '#e4e2da'), w, (u-.06, u+.06), (.2, .205), (.54, .6))
    parts.box(('plastic', '#8f2f2a'), w, (u-.09, u-.03), (.2, .204), (.45, .47))
    for v, line in ((-.07, ((.13, .05), (.13, .3), (.13, .34))), (.07, ((.13, .64), (.13, .78), (0., .78)))):
        if v < 0:
            parts.tube(pipe, [w.point(u-.17, .13, .02), w.point(u-.17, .13, .76), w.point(u+v, .13, .76), w.point(u+v, .13, .63)], .017, 8)
            parts.tube(('metal', '#8c7a3c'), [w.point(u-.17, .13, .3), w.point(u-.17, .13, .38)], .026, 8)
        else:
            parts.tube(pipe, [w.point(u+v, n, z) for n, z in line], .017, 8)


def _bottles(parts, w, u, r):
    """Two bottles of liquid gas chained to the wall, with the regulator between them."""
    for v in (-.2, .2):
        c = u+v, .23
        steel = 'metal', r.choice(('#8b8e8c', '#7f8381', '#969891'))
        rings = (.13, .155), (.16, .18), (.98, .18), (1.1, .13), (1.14, .06)
        parts.tube(steel, [w.point(*c, z) for z, _ in rings], [q for _, q in rings], 16)
        parts.tube(steel, [w.point(*c, z) for z in (1.14, 1.27)], .085, 12, False)
        parts.tube(('rubber', '#6b2f28'), [w.point(u+v, .23, 1.2), w.point(u+v*.6, .12, 1.36), w.point(u, .05, 1.42)], .009, 6)
    parts.box(('metal', '#c4c4bd'), w, (u-.05, u+.05), (0, .09), (1.38, 1.48))
    parts.tube(('metal', '#8f908c'), [w.point(u-.42, 0, .8), w.point(u-.38, .3, .78), w.point(u, .42, .76), w.point(u+.38, .3, .78), w.point(u+.42, 0, .8)], .005, 4)
    parts.box(('concrete', '#a3a19a', .4), w, (u-.44, u+.44), (.02, .45), (.02, .13))


def _tank(parts, w, u):
    """Hot water tank of a heat pump, which itself looks like a large outdoor unit."""
    body = 'plastic', '#d9d5c9'
    parts.box(('concrete', '#a3a19a', .4), w, (u-.75, u-.05), (.05, .8), (.02, .17))
    parts.box(body, w, (u-.71, u-.09), (.1, .74), (.27, 2.02))
    for v in (-.68, -.16):
        parts.box(('metal', '#8d8c88'), w, (u+v, u+v+.04), (.14, .7), (.17, .27))
    parts.box(('plastic', '#bdb9ad'), w, (u-.7, u-.1), (.74, .746), (.62, .63))
    for k in (.0, .06, .12):
        parts.tube(('plastic', '#cfc9bb'), [w.point(u-.08, .3+k, .4), w.point(u+.0, .3+k, .4), w.point(u+.08, .3+k, .35)], .018, 6)
    _cooler(parts, w, u+.45, 0.)


def _cooling(parts, floors, rooms, balconies, style, site, r, tops, entrance, taken):
    """One unit for each cooled room. Its pipe leaves the wall beside the window and runs
    down where no window is in the way; the unit stands on the ground, on the balcony or, without
    either, on a bracket."""
    taped = style.year < 1988 and r.random() < .5
    paint = 'plastic', r.choice(('#d9d3c4', '#d9d3c4', '#cfcabd', '#8b7d6d') if style.year < 2011 else ('#d9d3c4', '#dedbd4', '#4b4541'))

    def wall_at(storey, w, u):
        return next((v for v in floors[storey][0] if carries(v, w, u)), None)

    def open_wall(storey, w, u, half, below=99.):
        return shut(floors, storey, w, u, half, below)

    def room(w, v, x, low, top):
        """Nothing is where the unit and its pipe go."""
        return parts.clear(w.part(v-.41, v+.41, .1).before(0., .82, .33), low+.02, low+.68) and parts.clear(w.before(x-.05, x+.05, .08), low+.45, top+.1)

    def spots(storey, w, u):
        """(cost, kind, wall, middle of the unit, pipe on it)"""
        top = tops[storey]-.62
        for b, a, c, floor in balconies:
            if storey and floor == tops[storey-1] and covers(w, b):
                x = along_wall(b, w, u)
                for v in (a+.6, c-.6):
                    if a+.15 < x < c-.15 and abs(x-v) < 1.6 and not any(on is b and abs(v-q) < .9 for on, q, _ in taken) \
                            and room(b, v, x, floor+.02, top):
                        yield .5+.5*abs(x-v)+(0 if open_wall(storey, b, v, .4) else .8), 'balcony', b, v, x, floor+.02, top
        if all(open_wall(k, w, u, .07) for k in range(storey)):
            g = wall_at(0, w, u)
            x = along_wall(g, w, u)
            to_road = g.n[0]*site.road[0]+g.n[1]*site.road[1] > .7
            for v in (x-.45, x+.45, x-1.37, x+1.37, x-2.2, x+2.2):
                if not .46 < v < g.length-.46 or not open_wall(0, g, v, .44, 1.0) or site.own(g.point(v, 0, 0)[:2], g.n) < .5 \
                        or g is entrance[0] and abs(v-entrance[1]) < 1.5 or any(on is g and abs(v-q) < half+.44 for on, q, half in taken) \
                        or not room(g, v, x, 0., top):
                    continue
                yield .4*abs(v-x)+(.9 if to_road else 0.), 'ground', g, v, x, 0., top
        if storey and open_wall(storey, w, u, .46) and room(w, u-.4, u+.05, tops[storey-1]+.05, top):
            yield 3., 'bracket', w, u-.4, u+.05, tops[storey-1]+.05, top
    for storey, row in enumerate(rooms):
        for kind, outer in row:
            if r.random() > COOLED.get(kind, 0.):
                continue
            found = []
            for w in outer:
                count = int(w.length/.18)
                for k in range(1, count):
                    u = w.length*k/count
                    if open_wall(storey, w, u, .08):
                        found += [(cost+.3*min(u, w.length-u)+r.uniform(0, .3), *rest) for cost, *rest in spots(storey, w, u)]
            if not found:
                continue
            _, where, on, v, x, low, top = min(found, key=lambda f: f[0])
            taken += [(on, v, .44), (on, x, .06)]
            parts.fill(on.part(v-.41, v+.41, .1).before(0., .82, .33), low, low+.68)
            parts.fill(on.before(x-.05, x+.05, .08), low+.3, top+.1)
            parts.fill(on.before(min(x, v)-.03, max(x, v)+.03, .3), low+.2, low+.52)
            _cooler(parts, on, v, low, where == 'bracket')
            _pipe(parts, on, v, x, low, top, paint, taped)


def _pipe(parts, w, v, x, low, top, paint, taped):
    """The pipes of a unit at ``v`` leave the wall at ``x`` and run down it, in a cover or taped."""
    side = 1 if x > v else -1
    end = v+side*.4
    foot = [w.point(x, .05, low+.5), w.point(x, .14, low+.32), w.point(end+side*.06, .24, low+.26), w.point(end, .28, low+.3)]
    if taped:
        parts.tube(('plastic', '#cdc7b6', .4), [w.point(x, .0, top+.04), w.point(x, .05, top), w.point(x+.01, .045, (top+low)/2), *foot], .03, 8)
        for k in range(int((top-low-.6)/1.1)+1):
            parts.box(('metal', '#a5a6a2'), w, (x-.045, x+.045), (0, .085), (top-.25-1.1*k, top-.235-1.1*k))
        return
    parts.box(paint, w, (x-.037, x+.037), (0, .06), (low+.5, top))
    parts.box(paint, w, (x-.05, x+.05), (0, .075), (top-.02, top+.1))
    for k in range(1, int((top-low-.5)/2.)+1):
        parts.box(paint, w, (x-.041, x+.041), (0, .064), (top-2.*k, top-2.*k+.07))
    parts.tube(('plastic', '#cbc4b4'), foot, .022, 8)


def _cooler(parts, w, u, low, bracket=False):
    """Outdoor unit on feet that stand at the height ``low``."""
    body = 'plastic', '#d2cfc6'
    n = .12
    if bracket:
        for k in (-.3, .3):
            parts.box(('metal', '#9b9c99'), w, (u+k-.02, u+k+.02), (0, n+.33), (low-.04, low))
            parts.box(('metal', '#9b9c99'), w, (u+k-.02, u+k+.02), (0, .04), (low-.4, low))
    parts.box(body, w, (u-.4, u+.4), (n, n+.29), (low+.08, low+.66))
    for k in (-.3, .3):
        parts.box(('plastic', '#8d8c88'), w, (u+k-.04, u+k+.04), (n-.02, n+.31), (low, low+.08))
    # Fan opening behind concentric wires.
    c = u-.1, low+.37
    parts.tube(('metal', '#1f2021'), [w.point(c[0], n+.291, c[1]), w.point(c[0], n+.293, c[1])], .235, 28)
    for radius in (.05, .09, .13, .17, .21, .238):
        ring = [w.point(c[0]+radius*math.cos(t), n+.3, c[1]+radius*math.sin(t)) for t in (math.pi*k/14 for k in range(29))]
        parts.tube(('plastic', '#c9c6bd'), ring, .003, 4)
    for t in range(6):
        e = math.pi*t/6
        parts.tube(('plastic', '#c9c6bd'), [w.point(c[0]+s*.238*math.cos(e), n+.302, c[1]+s*.238*math.sin(e)) for s in (-1, 1)], .003, 4)


# Every aerial of a town looks at the same transmitter.
TRANSMITTER = -.6
MAST = 'metal', '#a7a9a8', .4
# Before the switch to digital in July 2011, and since, when flat ones came up: on the roof,
# on a bracket at the wall, flat on the wall. Never counted.
AERIALS = {False: (.6, .12, 0.), True: (.18, .1, .3)}


def _reception(parts, floors, roofs, style, r, tops):
    """How this household receives television; the others have it by cable."""
    roof, bracket, flat = AERIALS[style.year >= 2009]
    pick, turn = r.random(), TRANSMITTER+r.uniform(-.06, .06)
    if pick < roof:
        _mast(parts, roofs, style, turn, r)
        return
    storey = len(floors)-1
    look = math.cos(turn), math.sin(turn)
    if pick > roof+bracket+flat:
        return
    for w in sorted(floors[storey][0], key=lambda w: -(w.n[0]*look[0]+w.n[1]*look[1])):
        for u in (.35, w.length-.35, w.length/2):
            if w.n[0]*look[0]+w.n[1]*look[1] > -.3 and shut(floors, storey, w, u, .25) \
                    and parts.clear(w.before(u-.12, u+.12, .15), tops[storey]-1.3, tops[storey]-.6):
                high = tops[storey]
                if pick < roof+bracket:
                    for z in (high-1.1, high-.7):
                        parts.tube(MAST, [w.point(u, 0, z), w.point(u, .5, z)], .012, 6)
                    x, y, _ = w.point(u, .5, 0)
                    parts.tube(MAST, [(x, y, high-1.25), (x, y, high+1.3)], .016, 8)
                    _yagi(parts, x, y, high+1.2, turn, 20, 1.5, .27)
                else:
                    shell = 'plastic', r.choice(('#dedcd5', '#dedcd5', '#4a443f', '#8f8b84')), .15
                    parts.box(shell, w, (u-.11, u+.11), (.03, .14), (high-1.25, high-.65))
                    parts.box(MAST, w, (u-.03, u+.03), (0, .03), (high-1.05, high-.85))
                    parts.tube(('rubber', '#26262a'), [w.point(u, .08, high-1.25), w.point(u, .015, high-1.33), w.point(u, .015, high-1.6)], .0045, 5)
                return


def _mast(parts, roofs, style, turn, r):
    """A pole on a small stand on the ridge, held by wires, with what it has gathered over the years."""
    x, y, z = max((tuple(a+b for a, b in zip(v, s.location)) for s in roofs for v in s.vertices), key=lambda p: (round(p[2], 2), p[0]))
    analogue = style.year < 2009 and r.random() < .6
    # In a valley between taller houses the pole grows.
    top, x = z+(r.uniform(3., 4.2) if r.random() < .14 else r.uniform(1.3, 2.1)), x-.4
    parts.tube(MAST, [(x, y, z-.02), (x, y, top)], .016, 8)
    for a in (.6, 2.2, 3.7, 5.3):
        c, s = math.cos(a), math.sin(a)
        parts.tube(MAST, [(x+.03*c, y+.03*s, z+.32), (x+.24*c, y+.24*s, z-.07)], .009, 5)
        for share, reach in ((.55, 1.1), (.8, 1.7))[:1+(top-z > 2.5)]:
            parts.tube(MAST, [(x, y, z+share*(top-z)), (x+reach*c, y+reach*s, z-.32*reach)], .002, 3, False)
    _yagi(parts, x, y, top-.05, turn, r.choice((13, 20, 20)), r.choice((1.1, 1.5)), .28)
    if analogue:
        # Nobody took down what the digital programme made useless.
        _yagi(parts, x, y, top-.45, turn+r.choice((0., 0., .5)), r.choice((5, 8)), r.choice((1.1, 1.9)), .8)
        if r.random() < .3:
            _yagi(parts, x, y, top-.85, turn+r.uniform(.3, 1.4), 5, 1.1, 1.6)
    if r.random() < .3:
        look = -.55, -.55, .63
        dish(parts, (x-.16, y-.16, z+.75), (x, y, z+.7), look)
    parts.box(('plastic', '#d3d1c9', .4), Wall((x-.05, y-.03), (x+.05, y-.03)), (0, .1), (0, .05), (top-.72, top-.58))
    # The cable goes down the pole and over the roof.
    parts.tube(('rubber', '#26262a'), [(x+.02, y, top-.1), (x+.022, y, top-.6), (x+.02, y, z+.1), (x+.07, y+.05, z+.02)], .004, 5, False)


def _yagi(parts, x, y, z, turn, count, long, size):
    """A boom with ``count`` rods that grow shorter to the front, and a reflector at its back."""
    c, s = math.cos(turn), math.sin(turn)
    parts.tube(MAST, [(x+c*(t-.38)*long, y+s*(t-.38)*long, z) for t in (0, 1)], .009, 6)
    for k in range(count):
        t, half = (k/(count-1)-.38)*long, size*(.5-.14*k/count)
        parts.tube(MAST, [(x+c*t-q*s*half, y+s*t+q*c*half, z) for q in (-1, 1)], .004, 5)
    if count > 10:
        t = -.38*long
        for up in (-.09, -.045, .045, .09):
            parts.tube(MAST, [(x+c*t-q*s*.17, y+s*t+q*c*.17, z+up) for q in (-1, 1)], .004, 5)
        parts.tube(MAST, [(x+c*t, y+s*t, z-.1), (x+c*t, y+s*t, z+.1)], .006, 5)


def _solar(parts, roofs, sun, wide=1.65, tall=1., margin=.35):
    """Panels in rows on the slope that faces the sun best."""
    best = None
    for spec in roofs:
        covering = spec.group_names.index('covering')
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        for face, group in zip(spec.faces, spec.face_groups):
            if group != covering:
                continue
            ring = [points[i] for i in face]
            n = [sum((p[(k+1) % 3]-q[(k+1) % 3])*(p[(k+2) % 3]+q[(k+2) % 3]) for p, q in zip(ring, ring[1:]+ring[:1])) for k in range(3)]
            size = math.sqrt(sum(x*x for x in n))
            flat = math.hypot(n[0], n[1])
            if size < 1e-6 or n[2] < .5*size or flat < .05*size:
                continue
            value = size*(.6*n[2]+n[0]*sun[0]+n[1]*sun[1])/size
            if best is None or value > best[0]:
                best = value, ring, [x/size for x in n]
    if best is None:
        return
    _, ring, n = best
    flat = math.hypot(n[0], n[1])
    along = -n[1]/flat, n[0]/flat, 0.
    up = n[1]*along[2]-n[2]*along[1], n[2]*along[0]-n[0]*along[2], n[0]*along[1]-n[1]*along[0]
    o = ring[0]
    plane = [tuple(sum((p[k]-o[k])*d[k] for k in range(3)) for d in (along, up)) for p in ring]

    def at(u, v, h):
        return tuple(o[k]+u*along[k]+v*up[k]+h*n[k] for k in range(3))

    def inside(u, v):
        turns = [(b[0]-a[0])*(v-a[1])-(b[1]-a[1])*(u-a[0]) for a, b in zip(plane, plane[1:]+plane[:1])]
        sizes = [math.dist(a, b) for a, b in zip(plane, plane[1:]+plane[:1])]
        return all(t > margin*s for t, s in zip(turns, sizes)) or all(t < -margin*s for t, s in zip(turns, sizes))
    low, high = ([f(p[k] for p in plane) for k in (0, 1)] for f in (min, max))
    columns, rows = int((high[0]-low[0]-2*margin)/wide), int((high[1]-low[1]-2*margin)/tall)
    left = (low[0]+high[0]-columns*wide)/2
    for i in range(min(columns, 7)):
        for j in range(min(rows, 4)):
            u, v = left+i*wide, low[1]+margin+.05+j*tall
            corners = (u+.01, v+.01), (u+wide-.01, v+.01), (u+wide-.01, v+tall-.01), (u+.01, v+tall-.01)
            if not all(inside(*c) for c in corners):
                continue
            parts.face(('panel', '#10141c'), *(at(*c, .11) for c in corners))
            for a, b in zip(corners, corners[1:]+corners[:1]):
                parts.face(('metal', '#2a2b2d'), at(*a, .02), at(*b, .02), at(*b, .112), at(*a, .112))


def _heater(parts, w, u):
    parts.box(('plastic', '#d6d1c4'), w, (u-.23, u+.23), (0, .2), (1.15, 1.75))
    parts.box(('metal', '#6b6862'), w, (u-.06, u+.06), (.2, .215), (1.6, 1.68))
    for k in (-.12, -.04, .05, .13):
        parts.tube(('plastic', '#cfc9bb'), [w.point(u+k, .1, 1.15), w.point(u+k, .1, .3), w.point(u+k, .0, .22)], .014, 6)
