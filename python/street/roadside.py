# SPDX-License-Identifier: GPL-3.0-or-later
"""Gardens, fences, parking and lots without a house."""
from functools import partial
import math

from . import chance
from .belongings import planter
from .car import MODELS, car
from .foot import within
from .parts import Wall
from .planting import PASSAGE, front_bed, garden_beds, hedge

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


def front_uses(front, house, entrance, car):
    """Split the frontage into path, garden and, with a ``car``, parking: (kind, start, end, depth)."""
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
    for i in range(n if car else 0):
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


def has_parking(front, house):
    """Whether the house leaves room for a car at the road."""
    inward, step = (-front.n[0], -front.n[1]), .25
    free = [_reach(house, front.point((k+.5)*step, 0, 0)[:2], inward) > 4.6 for k in range(int(front.length/step))]
    return any(all(free[i:i+10]) for i in range(len(free)-9))


def garden(parts, props, place, house, entrance, style, year, district, uses, foot):
    """Ground, fences and plants of one lot, around the house and what was built at its ``foot``."""
    ring, built, r = place.points, foot.built, chance(place.key, 'garden')
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    front = walls[place.front]
    # Old gardens have grown, new ones hold a few young plants.
    lush = district.green+(.3 if year < 1988 else .1 if year < 2001 else -.1)+r.uniform(-.3, .3)
    # Who does not want to weed spreads gravel over all of it, others only where they walk.
    bare = year >= 2001 and lush < .3
    parts.polygon(('soil', 'gravel' if bare else 'earth'), ring, GROUND)
    if not bare:
        _passages(parts, walls, place.roads, house)

    def spare(w):
        """Room between the road and the house."""
        return min(_reach(house, w.point(w.length*k/8, 0, 0)[:2], (-w.n[0], -w.n[1])) for k in range(1, 8))
    tight = {i for i in place.roads if spare(walls[i]) < 1.}
    opened = year >= 2001 and r.random() < district.open
    hedged = year < 2001 and lush > .55 and r.random() < .45
    for kind, a, b, deep in uses:
        if kind == 'parking':
            _parking(parts, props, front, a, b, deep, style, r)
        elif kind == 'path':
            if deep > 1.2:
                parts.box(('tiles', '#9c9485') if style.year >= 2001 else ('concrete', '#9d9b93', style.worn), front, (a+.05, b-.05),
                          (-min(deep, 6.)+1., -.02), (0, GROUND+.03))
            if place.front not in tight:
                _gate(parts, front, a, b, style, r, opened)
        elif place.front in tight:
            _strip(parts, props, front, a, b, lush, r)
        else:
            if opened:
                _open_front(parts, props, front, a, b, deep, r)
            elif hedged:
                _blocks(parts, front, a, b, -.075, 1, style)
                hedge(props, front, a, b, GROUND, r)
            else:
                _fence(parts, front, a, b, style, r, -.075)
            front_bed(props, front, a, b, deep, lush, GROUND, r)
    for i in place.roads:
        if i == place.front:
            continue
        if i in tight:
            _strip(parts, props, walls[i], 0, walls[i].length, lush, r)
        elif hedged:
            _blocks(parts, walls[i], 0, walls[i].length, -.075, 1, style)
            hedge(props, walls[i], 0, walls[i].length, GROUND, r)
        else:
            _fence(parts, walls[i], 0, walls[i].length, style, r, -.075)
            front_bed(props, walls[i], .5, walls[i].length-.5, min(spare(walls[i]), 3.), lush-.2, GROUND, r)
    for i in place.fenced:
        w = walls[i]
        if style.fence == 'high':
            if chance(place.key, f'planks {i}').random() < .3:
                _planks(parts, w, style)
            else:
                _blocks(parts, w, 0, w.length, -.075, 6, style, True)
        else:
            _blocks(parts, w, 0, w.length, -.075, 2, style)
            _mesh(parts, w, 0, w.length, -.075, GROUND+.4, .6, '#5b5048' if style.year < 2001 else '#a19a90')

    def free(p, off):
        return all(foot.inside((p[0]+off*x, p[1]+off*y)) and not any(within(b, (p[0]+off*x, p[1]+off*y)) for b in built)
                   for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    if r.random() < .4:
        _shed(parts, ring, walls, (house, *built), place, entrance, r)
    garden_beds(props, place.key, walls, place.roads, free, partial(_depth, house, ring), .1+.9*max(lush, 0.),
                .9 if year < 1988 else .75 if year < 2001 else .6, GROUND)
    for k in range(int(front.length*(2+6*style.worn))):
        props.append(('weed', *front.point(r.uniform(0, front.length), r.uniform(-.02, .05), GROUND*.9), r.uniform(.5, 1.3), r.uniform(0, 6.3)))
    for w in walls:
        for k in range(int(w.length*7*style.worn)):
            props.append(('weed', *w.point(r.uniform(0, w.length), -r.uniform(.12, 1.1), GROUND), r.uniform(.6, 1.7), r.uniform(0, 6.3)))
    props[:] = [p for p in props if not any(within(b, p[1:3]) for b in built)]


def _depth(house, ring, w, u):
    """How far it is from a place on a boundary to the house, or to the other side."""
    p, inward = w.point(u, -.01, 0)[:2], (-w.n[0], -w.n[1])
    return min(_reach(house, p, inward), _reach(ring, p, inward))


def _passages(parts, walls, roads, house):
    """Gravel on the narrow ways between the house and its boundaries."""
    for i, w in enumerate(walls):
        if i in roads:
            continue
        n = max(1, round(w.length/.5))
        deep = [_reach(house, w.point(w.length*(k+.5)/n, -.01, 0)[:2], (-w.n[0], -w.n[1])) for k in range(n)]
        k = 0
        while k < n:
            j = k
            while j < n and deep[j] < PASSAGE:
                j += 1
            if j > k:
                parts.box(('soil', 'gravel'), w, (w.length*k/n, w.length*j/n), (-max(deep[k:j]), -.02), (GROUND-.02, GROUND+.012+.002*i))
            k = j+1


def _strip(parts, props, w, a, b, lush, r):
    """No room for a fence: a strip of concrete with flower pots."""
    parts.box(('concrete', '#9d9b93', .4), w, (a, b), (-.28, 0.), (0, GROUND+.01))
    u = a+r.uniform(.2, 1.)
    while u < b-.2:
        if r.random() < lush:
            props.append((r.choice(('pot', 'pot', 'flower pot', 'tall pot')), *w.point(u, -.16, GROUND+.01), r.uniform(.7, 1.15), r.uniform(0, 6.3)))
        u += r.choice((.3, .36, .42, .9, 1.6))


def _open_front(parts, props, w, a, b, deep, r):
    """New houses often leave the front open: a kerb of stones, a slender tree, a few posts."""
    if deep > 1.6 and r.random() < .35:
        # A low bed edged with bricks.
        bricks = 'facing', r.choice(BRICKS), 'brick', .3
        for n in ((-.14, -.03), (-1.05, -.94)):
            parts.box(bricks, w, (a, b), n, (0, GROUND+.24))
        for u in ((a, a+.11), (b-.11, b)):
            parts.box(bricks, w, u, (-.94, -.14), (0, GROUND+.24))
        parts.box(('soil', 'earth'), w, (a+.11, b-.11), (-.94, -.14), (GROUND, GROUND+.19))
    else:
        parts.box(('concrete', '#a7a39a', .2), w, (a, b), (-.14, -.02), (0, GROUND+.05))
        if r.random() < .3:
            # Planters in a row at the road.
            inner = Wall(w.point(b, -.15, 0)[:2], w.point(a, -.15, 0)[:2])
            for k in range(min(r.randint(1, 4), int((b-a-.2)/.74))):
                planter(parts, props, inner, .1+.74*k, GROUND, r)
    if b-a > 1.4 and r.random() < .35:
        wood, u = ('door', r.choice(('#5a3a28', '#6e4a30', '#4a3a30'))), a+.25
        for k in range(r.randint(4, 7)):
            if u > b-.25:
                break
            parts.box(wood, w, (u, u+.09), (-.42, -.33), (0, 1.25+.25*(k % 3)))
            u += .2
    if b-a > .8 and deep > 1.2:
        props.append(('slender', *w.point(r.uniform(a+.4, b-.4), -min(.9, deep/2), GROUND), r.uniform(.7, 1.05), r.uniform(0, 6.3)))


def _shed(parts, ring, walls, built, place, entrance, r):
    """A steel box for tools against a boundary, where neither house nor car is near."""
    wide, deep, high = r.choice(((1.3, .75, 1.6), (1.7, .9, 1.9), (.95, .6, 1.3)))
    door = entrance[0].point(entrance[1], 0, 0)[:2]
    for i in r.sample(range(len(walls)), len(walls)):
        w = walls[i]
        if i in place.roads or w.length < wide+1.:
            continue
        for u in r.sample([.4+k*.45 for k in range(int((w.length-wide-.8)/.45)+1)], int((w.length-wide-.8)/.45)+1):
            spots = [w.point(x, -y, 0)[:2] for x in (u, u+wide/2, u+wide) for y in (.22, .22+deep/2, .22+deep)]
            back = w.n[0]*-1, w.n[1]*-1
            near_road = any(_reach(ring, p, walls[k].n) < 5.6 and k == place.front for p in spots for k in place.roads)
            if near_road or math.dist(spots[4], door) < 2.6 or not all(within(ring, p) and not any(within(b, p) for b in built) for p in spots) \
                    or any(_reach(b, p, back) < .5 for b in built for p in spots[2::3]):
                continue
            color = 'metal', r.choice(('#b9b3a2', '#8a8576', '#6f665a', '#9aa39c'))
            parts.box(color, w, (u, u+wide), (-.22-deep, -.22), (GROUND+.1, GROUND+high))
            parts.box(('metal', '#5b5650'), w, (u-.03, u+wide+.03), (-.27-deep, -.19), (GROUND+high, GROUND+high+.05))
            for x in (u+.03, u+wide/2):
                parts.box(color, w, (x, x+wide/2-.05), (-.24-deep, -.22-deep), (GROUND+.16, GROUND+high-.06))
            for x in (u+.1, u+wide-.3):
                parts.box(('concrete', '#8d8b85', .5), w, (x, x+.2), (-.2-deep, -.25), (GROUND-.02, GROUND+.1))
            return


STALL = 2.5, 5.
BRICKS = '#a9744f', '#8d6a55', '#b89a78', '#8f8a82'


def open_ground(parts, props, place, kind, district):
    """A lot without a house: rented parking, or bare ground behind a rope."""
    ring, r = tuple(place.points), chance(place.key, 'open ground')
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    front = walls[place.front]
    for i in place.fenced:
        parts.box(('block', '#9c988f', .6), walls[i], (0, walls[i].length), (-.125, -.025), (-.05, GROUND+.35))
        _mesh(parts, walls[i], 0, walls[i].length, -.075, GROUND+.35, .8, '#8f918d')
    if kind == 'parking':
        stalls = _stalls(ring, walls, place)
        paved = r.random() < .6
        parts.polygon(('asphalt', '') if paved else ('soil', 'gravel'), ring, GROUND)
        for w, u, n in stalls:
            for x in (u, u+STALL[0]):
                if paved:
                    parts.box(('paintline', ''), w, (x-.05, x+.05), (-n-STALL[1], -n), (GROUND+.002, GROUND+.006))
                else:
                    parts.tube(('plastic', '#b8a13c'), [w.point(x, -n-STALL[1], GROUND+.01), w.point(x, -n, GROUND+.01)], .008, 4)
            # Cars are backed in: away from the road, or towards the boundary.
            at_road = w is front
            stop = -n-STALL[1]+.8 if at_road else -n-.95
            for x in (u+.45, u+1.5):
                parts.box(('concrete', '#b1aea6', .4), w, (x, x+.55), (stop, stop+.15), (GROUND, GROUND+.1))
            if r.random() < .6:
                size = r.choice([m[0] for m in MODELS.values() if m[0] < STALL[1]-.1])
                x, y, _ = w.point(u+STALL[0]/2, -n-(.4 if at_road else .45+size), 0)
                car(parts, x, y, math.atan2(w.n[1], w.n[0])+(0 if at_road else math.pi), GROUND+.01, r, size)
        for w in walls:
            for k in range(int(w.length*2)):
                props.append(('weed', *w.point(r.uniform(0, w.length), -r.uniform(.02, .3), GROUND), r.uniform(.6, 1.6), r.uniform(0, 6.3)))
        if stalls and stalls[0][0] is front:
            return [('parking', .3, front.length-.3, STALL[1])]
        return [('parking', *_entry(front, stalls), STALL[1])]
    parts.polygon(('soil', 'earth'), ring, GROUND)
    x = [p[0] for p in ring]
    y = [p[1] for p in ring]
    for k in range(int(place.size*(3+6*district.green))):
        p = r.uniform(min(x), max(x)), r.uniform(min(y), max(y))
        if within(ring, p):
            props.append(('weed', *p, GROUND, r.uniform(1., 3.2), r.uniform(0, 6.3)))
    for w in (walls[i] for i in place.roads):
        posts = max(1, round(w.length/2.2))
        spots = [.1+(w.length-.2)*k/posts for k in range(posts+1)]
        for u in spots:
            parts.box(('door', '#9a7a55'), w, (u-.022, u+.022), (-.2, -.156), (0, 1.))
        for z in (.45, .88):
            line = [w.point(u+(v-u)*t, -.18, z-.09*4*t*(1-t)) for u, v in zip(spots, spots[1:]) for t in (0, .25, .5, .75)]
            parts.tube(('plastic', '#c2a02c'), line+[w.point(spots[-1], -.18, z)], .006, 4)
    return []


def _stalls(ring, walls, place):
    """The larger number of places: side by side at the road, or along a boundary with a lane."""
    def row(w, lane):
        found, u = [], .3
        while u+STALL[0] < w.length-.2:
            spots = [w.point(u+x, -y, 0)[:2] for x in (.05, STALL[0]-.05) for y in (.1, STALL[1]+lane)]
            if all(within(ring, p) for p in spots):
                found.append((w, u, .1))
                u += STALL[0]
            else:
                u += .25
        return found
    front = walls[place.front]
    beside = [row(w, 4.) for i, w in enumerate(walls) if i not in place.roads and abs(w.n[0]*front.n[0]+w.n[1]*front.n[1]) < .5]
    # At the road the cars stand with their backs to the ground behind them.
    first = [(front, u, n) for _, u, n in row(front, .1)]
    return max([first, *beside], key=len)


def _entry(front, stalls):
    """The lane between the road and places that lie along a boundary."""
    along = [(p[0]-front.a[0])*front.u[0]+(p[1]-front.a[1])*front.u[1] for w, u, n in stalls
             for p in (w.point(u, -n, 0), w.point(u, -n-STALL[1], 0))]
    if not along:
        return .3, min(front.length-.3, 4.3)
    a, b = max(min(along), .3), min(max(along), front.length-.3)
    return (b, front.length-.3) if front.length-b > a else (.3, a)


def _parking(parts, props, front, a, b, deep, style, r):
    top = GROUND-.01
    slab = 'concrete', '#918f88', style.worn
    gap, half = .05, (b-a)/2
    rows = max(2, round(deep/2.4))
    for i in range(2):
        for k in range(rows):
            parts.box(slab, front, (a+half*i+gap, a+half*(i+1)-gap), (-deep*(k+1)/rows+gap, -deep*k/rows-gap if k else -.0), (-.05, top+.02))
    _park(parts, front, a, b, deep, r)
    # Drain lids and a water meter in the slab.
    parts.tube(('metal', '#6d6e6c'), [front.point(a+.35, -.5, top+.02), front.point(a+.35, -.5, top+.026)], .09, 16)
    parts.box(('plastic', '#51687a'), front, (b-.7, b-.46), (-.9, -.74), (top+.02, top+.026))
    lid = 'plastic', r.choice(('#9a9a94', '#7f8583'))
    for k in range(r.randint(1, 3)):
        x, y, _ = front.point(a+.22, -1.3-.95*k, 0)
        if .95*k+1.5 < deep:
            parts.tube(lid, [(x, y, top+.02), (x, y, top+.025)], r.choice((.09, .12)), 18)
    if style.year >= 1996 and r.random() < .4:
        # A slot that takes the rain off the slab.
        parts.box(('metal', '#8b8e8c'), front, (a+.06, b-.06), (-.2, -.09), (top+.015, top+.024))
        for k in range(int((b-a-.2)/.05)):
            parts.box(('rubber', '#141414'), front, (a+.1+.05*k, a+.115+.05*k), (-.185, -.105), (top+.024, top+.0245))
    if 1981 <= style.year < 2011 and r.random() < .3:
        _folding_gate(parts, front, a, b)
    if style.shutter == 'roll' and style.year < 2011 and b-a > 2.4 and deep > 4.6 and r.random() < .4:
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
    metal = 'metal', style.sash, style.worn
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


def _gate(parts, front, a, b, style, r, opened):
    """Gate pillar with name plate, intercom and letter box."""
    u = a-.35 if a > .6 else b+.1
    if opened or style.year >= 2001:
        parts.box(('metal', '#393432'), front, (u, u+.12), (-.3, -.18), (GROUND, 1.45))
        parts.box(('metal', '#2e2b2a'), front, (u-.12, u+.2), (-.34, -.12), (1.02, 1.2))
        parts.box(('plastic', '#d5d2ca'), front, (u+.02, u+.1), (-.18, -.17), (1.28, 1.4))
        return
    parts.box(('block', style.block, style.worn), front, (u-.05, u+.35), (-.32, -.02), (0, 1.35))
    parts.box(('stone', '#4c4a48'), front, (u+.04, u+.26), (-.02, -.008), (1.08, 1.18))
    parts.box(('plastic', '#c9c4b7'), front, (u+.1, u+.2), (-.02, 0.), (.88, 1.0))
    parts.box(('metal', '#8d3a30' if r.random() < .15 else '#8c8a85'), front, (u-.02, u+.32), (-.02, .01), (.6, .74))
    metal = 'metal', '#3a302a' if style.year >= 1988 else '#77756f'
    for k in range(int((b-a)/.1)):
        parts.box(metal, front, (a+.05+.1*k, a+.07+.1*k), (-.2, -.18), (GROUND+.08, 1.05))
    for z in (GROUND+.1, 1.):
        parts.box(metal, front, (a, b), (-.21, -.17), (z, z+.035))


def _blocks(parts, w, a, b, n, courses, style, pierced=False):
    """Concrete block wall, 390 x 190 x 100 mm with 10 mm joints."""
    material = 'block', style.block, style.worn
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


def _planks(parts, w, style):
    """Planks of concrete between posts, at times with stays on the side of the lot."""
    material = 'concrete', '#a19d93', style.worn
    count = max(1, round(w.length/1.82))
    for k in range(count+1):
        u = .06+(w.length-.12)*k/count
        parts.box(material, w, (u-.055, u+.055), (-.14, -.03), (-.05, 1.62))
        if k % 2 and count > 2:
            for q in (-.03, .03):
                parts.face(material, *(w.point(u+q, n, z) for n, z in ((-.14, 1.05), (-.14, .85), (-.52, GROUND), (-.62, GROUND))[::1 if q > 0 else -1]))
            parts.face(material, *(w.point(u+q, n, z) for q, n, z in ((-.03, -.14, 1.05), (.03, -.14, 1.05), (.03, -.62, GROUND), (-.03, -.62, GROUND))))
    for k in range(5):
        parts.box(material, w, (.02, w.length-.02), (-.105, -.06), (-.05+.315*k, .26+.315*k))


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
    if style.fence == 'plaster':
        # A rendered wall as tall as a person, in the colour of the house.
        tone = style.walls[1] if style.walls[0] != 'ribs' else '#cfc9bd'
        parts.box(('mortar', tone, style.worn), w, (a, b), (n-.075, n+.075), (-.05, 1.6))
        parts.box(('concrete', '#8d8a83', .3), w, (a, b), (n-.1, n+.1), (1.6, 1.66))
        return
    if style.fence == 'high':
        _blocks(parts, w, a, b, n, 6, style, True)
        return
    courses = {'mesh': 3, 'slats': 2, 'rail': 3}[style.fence]
    _blocks(parts, w, a, b, n, courses, style)
    z = GROUND-.05+.2*courses
    if style.fence == 'mesh':
        _mesh(parts, w, a, b, n, z, .6, '#1f1c1b' if style.year < 2001 else '#8f8a82')
    elif style.fence == 'slats':
        metal = 'metal', style.sash, style.worn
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
