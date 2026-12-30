# SPDX-License-Identifier: GPL-3.0-or-later
"""Balconies, their roofs, and what hangs there to dry."""
import math

from .parts import Wall
from .styles import SILVER

# Households that dry their washing outside, April 2026: 40.9 % (Panasonic, 4700 answers).
OUTSIDE = .409
CLOTHES = '#e6e4dd', '#dcdad2', '#c9cdd2', '#8f9db0', '#3f4a5c', '#2f3136', '#b7a28c', '#a9b5a2', '#c7a3a0', '#6d7f92', '#d9cfb8', '#5b5f62'
TOWELS = '#e8e6df', '#d8d2c4', '#b9c6cf', '#d7b9b2', '#c3cbb4', '#8ea0ad', '#cbb79b'


def balcony(parts, wall, a, b, top, style, material, site, r):
    """Up to the edge of the lot where the house stands close to it."""
    depth = min(.95, *(site.own(wall.point(u, 0, 0)[:2], wall.n)-.08 for u in (a, b)))
    floor, rail = top+.02, 1.12
    if style.balcony == 'panel':
        # Upright boards of dull glass between posts on a low wall.
        metal, low = ('metal', style.sash, style.worn), .3
        for u, v, n, m in ((a, a+.1, 0, depth), (b-.1, b, 0, depth), (a, b, depth-.1, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+low))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.34, floor-.1))
        for start, end, line in ((a, b, Wall(wall.point(a, depth-.05, 0)[:2], wall.point(b, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(a+.05, 0, 0)[:2], wall.point(a+.05, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(b-.05, 0, 0)[:2], wall.point(b-.05, depth-.05, 0)[:2]))):
            posts = max(1, round(line.length/.95))
            for k in range(posts+1):
                u = (line.length-.04)*k/posts
                parts.box(metal, line, (u, u+.04), (-.02, .02), (floor+low, floor+rail))
            parts.box(metal, line, (0, line.length), (-.03, .03), (floor+rail, floor+rail+.04))
            parts.face(('glass', 'frosted'), *(line.point(u, 0, z) for u, z in ((0, floor+low+.04), (line.length, floor+low+.04), (line.length, floor+rail-.03), (0, floor+rail-.03))))
    elif style.balcony == 'wall':
        for u, v, n, m in ((a, a+.13, 0, depth), (b-.13, b, 0, depth), (a, b, depth-.13, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+rail))
        parts.box(('metal', style.sash, style.worn), wall, (a-.015, b+.015), (depth-.145, depth+.015), (floor+rail, floor+rail+.035))
        for u in ((a-.015, a+.145), (b-.145, b+.015)):
            parts.box(('metal', style.sash, style.worn), wall, u, (0, depth), (floor+rail, floor+rail+.035))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.34, floor-.1))
        parts.tube(('metal', '#b9b8b3'), [wall.point(u, depth-.07, floor+rail+z) for u, z in ((a+.25, .03), (a+.25, .16), (b-.25, .16), (b-.25, .03))], .017, 8)
    else:
        metal = ('tin', style.rail, style.grime) if style.rail else ('metal', style.sash, style.worn)
        parts.box(('paint', '#b8b4aa'), wall, (a, b), (0, depth), (floor-.12, floor))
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
        for u in (a, b-.06):
            parts.box(metal, wall, (u, u+.06), (depth-.07, depth-.01), (.1, floor))
    roofed = r.random() < (.4 if style.year < 2001 else .15 if style.year < 2015 else 0.)
    if roofed:
        light_roof(parts, wall, a-.2, b+.2, floor+2.42, depth+.25, (depth-.1, floor+1.1), style, r)
    # Arms for the laundry pole and the pole itself: below the roof, or on the wall, higher where
    # a solid balustrade would keep the sun away.
    z, long = floor+(1.9 if roofed else 1.6 if style.balcony == 'wall' and r.random() < .6 else 1.28), min(b-a-.5, 2.7)
    a, b = (a+b-long)/2, (a+b+long)/2
    for u in (a+.4, b-.4):
        parts.box(('metal', SILVER), wall, (u, u+.03), (0, .55), (z, z+.03))
    parts.tube(('metal', '#c4c6c6'), [wall.point(u, .48, z+.045) for u in (a+.2, b-.2)], .016, 8)
    if r.random() < OUTSIDE:
        laundry(parts, wall, a+.45, b-.45, .48, z+.06, r)
    edge = depth-.13 if style.balcony == 'wall' else depth-.05
    if style.balcony != 'panel' and long > 1.5 and r.random() < .12:
        u = r.uniform(a+.1, b-1.15)
        _bedding(parts, wall, u, u+1., edge, depth, floor+rail+.04, r)


def light_roof(parts, wall, a, b, high, out, posts, style, r):
    """Sheets of plastic on a light frame, put up later so that the washing stays dry. Its
    ``posts`` stand at a distance from the wall and from a height on."""
    metal, sheet = ('metal', style.sash, style.worn), ('sheet', r.choice(('#6f5b4e', '#8d9a94', '#a59c8b')))
    low = high-.17*out

    def at(u, n, lift=0.):
        return wall.point(u, n, high+(low-high)*n/out+lift)
    # Waves of 76 mm run down the slope.
    count = round((b-a)/.038)
    row = [(a+(b-a)*k/count, .009 if k % 2 else -.009) for k in range(count+1)]
    for (u, p), (v, q) in zip(row, row[1:]):
        parts.face(sheet, at(u, 0, p), at(v, 0, q), at(v, out, q), at(u, out, p))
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
    for i in range(columns):
        for j in range(rows):
            parts.face(('cloth', color), at(i, j+1), at(i+1, j+1), at(i+1, j), at(i, j))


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
        parts.face(('cloth', color), *((x+q*along[0], y+q*along[1], top+h) for q, h in p))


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
    for i in range(len(path)-1):
        for k in range(count):
            for side, ends in ((1, (k, k+1)), (-1, (k+1, k))):
                parts.face(color, *(at(q, j, side) for q, j in ((ends[0], i), (ends[1], i), (ends[1], i+1), (ends[0], i+1))))
        for k in (0, count):
            parts.face(color, at(k, i, -1), at(k, i+1, -1), at(k, i+1, 1), at(k, i, 1))
    for i in (0, len(path)-1):
        for k in range(count):
            parts.face(color, at(k, i, -1), at(k+1, i, -1), at(k+1, i, 1), at(k, i, 1))
