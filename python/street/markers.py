# SPDX-License-Identifier: GPL-3.0-or-later
"""Marks at the corners of a lot on a road, where its boundary was surveyed.

A small plate with an arrow is glued to what stands or lies at the corner, where that leaves room
for it. Two neighbours share one: it belongs to the lot that puts up the fence."""
import math

from . import chance
from .parts import Wall, within

SHARE = .5             # of the corners with room for one
PLATE, THICK = .05, .002
# Places for a plate from the corner, along the road and into the lot: in the corner, or beside what stands in it.
SPOTS = *((d, d) for d in (.012, .03, .05, .08)), *((u, n) for u in (.09, .13, .18) for n in (.012, .03))
HIGHEST = 1.5          # above this nobody sees it
BRASS, RED = ('metal', '#8a7746', .45), ('paint', '#8f3a2e')


def markers(parts, place):
    ring = place.points
    for i in range(len(ring)):
        before, after = (i-1) % len(ring), i
        sides = [k for k in (after, before) if k in place.roads]
        if not sides or any(k not in place.roads and k not in place.fenced for k in (before, after)):
            continue
        if chance(place.key, f'marker {i}').random() >= SHARE:
            continue
        a, b = ring[sides[0]], ring[(sides[0]+1) % len(ring)]
        w = Wall(a, b)
        start, turn = (0., 1) if sides[0] == after else (w.length, -1)

        def at(u, n, z):
            return w.point(start+turn*u, -n, z)
        for spot in SPOTS:
            if not all(within(ring, at(spot[0]+u, spot[1]+n, 0)[:2]) for u in (0, PLATE) for n in (0, PLATE)):
                continue
            z = _top(parts, at, spot)
            if z is not None:
                _plate(parts, at, spot, z)
                break


def _top(parts, at, spot):
    """The height of the face that carries a plate; nothing where that is soil or uneven, or something
    stands in it."""
    o, e, f = at(0, 0, 0), at(1, 0, 0), at(0, 1, 0)
    e, f = (e[0]-o[0], e[1]-o[1]), (f[0]-o[0], f[1]-o[1])
    (left, low), (right, high) = spot, (spot[0]+PLATE, spot[1]+PLATE)
    best, soil, above = None, False, []
    for (kind, *_), (points, faces) in parts.faces.items():
        near = {k for k, (x, y, _) in enumerate(points) if (x-o[0])**2+(y-o[1])**2 < .1}
        local = {}
        for face in faces:
            # What covers the square without a corner near it is large and flat.
            if near.isdisjoint(face) and abs(points[face[0]][2]-points[face[2]][2]) > 1e-4:
                continue
            for k in face:
                if k not in local:
                    x, y, z = points[k]
                    local[k] = (x-o[0])*e[0]+(y-o[1])*e[1], (x-o[0])*f[0]+(y-o[1])*f[1], z
            c = [local[k] for k in face]
            if min(p[0] for p in c) > right or max(p[0] for p in c) < left or min(p[1] for p in c) > high or max(p[1] for p in c) < low:
                continue
            bottom, z = min(p[2] for p in c), max(p[2] for p in c)
            above.append((bottom, z))
            if z-bottom < 1e-4 and z < HIGHEST and (best is None or z > best) and \
                    all(within([p[:2] for p in c], (u, n)) for u in (left+.001, right-.001) for n in (low+.001, high-.001)):
                best, soil = z, kind == 'soil'
    # A roof or a balcony far above leaves room.
    return None if best is None or soil or any(bottom < best+.3 and z > best+.003 for bottom, z in above) else best


def _plate(parts, at, spot, z):
    """A plate whose arrow points to the corner, or along the road to it, with letters too small to read."""
    def slab(material, ring, low, high):
        parts.prism(material, [at(spot[0]+u, spot[1]+n, low) for u, n in ring], (0., 0., high-low))
    s, t = PLATE, z+THICK
    slab(BRASS, ((0, 0), (s, 0), (s, s), (0, s)), z-.001, t)
    if spot[0] == spot[1]:
        head, shaft = ((.004, .004), (.021, .008), (.008, .021)), ((.0125, .0165), (.0165, .0125), (.033, .029), (.029, .033))
        letters = (.027, .008, .017), (.031, .014, .013), (.008, .036, .014), (.008, .042, .019)
    else:
        head, shaft = ((.003, .025), (.017, .016), (.017, .034)), ((.016, .0222), (.044, .0222), (.044, .0278), (.016, .0278))
        letters = (.02, .007, .024), (.024, .0125, .016), (.02, .037, .024), (.024, .0425, .018)
    for ring in (head, shaft):
        slab(RED, ring, t-.0005, t+.0008)
    for u, n, long in letters:
        slab(RED, ((u, n), (u+long, n), (u+long, n+.0025), (u, n+.0025)), t-.0005, t+.0008)

