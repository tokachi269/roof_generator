# SPDX-License-Identifier: GPL-3.0-or-later
"""Front garden, fences, road, gutters, poles and wires."""
import math

from . import chance
from .car import MODELS, car
from .parts import Parts, Wall

GROUND = .12


def _reach(outline, p, d):
    """Distance from p along d to an outline, or a large number."""
    best = 99.
    for a, b in zip(outline, outline[1:]+outline[:1]):
        e = b[0]-a[0], b[1]-a[1]
        turn = d[0]*e[1]-d[1]*e[0]
        if abs(turn) < 1e-9:
            continue
        t = ((a[0]-p[0])*e[1]-(a[1]-p[1])*e[0])/turn
        s = ((a[0]-p[0])*d[1]-(a[1]-p[1])*d[0])/turn
        if t > 1e-6 and -1e-9 <= s <= 1+1e-9:
            best = min(best, t)
    return best


def front_uses(front, house, entrance):
    """Split the frontage into parking, path and garden: (kind, start, end, depth)."""
    inward = -front.n[0], -front.n[1]
    step, n = .25, int(front.length/.25)
    depth = [_reach(house, front.point((k+.5)*step, 0, 0)[:2], inward) for k in range(n)]
    door = entrance[0].point(entrance[1], 0, 0)
    path = (door[0]-front.a[0])*front.u[0]+(door[1]-front.a[1])*front.u[1]
    if entrance[0].n[0]*front.n[0]+entrance[0].n[1]*front.n[1] < .5:
        # A door in a side wall is reached beside the house.
        path += .5*(1 if (entrance[0].n[0]*front.u[0]+entrance[0].n[1]*front.u[1]) > 0 else -1)
    path = min(max(path, .9), front.length-.9)
    best = None
    for i in range(n):
        for j in range(i+10, min(n, i+22)+1):
            low = min(depth[i:j])
            if low < 4.4:
                break
            a, b = i*step, j*step
            covers = a < path+.6 and b > path-.6
            value = min(b-a, 5.2)-(.9 if covers else 0)+(.4 if i == 0 or j == n else 0)
            if best is None or value > best[0]:
                best = value, a, b, min(low, 5.4)
    uses = []
    if best:
        uses.append(('parking', *best[1:]))
    if not best or not best[1]-.2 < path < best[2]+.2:
        uses.append(('path', path-.65, path+.65, depth[min(n-1, int(path/step))]))
    uses.sort(key=lambda u: u[1])
    result, at = [], 0.
    for u in uses:
        if u[1]-at > .25:
            result.append(('garden', at, u[1], min(depth[int((at+u[1])/2/step)], 6.)))
        result.append((u[0], max(u[1], at), u[2], u[3]))
        at = max(at, u[2])
    if front.length-at > .25:
        result.append(('garden', at, front.length, min(depth[min(n-1, int((at+front.length)/2/step))], 6.)))
    return result


def garden(parts, props, ring, front, house, entrance, style, seed, shared):
    """Ground, fences and plants of one lot. ``shared``: edges this lot fences."""
    r = chance(seed, 'garden')
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    grime = round(style.grime, 2)
    parts.polygon(('soil', 'gravel' if style.grime < .5 else 'earth'), ring, GROUND)
    uses = front_uses(front, house, entrance)
    for kind, a, b, deep in uses:
        if kind == 'parking':
            _parking(parts, props, front, a, b, deep, style, r)
        elif kind == 'path':
            parts.box(('tiles', '#9c9485') if style.grime < .35 else ('concrete', '#9d9b93', grime), front, (a+.05, b-.05), (-min(deep, 6.)+1., -.02), (0, GROUND+.03))
            _gate(parts, front, a, b, style, r)
        else:
            _fence(parts, front, a, b, style, r, -.075)
            _planting(props, front, a, b, deep, style, r)
    for i in shared:
        w = walls[i]
        if style.fence == 'high':
            _blocks(parts, w, 0, w.length, -.075, 6, style, True)
        else:
            _blocks(parts, w, 0, w.length, -.075, 2, style)
            _mesh(parts, w, 0, w.length, -.075, GROUND+.4, .6, '#5b5048' if style.grime > .25 else '#a19a90')
    if r.random() < .5:
        # Along the wall beside the porch, if there is room.
        w, u = entrance
        spots = [s for s in (u-1.35-1.45, u+1.35+.35) if .3 < s < w.length-1.5]
        if spots:
            x, y, z = w.point(r.choice(spots), .32, GROUND)
            bicycle(parts, x, y, z, math.atan2(w.u[1], w.u[0])+r.uniform(-.06, .06), r)
    for k in range(int(front.length*(2+6*style.grime))):
        props.append(('weed', *front.point(r.uniform(0, front.length), r.uniform(-.02, .05), GROUND*.9), r.uniform(.5, 1.3), r.uniform(0, 6.3)))
    for w in walls:
        for k in range(int(w.length*7*style.grime)):
            props.append(('weed', *w.point(r.uniform(0, w.length), -r.uniform(.12, 1.1), GROUND), r.uniform(.6, 1.7), r.uniform(0, 6.3)))
    return uses


def _parking(parts, props, front, a, b, deep, style, r):
    top = GROUND-.01
    slab = 'concrete', '#918f88', round(style.grime, 2)
    gap, half = .05, (b-a)/2
    rows = max(2, round(deep/2.4))
    for i in range(2):
        for k in range(rows):
            parts.box(slab, front, (a+half*i+gap, a+half*(i+1)-gap), (-deep*(k+1)/rows+gap, -deep*k/rows-gap if k else -.0), (-.05, top+.02))
    _park(parts, front, a, b, deep, r)
    # Drain lids and a water meter in the slab.
    parts.tube(('metal', '#6d6e6c'), [front.point(a+.35, -.5, top+.02), front.point(a+.35, -.5, top+.026)], .09, 16)
    parts.box(('plastic', '#51687a'), front, (b-.7, b-.46), (-.9, -.74), (top+.02, top+.026))
    if .15 < style.grime < .7 and r.random() < .3:
        _folding_gate(parts, front, a, b)
    if style.shutter == 'roll' and style.grime > .1 and b-a > 2.4 and deep > 4.6 and r.random() < .4:
        _carport(parts, front, a, b, deep, style)


def _folding_gate(parts, front, a, b):
    """Folding aluminium gate across the parking place."""
    metal, count = ('metal', '#2b2725'), round((b-a)/.2)
    step = (b-a)/count
    for k in range(count+1):
        u = a+step*k
        parts.box(metal, front, (u-.012, u+.012), (-.16, -.13), (.18, 1.2 if k % 2 else 1.12))
        if k < count:
            for z in (.25, .6, .95-.12):
                for s in (0, 1):
                    parts.tube(metal, [front.point(u+step*s, -.12, z), front.point(u+step*(1-s), -.12, z+.32)], .008, 5, False)
        if k % 4 == 0:
            parts.tube(('rubber', '#1b1b1c'), [front.point(u-.012, -.145, .155), front.point(u+.012, -.145, .155)], .035, 10)


def bicycle(parts, x, y, z, heading, r):
    c, s = math.cos(heading), math.sin(heading)
    def at(u, h, v=0.):
        return x+c*u-s*v, y+s*u+c*v, z+h
    frame = 'metal', r.choice(('#8f9396', '#2b3c55', '#7a2f2a', '#d0cfc8', '#23382f'))
    for u in (0., 1.08):
        ring = [at(u+.33*math.cos(t), .335+.33*math.sin(t)) for t in (math.pi*k/14 for k in range(29))]
        parts.tube(('rubber', '#1b1b1c'), ring, .017, 6, False)
        for k in range(9):
            t = 2*math.pi*k/9
            parts.tube(('metal', '#a8aaab'), [at(u, .335), at(u+.32*math.cos(t), .335+.32*math.sin(t))], .0015, 3, False)
        cover = [at(u+.37*math.cos(t), .335+.37*math.sin(t)) for t in (.35+math.pi*k/12 for k in range(10))]
        parts.tube(('metal', '#9a9c9d'), cover, .014, 5)
    for line, size in (([at(1.08, .335), at(.98, .62), at(.9, .95)], .014), ([at(.95, .72), at(.6, .36), at(.42, .32)], .018), ([at(.42, .3), at(.3, .8)], .015),
                       ([at(0, .335), at(.42, .3)], .01), ([at(0, .335), at(.33, .66)], .009), ([at(.9, .95), at(.84, 1.02), at(.72, 1.02, .24)], .011),
                       ([at(.84, 1.02), at(.72, 1.02, -.24)], .011), ([at(-.3, .72), at(.3, .72)], .012)):
        parts.tube(frame, line, size, 7)
    parts.tube(('rubber', '#1b1b1c'), [at(.14, .83), at(.3, .85), at(.4, .84)], [.085, .06, .03], 8)
    front = Wall(at(1.36, 0, -.18)[:2], at(1.36, 0, .18)[:2])
    parts.box(('metal', '#6b6d6e'), front, (0, .36), (-.28, 0.), (z+.72, z+.95))


def mirror(parts, x, y, heading):
    """Convex traffic mirror on an orange pole."""
    orange, c, s = ('plastic', '#d4622a'), math.cos(heading), math.sin(heading)
    parts.tube(orange, [(x, y, 0), (x, y, 3.05)], .038, 12)
    z = 2.75
    parts.tube(orange, [(x+c*d, y+s*d, z) for d in (.02, .1, .16)], [.2, .34, .36], 28)
    parts.tube(('mirror', ''), [(x+c*d, y+s*d, z) for d in (.161, .175, .185, .19)], [.32, .24, .13, .03], 28)


def _park(parts, front, a, b, deep, r):
    """A car that fits the place, mostly backed in."""
    if b-a < 2.4 or r.random() > .62:
        return
    size = max(m[0] for m in MODELS.values() if m[0] < deep+.1) if deep > 3.4 else 0
    if not size:
        return
    turn = math.atan2(front.n[1], front.n[0])
    if r.random() < .75:
        x, y, _ = front.point((a+b)/2+r.uniform(-.15, .15), -r.uniform(.2, .45), 0)
    else:
        x, y, _ = front.point((a+b)/2, -.35-size, 0)
        turn += math.pi
    car(parts, x, y, turn+r.uniform(-.02, .02), GROUND+.01, r, size)


def _carport(parts, front, a, b, deep, style):
    metal = 'metal', style.sash
    width = min(b-a, 2.9)
    for n in (-.7, -deep+.9):
        parts.box(metal, front, (a+.1, a+.2), (n-.06, n+.06), (GROUND, 2.35))
        arc = [(a+.12+width*t, 2.3+.42*math.sin(1.9*t+.05)) for t in (k/8 for k in range(9))]
        parts.tube(metal, [front.point(u, n, z) for u, z in arc], .035, 6)
    arc = [(a+.08+(width+.05)*t, 2.35+.42*math.sin(1.9*t+.05)) for t in (k/10 for k in range(11))]
    for (u, z), (v, y) in zip(arc, arc[1:]):
        parts.face(('sheet', '#6f5b4e'), front.point(u, -.2, z), front.point(v, -.2, y), front.point(v, -deep+.3, y), front.point(u, -deep+.3, z))
    for k in range(8):
        n = -.2-(deep-.5)*k/7
        parts.tube(metal, [front.point(u, n, z+.01) for u, z in arc], .012, 4)
    for u, z in (arc[0], arc[-1]):
        parts.tube(metal, [front.point(u, -.2, z), front.point(u, -deep+.3, z)], .03, 6)


def _gate(parts, front, a, b, style, r):
    """Gate pillar with name plate, intercom and letter box."""
    u = a-.35 if a > .6 else b+.1
    if style.grime < .3:
        parts.box(('metal', '#393432'), front, (u, u+.12), (-.3, -.18), (GROUND, 1.45))
        parts.box(('metal', '#2e2b2a'), front, (u-.12, u+.2), (-.34, -.12), (1.02, 1.2))
        parts.box(('plastic', '#d5d2ca'), front, (u+.02, u+.1), (-.18, -.17), (1.28, 1.4))
        return
    parts.box(('block', style.block, round(style.grime, 2)), front, (u-.05, u+.35), (-.32, -.02), (0, 1.35))
    parts.box(('stone', '#4c4a48'), front, (u+.04, u+.26), (-.02, -.008), (1.08, 1.18))
    parts.box(('plastic', '#c9c4b7'), front, (u+.1, u+.2), (-.02, 0.), (.88, 1.0))
    parts.box(('metal', '#8d3a30' if r.random() < .4 else '#8c8a85'), front, (u-.02, u+.32), (-.02, .01), (.6, .74))
    metal = 'metal', '#3a302a' if style.grime < .5 else '#77756f'
    for k in range(int((b-a)/.1)):
        parts.box(metal, front, (a+.05+.1*k, a+.07+.1*k), (-.2, -.18), (GROUND+.08, 1.05))
    for z in (GROUND+.1, 1.):
        parts.box(metal, front, (a, b), (-.21, -.17), (z, z+.035))


def _blocks(parts, w, a, b, n, courses, style, pierced=False):
    """Concrete block wall, 390 x 190 x 100 mm with 10 mm joints."""
    material = 'block', style.block, round(style.grime, 2)
    top = GROUND-.05+.2*courses
    if not pierced:
        parts.box(material, w, (a, b), (n-.05, n+.05), (-.05, top))
        return
    # Every fourth block of the second course from the top is an ornamental one.
    holes, z = [], top-.4
    count = int((b-a)/.4)
    for k in range(2, count-1, 4):
        holes.append(((a+.4*k+.005, a+.4*k+.395), (z+.005, z+.195)))
    for m, turn in ((n+.05, 1), (n-.05, -1)):
        side = Wall(w.point(0, m, 0)[:2], w.point(w.length, m, 0)[:2])
        if turn < 0:
            side = Wall(side.b, side.a)
        here = holes if turn > 0 else [((w.length-q, w.length-p), h) for (p, q), h in holes]
        parts.wall(material, side, (-.05, top), here, .05, (a, b) if turn > 0 else (w.length-b, w.length-a))
    for (p, q), (y, t) in holes:
        middle, r = (p+q)/2, .085
        for c in (p, middle, q):
            ring = [(c+r*math.cos(e), (y+t)/2+r*math.sin(e)) for e in (math.pi*k/10 for k in range(21))]
            ring = [(min(max(u, p), q), v) for u, v in ring]
            parts.tube(material, [w.point(u, n, v) for u, v in ring], .014, 5, False)
    parts.box(material, w, (a, b), (n-.06, n+.06), (top, top+.06))
    for u in (a, b):
        parts.box(material, w, (u-.002, u+.002), (n-.05, n+.05), (-.05, top))


def _mesh(parts, w, a, b, n, z, height, color):
    metal = 'metal', color
    posts = max(1, round((b-a)/2.))
    for k in range(posts+1):
        u = a+.03+(b-a-.06)*k/posts
        parts.box(metal, w, (u-.02, u+.02), (n-.02, n+.02), (z-.05, z+height+.03))
    for k in range(int((b-a)/.05)):
        u = a+.05*k
        parts.box(metal, w, (u, u+.004), (n+.02, n+.024), (z+.04, z+height))
    for k in range(6):
        y = z+.05+(height-.08)*k/5
        parts.box(metal, w, (a, b), (n+.024, n+.029), (y, y+.005))


def _fence(parts, w, a, b, style, r, n):
    if style.fence == 'high':
        _blocks(parts, w, a, b, n, 6, style, True)
        return
    courses = {'mesh': 3, 'slats': 2, 'rail': 3}[style.fence]
    _blocks(parts, w, a, b, n, courses, style)
    z = GROUND-.05+.2*courses
    if style.fence == 'mesh':
        _mesh(parts, w, a, b, n, z, .6, '#1f1c1b' if style.grime > .25 else '#8f8a82')
    elif style.fence == 'slats':
        metal = 'metal', style.sash
        posts = max(1, round((b-a)/1.))
        for k in range(posts+1):
            u = a+.03+(b-a-.06)*k/posts
            parts.box(metal, w, (u-.025, u+.025), (n-.04, n+.0), (z, z+.8))
        for k in range(8):
            y = z+.06+.092*k
            parts.box(metal, w, (a, b), (n, n+.012), (y, y+.072))
    else:
        metal = 'metal', '#6a5442'
        for y in (z+.08, z+.62):
            parts.box(metal, w, (a, b), (n-.015, n+.015), (y, y+.035))
        for k in range(int((b-a)/.11)+1):
            u = a+.11*k
            parts.box(metal, w, (u, u+.018), (n-.009, n+.009), (z+.04, z+.72))


def _planting(props, front, a, b, deep, style, r):
    if style.grime > .2 and b-a > 1.5 and style.fence != 'high' and r.random() < .4:
        for k in range(int((b-a)/.4)):
            props.append(('hedge', *front.point(a+.2+.4*k, -.45, GROUND), r.uniform(.95, 1.1), r.choice((0, 3.14))))
        return
    count = int((b-a)*(1.1 if style.grime > .25 else .45))
    for k in range(count):
        u, n = r.uniform(a+.3, max(b-.3, a+.31)), -r.uniform(.4, max(.45, min(deep-.4, 1.6)))
        kind = r.choice(('shrub', 'shrub', 'ball', 'loose')) if style.grime > .25 else r.choice(('ball', 'loose'))
        size = r.uniform(.55, 1.15)*(1 if style.grime > .25 else .7)
        props.append((kind, *front.point(u, n, GROUND), size, r.uniform(0, 6.3)))
    if style.grime > .25 and b-a > 2. and deep > 2.2 and r.random() < .6:
        props.append(('tree', *front.point(r.uniform(a+.8, b-.8), -min(deep*.5, 1.6), GROUND), r.uniform(.75, 1.1), r.uniform(0, 6.3)))


def road(length, width, openings, seed):
    """Straight road along x from y = 0 down to -width. Openings: (side, start, end)."""
    parts, r = Parts(), chance(seed, 'road')
    # The crossings at both ends.
    for x in (-7., length):
        parts.face(('asphalt', ''), (x, -200, .0), (x+7, -200, .0), (x+7, 200, .0), (x, 200, .0))
    near, far = Wall((0, 0), (length, 0)), Wall((length, -width), (0, -width))
    parts.face(('asphalt', ''), (0, -width+.4, 0), (length, -width+.4, 0), (length, -width/2, .035), (0, -width/2, .035))
    parts.face(('asphalt', ''), (0, -width/2, .035), (length, -width/2, .035), (length, -.4, 0), (0, -.4, 0))
    # Repaired trenches of water and gas pipes.
    middle = Wall((0, -width/2), (length, -width/2))
    def strip(u0, u1, n0, n1, tone):
        z = lambda n: .035*(1-abs(n)/(width/2-.4))+.004
        cut = sorted({n0, n1, *((0.,) if n0 < 0 < n1 else ())})
        for p, q in zip(cut, cut[1:]):
            parts.face(('asphalt', tone), middle.point(u0, p, z(p)), middle.point(u0, q, z(q)), middle.point(u1, q, z(q)), middle.point(u1, p, z(p)))
    at = 0.
    while at < length:
        end = min(length, at+r.uniform(8, 26))
        if r.random() < .75:
            strip(at, end, .55, 1.25, r.choice(('dark', 'light', 'dark')))
        at = end
    for _ in range(int(length/7)):
        u, side = r.uniform(1, length-3), r.choice((-1, 1))
        n = side*r.uniform(.2, 1.)
        strip(u, u+r.uniform(.8, 2.4), min(n, n+side*(width/2-.45-abs(n))), max(n, n+side*(width/2-.45-abs(n))), r.choice(('dark', 'light', 'new')))
    for _ in range(int(length/16)+1):
        _lid(parts, (r.uniform(2, length-2), -width/2+r.choice((-.75, .1, .6))), .3, r)
        _lid(parts, (r.uniform(2, length-2), -width/2+r.uniform(-1.2, 1.2)), .1, r)
    for x, y, turn in ((-.4, .3, -.8), (length+.4, -width-.3, 2.3)):
        mirror(parts, x, y, turn)
    # L-shaped gutter blocks, 600 mm long, lowered in front of entries.
    for side, wall in enumerate((near, far)):
        cuts = [(a, b) for s, a, b in openings if s == side]
        for k in range(int(length/.6)):
            u, v = .6*k, .6*(k+1)
            low = any(a-.3 < (u+v)/2 < b+.3 for a, b in cuts)
            wobble = r.uniform(-.004, .004)
            tone = r.choice(('#a5a199', '#9d998f', '#aaa69d', '#928e85'))
            stone = 'concrete', tone, .6
            parts.box(stone, wall, (u+.004, v-.004), (.12, .42), (-.05, .008+wobble))
            parts.box(stone, wall, (u+.004, v-.004), (0., .12), (-.05, (.045 if low else .115)+wobble))
        for u in range(9, int(length)-3, 21):
            _grate(parts, wall, u+.6)
    return parts


def _lid(parts, p, radius, r):
    x, y = p
    disc = [(x+radius*math.cos(t), y+radius*math.sin(t)) for t in (math.pi*k/16 for k in range(32))]
    ring = [(x+(radius+.05)*math.cos(t), y+(radius+.05)*math.sin(t)) for t in (math.pi*k/16 for k in range(32))]
    z = .043
    for i in range(32):
        j = (i+1) % 32
        parts.face(('concrete', '#8f8c85', .5), (*ring[i], z-.004), (*ring[j], z-.004), (*disc[j], z), (*disc[i], z))
    parts.face(('iron', ''), *((*q, z) for q in disc))


def _grate(parts, wall, u):
    parts.box(('concrete', '#8a867d', .6), wall, (u, u+.55), (.1, .52), (-.04, .012))
    parts.box(('metal', '#141414'), wall, (u+.05, u+.5), (.14, .48), (-.03, .013))
    for k in range(12):
        parts.box(('metal', '#6e6c68'), wall, (u+.06+.037*k, u+.075+.037*k), (.14, .48), (.0, .018))


def line(length, width, seed):
    """Worn white line along one side."""
    parts = Parts()
    wall = Wall((0, -width+.95), (length, -width+.95))
    for k in range(int(length/2)):
        parts.face(('paintline', ''), *(wall.point(u, n, .0185-abs(n)*.01) for u, n in ((2*k, .06), (2*k+2, .06), (2*k+2, -.06), (2*k, -.06))))
    return parts


def poles(length, width, houses, seed):
    """Concrete poles on one side with their wires; houses are service points."""
    parts, r = Parts(), chance(seed, 'poles')
    y = -.22
    xs, x = [], -20.
    while x < length+40:
        xs.append(x)
        x += r.uniform(24, 30)
    tops = []
    for i, x in enumerate(xs):
        height = 10.2+r.uniform(-.3, .3)
        parts.tube(('concrete', '#a09d95', .35), [(x, y, -.1), (x, y, height)], [.165, .1], 18)
        for z in (2.6, 5.2, 7.6):
            parts.tube(('metal', '#8d8f8e'), [(x, y, z), (x, y, z+.05)], .15-.0065*z+.018, 14)
        if i % 2:
            _guard(parts, x, y)
        # Steps for climbing.
        for k in range(10):
            z, s = 2.2+.45*k, 1 if k % 2 else -1
            parts.tube(('metal', '#77797a'), [(x+s*.1, y, z), (x+s*.27, y, z)], .009, 5)
        arm = Wall((x, y-.9), (x, y+.9))
        for z in (height-.35, height-1.):
            parts.box(('metal', '#8b8d8c'), arm, (0, 1.8), (-.04, .04), (z, z+.075))
        for z, count in ((height-.35, 3), (height-1., 3)):
            for k in range(count):
                q = arm.point(.12+.78*k, 0, z+.075)
                parts.tube(('ceramic', '#d5d3cc'), [q, (q[0], q[1], q[2]+.05), (q[0], q[1], q[2]+.06), (q[0], q[1], q[2]+.15)], [.045, .045, .028, .028], 10)
        if i % 2 == 0:
            for s in (-.42, .42):
                parts.tube(('metal', '#8f9290'), [(x, y+s, height-2.55), (x, y+s, height-2.5), (x, y+s, height-1.75), (x, y+s, height-1.7)], [.2, .23, .23, .15], 18)
            parts.box(('metal', '#7d807f'), arm, (.3, 1.5), (-.05, .05), (height-2.62, height-2.55))
        else:
            parts.box(('metal', '#8e9190'), arm, (.55, .62), (.1, .16), (6., 6.05))
        # Street light.
        z = 5.4
        parts.tube(('metal', '#9a9c9b'), [(x, y, z), (x, y-.5, z+.22), (x, y-.75, z+.25)], .02, 8)
        parts.box(('metal', '#8b8d8d'), Wall((x-.09, y-.75), (x+.09, y-.75)), (0, .18), (-.05, .45), (z+.2, z+.28))
        parts.box(('lamp', '#e8ebf0'), Wall((x-.06, y-.75), (x+.06, y-.75)), (0, .12), (0, .4), (z+.192, z+.2))
        # Junction boxes of the telephone and cable lines.
        parts.box(('plastic', '#3b3d3f'), arm, (.75, .95), (.12, .3), (5.75, 6.25))
        for k in range(r.randint(2, 4)):
            u = r.uniform(-1.6, 1.6)
            parts.tube(('rubber', '#1b1b1c'), [(x+u-.28, y-.1, 6.1+.1*k), (x+u+.28, y-.1, 6.12+.1*k)], .05, 8)
        # Slack cable loops down the pole.
        for k in range(4):
            a = r.uniform(0, 6.3)
            loop = [(x+(.17+.09*math.sin(math.pi*t))*math.cos(a), y+(.17+.09*math.sin(math.pi*t))*math.sin(a), 7.3-1.5*t) for t in (j/8 for j in range(9))]
            parts.tube(('rubber', '#1b1b1c'), loop, .009, 5, False)
        tops.append((x, y, height))
    for (x, y, h), (v, _, k) in zip(tops, tops[1:]):
        for s in (-.78, 0, .78):
            wire(parts, (x, y+s, h-.13), (v, y+s, k-.13), .42, .006)
        for s in (-.78, 0, .78):
            wire(parts, (x, y+s, h-.78), (v, y+s, k-.78), .5, .009)
        for z, s, size in ((6.95, .16, .012), (6.75, -.16, .011), (6.4, -.12, .02), (6.2, -.14, .014), (6.05, .13, .024), (5.8, -.13, .012)):
            wire(parts, (x, y+s, z), (v, y+s*r.choice((1, -1)), z+r.uniform(-.1, .1)), r.uniform(.45, .75), size)
    for p in houses:
        x, _, h = min(tops, key=lambda t: abs(t[0]-p[0]))
        parts.tube(('ceramic', '#d5d3cc'), [(p[0], p[1], p[2]-.05), (p[0], p[1], p[2]+.05)], .022, 8)
        wire(parts, (x, y, 7.), p, .3, .009)
        wire(parts, (x+r.uniform(-1.5, 1.5), y-.1, 6.2), (p[0], p[1], p[2]-.25), .35, .006)
    return parts, xs


def wire(parts, a, b, sag, size):
    points = []
    for k in range(17):
        t = k/16
        points.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t-4*sag*t*(1-t)))
    parts.tube(('rubber', '#151516'), points, size, 5, False)


def _guard(parts, x, y):
    for k in range(9):
        parts.tube(('plastic', '#b98f2a' if k % 2 else '#1d1d1c'), [(x, y, .25+.15*k), (x, y, .4+.15*k)], .172, 16, False)
