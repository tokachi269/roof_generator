# SPDX-License-Identifier: GPL-3.0-or-later
"""What people plant around their houses."""
import math

from . import chance
from .foot import within

PASSAGE = 1.4         # beside a house: too narrow and too much used to plant
CROWN = {'tree': 1.2, 'broad': 2.1, 'conifer': .6, 'golden conifer': .6, 'slender': .75}


def hedge(props, w, a, b, ground, r):
    for k in range(int((b-a)/.36)):
        props.append(('hedge', *w.point(a+.2+.36*k, -.42, ground), r.uniform(1., 1.15), math.atan2(w.u[1], w.u[0])+r.choice((0, math.pi))))


def front_bed(props, front, a, b, deep, lush, ground, r):
    """Shrubs between the fence and the house, and trees where they have room."""
    if lush <= 0 or b-a < .8 or deep < .7:
        return
    far = max(.45, min(deep-.4, 2.2))
    for k in range(int((b-a)*min(far, 1.6)*lush*1.7)):
        kind = r.choice(('shrub', 'shrub', 'ball', 'loose', 'flower')) if lush > .5 else r.choice(('ball', 'loose', 'flower'))
        props.append((kind, *front.point(r.uniform(a+.3, max(b-.3, a+.31)), -r.uniform(.4, far), ground), r.uniform(.5, 1.15), r.uniform(0, 6.3)))
    for k in range(max(1, int((b-a)/3))):
        if b-a > 1.6 and deep > 1.8 and r.random() < lush:
            kind = r.choice(('tree', 'tree', 'conifer', 'broad' if deep > 3. and lush > .6 else 'slender'))
            u, size = r.uniform(a+.7, b-.7), r.uniform(.7, 1.15)
            if kind == 'conifer' and r.random() < .5:
                # Golden cypresses were planted small and in pairs, and have grown.
                kind = 'golden conifer'
                if u+1.7 < b-.3:
                    props.append((kind, *front.point(u+1.4, -min(deep*.5, 1.7), ground), size*r.uniform(.75, 1.1), r.uniform(0, 6.3)))
            props.append((kind, *front.point(u, -min(deep*.5, 1.7), ground), size, r.uniform(0, 6.3)))


def garden_beds(props, key, walls, roads, free, depth, lush, grown, ground):
    """Everything behind and beside the house. Shrubs line the boundaries, trees stand before them
    where a crown has room, and a deep garden holds more of both. ``free`` tells whether a point is
    neither built on nor walked on, ``depth`` how far it is from a place on a boundary to the house;
    ``grown`` is the size of the trees. Every spot draws for itself, so that a longer boundary
    only adds plants at its end."""
    trees = [(p[1:3], CROWN[p[0]]*p[4]) for p in props if p[0] in CROWN]

    def plant(kind, p, size, turn):
        props.append((kind, *p, ground, size, turn))
    for i, w in enumerate(walls):
        for k in range(int((w.length-.6)/.55)):
            r, u = chance(key, f'bed {i} {k}'), .5+.55*k
            deep = depth(w, u)
            if deep < PASSAGE:
                continue
            for row in range(1+int((min(deep, 12.)-1.6)/1.7)):
                # Behind the first row lies the open middle of the garden.
                share, n = (lush, r.uniform(.4, .75)) if not row else (.22*lush, 1.7*row+r.uniform(-.4, .6))
                pick, kind, size, turn = r.random(), r.random(), r.uniform(.7, 1.2), r.uniform(0, 6.3)
                if i in roads and not row:
                    continue
                p = w.point(u+r.uniform(-.2, .2), -n, 0)[:2]
                if pick < .06*share+.008*lush and deep > 2.:
                    name = ('conifer' if kind < .15 else 'slender' if kind < .3 else 'broad' if kind > .82 and deep > 4.5 and grown > .95 else 'tree')
                    wide = CROWN[name]*size*grown
                    q = w.point(u, -max(n, min(wide*.8, deep*.5)), 0)[:2]
                    if free(q, .5) and all(math.dist(q, at) > .75*(wide+other) for at, other in trees):
                        trees.append((q, wide))
                        plant(name, q, size*grown, turn)
                        continue
                if pick < share and free(p, .3):
                    plant('shrub' if kind < .42 else 'ball' if kind < .62 else 'loose' if kind < .85 else 'flower', p, size, turn)
