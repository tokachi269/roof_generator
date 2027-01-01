# SPDX-License-Identifier: GPL-3.0-or-later
"""What stands between a lot and the road, and the fences between neighbours.

A front is put together from four things: a wall, what stands on it, the gate and its post. A
period has its usual combinations; walls at the road are renewed apart from the house."""
from dataclasses import dataclass
import math

from .parts import Wall

GROUND = .12
POLE = .36      # what a post with letters needs beside a gate
DEPTH = .4      # how far a post at the gate, the deepest thing on a boundary, reaches into the lot
RENEWED = .25         # of the fronts older than 2001
# What the ground and the years do to a boundary, for a new one and for the oldest: how far a corner
# leans and a post between two corners does besides, in degrees, and how far panels sit too high or
# low and the free end of a gate has sunk, in metres.
CORNER, POST, STEP, SAG = (.06, .5), (.04, .35), (.0006, .005), (.0005, .011)


def _by_age(span, worn):
    return span[0]+(span[1]-span[0])*min(worn, 1.)


def lean(worn, r, span=CORNER):
    """A direction in which something leans, as metres per metre of height."""
    far, a = math.tan(math.radians(_by_age(span, worn)))*min(abs(r.gauss(0., .6)), 1.), r.uniform(0., 2*math.pi)
    return far*math.cos(a), far*math.sin(a)


def leaning(w, first, last, foot=GROUND, up=0.):
    """Moves points of what stands along ``w`` and leans at its start and its end, and evenly changing
    between them, so that what meets at a post or a corner still does."""
    def by(p):
        t = min(max(((p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1])/w.length, 0.), 1.)
        x, y = (a+(b-a)*t for a, b in zip(first, last))
        high = max(p[2]-foot, 0.)
        return p[0]+x*high, p[1]+y*high, p[2]+up
    return by


@dataclass(frozen=True)
class Front:
    base: str             # 'block', 'pierced', 'split', 'stone', 'brick', 'rendered', 'boards', 'ribs' or ''
    high: float           # of the wall
    tone: str
    top: str              # 'bars', 'iron', 'cast', 'mesh', 'planks', 'slats', 'panel' or ''
    metal: str            # its colour
    tall: float
    gate: str             # what fills its leaves, '' for none
    post: str             # material as for the wall, or 'pole' or 'sleeve'
    lamp: bool
    motif: str            # of pierced blocks: 'rings', 'waves' or 'bars'


IRON, BROWN, DARK, GREY = '#48413c', '#53453b', '#2b2725', '#9b9994'
BRICK = '#855a4a', '#8f6d59', '#7b5f50', '#a08b76', '#8a7f74'
RENDER = '#d9d2c2', '#cfc5b0', '#c9c2b4', '#e0dbcf', '#b9a48c'


def front_of(year, style, r):
    """How this family closes its lot at the road."""
    if year < 2001 and r.random() < RENEWED:
        year = 2008
    pick = r.random()
    grey, render, brick = style.block, r.choice(RENDER), r.choice(BRICK)

    def one(*kinds):
        return kinds[min(int(pick*len(kinds)), len(kinds)-1)]
    if style.fence == 'plaster':
        # Large houses hide behind a wall in their own colour.
        metal = r.choice((IRON, DARK, BROWN))
        base, high, tone, top, tall = one(('rendered', 1.5, style.walls[1], '', 0.), ('rendered', 1.1, style.walls[1], 'iron', .5), ('stone', .9, '#a29d88', 'planks', .7), ('brick', 1.3, brick, '', 0.))
        gate, post = r.choice(('iron', 'planks', 'cast')), base
    elif year < 1971:
        metal = r.choice((IRON, '#77756f', '#6b7a70'))
        base, high, tone, top, tall = one(('pierced', 1.2, grey, '', 0.), ('pierced', 1.4, grey, '', 0.), ('block', .6, grey, 'bars', .7), ('stone', .9, '#a29d88', '', 0.),
                                          ('stone', .6, '#a29d88', 'iron', .6), ('boards', 1.5, '#5f5146', '', 0.), ('ribs', 1.5, r.choice(('#8a9a90', '#9a8a78', '#8c9298')), '', 0.))
        gate, post = r.choice(('bars', 'sheet', 'sheet', 'cast', '')), 'stone' if base == 'stone' else 'block'
    elif year < 1988:
        metal = r.choice((IRON, BROWN, BROWN, '#8f8d86', '#e0ddd4'))
        base, high, tone, top, tall = one(('pierced', 1.2, grey, '', 0.), ('pierced', 1.2, grey, '', 0.), ('block', .6, grey, 'bars', .7), ('block', .8, grey, 'cast', .55),
                                          ('rendered', .8, render, 'planks', .7), ('rendered', 1.2, render, '', 0.), ('stone', .6, '#a29d88', 'iron', .6), ('split', .6, grey, 'bars', .7))
        gate, post = r.choice(('bars', 'sheet', 'cast', 'cast', 'planks')), 'rendered' if base == 'rendered' else 'stone' if base == 'stone' else r.choice(('block', 'block', 'brick'))
    elif year < 2001:
        metal = r.choice((DARK, DARK, BROWN, '#e4e1d8'))
        base, high, tone, top, tall = one(('split', .6, grey, 'mesh', .6), ('split', .6, grey, 'cast', .65), ('brick', .6, brick, 'cast', .65), ('brick', .55, brick, 'mesh', .6),
                                          ('rendered', .75, render, 'cast', .6), ('rendered', 1.1, render, '', 0.), ('split', .8, grey, 'bars', .6), ('brick', .7, brick, 'bars', .6))
        gate, post = r.choice(('cast', 'cast', 'bars', 'planks')), {'split': 'split', 'brick': 'brick', 'rendered': r.choice(('rendered', 'brick'))}[base]
    else:
        metal = r.choice((DARK, style.sash, GREY, '#dcdad4', '#6f5d4e'))
        base, high, tone, top, tall = one(('block', .4, '#a9a79f', 'mesh', .8), ('block', .4, '#a9a79f', 'mesh', .8), ('block', .4, '#a9a79f', 'slats', .8), ('rendered', .5, render, 'slats', .7),
                                          ('', 0., '', 'slats', 1.6), ('', 0., '', 'planks', 1.5), ('block', .4, '#a9a79f', 'panel', .8), ('rendered', 1.3, render, '', 0.))
        gate, post = r.choice(('slats', 'bars', 'mesh', '', '')), r.choice(('pole', 'sleeve', 'sleeve', 'brick'))
    return Front(base, high, tone, top, metal, tall, gate, post, year < 2001 and r.random() < .3, r.choice(('rings', 'waves', 'waves', 'bars')))


def fence(parts, w, a, b, front, worn, n, r):
    """The wall of a front and what stands on it, along a stretch of a boundary."""
    if b-a < .15:
        return
    # The pattern of the wall begins where the wall does.
    w, a, b = w.part(a, b), 0., b-a
    top = _base(parts, front.base, w, a, b, n, front.high, front.tone, worn, front.motif)
    if front.top:
        metal = 'metal', front.metal, worn
        posts = max(1, round((b-a)/(2. if front.top in ('mesh', 'slats', 'panel') else 1.6)))
        # A post stands at a corner for both sides.
        start, end = (w.cut(u, n)+(0. if m else s*.03) for u, m, s in ((a, w.mitres[0], 1), (b, w.mitres[1], -1)))
        ends = [start+(end-start)*k/posts for k in range(posts+1)]
        tilts = [(0., 0.), *(lean(worn, r, POST) for _ in ends[2:]), (0., 0.)]
        for u, tilt in zip(ends, tilts):
            with parts.moved(leaning(w, tilt, tilt, top)):
                parts.box(metal, w, (u-.022, u+.022), (n-.045, n-.005), (top-.03, top+front.tall+(.02 if front.top != 'iron' else -.12)))
        for u, v, *two in zip(ends, ends[1:], tilts, tilts[1:]):
            step = _by_age(STEP, worn)
            with parts.moved(leaning(w.part(u, v), *two, top, r.uniform(-step, step))):
                infill(parts, front.top, metal, w, u, v, n, top+.05, top+front.tall)


def _material(kind, tone, worn):
    return {'split': ('block', '#9a8674', worn), 'stone': ('concrete', tone, worn), 'brick': ('facing', tone, 'brick', round(.6*worn, 1)), 'rendered': ('mortar', tone, worn),
            'boards': ('boards', tone, worn), 'ribs': ('ribs', tone, worn)}.get(kind, ('block', tone, worn))


def _base(parts, kind, w, a, b, n, high, tone, worn, motif):
    """A wall as high as its kind allows; returns its upper edge."""
    material, top = _material(kind, tone, worn), GROUND-.05+high
    if not kind:
        return GROUND
    if kind in ('block', 'pierced', 'split'):
        blocks(parts, material, w, a, b, n, round(high/.2), motif if kind == 'pierced' else '')
    elif kind == 'brick':
        parts.box(material, w, (a, b), (n-.06, n+.06), (-.05, top))
        # The last course stands upright and a little out.
        parts.box(material, w, (a, b), (n-.075, n+.075), (top, top+.06))
        top += .06
    elif kind == 'rendered':
        parts.box(material, w, (a, b), (n-.065, n+.065), (-.05, top))
        parts.box(('concrete', '#9a968c', .4), w, (a, b), (n-.085, n+.085), (top, top+.045))
        top += .045
    elif kind == 'stone':
        # Soft stone from Oya, sawn into long pieces that have worn unevenly.
        rows = max(1, round(high/.3))
        for j in range(rows):
            u, k = a, 0
            while u < b-.01:
                v = min(u+(.9 if k or not j % 2 else .45), b)
                step = .004*math.sin(7.*u+3*j)
                parts.box(material, w, (u+.004, v-.004), (n-.075, n+.075+step), (top-high-.0+high*j/rows+.004-(.12 if not j else 0.), top-high+high*(j+1)/rows-.004))
                u, k = v, k+1
        parts.box(('concrete', '#77736a', .8), w, (a+.01, b-.01), (n-.06, n+.06), (-.05, top-.01))
    else:
        # Boards or sheet metal on a frame of timber.
        parts.box(material, w, (a, b), (n-.012, n+.012), (.06, top))
        for z in (.35, top-.2):
            parts.box(('door', '#6b5a4a'), w, (a+.01, b-.01), (n-.06, n-.012), (z, z+.05))
        for k in range(int((b-a)/1.8)+2):
            u = min(a+1.8*k, b-.09)
            parts.box(('door', '#5b4c3e'), w, (u, u+.09), (n-.1, n-.016), (-.05, top))
        parts.box(('metal', '#6f6a62', .5), w, (a, b), (n-.05, n+.03), (top, top+.02))
    return top


def infill(parts, kind, metal, w, a, b, n, z, top, arch=(0., 0.)):
    """The same patterns fill a panel of a fence and the leaf of a gate. Forged ones may rise
    by ``arch`` above ``top`` at their two ends."""
    size = b-a

    def rise(u):
        t = (u-a)/size
        return arch[0]+(arch[1]-arch[0])*(1-(1-t)**2 if arch[1] > arch[0] else t*t)

    def rail(y, high=.03):
        parts.box(metal, w, (a, b), (n-.014, n+.014), (y, y+high))
    if kind in ('bars', 'iron', 'cast'):
        rail(z)
        over = .1 if kind == 'iron' else 0.
        if any(arch):
            parts.tube(metal, [w.point(a+size*k/8, n, top-.015+rise(a+size*k/8)) for k in range(9)], .014, 6)
        else:
            rail(top-.03-over)
        count = max(2, round(size/(.105 if kind != 'cast' else .12)))
        for k in range(1, count):
            u = a+size*k/count
            parts.box(metal, w, (u-.007, u+.007), (n-.007, n+.007), (z, top-(.03 if kind != 'iron' else .02)+rise(u)))
            if kind == 'iron':
                # Points above the rail.
                tip = [w.point(u+s, n-.004, top+h+rise(u)) for s, h in ((-.013, -.03), (.013, -.03), (0., .04))]
                parts.prism(metal, tip, (.008*w.n[0], .008*w.n[1], 0.))
        if kind == 'cast':
            # Scrolls and rings between the bars.
            rail(top-.17, .02)
            for k in range(count):
                c = a+size*(k+.5)/count, top-.09
                radius = min(.045, size/count*.42)
                parts.tube(metal, [w.point(c[0]+radius*math.cos(t), n, c[1]+radius*math.sin(t)) for t in (math.pi*i/6 for i in range(13))], .006, 4, False)
            c = (a+b)/2, (z+top-.17)/2
            for s in (-1, 1):
                for q in (-1, 1):
                    curl = [w.point(c[0]+s*(.02+.1*t*math.cos(4.2*t)), n+.012, c[1]+q*(.03+.24*t-.1*t*math.sin(4.2*t))) for t in (i/9 for i in range(10))]
                    parts.tube(metal, curl, .007, 4, False)
    elif kind == 'mesh':
        for k in range(max(1, int(size/.05))+1):
            u = min(a+.05*k, b-.004)
            parts.box(metal, w, (u, u+.004), (n, n+.004), (z, top))
        for k in range(6):
            y = z+(top-z-.005)*k/5
            parts.box(metal, w, (a, b), (n+.004, n+.009), (y, y+.005))
    elif kind == 'planks':
        rail(z+.06)
        rail(top-.12)
        count = max(1, round(size/.1))
        for k in range(count):
            parts.box(metal, w, (a+size*k/count+.006, a+size*(k+1)/count-.006), (n+.014, n+.028), (z, top))
    elif kind == 'slats':
        count = max(3, round((top-z)/.092))
        for k in range(count):
            y = z+(top-z)*k/count
            parts.box(metal, w, (a, b), (n, n+.014), (y, y+.072))
    elif kind == 'panel':
        rail(z)
        rail(top-.03)
        parts.box(('glass', 'frosted'), w, (a+.004, b-.004), (n-.003, n+.003), (z+.03, top-.03))
        for u in (a+size/3, a+2*size/3):
            parts.box(metal, w, (u-.012, u+.012), (n-.012, n+.012), (z, top))
    elif kind == 'sheet':
        # Steel plate in a frame, pressed into fields; it rusts from below.
        plate = 'tin', metal[1], round(min(1., .3+metal[2]), 1)
        parts.box(plate, w, (a, b), (n-.004, n+.004), (z, top))
        for y in (z, (z+top)/2, top-.03):
            parts.box(plate, w, (a, b), (n-.014, n+.014), (y, y+.03))
        for k in range(1, 5):
            u = a+size*k/5
            parts.box(plate, w, (u-.012, u+.012), (n+.004, n+.012), (z+.03, top-.03))


def gate(parts, w, a, b, front, worn, r, room):
    """The gate between ``a`` and ``b`` and the post with bell, name and letters. ``room`` is how much
    of the garden lies before and behind it along the road; returns how much of that the post fills,
    where the fence stops. Where no garden is left the post stands in the way itself."""
    taken = [0., 0.]
    left = room[0] > .5 or room[0] >= room[1]
    kind = front.post if front.post != 'sleeve' or max(room) > 1.3 else 'pole'
    short = max(0., {'pole': POLE, 'sleeve': 0., 'brick': .36}.get(kind, .4)-room[not left])
    a, b = (a+short, b) if left else (a, b-short)
    letters = '#8d3a30' if r.random() < .15 else r.choice(('#8c8a85', '#3a3734', '#b5b2aa'))
    if kind == 'pole':
        wide = min(max(room[not left], POLE), .6)
        # Beside a gate it stands before a leaf that does not open.
        _pole(parts, w, a-.5*wide if left else b+.5*wide, .15 if front.gate else 0., letters, r)
        taken[not left] = wide
    elif kind == 'sleeve':
        # A free wall beside the path, with a slot for the post.
        wide = r.uniform(.95, 1.25)
        left = room[0] > wide+.05
        u, skin = (a-wide if left else b), r.choice((('mortar', front.tone or r.choice(RENDER), .2), ('mortar', r.choice(RENDER), .2), ('facing', r.choice(BRICK), 'brick', .1)))
        parts.box(skin, w, (u, u+wide), (-.42, -.26), (GROUND-.05, 1.5))
        parts.box(('metal', '#77736c'), w, (u-.015, u+wide+.015), (-.435, -.245), (1.5, 1.525))
        c = u+wide*(.68 if left else .32)
        _letterbox(parts, w, c, -.26, .92, letters, .36, .12, .02)
        parts.box(('metal', '#2f2d2c'), w, (c-.12, c+.12), (-.26, -.25), (1.24, 1.32))
        _bell(parts, w, c+.26, -.26, 1.12)
        far = u+wide*(.25 if left else .75)
        for z in (.75, .95, 1.15) if r.random() < .5 else ():
            # Glass blocks.
            parts.box(('glass', 'frosted'), w, (far-.07, far+.07), (-.43, -.25), (z, z+.14))
        taken[not left] = wide+.03
    else:
        both = worn > .15 and min(room) > .5 and r.random() < .6
        high = max(1.3, min(1.6, GROUND+front.high+.25))
        wide = .4 if kind != 'brick' else .36
        for side, u in ((0, a-wide), (1, b)) if both else ((0, a-wide),) if left else ((1, b),):
            # What comes beside it ends just inside the post.
            taken[side] = wide-.02
            body = _material(kind, front.tone if front.base == kind else {'brick': BRICK[0], 'stone': '#a29d88', 'rendered': RENDER[0]}.get(kind, front.tone or '#9c988f'), worn)
            parts.box(body, w, (u, u+wide), (-.38, -.02), (-.05, high))
            parts.box(('concrete', '#8f8b82', .4), w, (u-.02, u+wide+.02), (-.4, 0.), (high, high+.05))
            if front.lamp:
                x, y, _ = w.point(u+wide/2, -.2, 0)
                parts.tube(('metal', DARK), [(x, y, high+.05), (x, y, high+.12)], .03, 8)
                rings = [(high+.2-.085*math.cos(a), .085*math.sin(a)) for a in (.38+(math.pi-.43)*k/10 for k in range(11))]
                parts.tube(('lamp', '#fff1d8'), [(x, y, z) for z, _ in rings], [q for _, q in rings], 18)
            if side == (0 if left else 1):
                parts.box(('stone', '#4c4a48'), w, (u+.08, u+.3), (-.02, -.008), (high-.27, high-.17))
                _bell(parts, w, u+.19, -.02, high-.46)
                _letterbox(parts, w, u+.19, -.02, high-.75, letters, .32, .15, .025)
    if front.gate:
        metal, middle, n = ('metal', front.metal, worn), a+(b-a)*r.choice((.5, .5, .5, .3, .7)), -.19
        arch = r.choice((0., .16, .16, -.12)) if front.gate in ('cast', 'iron') else 0.
        top = max(1.05, min(1.35, GROUND+front.high+front.tall*(.75 if front.top else 0.)))
        if kind == 'pole':
            u, v = (a-wide-.02, a+.01) if left else (b-.01, b+wide+.02)
            for x in ((u, u+.03), (v-.03, v)):
                parts.box(metal, w, x, (n-.015, n+.015), (GROUND, top))
            infill(parts, front.gate, metal, w, u+.03, v-.03, n, GROUND+.09, top-.01)
        for u, v, s in ((a+.03, middle-.006, 1), (middle+.006, b-.03, -1)):
            # Leaves rise to the middle, or to the posts.
            ends = (max(-arch, 0.), max(arch, 0.))[::s]
            h, sunk = u if s > 0 else v, _by_age(SAG, worn)*r.random()
            x0, y0, _ = w.point(h, 0, 0)
            # The leaf hangs on its post and sinks at its free end.
            with parts.moved(lambda p: (p[0], p[1], p[2]-sunk*min(math.dist(p[:2], (x0, y0))/max(v-u, .1), 1.))):
                for x, more in zip(((u, u+.03), (v-.03, v)), ends):
                    parts.box(metal, w, x, (n-.015, n+.015), (GROUND+.07, top+more))
                infill(parts, front.gate, metal, w, u+.03, v-.03, n, GROUND+.09, top-.01, ends)
            for z in (GROUND+.2, top-.2):
                parts.box(metal, w, (h-.03, h+.03), (n-.02, n+.02), (z, z+.05))
        parts.box(('metal', '#8f8d86'), w, (middle-.05, middle+.05), (n-.03, n+.035), (top-.32, top-.25))
    taken[not left] -= short
    return taken


def _letterbox(parts, w, c, n, z, tone, wide, high, deep):
    """It stands out ``deep`` before what carries it at ``n``: a flap over the slot, and a lock."""
    skin = 'metal', tone
    a, b, front = c-wide/2, c+wide/2, n+deep
    parts.box(skin, w, (a, b), (n-.002, front), (z, z+high))
    parts.box(skin, w, (a-.004, b+.004), (front, front+.011), (z+high*.62, z+high+.005))
    parts.box(('rubber', '#161616'), w, (a+.02, b-.02), (front, front+.003), (z+high*.62-.012, z+high*.62))
    parts.box(('metal', '#c4c5c2'), w, (c-.008, c+.008), (front, front+.004), (z+high*.2, z+high*.2+.016))


def _bell(parts, w, c, n, z):
    """Intercom with its lens, its button and the slots one speaks into."""
    parts.box(('plastic', '#d5d2ca', .1), w, (c-.045, c+.045), (n-.002, n+.02), (z, z+.13))
    parts.box(('glass', 'dark'), w, (c-.022, c+.022), (n+.02, n+.0225), (z+.082, z+.112))
    parts.box(('plastic', '#8b8d8c'), w, (c-.014, c+.014), (n+.02, n+.023), (z+.045, z+.066))
    for k in range(3):
        parts.box(('rubber', '#2a2a2a'), w, (c-.02, c+.02), (n+.02, n+.0208), (z+.012+.008*k, z+.015+.008*k))


def _pole(parts, w, c, n, letters, r):
    """What carries bell, name and letters where there is no wall: sold as one piece, or made from sleepers."""
    dark, name = ('metal', r.choice(('#393432', '#6f5d4e', '#b7b5af', '#d9d7d0'))), ('metal', r.choice(('#2f2d2c', '#c9c8c3')))
    kind = r.choice(('post', 'slab', 'frame', 'sleepers'))
    back, face = n-.3, n-.2
    if kind == 'post':
        parts.box(dark, w, (c-.06, c+.06), (back, face), (GROUND-.05, 1.46))
        parts.box(('lamp', '#fff1d8'), w, (c-.045, c+.045), (face, face+.006), (1.405, 1.435))
        parts.box(name, w, (c-.05, c+.05), (face, face+.006), (1.33, 1.38))
        _bell(parts, w, c, face, 1.17)
        _letterbox(parts, w, c, face, .93, letters, .3, .2, .1)
    elif kind == 'slab':
        skin = r.choice((('boards', r.choice(('#8a6a4c', '#6b5340')), .1), ('mortar', r.choice(RENDER), .2), dark))
        parts.box(skin, w, (c-.16, c+.16), (back+.02, face), (GROUND-.05, 1.36))
        parts.box(('metal', '#55524e'), w, (c-.165, c+.165), (back+.015, face+.005), (1.36, 1.375))
        parts.box(name, w, (c-.13, c-.01), (face, face+.008), (1.22, 1.27))
        _bell(parts, w, c+.085, face, 1.15)
        _letterbox(parts, w, c, face, .9, letters, .28, .13, .015)
    elif kind == 'frame':
        for x in (c-.145, c+.115):
            parts.box(dark, w, (x, x+.03), (back+.03, back+.06), (GROUND-.05, 1.42))
        parts.box(('boards', '#8a6a4c', .1), w, (c-.15, c+.15), (back+.06, face-.02), (1.12, 1.4))
        parts.box(name, w, (c-.13, c-.01), (face-.02, face-.012), (1.28, 1.34))
        _bell(parts, w, c+.08, face-.02, 1.2)
        _letterbox(parts, w, c, back+.06, .84, letters, .3, .24, .13)
    else:
        # Sleepers, or what is sold as such, each cut to another length.
        tone, highs = r.choice(('#6b5646', '#7b6855', '#5b4a3e')), (1.42+r.uniform(-.05, .05), 1.12+r.uniform(-.08, .08))
        for x, high in zip((c-.165, c+.02), highs[::r.choice((1, -1))]):
            parts.box(('boards', tone, .4), w, (x, x+.145), (back+.02, face), (GROUND-.05, high))
            if high > 1.3:
                _bell(parts, w, x+.0725, face, 1.16)
                parts.box(name, w, (x+.02, x+.125), (face, face+.006), (1.31, 1.35))
        _letterbox(parts, w, c, face, .8, letters, .3, .17, .11)


def blocks(parts, material, w, a, b, n, courses, motif=''):
    """Concrete block wall, 390 x 190 x 100 mm with 10 mm joints. With a ``motif`` every fourth
    block of the second course from the top is an ornamental one, open from side to side."""
    top = GROUND-.05+.2*courses
    w, a, b = w.part(a, b), 0., b-a
    if not motif:
        parts.box(material, w, (a, b), (n-.05, n+.05), (-.05, top))
        return
    # Steel runs through the joints, so blocks stand straight above each other.
    z = top-.4
    holes = [((.4*k+.005, .4*k+.395), (z+.005, z+.195)) for k in range(2, int(b/.4)-1, 4)]
    for m, turn in ((n+.05, 1), (n-.05, -1)):
        start, end = w.cut(a, m), w.cut(b, m)
        side = Wall(w.point(0, m, 0)[:2], w.point(w.length, m, 0)[:2])
        if turn < 0:
            side = Wall(side.b, side.a)
        here = holes if turn > 0 else [((w.length-q, w.length-p), h) for (p, q), h in holes]
        parts.wall(material, side, (-.05, top), here, .05, (start, end) if turn > 0 else (w.length-end, w.length-start))
    for (p, q), (y, t) in holes:
        middle, r, rib = (p+q)/2, .085, .011
        if motif == 'rings':
            arcs = [(c, (y+t)/2, r, 0., 2*math.pi) for c in (p, middle, q)]
        elif motif == 'waves':
            # Fans that stand on each other.
            arcs = [(p+(q-p)*(k+.5*(row % 2))/3, y+.055*row, .065*(1-inner), 0., math.pi) for row in range(3) for k in range(4-row % 2) for inner in (0., .5)]
        else:
            arcs = []
            for k in range(1, 6):
                u = p+(q-p)*k/6
                parts.box(material, w, (u-.012, u+.012), (n-.045, n+.045), (y, t))
        for c, v, size, low, high in arcs:
            # As deep as the block itself, like everything that is cast in one mould.
            line = [[(min(max(c+g*math.cos(e), p), q), min(max(v+g*math.sin(e), y), t)) for e in (low+(high-low)*k/8 for k in range(9))] for g in (size-rib, size+rib)]
            first = len(parts.faces.get(material, ((), ()))[1])
            at = parts.surface(material, [[w.point(*at, h) for at, h in ring] for i in range(8) for ring in (
                [((line[g][i+d][0], n+m), line[g][i+d][1]) for g, d, m in corners] for corners in (
                    ((0, 0, .045), (1, 0, .045), (1, 1, .045), (0, 1, .045)), ((0, 1, -.045), (1, 1, -.045), (1, 0, -.045), (0, 0, -.045)),
                    ((1, 0, .045), (1, 0, -.045), (1, 1, -.045), (1, 1, .045)), ((0, 1, .045), (0, 1, -.045), (0, 0, -.045), (0, 0, .045))))])
            parts.rod(material, first, [[at(w.point(line[g][i][0], n+m, line[g][i][1])) for g, m in ((0, .045), (1, .045), (1, -.045), (0, -.045))] for i in range(9)])
    parts.box(material, w, (a, b), (n-.06, n+.06), (top, top+.06))
    for u, inwards in ((a, 1), (b, -1)):
        if not w.mitres[inwards < 0]:
            parts.face(material, *(w.point(u, n+m, v) for m, v in ((-.05, -.05), (.05, -.05), (.05, top), (-.05, top))[::inwards]))


def planks(parts, w, worn, r):
    """Planks of concrete between posts, at times with stays on the side of the lot."""
    material = 'concrete', '#a19d93', worn
    count = max(1, round(w.length/1.82))
    at = [.06+(w.length-.12)*k/count for k in range(count+1)]
    tilts = [lean(worn, r, POST) for _ in at]
    for k, (u, tilt) in enumerate(zip(at, tilts)):
        with parts.moved(leaning(w, tilt, tilt)):
            parts.box(material, w, (u-.055, u+.055), (-.14, -.03), (-.05, 1.62))
        if k % 2 and count > 2 and parts.clear(w.before(u-.03, u+.03, -.62), GROUND, 1.05):
            parts.fill(w.before(u-.03, u+.03, -.62), 0., 1.05)
            parts.prism(material, [w.point(u-.03, n, z) for n, z in ((-.14, 1.05), (-.14, .85), (-.52, GROUND), (-.62, GROUND))], (.06*w.u[0], .06*w.u[1], 0.))
    for u, v, *two in zip(at, at[1:], tilts, tilts[1:]):
        step = _by_age(STEP, worn)
        with parts.moved(leaning(w.part(u, v), *two, GROUND, r.uniform(-step, 0.))):
            for k in range(5):
                parts.box(material, w, (u-.04, v+.04), (-.105, -.06), (-.05+.315*k, .26+.315*k))
