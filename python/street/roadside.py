# SPDX-License-Identifier: GPL-3.0-or-later
"""Gardens, fences, parking and lots without a house."""
from dataclasses import replace
from functools import partial
import math

from . import chance
from .belongings import planter
from .car import MODELS, car
from .fences import BROWN, DARK, GROUND, Front, blocks, fence, front_of, gate, infill, lean, leaning, planks
from .garbage import BAYS, has_room, kind_of, station
from .meters import round_lid, water
from .openland import PLOT, vegetables, wasteland
from .parts import Wall, mitred, within
from .planting import PASSAGE, WILD, Beds, front_bed, garden_beds, grown, hedge, in_joint, ivy, on_soil, pots, taste_of

# What neighbours put between their gardens.
NEIGHBOUR = Front('block', .4, '#9c988f', 'mesh', '#5b5048', .6, '', '', False, '')


# One lot in fifteen or so has the garbage of its street before it; not all have the room.
STATION = .12
# Gardens with earth whose owners grow vegetables, if they have a sunny place.
TENDED = .16
# A bay for it and a post of the gate that is a wall of its own.
BAY = max(wide for wide, _ in BAYS.values())+1.3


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


def _open_depth(front, lot, house, step=.25):
    """How deep the lot is open behind each stretch of the front: to the house or the next boundary."""
    inward = -front.n[0], -front.n[1]
    starts = (front.point((k+.5)*step, -.02, 0)[:2] for k in range(int(front.length/step)))
    return [.02+min(_reach(house, p, inward), _reach(lot, p, inward)) for p in starts]


def front_uses(front, lot, house, entrance, car):
    """Split the frontage into path, garden and, with a ``car``, parking: (kind, start, end, depth)."""
    step, depth = .25, _open_depth(front, lot, house)
    n = len(depth)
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
    for kind, a, b, deep in (*uses, ('', front.length, front.length, 0.)):
        if a-at > .25:
            result.append(('garden', at, a, min(depth[min(n-1, int((at+a)/2/step))], 6.)))
        elif kind == 'path':
            # It takes in what is too narrow for a garden.
            a = at
        elif result and result[-1][0] == 'path' and a > at:
            result[-1] = *result[-1][:2], a, result[-1][3]
        if kind:
            result.append((kind, max(a, at), b, deep))
        at = max(at, b)
    return result


def has_parking(front, lot, house):
    """Whether the house leaves room for a car at the road."""
    free = [d > 4.6 for d in _open_depth(front, lot, house)]
    return any(all(free[i:i+10]) for i in range(len(free)-9))


def _ground(parts, material, place):
    """The ground of the lot, and the edge that is seen where the gutter lies lower."""
    ring = place.outline
    parts.polygon(material, ring, GROUND)
    for i in place.roads:
        for k in place.sides[i]:
            w = Wall(ring[k], ring[(k+1) % len(ring)])
            # Just behind the face of what stands on the boundary.
            parts.wall(('concrete', '#a09c92', .5), w.part(0., w.length, -.004), (-.1, GROUND))


def garden(parts, props, place, house, entrance, style, year, district, uses, foot, sun):
    """Ground, fences and plants of one lot, around the house and what was built at its ``foot``."""
    ring, built, of = place.points, foot.built, partial(chance, place.key)
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    front = walls[place.front]
    # Old gardens have grown, new ones hold a few young plants.
    lush = district.green+(.3 if year < 1988 else .1 if year < 2001 else -.1)+of('lush').uniform(-.3, .3)
    # Who does not want to weed spreads gravel over all of it, others only where they walk.
    bare = year >= 2001 and lush < .3
    taste = taste_of(year, of('taste'))
    _ground(parts, ('soil', 'gravel' if bare else 'earth'), place)
    # Nobody goes into some of the gaps between two houses any more.
    wild = not bare and of('gaps').random() < .15+.7*style.worn
    if not bare and not wild:
        _passages(parts, walls, place.roads, house)

    def spare(w):
        """Room between the road and the house."""
        return min(_reach(house, w.point(w.length*k/8, 0, 0)[:2], (-w.n[0], -w.n[1])) for k in range(1, 8))
    tight = {i for i in place.roads if spare(walls[i]) < 1.}
    opened = year >= 2001 and of('opened').random() < district.open
    closed, block = front_of(year, style, of('front')), ('block', style.block, style.worn)
    hedged = year < 2001 and lush > .55 and of('hedged').random() < .45
    # What closes the lot is joined at the corners where both boundaries have something.
    walled = [i in place.roads and i not in tight or i in place.fenced for i in range(len(ring))]
    sides = [[on and (i != place.front or not opened and uses[end][0] == 'garden') for i, on in enumerate(walled)] for end in (0, -1)]
    joined = mitred(ring, *sides)
    leans = _leans(place.key, walls, style.worn)

    def free(p, off):
        return all(foot.inside((p[0]+off*x, p[1]+off*y)) and not any(within(b, (p[0]+off*x, p[1]+off*y)) for b in built)
                   for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
    # Neighbours agreed on this lot for the garbage of the street: beside a corner, or at the end of its
    # front, where a bay may take the place of the fence.
    rows = [(i, .3, walls[i].length-.3, False) for i in place.roads if i != place.front and i not in tight]
    if place.front not in tight:
        rows += [(place.front, a, b, deep > 1.3 and b-a > BAY) for kind, a, b, deep in uses if kind == 'garden']
    rows = sorted((row for row in rows if row[2]-row[1] > 2.4), key=lambda row: not row[3])
    collected = None
    if rows and of('garbage').random() < STATION:
        i, a, b, bay = rows[0]
        outside = has_room(place.roads[i], place.outside.get(i))
        collected = i, a, kind_of(year, bay, outside, of('station'))
        if collected[2] not in BAYS:
            station(parts, walls[i], b-1.8, collected[2], of('bags'), i in place.outside, outside)
    spot = None if place.front in tight else _meter_lid(parts, walls[place.front], uses, free)
    if spot:
        kind, around, *spot = spot
        water(parts, walls[place.front], *spot, of('water meter'))
        if kind == 'garden':
            # Nothing is planted over it.
            built.append(around)
    beds = Beds(props, free, GROUND)
    ways = {}        # the ends of each path along the road, and what its post fills beside it
    for kind, a, b, _ in uses:
        if kind == 'path' and place.front not in tight:
            room = [next((v-u for k, u, v, _ in uses if k == 'garden' and abs((v, u)[side]-(a, b)[side]) < .3), 0.) for side in (0, 1)]
            with parts.moved(leans[place.front]):
                ways[a, b] = gate(parts, front, a, b, replace(closed, gate='') if opened else closed, style.worn, of('gate'), room)
    for n, (kind, a, b, deep) in enumerate(uses):
        # The second garden stays as it is when the first one gets another shrub.
        nth = sum(use[0] == kind for use in uses[:n])
        r = of(f'{kind} {nth}')
        if kind == 'parking':
            _parking(parts, props, front, a, b, deep, style, r)
            _park(parts, front, a, b, deep, of(f'car {nth}'))
            _car_gate(parts, front, a, b, closed.metal, year, of(f'car gate {nth}'))
        elif kind == 'path':
            if deep > 1.2:
                parts.box(('tiles', '#9c9485') if style.year >= 2001 else ('concrete', '#9d9b93', style.worn), front, (a+.05, b-.05),
                          (-min(deep, 6.)+1., -.02), (0, GROUND+.03))
                for u in (a+.03, b-.03):
                    in_joint(props, front.point(u, -.3, 0), front.point(u, -min(deep, 6.)+1., 0), GROUND, 2+7*style.worn, r)
        elif place.front in tight:
            _strip(parts, props, front, a, b, lush, r)
        else:
            first, last = a+sum(t[1] for (_, v), t in ways.items() if abs(v-a) < .3), b-sum(t[0] for (u, _), t in ways.items() if abs(u-b) < .3)
            if collected and collected[:2] == (place.front, a) and collected[2] in BAYS:
                wide, back = BAYS[collected[2]]
                last -= wide
                built.append([front.point(u, n, 0)[:2] for u, n in ((last, 0), (last, -back-.1), (last+wide, -back-.1), (last+wide, 0))])
                station(parts, front, last, collected[2], of('bags'))
            if opened:
                if last-first > .3:
                    _open_front(parts, props, front, first, last, deep, r)
                front_bed(beds, taste, front, a, b, deep, lush+.35, r)
            elif hedged:
                if last-first > .3:
                    with parts.moved(leans[place.front]):
                        blocks(parts, block, joined[place.front], first, last, -.075, 1)
                    hedge(props, taste.hedge, front, first, last, GROUND, r)
            else:
                with parts.moved(leans[place.front]):
                    fence(parts, joined[place.front], first, last, closed, style.worn, -.075, of(f'fence {nth}'))
                if not closed.top and b-a > 1.6 and year < 2001 and r.random() < .3*lush:
                    ivy(props, front, a, b, closed.high, 0., r)
            if hedged:
                front_bed(beds, taste, Wall(front.point(0, -.75, 0)[:2], front.point(front.length, -.75, 0)[:2]), a, b, deep-.75, lush, r)
            elif not opened:
                front_bed(beds, taste, front, a, b, deep, lush, r)
    for i in place.roads:
        r = of(f'side {i}')
        if i == place.front:
            continue
        if i in tight:
            _strip(parts, props, walls[i], 0, walls[i].length, lush, r)
        elif hedged:
            blocks(parts, block, joined[i], 0, walls[i].length, -.075, 1)
            hedge(props, taste.hedge, walls[i], 0, walls[i].length, GROUND, r)
        else:
            with parts.moved(leans[i]):
                fence(parts, joined[i], 0, walls[i].length, closed, style.worn, -.075, of(f'posts {i}'))
            front_bed(beds, taste, walls[i], .5, walls[i].length-.5, min(spare(walls[i]), 3.), lush-.1, r)
    for i in place.fenced:
        w = joined[i]
        with parts.moved(leans[i]):
            if style.fence != 'high':
                fence(parts, w, 0, w.length, NEIGHBOUR if year < 2001 else replace(NEIGHBOUR, metal='#a19a90'), style.worn, -.075, of(f'posts {i}'))
            elif of(f'planks {i}').random() < .3:
                planks(parts, w, style.worn, of(f'posts {i}'))
            else:
                blocks(parts, block, w, 0, w.length, -.075, 6, 'rings')
    r = of('shed')
    if r.random() < .4:
        _shed(parts, ring, walls, (house, *built), place, entrance, r)
    plot = None
    if not bare and of('vegetables').random() < TENDED:
        plot = _plot(parts, walls, place.roads, free, partial(_light, sun, house, ring), of('plot'))
    if plot:
        w, u, wide, deep = plot
        built.append([w.point(x, -y, 0)[:2] for x, y in ((u-.2, .05), (u-.2, deep+.6), (u+wide+.2, deep+.6), (u+wide+.2, .05))])
    garden_beds(beds, taste, place.key, walls, place.roads, partial(_depth, house, ring), partial(_light, sun, house, ring), .1+.9*max(lush, 0.),
                1. if year < 1988 else .85 if year < 2001 else .7, 1. if year < 1988 else .85 if year < 2001 else .65)
    # Weeds come up where there is earth: in the joint between lot and road, along the boundaries.
    for i in place.roads:
        in_joint(props, walls[i].point(0, .012, 0), walls[i].point(walls[i].length, .012, 0), 0., 1.5+8*style.worn, of(f'joint {i}'))
    if not bare:
        on_soil(props, [walls[i] for i in range(len(walls)) if i not in place.roads], lambda p: foot.inside(p), GROUND, .3+2.2*style.worn, of('soil'))
    if wild:
        _gaps(props, walls, place.roads, house, foot, of('wild'))
    props[:] = [p for p in props if not any(within(b, p[1:3]) for b in built)]
    if plot:
        vegetables(parts, props, *plot, of('crops'))


def _meter_lid(parts, front, uses, free):
    """Where the water meter lies near the road, so that somebody can read it: in the slab, the path
    or the earth, as (use, its outline, along the front, before it, height)."""
    for wanted, top in ('parking', GROUND+.01), ('path', GROUND+.03), ('garden', GROUND):
        for kind, a, b, deep in uses:
            if kind != wanted or b-a < .9:
                continue
            for u, n in ((b-.6, -.85),) if kind == 'parking' else ((b-.42, -.95), (b-.42, -.7), (a+.42, -.7)) if kind == 'path' else ((a+.45, -.62), (b-.45, -.62), (a+.45, -.4)):
                around = [front.point(u+x, n+y, 0)[:2] for x, y in ((-.24, -.15), (.24, -.15), (.24, .15), (-.24, .15))]
                # The path ends a metre before the house, and steps may reach into it.
                if parts.clear(around, GROUND, GROUND+.3) and (kind != 'path' or n > 1.2-deep) and (kind != 'garden' or free(front.point(u, n, 0)[:2], .26)):
                    return kind, around, u, n, top
    return None


def _leans(key, walls, worn):
    """How each boundary leans: its corners do so this way or that, together with what meets there."""
    corners = [lean(worn, chance(key, f'corner {i}')) for i in range(len(walls))]
    return [leaning(w, a, b) for w, a, b in zip(walls, corners, corners[1:]+corners[:1])]


def _plot(parts, walls, roads, free, light, r):
    """The sunniest place at a boundary for a few ridges of vegetables: (wall, start, width, depth)."""
    best = None
    for wide, deep in ((r.uniform(*PLOT[0]), r.uniform(*PLOT[1])), (PLOT[0][0], PLOT[1][0]), (1.6, PLOT[1][0])):
        for i, w in enumerate(walls):
            for k in range(int((w.length-wide-.6)/.4)+1 if i not in roads else 0):
                u = .3+.4*k
                sun = min(light(w, u), light(w, u+wide))
                if sun > max(.6, best[0] if best else 0.) and all(free(w.point(u+wide*x, -.3-deep*y, 0)[:2], .15) for x in (0, .5, 1) for y in (0, .5, 1)) \
                        and parts.clear(w.before(u, u+wide, -.3-deep), GROUND, GROUND+1.6):
                    best = sun, w, u, wide, deep
        if best:
            return best[1:]
    return None


def _depth(house, ring, w, u):
    """How far it is from a place on a boundary to the house, or to the other side."""
    p, inward = w.point(u, -.01, 0)[:2], (-w.n[0], -w.n[1])
    return min(_reach(house, p, inward), _reach(ring, p, inward))


def _light(sun, house, ring, w, u, high=6.):
    """From 0 to 1: how much of the sun reaches the ground at a boundary. A house takes it away
    unless there is about as much open ground from north to south as half of its height."""
    deep = _depth(house, ring, w, u)
    p = w.point(u, -min(.5*deep, 1.), 0)[:2]
    along = sum(min(_reach(house, p, d), _reach(ring, p, d)) for d in (sun, (-sun[0], -sun[1])))
    return min(max((min(along, 1.7*deep)-.25*high)/(.4*high), 0.), 1.)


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


def _gaps(props, walls, roads, house, foot, r):
    """Weeds fill the narrow way between the house and a boundary, taller where nobody passes."""
    for i, w in enumerate(walls):
        for k in range(int(w.length/.16) if i not in roads else 0):
            u = .16*(k+r.random())
            deep = _reach(house, w.point(u, -.01, 0)[:2], (-w.n[0], -w.n[1]))
            p = w.point(u, -r.uniform(.12, max(.13, deep-.08)), 0)[:2]
            if deep < PASSAGE and foot.inside(p):
                props.append(grown(r.choice(WILD[:6] if deep > .5 else WILD[:3]), p, GROUND, r.uniform(.45, 1.25), r))


def _strip(parts, props, w, a, b, lush, r):
    """No room for a fence: a strip of concrete with flower pots."""
    parts.box(('concrete', '#9d9b93', .4), w, (a, b), (-.28, 0.), (0, GROUND+.01))
    pots(props, w, a, b, -.16, GROUND+.01, r, lush)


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
                    or any(_reach(b, p, back) < .5 for b in built for p in spots[2::3]) \
                    or not parts.clear(w.before(u-.03, u+wide+.03, -.27-deep), GROUND, GROUND+high+.05):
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
    joined = mitred(ring, *2*([i in place.fenced for i in range(len(ring))],))
    leans = _leans(place.key, walls, .6)
    for i in place.fenced:
        with parts.moved(leans[i]):
            fence(parts, joined[i], 0, walls[i].length, replace(NEIGHBOUR, metal='#8f918d', tall=.8), .6, -.075, chance(place.key, f'posts {i}'))
    if kind == 'parking':
        stalls = _stalls(ring, walls, place)
        paved = r.random() < .6
        _ground(parts, ('asphalt', '') if paved else ('soil', 'gravel'), place)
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
        for i, w in enumerate(walls):
            if i in place.roads:
                in_joint(props, w.point(0, .012, 0), w.point(w.length, .012, 0), 0., 4., r)
            elif paved:
                in_joint(props, w.point(0, -.16, 0), w.point(w.length, -.16, 0), GROUND, 9., r, WILD[:5], .8)
        if not paved:
            on_soil(props, [w for i, w in enumerate(walls) if i not in place.roads], lambda p: within(ring, p), GROUND, 2.5, r, WILD[:5], .6)
        if stalls and stalls[0][0] is front:
            return [('parking', .3, front.length-.3, STALL[1])]
        return [('parking', *_entry(front, stalls), STALL[1])]
    _ground(parts, ('soil', 'earth'), place)
    wasteland(parts, props, ring, walls, place, district, r)
    for w in (walls[i] for i in place.roads):
        posts = max(1, round(w.length/2.2))
        spots = [.1+(w.length-.2)*k/posts for k in range(posts+1)]
        for u in spots:
            parts.box(('door', '#9a7a55'), w, (u-.022, u+.022), (-.2, -.156), (0, 1.))
        for z in (.45, .88):
            line = [w.point(u+(v-u)*t, -.18, z-.09*4*t*(1-t)) for u, v in zip(spots, spots[1:]) for t in (0, .25, .5, .75)]
            parts.tube(('plastic', '#c2a02c'), line+[w.point(spots[-1], -.18, z)], .006, 4)
    return []


def cars_on(place):
    """How many cars find room on a lot without a house."""
    ring = tuple(place.points)
    return len(_stalls(ring, [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])], place))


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
    rows, kind = max(2, round(deep/2.4)), r.random()
    across = [(k, -deep*k/rows) for k in range(1, rows)]
    if kind < .12:
        # Two tracks for the wheels, and gravel or earth between them.
        for u in (half-.98, half+.42):
            for k in range(rows):
                parts.box(slab, front, (a+u, a+u+.56), (-deep*(k+1)/rows+.01, -deep*k/rows-.01 if k else 0.), (-.05, top+.02))
        lines = [((a+u, -.1), (a+u, -deep)) for u in (half-1., half-.4, half+.4, half+1.)]
    elif kind < .24:
        parts.box(('asphalt', ''), front, (a+.02, b-.02), (-deep, 0.), (-.05, top+.02))
        lines = [((u, -.1), (u, -deep)) for u in (a, b)]
    else:
        for i in range(2):
            for k in range(rows):
                parts.box(slab, front, (a+half*i+gap, a+half*(i+1)-gap), (-deep*(k+1)/rows+gap, -deep*k/rows-gap if k else -.0), (-.05, top+.02))
        lines = [((u, -.1), (u, -deep)) for u in (a+gap/2, a+half, b-gap/2)]+[((a+gap, n), (b-gap, n)) for _, n in across]
        if style.year >= 2001 and r.random() < .4:
            # New slabs come with lilyturf in their joints.
            for (u, n), (v, m) in lines[1:2]+lines[3:]:
                count = int(math.hypot(v-u, m-n)/.13)
                props.extend(grown('lilyturf', front.point(u+(v-u)*(k+.5)/count, n+(m-n)*(k+.5)/count, 0), GROUND-.03, .42, r) for k in range(count))
            lines = lines[:1]+lines[2:3]
    for p, q in lines:
        in_joint(props, front.point(*p, 0), front.point(*q, 0), GROUND-.02, 1.5+8*style.worn, r)
    # Lids of the drains in the slab: the last one before the road is the oldest or of iron.
    round_lid(parts, *front.point(a+.35, -.5, 0)[:2], top+.02, .1, ('metal', '#6d6e6c', .4))
    lid = 'plastic', r.choice(('#9a9a94', '#7f8583', '#6a6d6c')), .2
    for k in range(r.randint(1, 3)):
        x, y, _ = front.point(a+.22, -1.3-.95*k, 0)
        if .95*k+1.5 < deep:
            round_lid(parts, x, y, top+.02, r.choice((.09, .12)), lid)
    if style.year >= 1996 and r.random() < .4:
        # A slot that takes the rain off the slab.
        parts.box(('metal', '#8b8e8c'), front, (a+.06, b-.06), (-.2, -.09), (top+.015, top+.024))
        for k in range(int((b-a-.2)/.05)):
            parts.box(('rubber', '#141414'), front, (a+.1+.05*k, a+.115+.05*k), (-.185, -.105), (top+.0225, top+.026))
    if style.shutter == 'roll' and style.year < 2011 and b-a > 2.4 and deep > 4.6 and r.random() < .4:
        _carport(parts, front, a, b, deep, style)


def _car_gate(parts, front, a, b, metal, year, r):
    """Some close the parking place too: with a gate that folds, mostly left open at the side, or
    one that is lifted over the car."""
    if b-a < 2. or not 1981 <= year < 2016 or r.random() > .4:
        return
    metal = metal if r.random() < .6 else r.choice(('#b9b8b3', DARK, BROWN))
    count = round((b-a)/.2)
    if year >= 1993 and r.random() < .35:
        for u in (a+.04, b-.14):
            parts.box(('metal', metal), front, (u, u+.1), (-.32, -.2), (GROUND, 1.1))
            parts.box(('metal', metal), front, (u+.03, u+.07), (-.2, -.1), (.68, .76))
        infill(parts, r.choice(('bars', 'slats', 'mesh')), ('metal', metal), front, a+.06, b-.06, -.09, .28, 1.12)
    elif r.random() < .55:
        side = Wall(front.point(b-.2, -.1, 0)[:2], front.point(b-.2, -.1-.055*count, 0)[:2])
        _folding_gate(parts, side, 0, .055*count, metal, count)
    else:
        _folding_gate(parts, front, a, b, metal, count)


def _folding_gate(parts, front, a, b, color, count):
    metal, step = ('metal', color), (b-a)/count
    for k in range(count+1):
        u = a+step*k
        parts.box(metal, front, (u-.012, u+.012), (-.16, -.13), (.18, 1.2 if k % 2 else 1.12))
        if k < count:
            for z in (.25, .6, .95-.12):
                for s in (0, 1):
                    parts.tube(metal, [front.point(u+step*s, -.12, z), front.point(u+step*(1-s), -.12, z+.32)], .008, 5, False)
        if k % 4 == 0:
            parts.tube(('rubber', '#1b1b1c'), [front.point(u-.014, -.145, .155), front.point(u+.014, -.145, .155)], .035, 10)


def _park(parts, front, a, b, deep, r):
    """A car that fits the place, mostly backed in."""
    if b-a < 2.4 or r.random() > .62:
        return
    turn, backed = math.atan2(front.n[1], front.n[0]), r.random() < .75
    u, off = ((a+b)/2+r.uniform(-.15, .15), r.uniform(.2, .45)) if backed else ((a+b)/2, .35)
    # It leaves the way to the door and what hangs on the wall behind it.
    size = max((m[0] for m in MODELS.values() if m[0]+off < deep-.05 and parts.clear(front.before(u-.9, u+.9, -m[0]-off), .2, 1.5)), default=0)
    if not size:
        return
    x, y, _ = front.point(u, -off if backed else -off-size, 0)
    if not backed:
        turn += math.pi
    car(parts, x, y, turn+r.uniform(-.02, .02), GROUND+.01, r, size)


def _carport(parts, front, a, b, deep, style):
    metal = 'metal', style.sash, style.worn
    width = min(b-a, 2.9)
    # Its roof ends before what hangs on the house.
    deep = next((d for d in (deep-.2*k for k in range(6)) if parts.clear(front.before(a+.04, a+width+.14, .3-d), 2.25, 2.85)), 0.)
    if deep < 4.:
        return
    for n in (-.7, -deep+.9):
        parts.box(metal, front, (a+.1, a+.2), (n-.06, n+.06), (GROUND, 2.35))
        arc = [(a+.12+width*t, 2.3+.42*math.sin(1.9*t+.05)) for t in (k/8 for k in range(9))]
        parts.tube(metal, [front.point(u, n, z) for u, z in arc], .035, 6)
    arc = [(a+.08+(width+.05)*t, 2.35+.42*math.sin(1.9*t+.05)) for t in (k/10 for k in range(11))]
    parts.slab(('sheet', '#6f5b4e'), [[front.point(u, n, z) for u, z in arc] for n in (-.2, -deep+.3)], (0., 0., -.004))
    for k in range(8):
        n = -.2-(deep-.5)*k/7
        parts.tube(metal, [front.point(u, n, z+.01) for u, z in arc], .012, 4)
    for u, z in (arc[0], arc[-1]):
        parts.tube(metal, [front.point(u, -.2, z), front.point(u, -deep+.3, z)], .03, 6)
