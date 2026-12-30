# SPDX-License-Identifier: GPL-3.0-or-later
"""What people fix to their house: cooling, gas and water heating, meters, aerial and solar panels."""
import math

from .parts import along_wall, carries, covers, shared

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
    for w in facing[:2]:
        u = _free(floors, entrance, w, .12, entrance[1]+1.3 if w is entrance[0] else w.length*.2)
        if u is None:
            continue
        parts.box(('plastic', '#d8d4c8'), w, (u-.09, u+.09), (0, .11), (1.72, 2.04))
        parts.box(('glass', 'dark'), w, (u-.055, u+.055), (.11, .114), (1.86, 1.98))
        high = max(top for (row, _, _), top in zip(floors, tops) if any(carries(v, w, u) for v in row))
        taken.append((w, u, .12))
        meter = w.point(u, .03, high-.5)
        parts.tube(('plastic', '#cfcabd'), [w.point(u, .03, 2.04), meter], .014, 8)
        break
    sides = sorted(walls, key=lambda w: w.n[0]*site.sun[0]+w.n[1]*site.sun[1])
    for w in sides[:2]:
        for k in range(r.randint(1, 3)):
            u, z = r.uniform(.5, w.length-.5), r.choice((2.72, 2.78, 5.5))
            storey = 1 if z > 4 and len(floors) > 1 else 0
            if z > 4 and (storey == 0 or not shared(floors[1][0][min(walls.index(w), len(floors[1][0])-1)], walls)):
                continue
            if any(o.wall is (floors[storey][0][walls.index(w)] if walls.index(w) < len(floors[storey][0]) else None) and abs(o.u-u) < o.width/2+.2 and o.z+o.height > z-.15 for o in floors[storey][1]):
                continue
            _hood(parts, w, u, z, r.choice((.06, .085)), '#b8b7b2' if style.year < 2001 else style.sash)
    _hot_water(parts, floors, entrance, sides, facing, style, site, r, taken)
    _cooling(parts, floors, rooms, balconies, style, site, r, tops, entrance, taken)
    if r.random() < (.6 if style.year < 2011 else .15):
        _aerial(parts, roofs, r)
    if r.random() < style.solar:
        _solar(parts, roofs, site.sun)
    return meter


def _free(floors, entrance, w, half, wanted, taken=()):
    """The place on a wall of the ground floor without windows that is next to the wanted one."""
    spots = [w.length*k/24 for k in range(1, 24)]
    spots = [u for u in spots if half+.1 < u < w.length-half-.1
             and all(abs(u-o.u) > o.reach+half+.06 for o in floors[0][1] if o.wall is w)
             and all(abs(u-v) > half+wide+.06 for on, v, wide in taken if on is w)]
    if w is entrance[0]:
        spots = [u for u in spots if abs(u-entrance[1]) > 1.+half]
    return min(spots, key=lambda u: abs(u-wanted), default=None)


def _hot_water(parts, floors, entrance, sides, facing, style, site, r, taken):
    """A gas heater with its meter or bottles, or the tank of an electric heat pump."""
    if site.gas == 'none':
        for w in sides:
            u = _free(floors, entrance, w, .75, w.length*r.uniform(.3, .7), taken)
            if u is not None and site.own(w.point(u, 0, 0)[:2], w.n) > .95:
                _tank(parts, w, u)
                taken += [(w, u-.4, .36), (w, u+.45, .42)]
                return
        return
    u = _free(floors, entrance, sides[0], .25, r.uniform(.3, .7)*sides[0].length, taken)
    if u is not None:
        _heater(parts, sides[0], u)
        taken.append((sides[0], u, .25))
    bottles = site.gas == 'bottles'
    half = .42 if bottles else .22
    # Read or changed from outside, so near the road, but hardly ever beside the door.
    for w in (*facing[1:3], facing[0], facing[-1]):
        toward = w.length*(.12 if (w.u[0]*site.road[0]+w.u[1]*site.road[1]) < 0 else .88)
        u = _free(floors, entrance, w, half, toward, taken)
        if u is not None and site.own(w.point(u, 0, 0)[:2], w.n) > (.55 if bottles else .35):
            (_bottles if bottles else _gas_meter)(parts, w, u, r)
            taken.append((w, u, half))
            return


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

    def shut(storey, w, u, half, below=99.):
        """The stretch of the wall around a point has no opening."""
        on = wall_at(storey, w, u)
        x = along_wall(on, w, u) if on else 0.
        return on is not None and half < x < on.length-half and all(
            o.wall is not on or o.z > below or abs(o.u-x) > o.reach+half for o in floors[storey][1])

    def spots(storey, w, u):
        """(cost, kind, wall, middle of the unit, pipe on it)"""
        top = tops[storey]-.62
        for b, a, c, floor in balconies:
            if storey and floor == tops[storey-1] and covers(w, b):
                x = along_wall(b, w, u)
                for v in (a+.6, c-.6):
                    if a+.15 < x < c-.15 and abs(x-v) < 1.6 and not any(on is b and abs(v-q) < .9 for on, q, _ in taken):
                        yield .5+.5*abs(x-v)+(0 if shut(storey, b, v, .4) else .8), 'balcony', b, v, x, floor+.02, top
        if all(shut(k, w, u, .07) for k in range(storey)):
            g = wall_at(0, w, u)
            x = along_wall(g, w, u)
            to_road = g.n[0]*site.road[0]+g.n[1]*site.road[1] > .7
            for v in (x-.45, x+.45, x-1.37, x+1.37, x-2.2, x+2.2):
                if not .46 < v < g.length-.46 or not shut(0, g, v, .44, 1.0) or site.own(g.point(v, 0, 0)[:2], g.n) < .5 \
                        or g is entrance[0] and abs(v-entrance[1]) < 1.5 or any(on is g and abs(v-q) < half+.44 for on, q, half in taken):
                    continue
                yield .4*abs(v-x)+(.9 if to_road else 0.), 'ground', g, v, x, 0., top
        if storey and shut(storey, w, u, .46):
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
                    if shut(storey, w, u, .08):
                        found += [(cost+.3*min(u, w.length-u)+r.uniform(0, .3), *rest) for cost, *rest in spots(storey, w, u)]
            if not found:
                continue
            _, where, on, v, x, low, top = min(found, key=lambda f: f[0])
            taken += [(on, v, .44), (on, x, .06)]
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


def _aerial(parts, roofs, r):
    """Television aerial on a mast with guy wires."""
    x, y, z = max((tuple(a+b for a, b in zip(v, s.location)) for s in roofs for v in s.vertices), key=lambda p: (round(p[2], 2), p[0]))
    metal, top = ('metal', '#a7a9a8'), z+r.uniform(1.2, 1.9)
    x -= .4
    parts.tube(metal, [(x, y, z-.3), (x, y, top)], .016, 8)
    for a in (.6, 2.2, 3.7, 5.3):
        parts.tube(metal, [(x, y, z+.8), (x+1.1*math.cos(a), y+1.1*math.sin(a), z-.35)], .002, 3, False)
    turn = -.6
    c, s = math.cos(turn), math.sin(turn)
    for low, size, count in ((0., .3, 13), (.35, .75, 5)):
        long = 1.25 if count > 5 else 1.
        parts.tube(metal, [(x+c*(t-.4)*long, y+s*(t-.4)*long, top-.05-low) for t in (0, 1)], .009, 6)
        for k in range(count):
            t = (k/(count-1)-.4)*long
            half = size*(.5-.12*k/count)
            parts.tube(metal, [(x+c*t-q*s*half, y+s*t+q*c*half, top-.05-low) for q in (-1, 1)], .004, 5)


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


def _hood(parts, w, u, z, radius, color):
    parts.tube(('metal', color), [w.point(u, 0, z), w.point(u, .05, z), w.point(u, .08, z-.01)], [radius, radius, radius*.7], 14)


def _heater(parts, w, u):
    parts.box(('plastic', '#d6d1c4'), w, (u-.23, u+.23), (0, .2), (1.15, 1.75))
    parts.box(('metal', '#6b6862'), w, (u-.06, u+.06), (.2, .215), (1.6, 1.68))
    for k in (-.12, -.04, .05, .13):
        parts.tube(('plastic', '#cfc9bb'), [w.point(u+k, .1, 1.15), w.point(u+k, .1, .3), w.point(u+k, .0, .22)], .014, 6)
