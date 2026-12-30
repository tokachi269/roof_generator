# SPDX-License-Identifier: GPL-3.0-or-later
"""What the surface of a wall shows: strips in another material, laps of sheet metal, cracks."""
import math

from .parts import Wall, covers


def strips(floors, style, site, r):
    """An upright strip in the second material around the windows that stand above each other,
    on the wall at the road and at times on a side: (wall of the ground floor, start, end)."""
    found = []
    top, openings, _ = floors[-1]
    for w in sorted(top, key=lambda w: -(w.n[0]*site.road[0]+w.n[1]*site.road[1]))[:2]:
        windows = [o for o in openings if o.wall is w and o.kind in ('slide', 'casement', 'fixed') and o.z > 0]
        if not windows or found and r.random() < .5:
            continue
        o = min(windows, key=lambda o: (o.width > 1.3, abs(o.u-w.length/2)))
        edge = r.uniform(.2, .45)
        a, b = o.u-o.width/2-edge, o.u+o.width/2+edge
        # Up to the corner where only a sliver would be left.
        a, b = 0. if a < .5 else a, w.length if b > w.length-.5 else b
        if b-a < .75*w.length:
            found.append((w, a, b))
    return found


def strip(parts, material, w, a, b, floors, tops, base, thick=.014):
    """The strip on every storey where a wall stands below it."""
    for walls, openings, storey in floors:
        for v in walls:
            if not (v is w or covers(v, w)):
                continue
            low, high = (((x-v.a[0])*v.u[0]+(y-v.a[1])*v.u[1]) for x, y, _ in (w.point(a, 0, 0), w.point(b, 0, 0)))
            low, high = max(low, 0.), min(high, v.length)
            cut = [(o.u-o.width/2, o.u+o.width/2, o) for o in openings if o.wall is v]
            if high-low < .3:
                continue
            # A window across the edge of the strip takes the edge with it.
            for p, q, _ in cut:
                if p < low < q:
                    low = p
                if p < high < q:
                    high = q
            front = Wall(v.point(low, thick, 0)[:2], v.point(high, thick, 0)[:2])
            holes = [((p-low, q-low), (o.z, o.z+o.height)) for p, q, o in cut if p >= low-1e-9 and q <= high+1e-9]
            z = base if not storey else tops[storey-1], tops[storey]
            parts.wall(material, front, z, holes, thick)
            for u in ((0., .006), (front.length-.006, front.length)):
                parts.box(material, front, u, (-thick, 0.), z)


def laps(parts, material, w, z, openings, r):
    """Sheets of ribbed metal overlap at changing heights, held by rows of nails: (start, end, height)."""
    u, found = 0., []
    while u < w.length-.3:
        end = min(u+r.choice((.78, .78, 1.56, 2.34)), w.length)
        y = z[0]+r.uniform(.5, 1.7)
        while y < z[1]-.2:
            if not any(o.u-o.width/2-.06 < end and u < o.u+o.width/2+.06 and o.z-.1 < y < o.z+o.height+.3 for o in openings):
                parts.box(material, w, (u, end), (-.004, .009), (y-.003, y+.003))
                found.append((u, end, y))
                for k in range(math.ceil((u-.06)/.13), int((end-.071)/.13)+1):
                    parts.box(('metal', '#6f6a62'), w, (.059+.13*k, .071+.13*k), (0, .011), (y+.025, y+.037))
            y += 1.82
        u = end
    return found


def cracks(parts, w, z, openings, age, r):
    """Mortar tears from the corners of windows; some tears were filled and never painted."""
    for o in openings:
        if o.kind == 'door':
            continue
        for x, y, side, way in ((o.u-o.width/2, o.z, -1, -1), (o.u+o.width/2, o.z, 1, -1), (o.u-o.width/2, o.z+o.height, -1, 1), (o.u+o.width/2, o.z+o.height, 1, 1)):
            if r.random() > .28*age:
                continue
            filled = r.random() < .4
            points, long = [(x, y)], r.uniform(.35, 1.1)
            for k in range(1, 9):
                points.append((x+side*(long*k/8*.45+r.uniform(-.02, .02)), y+way*(long*k/8+r.uniform(-.02, .02))))
            if any(not (.06 < u < w.length-.06 and z[0]+.05 < v < z[1]-.05) or p is not o and abs(u-p.u) < p.reach+.03 and p.z-.03 < v < p.z+p.height+.03
                   for u, v in points[1:] for p in openings):
                continue
            wide = .011 if filled else .0016
            color = ('mortar', '#b5b0a5', age) if filled else ('paint', '#4d4840')
            for k, ((a, b), (c, d)) in enumerate(zip(points, points[1:])):
                h, g = (wide*(1-j/8.5)*(r.uniform(.7, 1.3) if filled else 1.) for j in (k, k+1))
                parts.face(color, *(w.point(u, .0012, v) for u, v in ((a-h, b), (a+h, b), (c+g, d), (c-g, d))[::1 if way > 0 else -1]))
