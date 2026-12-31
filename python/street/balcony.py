# SPDX-License-Identifier: GPL-3.0-or-later
"""Balconies, their roofs, and what hangs there to dry."""
import math

from .parts import Wall, meet
from .styles import SILVER

# Households that dry their washing outside, April 2026: 40.9 % (Panasonic, 4700 answers).
OUTSIDE = .409
CLOTHES = '#e6e4dd', '#dcdad2', '#c9cdd2', '#8f9db0', '#3f4a5c', '#2f3136', '#b7a28c', '#a9b5a2', '#c7a3a0', '#6d7f92', '#d9cfb8', '#5b5f62'
TOWELS = '#e8e6df', '#d8d2c4', '#b9c6cf', '#d7b9b2', '#c3cbb4', '#8ea0ad', '#cbb79b'
SLOT = 'paint', '#55534e'


def depth_of(wall, a, b, site):
    """Up to the edge of the lot where the house stands close to it."""
    return min(.95, *(site.own(wall.point(u, 0, 0)[:2], wall.n)-.08 for u in (a, b)))


def _posts(wall, a, b, depth, door):
    """Where the posts below a railing stand: at its ends, but beside whoever goes in at the
    ``door`` (wall, place). Without room there the balcony hangs from the house."""
    w, u = door
    way = w.before(u-1.02, u+1.02, 1.8)
    for at in (a, b-.06):
        inside = -1 if at > a else 1
        spots = (at+inside*.1*k for k in range(int((b-a)/.2)))
        free = (v for v in spots if not meet(way, [wall.point(v+s, depth-.04+t, 0)[:2] for s, t in ((0, -.03), (.06, -.03), (.06, .03), (0, .03))]))
        found = next(free, None)
        if found is not None:
            yield found


def occupy(parts, wall, a, b, depth, top):
    """The floor of a balcony and what stands around it; whoever has room may stand on it."""
    parts.fill(wall.before(a, b, depth), top-.34, top+.01)
    for u, v in ((a, a+.13), (b-.13, b)):
        parts.fill(wall.before(u, v, depth), top, top+1.2)
    parts.fill(wall.part(a, b, depth-.14).before(0., b-a, .14), top, top+1.2)


def soffit(parts, wall, u, n, z):
    """The boards of 91 cm under what stands out or goes back, the joints between them, and the slot along
    the house through which it dries. ``n`` begins at the house."""
    (a, b), (near, far) = u, n
    parts.box(('paint', '#cfcbc1'), wall, u, n, (z, z+.016))
    count = max(1, math.ceil((b-a)/.91-.2))
    # A joint is too narrow to see into.
    for k in range(1, count):
        at = a+(b-a)*k/count
        parts.box(SLOT, wall, (at-.002, at+.002), n, (z-.001, z))
    parts.box(SLOT, wall, u, (near, near+(.014 if far > near else -.014)), (z-.001, z))


def balcony(parts, wall, a, b, top, style, material, site, r, door):
    depth = depth_of(wall, a, b, site)
    floor, rail = top+.02, 1.12
    occupy(parts, wall, a, b, depth, top)
    if style.balcony == 'panel':
        # Upright boards of dull glass between posts on a low wall.
        metal, low = ('metal', style.sash, style.worn), .3
        for u, v, n, m in ((a, a+.1, 0, depth), (b-.1, b, 0, depth), (a, b, depth-.1, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+low))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.32, floor-.1))
        soffit(parts, wall, (a+.02, b-.02), (.002, depth-.02), floor-.337)
        for start, end, line in ((a, b, Wall(wall.point(a, depth-.05, 0)[:2], wall.point(b, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(a+.05, 0, 0)[:2], wall.point(a+.05, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(b-.05, 0, 0)[:2], wall.point(b-.05, depth-.05, 0)[:2]))):
            posts = max(1, round(line.length/.95))
            for k in range(posts+1):
                u = (line.length-.04)*k/posts
                parts.box(metal, line, (u, u+.04), (-.02, .02), (floor+low, floor+rail))
            parts.box(metal, line, (0, line.length), (-.03, .03), (floor+rail, floor+rail+.04))
            parts.box(('glass', 'frosted'), line, (.004, line.length-.004), (-.004, .004), (floor+low+.04, floor+rail-.03))
    elif style.balcony == 'wall':
        for u, v, n, m in ((a, a+.13, 0, depth), (b-.13, b, 0, depth), (a, b, depth-.13, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+rail))
        parts.box(('metal', style.sash, style.worn), wall, (a-.015, b+.015), (depth-.145, depth+.015), (floor+rail, floor+rail+.035))
        for u in ((a-.015, a+.145), (b-.145, b+.015)):
            parts.box(('metal', style.sash, style.worn), wall, u, (0, depth), (floor+rail, floor+rail+.035))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.32, floor-.1))
        soffit(parts, wall, (a+.02, b-.02), (.002, depth-.02), floor-.337)
        parts.tube(('metal', '#b9b8b3'), [wall.point(u, depth-.07, floor+rail+z) for u, z in ((a+.25, .03), (a+.25, .16), (b-.25, .16), (b-.25, .03))], .017, 8)
    else:
        metal = ('tin', style.rail, style.grime) if style.rail else ('metal', style.sash, style.worn)
        parts.box(('paint', '#b8b4aa'), wall, (a+.003, b-.003), (0, depth-.003), (floor-.12, floor))
        for z in (floor+.08, floor+rail-.04):
            parts.box(metal, wall, (a, b), (depth-.04, depth), (z, z+.05))
            for u in (a, b-.04):
                parts.box(metal, wall, (u, u+.04), (0, depth), (z, z+.05))
        count = int((b-a)/.115)
        for k in range(count+1):
            u = a+(b-a-.02)*k/count
            parts.box(metal, wall, (u, u+.02), (depth-.03, depth-.01), (floor+.1, floor+rail))
        for u in (a, b-.02):
            for k in range(1, 8):
                parts.box(metal, wall, (u, u+.02), (depth*k/8, depth*k/8+.02), (floor+.1, floor+rail))
        for u in _posts(wall, a, b, depth, door):
            parts.box(metal, wall, (u, u+.06), (depth-.07, depth-.01), (.1, floor))
            parts.fill(wall.part(u, u+.06, depth-.07).before(0., .06, .06), 0., top)
    roofed = r.random() < (.4 if style.year < 2001 else .15 if style.year < 2015 else 0.)
    if roofed:
        light_roof(parts, wall, a-.2, b+.2, floor+2.42, depth+.25, (depth-.1, floor+1.1), style, r)
    # Below the roof, or on the wall, higher where a solid balustrade would keep the sun away.
    a, b, long = _pole(parts, wall, a, b, floor+(1.9 if roofed else 1.6 if style.balcony == 'wall' and r.random() < .6 else 1.28), r)
    edge = depth-.13 if style.balcony == 'wall' else depth-.05
    if style.balcony != 'panel' and long > 1.5 and r.random() < .12:
        u = r.uniform(a+.1, b-1.15)
        _bedding(parts, wall, u, u+1., edge, depth, floor+rail+.04, r)


def _pole(parts, wall, a, b, z, r):
    """Arms for the laundry pole and the pole itself: (start, end, length)."""
    long = min(b-a-.5, 2.7)
    a, b = (a+b-long)/2, (a+b+long)/2
    for u in (a+.4, b-.4):
        parts.box(('metal', SILVER), wall, (u, u+.03), (0, .55), (z, z+.03))
    parts.tube(('metal', '#c4c6c6'), [wall.point(u, .48, z+.045) for u in (a+.2, b-.2)], .016, 8)
    if r.random() < OUTSIDE:
        laundry(parts, wall, a+.45, b-.45, .48, z+.06, r)
    return a, b, long


def loggia(parts, back, edge, spot, low, floor, top, style, material, r):
    """A balcony within the house: ``back`` is the wall of the room, ``edge`` the line of the wall
    around it, from ``low`` up to the balustrade and again below the roof."""
    long, depth, rail, head = edge.length, math.dist(spot[1], spot[2]), 1.12, top-.42
    metal = ('tin', style.rail, style.grime) if style.rail else ('metal', style.sash, style.worn)
    barred = style.balcony == 'rail' or r.random() < .25
    wall = floor+(.18 if barred else rail)
    for z0, z1 in ((low, wall), (head, top)):
        parts.wall(material, edge, (z0, z1))
        parts.box(material, edge, (0, long), (-.12, -.004), (max(z0, floor-.1), z1-.001))
    parts.box(metal, edge, (0, long), (-.135, .015), (wall, wall+.03))
    if barred:
        for z in (floor+.28, floor+rail-.04):
            parts.box(metal, edge, (0, long), (-.085, -.045), (z, z+.045))
        count = round(long/.115)
        for k in range(1, count):
            parts.box(metal, edge, (long*k/count-.01, long*k/count+.01), (-.075, -.055), (floor+.3, floor+rail-.03))
        for u in (.0, long/2-.025, long-.05):
            parts.box(metal, edge, (u, u+.05), (-.09, -.04), (wall, floor+rail-.03))
    parts.box(('deck', '#8b8d88', style.grime), edge, (0, long), (-depth, -.12), (floor-.1, floor))
    soffit(parts, edge, (.002, long-.002), (-depth+.002, -.004), head-.013)
    # What the drain does not swallow runs out through a short pipe.
    u = r.choice((.18, long-.18))
    parts.tube(('plastic', '#b9b8b2'), [edge.point(u, -.1, floor+.05), edge.point(u, .075, floor+.045)], .027, 10)
    _pole(parts, back, 0., long, floor+(1.6 if not barred else 1.75), r)


def light_roof(parts, wall, a, b, high, out, posts, style, r):
    """Sheets of plastic on a light frame, put up later so that the washing stays dry. Its
    ``posts`` stand at a distance from the wall and from a height on."""
    metal, sheet = ('metal', style.sash, style.worn), ('sheet', r.choice(('#6f5b4e', '#8d9a94', '#a59c8b')))
    low = high-.17*out
    parts.fill(wall.before(a, b, out), low-.08, high+.02)

    def at(u, n, lift=0.):
        return wall.point(u, n, high+(low-high)*n/out+lift)
    # Waves of 76 mm run down the slope.
    count = round((b-a)/.038)
    row = [(a+(b-a)*k/count, .009 if k % 2 else -.009) for k in range(count+1)]
    parts.slab(sheet, [[at(u, n, p) for u, p in row] for n in (0., out)], (0., 0., -.003))
    beams = max(2, round((b-a)/.9))
    for k in range(beams+1):
        u = a+.04+(b-a-.08)*k/beams
        parts.tube(metal, [at(u, 0, -.045), at(u, out, -.045)], .017, 4)
    for n in (.02, out*.5, out-.02):
        parts.tube(metal, [at(a, n, -.03), at(b, n, -.03)], .02 if n > out*.6 else .015, 4)
    for u in (a+.22, b-.22):
        parts.box(metal, wall, (u-.022, u+.022), (posts[0], posts[0]+.045), (posts[1], high+(low-high)*posts[0]/out-.04))


def _cloth(parts, color, corner, along, wide, high, wave, r, taper=0.):
    """A hanging piece of cloth; its folds open towards the lower edge."""
    columns, rows = max(4, round(wide/.05)), 3
    out, turn, folds = (along[1], -along[0]), r.uniform(0, 6.3), r.uniform(1.2, 2.6)

    def at(i, j):
        t, s = i/columns, j/rows
        u = (t-.5)*wide*(1-taper*s)+.5*wide
        n = wave*(.25+.75*s)*math.sin(turn+folds*2*math.pi*t)
        return corner[0]+u*along[0]+n*out[0], corner[1]+u*along[1]+n*out[1], corner[2]-high*s
    parts.slab(('cloth', color), [[at(i, j) for i in range(columns+1)] for j in range(rows+1)], (.004*out[0], .004*out[1], 0.))


def laundry(parts, wall, a, b, n, z, r):
    """Towels over the pole, shirts on hangers across it, small things on a frame of pegs."""
    u = a+r.uniform(0., .5)
    full = r.uniform(.45, 1.)*(b-a)
    while u < a+full:
        kind = r.choices(('towel', 'shirt', 'frame', 'sheet', 'gap'), (5, 9, 1.6, .7, 2))[0]
        if kind == 'towel':
            wide, high = r.choice(((.34, .42), (.6, .62), (.34, .38)))
            if u+wide < b:
                _cloth(parts, r.choice(TOWELS), wall.point(u, n+.018, z), wall.u, wide, high, .012, r)
            u += wide+.06
        elif kind == 'shirt':
            _shirt(parts, wall, u, n, z, r)
            u += r.uniform(.11, .19)
        elif kind == 'frame':
            if u+.62 < b:
                _pegs(parts, wall, u, n, z-.18, r)
            u += .7
        elif kind == 'sheet':
            if u+1.4 < b:
                _cloth(parts, r.choice(TOWELS[:4]), wall.point(u, n+.02, z), wall.u, 1.4, .95, .03, r)
            u += 1.45
        else:
            u += .3


def _shirt(parts, wall, u, n, z, r):
    turn = math.atan2(wall.n[1], wall.n[0])+r.uniform(-.35, .35)
    along = math.cos(turn), math.sin(turn)
    color, wide, high = r.choice(CLOTHES), r.uniform(.4, .5), r.uniform(.5, .72)
    x, y, _ = wall.point(u, n, 0)
    top = z-.13
    parts.tube(('metal', '#8d8f90'), [(x, y, z+.02), (x, y, top+.03)], .003, 4, False)
    if r.random() < .22:
        # Trousers hang longer and narrower.
        return _cloth(parts, r.choice(CLOTHES[3:6]), (x-.17*along[0], y-.17*along[1], top), along, .34, r.uniform(.75, .9), .02, r)
    _cloth(parts, color, (x-wide/2*along[0], y-wide/2*along[1], top), along, wide, high, .025, r)
    for side in (-1, 1):
        p = [(side*wide/2, 0.), (side*(wide/2+.13), -.2), (side*(wide/2+.03), -.27), (side*(wide/2-.01), -.14)]
        parts.prism(('cloth', color), [(x+q*along[0], y+q*along[1], top+h) for q, h in p], (.006*along[1], -.006*along[0], 0.))


def _pegs(parts, wall, u, n, z, r):
    """A square frame that hangs from the pole with small things around it."""
    frame, wide, deep = ('plastic', r.choice(('#7fa0b5', '#d8d6d0', '#b98f9a'))), .6, .32
    ring = [(u, n-deep/2), (u+wide, n-deep/2), (u+wide, n+deep/2), (u, n+deep/2)]
    parts.tube(frame, [wall.point(*p, z) for p in ring+ring[:1]], .007, 4, False)
    for p in ring:
        parts.tube(frame, [wall.point(*p, z), wall.point(u+wide/2, n, z+.18)], .002, 3, False)
    for m in (n-deep/2, n, n+deep/2):
        v = u+.03
        while v < u+wide-.1:
            size = r.choice((.09, .09, .1, .26))
            if v+size < u+wide and r.random() < .85:
                _cloth(parts, r.choice(CLOTHES+TOWELS), wall.point(v, m, z-.02), wall.u, size, r.uniform(.2, .3), .006, r)
            v += size+.02


def _bedding(parts, wall, a, b, inner, outer, top, r):
    """A quilt over the balustrade: thick, soft at its edges and never quite straight."""
    color = 'cloth', r.choice(('#dcd8ce', '#c9b0a8', '#aebac4', '#d3c4a4', '#e2e0da', '#b9c2ad'))
    thick, high, low, lean = .06, r.uniform(.6, .85), .5, r.uniform(-.05, .05)
    # Halfway through the quilt, from its edge inside over the rail to the edge outside.
    path = [(inner-.05, top-low+low*k/5) for k in range(6)]+[(inner+.01, top+.05), (outer, top+.05)]
    path += [(outer+.05, top-high*k/7) for k in range(8)]
    turn, count = r.uniform(0, 6.3), 12

    def at(k, i, side):
        t, (n, z) = k/count, path[i]
        # Seams hold the filling together every quarter of the width.
        soft = min(1., 4.5*min(t, 1-t)+.25)*min(1., .35+.4*min(i, len(path)-1-i))*(.72+.28*abs(math.sin(4*math.pi*t)))
        hang = max(0, i-7)/7
        (n0, z0), (n1, z1) = path[max(i-1, 0)], path[min(i+1, len(path)-1)]
        size = math.hypot(n1-n0, z1-z0)
        out, up = -(z1-z0)/size, (n1-n0)/size
        wave = hang*.018*math.sin(turn+5*t)
        return wall.point(a+(b-a)*t+lean*hang, n+side*out*thick/2*soft+wave, z+side*up*thick/2*soft-hang*.03*math.sin(turn+3*t))
    # Around the quilt from one of its long edges to the other.
    around = [(k, 1) for k in range(count+1)]+[(k, -1) for k in range(count, -1, -1)]
    parts.surface(color, [[at(k, i, s), at(q, i, t), at(q, i+1, t), at(k, i+1, s)] for i in range(len(path)-1) for (k, s), (q, t) in zip(around, around[1:]+around[:1])]
                  + [[at(k, i, 1), at(k, i, -1), at(k+1, i, -1), at(k+1, i, 1)][::way] for i, way in ((0, 1), (len(path)-1, -1)) for k in range(count)])
