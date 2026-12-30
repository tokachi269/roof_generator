# SPDX-License-Identifier: GPL-3.0-or-later
"""What people keep outside at the foot of the house: bicycles, planters, bins, a tap with its hose."""
import math

from .roadside import bicycle

# Seen in most street views, never counted.
BICYCLE, COVERED, PLANTERS, BINS, TAP = .55, .3, .6, .3, .6


def belongings(parts, props, foot, entrance, ground, style, green, r):
    """Each thing stands before a bare stretch of wall, near the door first."""
    door = entrance[0].point(entrance[1], 0, 0)

    def place(long, out, high, near=True):
        """A free stretch: (wall, start), the nearest to the door or any."""
        found = []
        for w in foot.walls:
            for k in range(int((w.length-long)/.25)):
                a = .06+.25*k
                if foot.bare(w, a, a+long, high) and foot.free(w, a, a+long, out, .1):
                    x, y, _ = w.point(a+long/2, 0, 0)
                    away = math.dist((x, y), door[:2])
                    if away > 1.3+long/2 or w is not entrance[0]:
                        found.append((away if near else r.random(), k, w, a))
        if not found:
            return None
        _, _, w, a = min(found, key=lambda f: f[:2])
        foot.keep(w, a, a+long, out)
        return w, a

    if r.random() < BICYCLE:
        for _ in range(r.choice((1, 1, 2))):
            spot = place(1.85, .62, .9)
            if spot:
                w, a = spot
                x, y, _ = w.point(a+.38, .34, 0)
                turn = math.atan2(w.u[1], w.u[0])
                if r.random() < COVERED:
                    _cover(parts, w, a+.02, r, ground)
                else:
                    bicycle(parts, x, y, ground, turn+r.uniform(-.05, .05), r)
    if r.random() < TAP and place(.4, .4, .3, False) is not None:
        ring = foot.built[-1]
        _tap(parts, ring, ground, style, r)
    if r.random() < BINS:
        for _ in range(r.randint(1, 2)):
            spot = place(.5, .48, .6)
            if spot:
                _bin(parts, *spot, ground, r)
    if r.random() < PLANTERS*(.5+green):
        for _ in range(r.randint(1, 5)):
            spot = place(.68, .26, .4)
            if spot:
                _planter(parts, props, *spot, ground, r)


def _planter(parts, props, w, a, ground, r):
    """The common planter of 65 cm with small flowers, or two pots."""
    if r.random() < .35:
        for u in (.17, .5):
            props.append((r.choice(('pot', 'flower pot', 'pot')), *w.point(a+u, .15, ground), r.uniform(.75, 1.1), r.uniform(0, 6.3)))
        return
    clay = 'plastic', r.choice(('#7a5a45', '#8a6a52', '#d6d2c6', '#5f6b57', '#a8a49a')), .25
    for (u0, u1), (n0, n1), (z0, z1) in (((.02, .66), (.05, .23), (.0, .16)), ((.0, .68), (.03, .25), (.16, .19))):
        parts.box(clay, w, (a+u0, a+u1), (n0, n1), (ground+z0, ground+z1))
    parts.box(('soil', 'earth'), w, (a+.03, a+.65), (.06, .22), (ground+.19, ground+.193))
    kind = r.choice(('flower', 'flower', 'ball', 'loose'))
    for u in (.14, .34, .54):
        if r.random() < .88:
            props.append((kind, *w.point(a+u+r.uniform(-.03, .03), .14, ground+.17), r.uniform(.22, .32), r.uniform(0, 6.3)))


def _bin(parts, w, a, ground, r):
    body = 'plastic', r.choice(('#4a78a0', '#8d9294', '#5d7f6a', '#3f4a55')), .2
    x, y, _ = w.point(a+.25, .26, 0)
    high = r.choice((.52, .62))
    parts.tube(body, [(x, y, ground), (x, y, ground+high)], [.165, .21], 18)
    parts.tube(body, [(x, y, ground+high), (x, y, ground+high+.03), (x, y, ground+high+.07)], [.225, .225, .15], 18)
    parts.tube(body, [(x-.05, y, ground+high+.07), (x-.04, y, ground+high+.1), (x+.04, y, ground+high+.1), (x+.05, y, ground+high+.07)], .009, 6)


def _tap(parts, ring, ground, style, r):
    """A post with a tap over a shallow basin, and a hose on its reel or thrown over the tap."""
    (ax, ay), (bx, by) = ring[0], ring[2]
    x, y = (ax+bx)/2, (ay+by)/2
    size = math.dist(ring[0], ring[1])
    nx, ny = (ring[1][0]-ring[0][0])/size, (ring[1][1]-ring[0][1])/size
    post = ('concrete', '#a5a198', .5) if style.year < 1988 else ('plastic', r.choice(('#8a6a52', '#d9d5cb', '#6d6f70')), .2)
    parts.tube(post, [(x, y, ground-.02), (x, y, ground+.78)], .042, 4)
    parts.tube(('metal', '#b9bcbb'), [(x, y, ground+.66), (x+.1*nx, y+.1*ny, ground+.66), (x+.11*nx, y+.11*ny, ground+.61)], .011, 7)
    parts.tube(('metal', '#b9bcbb'), [(x+.06*nx, y+.06*ny, ground+.67), (x+.06*nx, y+.06*ny, ground+.71)], [.008, .022], 8)
    hose = 'plastic', r.choice(('#3f7f5a', '#4a86a8', '#6fa05a'))
    points = []
    # Loops thrown over the tap, each hanging a little differently, and the end on the ground.
    drop, wide = .13, .1
    for k in range(20*6+8):
        t = math.pi/2+2*math.pi*k/20
        if k % 20 == 10:
            drop, wide = r.uniform(.12, .2), r.uniform(.085, .125)
        side, out = wide*math.cos(t), .05+.045*((k*7//20) % 5)/4
        points.append((x-side*ny+out*nx, y+side*nx+out*ny, ground+.66-drop+drop*math.sin(t)))
    q = points[-1]
    points += [(q[0]+.02*nx, q[1]+.02*ny, ground+.2), (q[0]+.07*nx, q[1]+.07*ny, ground+.02), (q[0]+.3*nx-.1*ny, q[1]+.3*ny+.1*nx, ground+.012)]
    parts.tube(hose, points, .007, 6)


def _cover(parts, w, a, r, ground):
    """A bicycle below its silver cover: high at the handlebar and the saddle, narrow below."""
    skin = 'tarp', r.choice(('#a9adb0', '#a9adb0', '#8f9aa3', '#6f7d8a'))
    # Along the bicycle: position, height, half of the width at the top.
    outline = (.0, .55, .06), (.1, .86, .1), (.42, .96, .13), (.72, .92, .1), (1.0, 1.0, .16), (1.22, 1.12, .27), (1.45, 1.0, .22), (1.68, .7, .1), (1.8, .5, .05)
    phase, rings, around = r.uniform(0, 6), [], 24
    for k in range(37):
        u = .012+1.776*k/36
        i = max(j for j, o in enumerate(outline[:-1]) if o[0] <= u)
        t = (u-outline[i][0])/(outline[i+1][0]-outline[i][0])
        t = t*t*(3-2*t)
        high, half = (p+(q-p)*t for p, q in zip(outline[i][1:], outline[i+1][1:]))
        ring = []
        for j in range(around+1):
            # Over the top it is taut, further down it falls in folds that widen towards the hem.
            s = -1+2*j/around
            side, drop = math.copysign(min(1., abs(s)/.3)**.75, s), max(0., (abs(s)-.3)/.7)
            fold = .03*drop*math.sin(17*u+phase+2*s)+.012*drop*math.sin(41*u+phase)
            n = .33+side*(half+.05*drop)+fold
            z = high-.03*min(1., abs(s)/.3)**2-(high-.13-.03*math.sin(13*u+phase))*drop
            ring.append(w.point(a+u, n, ground+z))
        rings.append(ring)
    for p, q in zip(rings, rings[1:]):
        for k in range(around):
            parts.face(skin, p[k], q[k], q[k+1], p[k+1])
    parts.face(skin, *rings[0])
    parts.face(skin, *rings[-1][::-1])
