# SPDX-License-Identifier: GPL-3.0-or-later
"""Where a street puts out its garbage: whatever the neighbours agreed on, bought or put up with.

Cities ask for a place for about every fifteen households, for walls about a metre high on three
sides, and for a net against crows. Sources: docs/research/TOWN_PARAMETERS.md."""
import math

from .fences import GROUND, blocks
from .parts import Wall

FLOOR = GROUND+.012
# Five metres for the cars and seventy centimetres for what stands beside them: Ichinomiya allows no cage where less is left.
PASSED = 5.7
# Kinds with a bay in the lot, (width, depth), and those that stand at the edge of the road.
BAYS = {'walls': (1.75, .8), 'crate': (1.75, .85), 'cabinet': (1.9, .9), 'cage': (1.9, .8)}
ROADSIDE = 'net', 'net', 'folding', 'hooks'
CRATES = '#c9a63c', '#3f6f9f', '#4f8a5f'      # for bottles, cans and paper
NET = '#3d6fa3', '#3d6fa3', '#4f8a5f', '#c9a93c', '#5a5f63'


def kind_of(year, bay, outside, r):
    """New estates get theirs with the houses, old streets go on as they always did, unless there is no
    room ``outside``. Without room for a ``bay`` in the lot something is left at the edge of the road."""
    pick = r.random()
    if not bay:
        return 'folding' if pick < (.7 if year >= 2001 else .3) else 'hooks' if pick > .85 else 'net'
    if year >= 2001:
        return 'walls' if pick < .3 else 'crate' if pick < .5 else 'cabinet' if pick < .75 else 'cage'
    if outside:
        return 'walls' if pick < .25 else 'crate' if pick < .33 else r.choice(ROADSIDE)
    return 'walls' if pick < .6 else 'crate' if pick < .75 else 'cage'


def has_room(road, pavement):
    """Whether what is put out at the edge of a road is in nobody's way: on a pavement, or where cars
    still pass beside it."""
    return bool(pavement) or road >= PASSED


def station(parts, front, u, kind, r, ground=0., outside=True):
    """Build it from ``u`` along the front of a lot. What stands outside stands on the ``ground`` there;
    without room ``outside`` it is put up against the boundary until the next morning."""
    before = {k: len(points) for k, (points, _) in parts.faces.items()}
    wide, deep = BAYS.get(kind, (1.7, .5))
    full = r.random() < .55 and (kind in BAYS or outside)
    if kind in BAYS:
        parts.box(('concrete', '#a3a199', .7), front, (u, u+wide), (-deep, 0.), (0, FLOOR))
        if kind == 'cage':
            # The same as at the road, behind the boundary. Folded it closes the bay.
            _folding(parts, front.part(0., front.length, -deep if full else -.14), u+.1, 1.7, full, r, FLOOR)
        else:
            {'walls': _walls, 'crate': _crate, 'cabinet': _cabinet}[kind](parts, front, u, wide, deep, full, r)
    else:
        {'net': _net_only, 'folding': _folding, 'hooks': _hooks}[kind](parts, front, u, wide, full, r)
    if kind not in BAYS and outside and r.random() < .6:
        box(parts, front, u-.6, .08, 0., r.choice(CRATES), r.randint(1, 3), r)
    elif kind == 'walls' and not full and r.random() < .6:
        box(parts, front, u+wide-.65, -.5, FLOOR, r.choice(CRATES), r.randint(1, 3), r)
    if ground and kind not in BAYS:
        for k, (points, _) in parts.faces.items():
            points[before.get(k, 0):] = [(x, y, z+ground) for x, y, z in points[before.get(k, 0):]]


def _walls(parts, front, u, wide, deep, full, r):
    """Three walls of blocks or of concrete boards."""
    ring = [front.point(x, n, 0)[:2] for x, n in ((u, 0), (u, -deep), (u+wide, -deep), (u+wide, 0))]
    courses, boards = r.choice((4, 5)), r.random() < .3
    for a, b in zip(ring, ring[1:]):
        w = Wall(b, a)
        if boards:
            for k in range(3):
                parts.box(('concrete', '#a8a59c', .7), w, (0, w.length), (-.05, 0.), (.02+.32*k, .33+.32*k))
        else:
            blocks(parts, ('block', '#a3a199', .8), w, 0, w.length, -.05, courses)
    _board(parts, front.part(u+.2, u+.9, -deep+.12), .44, r)
    bags = _bags(parts, front, u+.15, u+wide-.15, -deep+.2, -.15, FLOOR, r) if full else []
    if full:
        _net(parts, front, (u+.08, u+wide-.08), (-deep+.13, -.03), FLOOR, bags, r)
    else:
        _rolled(parts, front, u+.25, u+wide-.25, -deep+.27, FLOOR, r)
        _broom(parts, front, u+.13, -deep+.16, FLOOR)


def _net_only(parts, front, u, wide, full, r):
    """No more than a net at the foot of somebody's fence, and what keeps the wind from taking it."""
    if full:
        bags = _bags(parts, front, u+.15, u+wide-.15, .15, .34, 0., r)
        _net(parts, front, (u-.12, u+wide+.12), (.03, .78), 0., bags, r)
        for k in range(r.randint(2, 4)):
            x, n = u+r.uniform(0., wide), .72
            if r.random() < .5:
                parts.box(('facing', '#9a5f48', 'brick', .4), front, (x, x+.21), (n-.05, n+.05), (.01, .07))
            else:
                bottle(parts, front.point(x, n, .01), r)
    else:
        _rolled(parts, front, u+.1, u+wide*.7, .1, 0., r)
    if r.random() < .6:
        # Low on two stakes, or on one as high as people look.
        size, low = r.choice(((1., .95), (.8, .35), (.62, 1.15)))
        for x in ((.45, .35+.5*size) if size > .7 else (.4+.3*size,)):
            parts.tube(('metal', '#8f918f'), [front.point(u+x, .02, 0), front.point(u+x, .02, low+.38*size)], .009, 6)
        _board(parts, front.part(u+.4, u+1.1, .03), low, r, size)


def _hooks(parts, front, u, wide, full, r):
    """The net hangs on a pipe between two posts and is let down over the bags."""
    steel = 'metal', '#a5a8a6', .5
    for x in (u, u+wide):
        parts.tube(steel, [front.point(x, .05, 0), front.point(x, .05, 1.15)], .021, 8)
        parts.box(('concrete', '#9d9b93', .7), front, (x-.1, x+.1), (0, .16), (0, .07))
    parts.tube(steel, [front.point(u, .05, 1.13), front.point(u+wide, .05, 1.13)], .017, 8)
    tone, low = r.choice(NET), []
    bags = _bags(parts, front, u+.15, u+wide-.15, .15, .27, 0., r, .55) if full else []
    count = 24
    for n, z in ((.055, 1.12), (.075, .8), (.09, .5)) if not full else ((.055, 1.12), (.12, .86), (.44, .62), (.6, .32), (.66, .015)):
        low.append([front.point(u+.04+(wide-.08)*k/count, n+.02*math.sin(2.2*k+9*z), z+(.02*math.sin(1.3*k) if z < 1.1 else 0.)) for k in range(count+1)])
    parts.surface(('net', tone), [(a[k], b[k], b[k+1], a[k+1]) for a, b in zip(low, low[1:]) for k in range(count)], (front.n[0], front.n[1], .3))
    parts.tube(('plastic', '#d8d6cc'), low[-1], .006, 5, False)
    for k in range(7):
        x = u+.06+(wide-.12)*k/6
        parts.tube(('metal', '#6f7370'), [front.point(x, .05+.028*math.cos(t), 1.13+.028*math.sin(t)) for t in (math.pi*j/4 for j in range(9))], .003, 4, False)
    # The board is tied to the pipe and stands above it.
    _board(parts, front.part(u+.5, u+1.2, .068), 1.1, r, .8)


def _folding(parts, front, u, wide, full, r, floor=0.):
    """A cage of net over a frame of pipes, which somebody folds flat against the fence afterwards."""
    tone = r.choice(('#c9b23c', '#c9b23c', '#4f8a5f', '#3f6f9f', '#3b3d3e'))
    frame, high, deep = ('metal', tone, .4), .78, .56
    skew = r.uniform(-.03, .05)
    if not full:
        rows = [(.035, 0.), (.075, 0.)]
        for n, lean in rows:
            ring = [front.point(u+x, n+lean*z, floor+z) for x, z in ((0, .02), (wide, .02), (wide, high), (0, high), (0, .02))]
            for a, b in zip(ring, ring[1:]):
                parts.tube(frame, [a, b], .011, 7)
        parts.slab(('net', tone), [[front.point(u+wide*k/6, .055, floor+z) for k in range(7)] for z in (.03, high)], (.003*front.n[0], .003*front.n[1], 0.))
        _board(parts, front.part(u+.45, u+1.1, .09), floor+.3, r, .8)
        return
    def at(x, n, z):
        return front.point(u+x, .06+n+skew*x, floor+z)
    for z in (.03, high):
        ring = [at(x, n, z) for x, n in ((0, 0), (wide, 0), (wide, deep), (0, deep), (0, 0))]
        for a, b in zip(ring, ring[1:]):
            parts.tube(frame, [a, b], .011, 7)
    for x, n in ((0, 0), (wide, 0), (wide, deep), (0, deep), (wide/2, deep), (wide/2, 0)):
        parts.tube(frame, [at(x, n, .03), at(x, n, high)], .011, 7)
    ring = (0, 0), (wide, 0), (wide, deep), (0, deep), (0, 0)
    for (x0, n0), (x1, n1) in zip(ring, ring[1:]):
        parts.surface(('net', tone), [(at(x0, n0, .03), at(x1, n1, .03), at(x1, n1, high), at(x0, n0, high))], None)
    parts.surface(('net', tone), [(at(0, 0, high), at(wide, 0, high), at(wide, deep, high), at(0, deep, high))], (0, 0, 1))
    other = front.part(0., front.length, .06)
    _bags(parts, other, u+.12, u+wide-.12, .14, deep-.14, floor+.03, r, .55)
    _board(parts, front.part(u+.5, u+1.1, .06+deep+.015+skew*.8), floor+.35, r, .8)


def _crate(parts, front, u, wide, deep, full, r):
    """A galvanised cage on feet with a lid in two halves, one of them at times left open."""
    steel, high = ('metal', '#a9adab', .5), 1.02
    a, b, n0, n1 = u+.1, u+wide-.1, -deep+.12, -.1
    for x in (a, b-.035):
        for n in (n0, n1-.035):
            parts.box(steel, front, (x, x+.035), (n, n+.035), (FLOOR, FLOOR+(high+.12 if n == n0 else high)))
    for z in (FLOOR+.12, FLOOR+.62, FLOOR+high-.03):
        for n in (n0, n1-.03):
            parts.box(steel, front, (a, b), (n, n+.03), (z, z+.03))
        for x in (a, b-.03):
            parts.box(steel, front, (x, x+.03), (n0, n1), (z, z+.03))
    parts.box(steel, front, (a, b), (n0, n1), (FLOOR+.12, FLOOR+.135))
    # Wires every 5 cm; crows reach through anything wider.
    for k in range(1, int((b-a)/.05)):
        for n in (n0+.012, n1-.018):
            parts.tube(steel, [front.point(a+.05*k, n, FLOOR+.14), front.point(a+.05*k, n, FLOOR+high-.02)], .0022, 4, False)
    for k in range(1, int((n1-n0)/.05)):
        for x in (a+.015, b-.015):
            parts.tube(steel, [front.point(x, n0+.05*k, FLOOR+.14), front.point(x, n0+.05*k, FLOOR+high-.02)], .0022, 4, False)
    middle, opened = (a+b)/2, r.randrange(4)
    for side, (x0, x1) in enumerate(((a, middle-.01), (middle+.01, b))):
        turn = 1.75 if side == opened else .12
        def lid(x, t):
            return front.point(x, n0+.02+t*math.cos(turn), FLOOR+high+.12-t*math.sin(.12) if side != opened else FLOOR+high+.12+t*math.sin(turn))
        long = n1-n0-.02
        for p, q in (((x0, 0), (x1, 0)), ((x1, 0), (x1, long)), ((x1, long), (x0, long)), ((x0, long), (x0, 0))):
            parts.tube(steel, [lid(*p), lid(*q)], .013, 6)
        for k in range(1, int((x1-x0)/.05)):
            parts.tube(steel, [lid(x0+.05*k, 0), lid(x0+.05*k, long)], .0022, 4, False)
    if full:
        _bags(parts, front, a+.1, b-.1, n0+.15, n1-.15, FLOOR+.14, r, .8)
    _board(parts, front.part(a+.3, a+.95, n1+.004), FLOOR+.4, r, .9)


def _cabinet(parts, front, u, wide, deep, full, r):
    """Panels of aluminium with sliding doors, bought together by those who live here."""
    skin, frame = ('metal', r.choice(('#b9bcba', '#8d7f6f', '#5f5b57')), .25), ('metal', '#7f8280', .3)
    a, b, n0, n1, low, high = u+.08, u+wide-.08, -deep+.1, -.12, FLOOR+.08, FLOOR+1.12
    for x in (a+.05, b-.13):
        for n in (n0+.05, n1-.13):
            parts.box(('concrete', '#96948c', .5), front, (x, x+.08), (n, n+.08), (FLOOR, low))
    parts.box(skin, front, (a, b), (n0, n1-.05), (low, high))
    # The roof falls to the back.
    rows = [[front.point(x, n, z) for x in (a-.04, b+.04)] for n, z in ((n0-.04, high+.02), (n1+.03, high+.11))]
    parts.slab(skin, rows, (0., 0., -.018))
    parts.prism(skin, [front.point(b-.01, n, z) for n, z in ((n0, high), (n1-.05, high), (n1-.05, high+.088))], (-(b-a-.02)*front.u[0], -(b-a-.02)*front.u[1], 0.))
    for k in range(3):
        x0, x1 = a+.03+(b-a-.06)*k/3, a+.03+(b-a-.06)*(k+1)/3
        n = n1-.05+(.012 if k % 2 else 0.)
        parts.box(skin, front, (x0, x1+.01), (n, n+.014), (low+.05, high-.04))
        # Slots let the smell out.
        for j in range(5):
            parts.box(('rubber', '#1a1a1a'), front, (x0+.08, x1-.08), (n+.013, n+.0155), (high-.13-.03*j, high-.12-.03*j))
        parts.box(frame, front, (x1-.07, x1-.05), (n+.014, n+.03), (low+.45, low+.6))
    for z in (low, high-.04):
        parts.box(frame, front, (a, b), (n1-.05, n1), (z, z+.05))
    _board(parts, front.part(a+.12, a+.6, n1-.034), low+.3, r, .62)


def _board(parts, w, z, r, size=1.):
    """What may be put out on which day; lines instead of words, until there are signs."""
    wide, high = .6*size, .4*size
    lean = r.uniform(-.02, .02)
    ground = r.choice(('#c6c4b8', '#bdbab0', '#c4bb86', '#b4c2c4', '#a9b89a'))
    def bar(tone, x0, x1, z0, z1, n0, n1):
        ring = [w.point(x, n1, z+y+lean*x) for x, y in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
        parts.prism(('plastic', tone, .3), ring, ((n0-n1)*w.n[0], (n0-n1)*w.n[1], 0.))
    bar(ground, 0, wide, 0, high, 0, .008)
    bar(r.choice(('#3f6f8f', '#4f7f5a', '#a85a50')), .03*size, wide-.03*size, high*.8, high*.94, .007, .0092)
    for k in range(4):
        y = high*(.68-.17*k)
        bar(('#c07a3c', '#3f7f6a', '#3f5f9f', '#8f5f9a')[k], .04*size, .11*size, y-.02*size, y+.03*size, .007, .0092)
        bar('#6f7072', .15*size, (.15+r.uniform(.2, .4))*size, y, y+.014*size, .007, .0092)
    for x in (.025*size, wide-.025*size):
        parts.tube(('metal', '#8f918f'), [w.point(x, .008, z+high-.02*size+lean*x), w.point(x, .012, z+high-.02*size+lean*x)], .006, 6)


def _bags(parts, front, u0, u1, n0, n1, floor, r, most=9.):
    """Bags where people threw them, some on top of others: (place, height, size)."""
    bags = []
    for _ in range(r.randint(4, 9)):
        size = r.uniform(.15, .23)
        x, n = r.uniform(u0+size*.8, u1-size*.8), r.uniform(min(n0, n1), max(n0, n1))
        low = max([floor]+[z+.75*s for p, z, s in bags if math.dist(p, (x, n)) < .7*(s+size)])
        if low < floor+min(.45, most-1.6*size):
            bags.append(((x, n), low, size))
            _bag(parts, front.point(x, n, low), size, r)
    return bags


def _bag(parts, p, size, r):
    """A knotted bag, wider where its load has sunk."""
    tone = r.choice(('#d9dbd6', '#d9dbd6', '#cfd4cf', '#c9b34a', '#b9c7c9'))
    turn, around = r.uniform(0, 6.3), 14
    rings = []
    for t, wide in ((0., .55), (.12, .92), (.4, 1.), (.7, .8), (.9, .42), (1., .14), (1.12, .1), (1.3, .26)):
        row = []
        for k in range(around):
            a = turn+2*math.pi*k/around
            q = size*wide*(1+.09*math.sin(3*a+7*t)+.05*math.sin(7*a-9*t))
            row.append((p[0]+q*math.cos(a), p[1]+q*math.sin(a), p[2]+1.35*size*t))
        rings.append(row)
    faces = [(a[k], a[(k+1) % around], b[(k+1) % around], b[k]) for a, b in zip(rings, rings[1:]) for k in range(around)]
    parts.surface(('bag', tone), [rings[0][::-1], *faces, rings[-1]])


def _net(parts, front, u, n, floor, bags, r):
    """It follows whatever lies below it, taut from one bag to the next."""
    across, along = 9, 17
    xs, ns = [u[0]+(u[1]-u[0])*k/(along-1) for k in range(along)], [n[1]+(n[0]-n[1])*j/(across-1) for j in range(across)]

    def height(p):
        return max([floor+.006]+[z+1.45*s*math.sqrt(1-(math.dist(q, p)/(1.2*s))**2) for q, z, s in bags if math.dist(q, p) < 1.2*s])
    # It is larger than the heap, so that its edge lies on the ground.
    high = [[height((x, m)) if 0 < j < across-1 and 0 < k < along-1 else floor+.006 for k, x in enumerate(xs)] for j, m in enumerate(ns)]
    for _ in range(2):
        high = [[high[j][k] if j in (0, across-1) or k in (0, along-1) else max(high[j][k], *(high[i][m]-1.6*math.dist((xs[k], ns[j]), (xs[m], ns[i])) for i in range(max(0, j-1), min(across, j+2)) for m in range(max(0, k-1), min(along, k+2))))
                 for k in range(along)] for j in range(across)]
    rows = [[front.point(x, m, h+.012+r.uniform(0, .012)) for x, h in zip(xs, row)] for m, row in zip(ns, high)]
    tone = r.choice(NET)
    parts.surface(('net', tone), [(a[k], a[k+1], b[k+1], b[k]) for a, b in zip(rows, rows[1:]) for k in range(along-1)], (0, 0, 1))
    edge = [*rows[0], *(row[-1] for row in rows[1:]), *rows[-1][-2::-1], *(row[0] for row in rows[-2::-1])]
    parts.tube(('plastic', '#d8d6cc'), edge, .006, 5, False)


def _rolled(parts, front, u0, u1, n, floor, r):
    """Put aside until the next morning."""
    phase = r.uniform(0, 6)
    line = [front.point(u0+(u1-u0)*k/10, n+.03*math.sin(2.1*k+phase), floor+.06+.012*math.sin(3.3*k+phase)) for k in range(11)]
    parts.tube(('net', r.choice(NET)), line, [.045+.025*math.sin(1.7*k+phase)**2 for k in range(11)], 9)


def bottle(parts, p, r):
    """Two litres of water: a weight here, and elsewhere against cats."""
    x, y, z = p
    parts.tube(('plastic', '#b7c6ca', .05), [(x, y, z), (x, y, z+.01), (x, y, z+.2), (x, y, z+.265), (x, y, z+.285)], [.042, .047, .047, .016, .014], 10)
    parts.tube(('plastic', r.choice(('#d9d9d4', '#3f6fa8', '#c9803c'))), [(x, y, z+.283), (x, y, z+.303)], .0165, 10)


def _broom(parts, front, u, n, floor):
    wood = 'door', '#a98a5f'
    parts.tube(wood, [front.point(u, n+.13, floor+.28), front.point(u+.04, n, floor+1.18)], .011, 7)
    parts.surface(('door', '#8a6f45'), [[front.point(u+x, n+.13+y, floor+z) for x, y, z in ring] for ring in (
        ((-.03, -.02, .3), (.03, -.02, .3), (.13, -.03, .0), (-.13, -.03, .0)), ((.03, .02, .3), (-.03, .02, .3), (-.13, .05, .0), (.13, .05, .0)),
        ((-.03, .02, .3), (-.03, -.02, .3), (-.13, -.03, .0), (-.13, .05, .0)), ((.03, -.02, .3), (.03, .02, .3), (.13, .05, .0), (.13, -.03, .0)),
        ((-.03, .02, .3), (.03, .02, .3), (.03, -.02, .3), (-.03, -.02, .3)), ((-.13, -.03, .0), (.13, -.03, .0), (.13, .05, .0), (-.13, .05, .0)))])


def box(parts, w, u, n, floor, tone, count, r, wide=.52, deep=.36, high=.3):
    """Open plastic crates stacked into each other, none quite square to the one below."""
    skin, t = ('plastic', tone, .35), .012
    for k in range(count):
        a = r.uniform(-.05, .05)
        c, s = math.cos(a), math.sin(a)
        mid = w.point(u+wide/2, n+deep/2, 0)
        turned = Wall((mid[0]-w.u[0]*c*wide/2+w.n[0]*s*wide/2, mid[1]-w.u[1]*c*wide/2+w.n[1]*s*wide/2),
                      (mid[0]+w.u[0]*c*wide/2-w.n[0]*s*wide/2, mid[1]+w.u[1]*c*wide/2-w.n[1]*s*wide/2))
        z = floor+.09*k
        parts.box(skin, turned, (0, wide), (-deep/2, deep/2), (z, z+t))
        for x in ((0, t), (wide-t, wide)):
            parts.box(skin, turned, x, (-deep/2, deep/2), (z+t, z+high))
        for m in ((-deep/2, -deep/2+t), (deep/2-t, deep/2)):
            parts.box(skin, turned, (t, wide-t), m, (z+t, z+high))
        for m in ((-deep/2-.012, -deep/2), (deep/2, deep/2+.012)):
            parts.box(skin, turned, (-.012, wide+.012), m, (z+high-.03, z+high))
