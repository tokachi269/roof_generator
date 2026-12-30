# SPDX-License-Identifier: GPL-3.0-or-later
"""Parked cars without a make: a lofted body with materials by region."""
import math

# Length, width, roof line and shoulder line as (distance from the front, height), wheels.
MODELS = {
    'kei': (3.39, 1.47, ((0, .72), (.06, .86), (.3, .97), (.62, 1.03), (1.18, 1.58), (1.5, 1.69), (2.3, 1.73), (3.05, 1.69), (3.27, 1.6), (3.36, 1.05), (3.39, .72)),
            ((.62, 1.0), (1.5, 1.0), (3.39, 1.05)), (.55, 2.96), .275),
    'compact': (3.95, 1.69, ((0, .6), (.08, .74), (.45, .88), (.95, .97), (1.75, 1.4), (2.15, 1.49), (2.7, 1.49), (3.4, 1.38), (3.78, 1.05), (3.92, .93), (3.95, .65)),
                ((.95, .93), (2, .96), (3.95, 1.04)), (.78, 3.32), .3),
    'van': (4.69, 1.72, ((0, .68), (.07, .84), (.4, .98), (.85, 1.07), (1.65, 1.66), (2.05, 1.78), (3., 1.82), (4.2, 1.78), (4.52, 1.68), (4.65, 1.05), (4.69, .7)),
            ((.85, 1.03), (2, 1.05), (4.69, 1.1)), (.88, 3.73), .315),
}
# In the shares of new cars in Japan: white 38 %, black 18 %, silver, blue and grey some 10 % each.
COLORS = ('#e4e4e2',)*8+('#1c1d20',)*4+('#a9acae',)*2+('#55585c', '#6f7376', '#2a3a52', '#5d7f9c', '#b9c7c4', '#6e2a2a', '#8a7f6e')


def _at(points, x):
    if x <= points[0][0]:
        return points[0][1]
    for (a, p), (b, q) in zip(points, points[1:]):
        if x <= b:
            t = (x-a)/(b-a)
            return p+(q-p)*t
    return points[-1][1]


def _smooth(points, x):
    """Rounded polyline."""
    return sum(_at(points, x+d)*w for d, w in ((-.09, .15), (-.045, .2), (0, .3), (.045, .2), (.09, .15)))


def car(parts, x, y, heading, ground, r, longest=9.):
    """Front of the car at (x, y), standing along ``heading``."""
    kind = r.choice([k for k, m in MODELS.items() if m[0] <= longest])
    length, width, roof, belt, wheels, radius = MODELS[kind]
    paint, c, s = ('car', r.choice(COLORS)), math.cos(heading), math.sin(heading)
    cabin = roof[3][0]

    def place(u, v, z):
        return x-c*u-s*v, y-s*u+c*v, ground+z

    def section(u):
        end = min(u, length-u)
        half = width/2*(1-.13*max(0., 1-end/.3)**2)
        top = _smooth(roof, u) if .1 < u < length-.05 else _at(roof, u)
        line = min(_at(belt, u), top-.03)
        low = .24+.08*max(0., 1-end/.5)
        tall = max(0., (top-line-.05)/.65)
        lean = .17*tall
        return [(half-.05, low), (half-.005, low+.07), (half, .5), (half+.004, .5+(line-.5)*.55), (half-.012, line-.03), (half-.03, line),
                (half-.03-lean*.45, line+(top-line)*.45), (half-.03-lean*.85, top-.075*min(1., tall+.3)), (half-.1-lean, top-.02), (half*.45, top+.012*tall), (0, top+.018*tall)]
    count = round(length/.045)
    rows = [section(length*k/count) for k in range(count+1)]
    pillar = [w for w in ({'kei': (1.62, 2.62), 'compact': (2.3, 3.2), 'van': (2.1, 3.25)}[kind])]
    skins = {}
    for k in range(count):
        u = length*(k+.5)/count
        slope = abs(rows[k+1][-1][1]-rows[k][-1][1])/(length/count)
        for j in range(10):
            z = (rows[k][j][1]+rows[k][j+1][1])/2
            tall = rows[k][-1][1]-rows[k][5][1]
            material = paint
            if j < 1:
                material = 'rubber', '#1b1b1c'
            if 5 <= j <= 6 and u > cabin+.12 and tall > .3 and u < length-.12:
                material = ('car glass', '') if min(abs(u-p) for p in pillar) > .045 else ('rubber', '#1b1b1c')
            if j >= 7 and slope > .45 and z > _at(belt, u)+.04 and (cabin < u < cabin+1. or u > length-.75):
                material = ('car glass', '') if j >= 8 else paint
            if 2 <= j <= 4 and .56 < z < .95 and u < .42 and kind != 'kei' or kind == 'kei' and 3 <= j <= 4 and u < .3:
                material = 'headlamp', ''
            if 2 <= j <= 5 and u > length-.16 and z > .6:
                material = 'plastic', '#7c1512'
            for side in (1, -1):
                q = [place(length*(k+a)/count, side*rows[k+a][j+b][0], rows[k+a][j+b][1]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                skins.setdefault(material, []).append(q if side > 0 else q[::-1])
    for material, rings in skins.items():
        parts.surface(material, rings)
    # Front and rear close the body.
    for row, u, turn in ((rows[0], 0., 1), (rows[-1], length, -1)):
        ring = [(v, z) for v, z in row]+[(-v, z) for v, z in row[-2::-1]]
        parts.face(paint, *(place(u, v, z) for v, z in ring[::turn]))
        low, high = row[0][1], row[-1][1]
        parts.face(('rubber', '#1b1b1c'), *(place(u-.004*turn, v, z) for v, z in ((-.5, low+.02), (.5, low+.02), (.46, low+.17), (-.46, low+.17))[::turn]))
        plate = ('plastic', '#c4a23a') if kind == 'kei' else ('plastic', '#d9d9d5')
        h = low+.2 if turn > 0 else low+.3
        parts.face(plate, *(place(u-.012*turn, v, z) for v, z in ((-.165, h), (.165, h), (.165, h+.165), (-.165, h+.165))[::turn]))
        if turn > 0:
            for k in range(4):
                z = low+.38+(high-low-.42)*k/4
                parts.face(('metal', '#55585b'), *(place(u-.006, v, q) for v, q in ((-.33, z), (.33, z), (.33, z+.012), (-.33, z+.012))))
    # Panel gaps of doors and the mirrors.
    for u in (cabin+.28, *pillar):
        k = round(u/length*count)
        for side in (1, -1):
            line = [place(length*k/count, side*(v+.003), z) for v, z in rows[k][1:6]]
            parts.tube(('rubber', '#1b1b1c'), line, .0035, 4, False)
    for side in (1, -1):
        m = [place(cabin+.42, side*(width/2-.02), 1.08), place(cabin+.42, side*(width/2+.09), 1.1), place(cabin+.42, side*(width/2+.19), 1.1)]
        parts.tube(paint, m, [.03, .075, .06], 10)
        for u in wheels:
            hub = [place(u, side*(width/2-t), radius) for t in (.2, .015)]
            parts.tube(('rubber', '#141414'), [place(u, side*(width/2+.006), radius), place(u, side*(width/2+.008), radius)], radius+.055, 28)
            parts.tube(('tyre', '#26262a'), [hub[0], place(u, side*(width/2+.0), radius), place(u, side*(width/2+.012), radius)], [radius, radius, radius-.02], 28)
            parts.tube(('metal', '#a9abad'), [place(u, side*(width/2+.012), radius), place(u, side*(width/2+.016), radius)], radius*.66, 24)
            for t in range(7):
                a = 2*math.pi*t/7
                p = [place(u+radius*f*math.cos(a), side*(width/2+.018), radius+radius*f*math.sin(a)) for f in (.2, .6)]
                parts.tube(('rubber', '#1c1c1e'), p, .022, 5)
