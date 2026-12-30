# SPDX-License-Identifier: GPL-3.0-or-later
"""What families add to a house over the years: a roof or a deck before the garden door,
poles for the washing, a small room built on. Each needs a free wall and room in the garden."""
from .balcony import OUTSIDE, laundry, light_roof
from .parts import along_wall, covers
from .roadside import _within
from .windows import Window, window

# Observed now and then, never counted.
ROOF, DECK, POLES, ROOM = .3, .3, .4, .22


def additions(parts, foot, balconies, inside, ground, style, r):
    """``foot`` are the walls, openings and taken stretches at the ground; ``inside`` tells whether a
    point may be built on. Returns the outlines of what was built."""
    walls, openings, taken = foot
    built = []

    def free(w, a, b, out):
        """The ground before a stretch of the wall, and a bit more to walk around it."""
        spots = [w.point(a+(b-a)*i/5, n, 0)[:2] for i in range(6) for n in (.06, out/2, out, out+.3)]
        return all(inside(p) and not any(_within(ring, p) for ring in built) for p in spots)

    def keep(w, a, b, out, near=0.):
        built.append([w.point(u, n, 0)[:2] for u, n in ((a, near), (a, out), (b, out), (b, near))])

    def below(w, a, b):
        return any(covers(w, v) and a < along_wall(w, v, d) and along_wall(w, v, c) < b for v, c, d, _ in balconies)
    doors = [o for o in openings if o.kind == 'slide' and o.z < .7 and o.width > 1.6]
    for o in doors:
        w, a, b = o.wall, max(o.u-o.width/2-.35, .05), min(o.u+o.width/2+.35, o.wall.length-.05)
        under = below(w, a, b)
        out = next((n for n in (2.7, 2.3, 1.8, 1.35) if free(w, a, b, n)), 0.)
        roofed = out and style.year < 2011 and not under and not style.canopy and r.random() < ROOF
        if roofed:
            out = min(out, 2.3)
            light_roof(parts, w, a, b, 2.84, out, (out-.12, ground), style, r)
        if out and style.year >= 1988 and r.random() < DECK and not any(v is w and a < u+half and u-half < b for v, u, half in taken):
            _deck(parts, w, a, b, min(out, 1.8), ground, r)
            keep(w, a, b, min(out, 1.8))
        elif out > .7:
            _step(parts, w, o.u, ground, style, r)
            keep(w, o.u-.45, o.u+.45, .5)
        if roofed and r.random() < OUTSIDE:
            z = 2.1
            for u in (a+.25, b-.25):
                parts.box(('metal', style.sash), w, (u-.01, u+.01), (.9, .94), (z, 2.68))
            parts.tube(('metal', '#c4c6c6'), [w.point(u, .92, z) for u in (a+.1, b-.1)], .016, 8)
            laundry(parts, w, a+.2, b-.2, .92, z+.016, r)
        elif out > 2.5 and style.year < 2001 and r.random() < POLES:
            _poles(parts, w, a, b, 2.05, ground, r)
            keep(w, (a+b)/2-1.3, (a+b)/2+1.3, 2.4, 1.7)
    if style.year < 1988 and r.random() < ROOM:
        _room(parts, walls, openings, taken, lambda w, a, b, out: not below(w, a, b) and free(w, a, b, out), keep, ground, style, r)
    return built


def _deck(parts, w, a, b, out, ground, r):
    wood, top = ('door', r.choice(('#7a5a40', '#6b4f3a', '#8a7a68', '#5b4636'))), .52
    count = round(out/.125)
    for k in range(count):
        parts.box(wood, w, (a, b), (.03+out*k/count, .03+out*(k+1)/count-.006), (top-.028, top))
    for u in (a+.02, b-.06):
        parts.box(wood, w, (u, u+.04), (.03, out), (top-.13, top-.03))
    parts.box(wood, w, (a, b), (out-.03, out+.01), (top-.15, top-.028))
    for k in range(3):
        u = a+.1+(b-a-.28)*k/2
        for n in (.15, out-.18):
            parts.box(wood, w, (u, u+.08), (n, n+.08), (ground, top-.03))
            parts.box(('concrete', '#a3a19a', .4), w, (u-.05, u+.13), (n-.05, n+.13), (ground-.02, ground+.06))


def _step(parts, w, u, ground, style, r):
    """The floor lies half a metre above the garden."""
    if style.year < 1988 or r.random() < .5:
        parts.box(('concrete', '#a09d94', style.worn), w, (u-.4, u+.4), (.06, .42), (ground-.02, ground+.24))
        return
    metal = 'metal', '#b3b4b1'
    parts.box(metal, w, (u-.4, u+.4), (.08, .4), (ground+.24, ground+.27))
    for v in (-.36, .33):
        for n in (.1, .36):
            parts.box(metal, w, (u+v, u+v+.03), (n, n+.03), (ground, ground+.24))


def _poles(parts, w, a, b, n, ground, r):
    """Two posts on concrete feet with arms for two poles."""
    metal, middle = ('metal', '#b4b6b5'), (a+b)/2
    a, b = middle-1.25, middle+1.25
    for u in (a+.15, b-.15):
        parts.box(('concrete', '#a3a19a', .5), w, (u-.17, u+.17), (n-.17, n+.17), (ground-.01, ground+.12))
        parts.tube(metal, [w.point(u, n, ground+.1), w.point(u, n, 1.86)], .017, 8)
        parts.tube(metal, [w.point(u, n-.3, 1.8), w.point(u, n+.3, 1.8)], .012, 6)
    for m in (-.26, .26):
        parts.tube(('metal', '#c4c6c6'), [w.point(u, n+m, 1.83) for u in (a, b)], .015, 8)
        if r.random() < OUTSIDE:
            laundry(parts, w, a+.3, b-.3, n+m, 1.845, r)


def _room(parts, walls, openings, taken, free, keep, ground, style, r):
    """One more room of one storey, in the materials of a cheaper builder."""
    found = []
    for w in walls:
        for k in range(int(w.length/.3)):
            for long in (2.73, 1.82):
                a, b = .06+.3*k, .06+.3*k+long
                if b > w.length-.06 or any(o.wall is w and a-.1 < o.u+o.reach and o.u-o.reach < b+.1 for o in openings) \
                        or any(v is w and a < u+half and u-half < b for v, u, half in taken):
                    continue
                out = next((n for n in (1.82, 1.365, .91) if free(w, a, b, n)), None)
                if out:
                    found.append((long*out+r.uniform(0, .8), w, a, b, out))
    if not found:
        return
    _, w, a, b, out = max(found, key=lambda f: f[0])
    keep(w, a, b, out)
    skin = r.choice((('ribs', r.choice(('#8a8f8b', '#a39a86', '#6f8089', '#7f8f80'))), ('tin', '#9a8f7c'), ('mortar', style.walls[1])))
    skin, high, low = (*skin, max(style.grime, .3)), 2.62, 2.62-.12*out
    front = w.part(a, b, out)
    corner = [w.point(u, n, 0)[:2] for u, n in ((a, 0), (a, out), (b, out), (b, 0))]
    left, right = type(w)(corner[0], corner[1]), type(w)(corner[2], corner[3])
    o = Window(front, front.length/2, 1.25, .94, .7, 'slide', glass='frosted' if out < 1.3 else 'clear', grille='bars' if r.random() < .5 else '')
    parts.wall(skin, front, (ground+.2, low), [((o.u-o.width/2, o.u+o.width/2), (o.z, o.z+o.height))])
    window(parts, o, style, r)
    for side in (left, right):
        ends = (high, low) if side is left else (low, high)
        parts.face(skin, side.point(0, 0, ground+.2), side.point(side.length, 0, ground+.2), side.point(side.length, 0, ends[1]), side.point(0, 0, ends[0]))
    for wall in (front, left, right):
        parts.box(('concrete', '#a5a39c', style.worn), wall, (0, wall.length), (-.1, -.015), (0, ground+.2))
    sheet, eave, over = ('tin', r.choice(('#5f4238', '#4f5f6c', '#7a7a76', '#59534e')), style.worn), .18, .12
    top = [(a-over, 0, high+.06), (b+over, 0, high+.06), (b+over, out+eave, low-.12*eave+.06), (a-over, out+eave, low-.12*eave+.06)]
    under = [(u, n, z-.05) for u, n, z in top]
    parts.face(sheet, *(w.point(*p) for p in top[::-1]))
    parts.face(('paint', style.trim, style.grime), *(w.point(*p) for p in under))
    for i, j in ((1, 2), (2, 3), (3, 0)):
        parts.face(sheet, *(w.point(*p) for p in (under[i], under[j], top[j], top[i])))
    count = round((b-a)/.42)
    for k in range(1, count):
        u = a+(b-a)*k/count
        parts.tube(sheet, [w.point(u, n, z+.005) for _, n, z in (top[0], top[3])], .014, 4, False)
