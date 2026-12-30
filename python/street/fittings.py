# SPDX-License-Identifier: GPL-3.0-or-later
"""Small things on the walls: where rooms breathe, dishes, and the lines that run along them."""
import math

from .parts import along_wall, carries

DISH = .22            # houses with a satellite dish
LINES = .75           # older houses whose telephone line runs openly along the wall


def shut(floors, storey, w, u, half, below=99.):
    """The stretch of the wall of a storey around the point u of w has no opening."""
    on = next((v for v in floors[storey][0] if carries(v, w, u)), None)
    x = along_wall(on, w, u) if on else 0.
    return on is not None and half < x < on.length-half and all(
        o.wall is not on or o.z > below or abs(o.u-x) > o.reach+half for o in floors[storey][1])


def fittings(parts, floors, rooms, balconies, style, site, r, tops, entrance, taken):
    """Every room has its own way out for air: small ones a hood of their own, the kitchen the
    largest. ``taken`` are stretches of walls with pipes and units: (wall, middle, half)."""
    dull = r.choice(('#b8b7b2', '#d8d4ca', '#9d9a92')) if style.year < 2001 else r.choice((style.sash, '#dedbd4', style.gutter))
    used = []

    def free(storey, w, u, half):
        x, y, _ = w.point(u, 0, 0)
        return shut(floors, storey, w, u, half+.06) and not any(carries(on, w, u) and abs(along_wall(on, w, u)-v) < half+wide+.05 for on, v, wide in taken) \
            and not any(k == storey and math.dist((x, y), p) < half+wide+.25 for k, p, wide in used)

    def place(storey, walls, half, wanted, draw, *more):
        """At the free spot nearest to a share of the outer walls of a room."""
        z = (0. if not storey else tops[storey-1])+.45*(not storey)+2.2
        for w in walls:
            spots = [w.length*k/16 for k in range(1, 16) if free(storey, w, w.length*k/16, half)]
            if spots:
                u = min(spots, key=lambda u: abs(u-wanted*w.length))
                draw(parts, w, u, z, *more)
                used.append((storey, w.point(u, 0, 0)[:2], half))
                return
    for storey, row in enumerate(rooms):
        cooked = False
        for kind, outer in row:
            # Away from the sun and from the road first.
            dark = sorted(outer, key=lambda w: w.n[0]*(site.sun[0]+.6*site.road[0])+w.n[1]*(site.sun[1]+.6*site.road[1]))
            pick, share = r.random(), r.choice((.2, .5, .8))
            if kind == 'living' and not cooked:
                cooked = True
                if style.year < 1995 and pick < .6:
                    place(storey, dark, .2, share, _cover, dull)
                else:
                    place(storey, dark, .12, share, _bell, .11, dull)
            if kind in ('bath', 'toilet', 'wash') and pick < (.9 if kind != 'wash' else .4):
                if kind == 'bath' and style.year < 1980 and pick < .4:
                    place(storey, dark, .08, share, _elbow, '#cfcabd')
                else:
                    place(storey, dark, .09, share, _bell, .085, dull)
            if kind in ('living', 'bedroom', 'tatami') and pick < (.95 if style.year >= 2003 else .5 if style.year >= 1988 else .3):
                place(storey, dark[::-1] if pick < .4 else dark, .08, share, _bell if style.year >= 2003 and pick > .4 else _grid, .07, dull)
    if r.random() < DISH:
        _dish_somewhere(parts, floors, balconies, site, tops, free, r)
    if style.year < 2001 and r.random() < LINES:
        _line(parts, floors, site, tops, r)


def _bell(parts, w, u, z, half, color):
    """A deep round hood, open below."""
    metal, deep = ('metal', color), half*1.5
    parts.tube(metal, [w.point(u, 0, z), w.point(u, .012, z)], half*1.12, 16)
    arc = [(deep*math.sin(t), half*math.cos(t)) for t in (math.pi*k/12 for k in range(8))]
    for (n, y), (m, x) in zip(arc, arc[1:]):
        parts.face(metal, w.point(u-half, n, z+y), w.point(u+half, n, z+y), w.point(u+half, m, z+x), w.point(u-half, m, z+x))
    for s in (-1, 1):
        parts.face(metal, *(w.point(u+s*half, n, z+y) for n, y in (*arc, (0., arc[-1][1]))[::s]))
    parts.face(('paint', '#2b2927'), *(w.point(u+s*half, n, z-half*.26) for s, n in ((-1, .01), (1, .01), (1, deep*.98), (-1, deep*.98))))


def _grid(parts, w, u, z, half, color):
    """A flat round cap with slats."""
    metal = 'metal', color
    parts.tube(metal, [w.point(u, 0, z), w.point(u, .022, z)], [half*1.1, half], 18)
    for k in range(5):
        y = half*(-.7+.32*k)
        x = math.sqrt(max(half**2-y**2, 0.))*.85
        parts.box(('paint', '#33312e'), w, (u-x, u+x), (.022, .0235), (z+y, z+y+.012))


def _cover(parts, w, u, z, color):
    """The hood over a kitchen fan: a sloping box as wide as the fan behind it."""
    metal, half = ('metal', color), .19
    top, front, low = z+.2, z+.02, z-.2
    side = [(0., top), (.09, top), (.24, front), (.24, low), (0., low)]
    for (n, y), (m, x) in zip(side[:-1], side[1:-1]):
        parts.face(metal, w.point(u-half, n, y), w.point(u-half, m, x), w.point(u+half, m, x), w.point(u+half, n, y))
    for s in (-1, 1):
        parts.face(metal, *(w.point(u+s*half, n, y) for n, y in side[::s]))
    parts.face(('paint', '#2b2927'), *(w.point(u+s*half, n, low+.03) for s, n in ((-1, 0.), (1, 0.), (1, .238), (-1, .238))))
    parts.box(metal, w, (u-half-.02, u+half+.02), (0, .01), (low-.02, top+.02))


def _elbow(parts, w, u, z, color):
    """A pipe that leads the steam of an old bath up the wall."""
    pipe = 'plastic', color
    parts.tube(pipe, [w.point(u, 0, z-.5), w.point(u, .1, z-.5), w.point(u, .13, z-.44), w.point(u, .13, z+.22)], .05, 10)
    parts.tube(pipe, [w.point(u, .13, z+.22), w.point(u, .13, z+.27)], .075, 12)
    parts.box(('metal', '#a5a6a2'), w, (u-.055, u+.055), (0, .185), (z-.1, z-.08))


def _dish_somewhere(parts, floors, balconies, site, tops, free, r):
    """On the railing of a balcony or on a wall, towards the satellite in the southwest."""
    look = _unit((site.sun[0]*.72-site.sun[1]*-.69, site.sun[1]*.72+site.sun[0]*-.69, .78))
    for w, a, b, floor in balconies:
        if w.n[0]*look[0]+w.n[1]*look[1] > .2:
            u = a-.02 if r.random() < .5 else b+.02
            _dish(parts, w.point(u, .75, floor+1.3), w.point(u, .75, floor+1.05), look)
            return
    storey = len(floors)-1
    for w in sorted(floors[storey][0], key=lambda w: -(w.n[0]*look[0]+w.n[1]*look[1])):
        for share in (.12, .88, .5):
            u = share*w.length
            if w.n[0]*look[0]+w.n[1]*look[1] > .2 and free(storey, w, u, .3):
                z = tops[storey]-1.
                _dish(parts, w.point(u, .3, z), w.point(u, 0., z-.12), look)
                return


def _dish(parts, p, foot, look):
    steel, skin = ('metal', '#8f918f'), ('plastic', '#c9c8c2', .3)
    parts.tube(steel, [foot, (p[0], p[1], foot[2]), p], .014, 7)
    side = _unit((-look[1], look[0], 0.))
    up = tuple(look[(k+1) % 3]*side[(k+2) % 3]-look[(k+2) % 3]*side[(k+1) % 3] for k in range(3))

    def at(q, t, out):
        return tuple(p[k]+look[k]*(out+.05)+side[k]*q*math.cos(t)+up[k]*q*1.08*math.sin(t) for k in range(3))
    count = 20
    turns = [2*math.pi*k/count for k in range(count)]
    for back in (0., -.006):
        for q, s in ((0., .12), (.12, .225)):
            for t, v in zip(turns, turns[1:]+turns[:1]):
                ring = [at(q, t, q*q*1.1+back), at(s, t, s*s*1.1+back), at(s, v, s*s*1.1+back), at(q, v, q*q*1.1+back)]
                parts.face(skin, *(ring if q else ring[1:]))
    head = tuple(p[k]+look[k]*.3-up[k]*.1 for k in range(3))
    parts.tube(steel, [at(.215, -math.pi/2, .05), head], .007, 6)
    parts.tube(('plastic', '#4b4a47'), [head, tuple(head[k]-look[k]*.07+up[k]*.02 for k in range(3))], .022, 10)


def _line(parts, floors, site, tops, r):
    """A telephone line that came later: along the wall on clips, sagging between them."""
    storey = len(floors)-1
    w = max(floors[storey][0], key=lambda w: w.length*(1.2+w.n[0]*site.road[0]+w.n[1]*site.road[1]))
    z = (tops[storey-1]+.12) if storey else 2.75
    count = max(2, round(w.length/r.uniform(.9, 1.5)))
    points = []
    for k in range(count):
        a, b = .06+(w.length-.12)*k/count, .06+(w.length-.12)*(k+1)/count
        sag = r.uniform(.005, .05)
        points += [w.point(a+(b-a)*t, .012, z-4*sag*t*(1-t)) for t in (0., .25, .5, .75)]
        parts.box(('plastic', '#d8d4c8'), w, (a-.01, a+.01), (0, .018), (z-.008, z+.012))
    points.append(w.point(w.length-.06, .012, z))
    line = 'rubber', '#26262a'
    parts.tube(line, points, .0045, 5, False)
    # Down to the socket, where nothing is in the way.
    u = next((u for u in (.35, w.length-.35, .8, w.length-.8) if all(shut(floors, k, w, u, .05) for k in range(len(floors)))), None)
    if u is not None and storey:
        low = r.uniform(.5, 1.6)
        parts.tube(line, [w.point(u, .012, z), w.point(u+.01, .012, (z+low)/2), w.point(u, .012, low)], .0045, 5, False)
        parts.box(('plastic', '#d5d2c8'), w, (u-.05, u+.05), (0, .04), (low-.13, low))


def _unit(v):
    size = math.sqrt(sum(x*x for x in v))
    return tuple(x/size for x in v)
