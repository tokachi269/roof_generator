# SPDX-License-Identifier: GPL-3.0-or-later
"""One house: walls, windows, balcony, gutters and equipment around given storeys."""
from dataclasses import dataclass
from functools import partial
import math

from roof_generator.core.footprint import area

from . import chance
from .balcony import balcony as draw_balcony, loggia, soffit
from .equipment import drains, equipment
from .fences import DEPTH
from .fittings import fittings
from .parts import Parts, Wall, alike, along_wall, carries, covers, shared, within
from .rooms import plan_rooms, program_of
from .roofing import porch_roof
from .skin import cracks, laps, strip, strips
from .windows import Window, door, window

BASE = .4            # top of the foundation
FLOOR = .58
LOGGIA = .3           # of the balconies, never counted
SMALL_ROOF = .4       # over a wide window of a house with tiles, never counted
STOREY = .13         # from the top of a wall to the floor above it
# Nominal sizes (width, height) of JSMA standard sashes.
TERRACE = (2.56, 2.03), (1.69, 2.03), (1.69, 1.83)
WAIST = (1.69, 1.17), (1.69, .97), (1.235, .97), (1.69, 1.37)


@dataclass
class Site:
    """What a house needs to know about its surroundings."""
    clear: object        # function (point, direction) -> free distance
    own: object          # the same up to the edge of the lot
    sun: tuple
    road: tuple
    gas: str = 'mains'   # 'mains', 'bottles' or 'none' in a house without gas
    ground: float = .12


@dataclass
class Garage:
    """A place for the car below the upper storeys, at one end of a wall."""
    ground: tuple        # what is left of the ground floor
    wall: Wall
    start: float
    end: float
    depth: float


def garage_in(ground, site, r, width=2.73, car=4.95):
    """Take a corner at the road out of the ground floor, or None without room for it."""
    walls = _walls(ground)
    i = max(range(len(walls)), key=lambda i: (round(walls[i].n[0]*site.road[0]+walls[i].n[1]*site.road[1], 1), walls[i].length))
    front = walls[i]
    depth = car-site.own(front.point(front.length/2, 0, 0)[:2], front.n)
    if front.length < width+1.6 or front.n[0]*site.road[0]+front.n[1]*site.road[1] < .9 or depth < 1.5:
        return None
    before, after = walls[i-1], walls[(i+1) % len(walls)]
    ends = [k for k, side in enumerate((before, after))
            if side.length > depth+2.5 and abs(side.u[0]*front.u[0]+side.u[1]*front.u[1]) < .02]
    if not ends:
        return None
    left = r.choice(ends) == 0
    start, end = (0., width) if left else (front.length-width, front.length)
    a, b, c, d = (front.point(u, n, 0)[:2] for u, n in ((start, 0), (start, -depth), (end, -depth), (end, 0)))
    ring = list(ground)
    if left:
        ring[i:i+1] = [b, c, d]
    else:
        ring[i+1:] = [a, b, c]+ring[i+2:]
        if i+1 == len(ground):
            ring[0:1] = []
    return Garage(tuple(ring), front, start, end, depth)


def build_house(storeys, tops, style, site, seed, roofs, garage=None):
    """Parts of the house, its entrance (wall frame, middle along it), the end of the pipe from the
    meter, what stands at its foot: walls, openings and taken stretches (wall, middle, half),
    its balconies (wall, start, end, floor), and the stretches (wall, start, end) of the highest
    storey with a window or a balcony."""
    parts = Parts()
    for spec in roofs:
        covering = spec.group_names.index('covering')
        for face, group in zip(spec.faces, spec.face_groups):
            if group == covering:
                parts.slope([tuple(a+b for a, b in zip(spec.vertices[i], spec.location)) for i in face])
    ground = garage.ground if garage else storeys[0]
    # Upper walls stand on these; a garage only takes away what is below them.
    carry = [_walls(o) for o in storeys]
    floors, inside, balconies, loggias, stairs = [], [], [], [], None
    for k, outline in enumerate((ground, *storeys[1:])):
        name = ('ground', 'upper')[k] if k < 2 else f'storey {k}'
        rooms = plan_rooms(outline, program_of(k, len(storeys), area(outline)), site.sun, site.road, chance(seed, name), stairs)
        ring = next(r for r in rooms if r.kind == 'stairs').outline
        stairs = tuple(sum(p[j] for p in ring)/len(ring) for j in (0, 1))
        r = chance(seed, 'windows' if k == 0 else f'{name} windows')
        if k == 0:
            walls = _walls(ground)
            openings, entrance = _ground_openings(parts, rooms, walls, style, site, r)
        else:
            walls = carry[k]
            lower_roof = {i: _roof_at(w, roofs, tops[k]-.8)+.12 for i, w in enumerate(walls) if not shared(w, carry[k-1])}
            openings, balcony = _upper_openings(parts, rooms, walls, style, site, r, lower_roof, tops[k-1]+STOREY)
            back = balcony and style.year >= 1978 and chance(seed, f'{name} loggia').random() < LOGGIA and _loggia(walls, openings, balcony, outline)
            if back:
                walls = back[0]
                loggias.append((*back[1:], k))
            elif balcony:
                balconies.append((*balcony, tops[k-1]))
        floors.append((walls, openings, k))
        inside.append([(room.kind, [walls[i].part(a, b) for i, a, b in room.walls]) for room in rooms])
    below = floors[0][0]
    upper = len(storeys) > 1
    recess = None
    # Where the steps have no room before the wall the door stands back in it.
    tight = site.own(entrance[0].point(entrance[1], 0, 0)[:2], entrance[0].n) < 1.4
    if upper and any(shared(w, [entrance[0]]) for w in floors[1][0]) and (tight or chance(seed, 'recess').random() < (.35 if style.year < 2001 else .6)):
        recess = _recess(below, floors[0][1], entrance)
        if recess:
            floors[0] = recess[0], floors[0][1], 0
            entrance = recess[1]
    for _, openings, _ in floors:
        _shutter_cases(openings)
    wall = (*style.walls, style.grime)
    second = (*style.second, style.grime) if style.second else wall
    for walls, openings, storey in floors:
        bottom, top = (BASE, tops[0]) if not storey else (tops[storey-1]-.25, tops[storey])
        for i, w in enumerate(walls):
            material = second if (style.second_place == 'ground' and not storey) or (
                style.second_place == 'porch' and recess and w is entrance[0]) or (
                style.second_place == 'sides' and w.n[0]*site.road[0]+w.n[1]*site.road[1] < .7) or (
                style.second_place == 'entrance' and w.n[0]*entrance[0].n[0]+w.n[1]*entrance[0].n[1] > .9) else wall
            bottom_here = tops[storey-1] if storey and shared(w, carry[storey-1]) else bottom
            holes = [((o.u-o.width/2, o.u+o.width/2), (o.z, o.z+o.height)) for o in openings if o.wall is w]
            skin = chance(seed, f'skin {storey}/{i}')
            here = [o for o in openings if o.wall is w]
            lapped = ()
            if material[0] == 'ribs':
                lapped = laps(parts, material, w, (bottom_here, top), here, skin)
            elif material[0] in ('mortar', 'stucco') and style.year < 1995 and style.grime > .3:
                cracks(parts, w, (bottom_here, top), here, style.grime, skin)
            parts.wall(material, w, (bottom_here, top), holes, sources=_sources(w, storey, floors, tops, style.roofs == ('flat',)), laps=lapped)
            for o in openings:
                if o.wall is w:
                    if o.kind == 'door':
                        door(parts, o, style)
                    else:
                        window(parts, o, style, chance(seed, f'{storey}/{i}/{o.u:.1f}'))
                        # Below a balcony no canopy is needed, and above one the eaves are near.
                        if style.canopy and o.kind == 'slide' and o.width > 1. and not any(w is back for back, *_ in loggias) and not any(
                                covers(b[0], w) and b[1] < o.u < b[2] and b[3] in tops[max(storey-1, 0):storey+1] for b in balconies):
                            a, b = o.stretch(o.case)
                            z, out = o.z+o.height+.08, .3 if storey else .38
                            # Beside another one it is as wide as the window.
                            more = next((q for q in (.12, .02) if parts.clear(w.before(a-q, b+q, out), z-.05, z+.05)), None)
                            if more:
                                canopy(parts, w, a-more, b+more, z, out, style)
                        elif not storey and 1978 <= style.year < 2011 and style.roof[0] in ('tile', 'slate') and o.kind in ('bay', 'slide') and o.width > 1.5 \
                                and skin.random() < SMALL_ROOF and not any(covers(b[0], w) for b in balconies) \
                                and o.u-o.width/2 > .3 and o.u+o.width/2 < w.length-.3 and site.own(w.point(o.u, 0, 0)[:2], w.n) > 1.2:
                            # Its small roof is covered like the large one.
                            low = o.z+o.height+(.3 if o.shutter == 'roll' else .1)
                            if low+.34 < tops[0]:
                                porch_roof(parts, w, o.u-o.width/2-.22, o.u+o.width/2+.22, low, .72, style, False)
            if not storey:
                if style.second_place == 'door' and w is entrance[0]:
                    _facing(parts, second, w, entrance[1], [o for o in openings if o.wall is w])
                parts.wall(('concrete', '#a5a39c', style.worn), _inset(w, .02), (0, BASE))
                # Drip edge between wall and foundation.
                parts.box(('metal', style.sash, style.worn), w, (-.016, w.length+.016), (0, .016), (BASE-.012, BASE+.01))
                if style.band and (not upper or any(covers(a, w) for a in carry[1])):
                    parts.box(('paint', style.band), w, (-.03, w.length+.03), (-.01, .03), (tops[0]-.2, tops[0]))
            if style.walls[0] == 'siding':
                _corner(parts, walls, i, material[1], bottom_here, top)
    if style.second_place == 'strip':
        for w, a, b in strips(floors, style, site, chance(seed, 'strip')):
            strip(parts, second, w, a, b, floors, tops, BASE)
    if recess:
        edge, spot = recess[2], recess[3]
        front = second if style.second_place not in ('', 'door', 'sides', 'strip') else wall
        parts.wall(front, edge, (tops[0]-.3, tops[0]))
        for u in ((0, .1), (edge.length-.1, edge.length)):
            parts.box(front, edge, u, (-.9, -.004), (tops[0]-.298, tops[0]-.02))
        soffit(parts, edge, (.002, edge.length-.002), (-math.dist(spot[1], spot[2])+.002, -.004), tops[0]-.296)
    if garage:
        _garage(parts, garage, second if style.second_place in ('ground', 'entrance') else wall,
                second if style.second_place == 'ground' else wall, tops[0])
    for back, edge, spot, k in loggias:
        front = second if style.second_place == 'balcony' or style.second_place == 'entrance' and alike(edge, entrance[0]) else wall
        loggia(parts, back, edge, spot, tops[k-1] if shared(edge, carry[k-1]) else tops[k-1]-.25, tops[k-1]+.02, tops[k], style, front, chance(seed, f'loggia {k}'))
    for balcony in balconies:
        draw_balcony(parts, *balcony, style, second if style.second_place in ('ground', 'balcony') else wall, site, chance(seed, f'balcony {balcony[3]:.0f}'), entrance)
    if style.roofs == ('flat',):
        _parapet(parts, storeys, tops, style, wall)
    _porch(parts, entrance, style, recess, site,
           not recess and garage and not shared(entrance[0], carry[0]), chance(seed, 'porch'))
    voids = [(recess[2], 0)] if recess else []
    taken = _gutters(parts, roofs, storeys, tops, style, site, seed, floors, entrance, voids+[(edge, k) for _, edge, _, k in loggias], garage)
    drains(parts, floors, inside, balconies, style, site, chance(seed, 'drains'), tops, entrance, taken)
    meter = equipment(parts, floors, inside, balconies+[(back, 0., back.length, tops[k-1]) for back, _, _, k in loggias], roofs, style, site, partial(chance, seed), tops, entrance, taken)
    fittings(parts, floors, inside, balconies, style, site, chance(seed, 'fittings'), tops, entrance, taken)
    high = [(o.wall, *o.stretch(o.case)) for o in floors[-1][1]]+[(w, a, b) for w, a, b, floor in balconies if upper and floor == tops[len(storeys)-2]]
    high += [(edge, 0., edge.length) for _, edge, _, k in loggias if k == len(storeys)-1]
    return parts, entrance, meter, (floors[0][0], floors[0][1], taken), balconies, high


def canopy(parts, w, u0, u1, z, out, style):
    """Small sheet-metal roof on the wall, sloping away from it."""
    sheet, fall, thick = ('tin', style.canopy, style.grime), .3*out, .035
    parts.fill(w.before(u0, u1, out), z-.1, z+fall+thick)
    rear, edge = z+fall, z
    top = [(u0, 0, rear+thick), (u0, out, edge+thick), (u1, out, edge+thick), (u1, 0, rear+thick)]
    low = [(u, n, h-thick) for u, n, h in top]
    parts.face(sheet, *(w.point(*p) for p in top))
    parts.face(('paint', style.trim, style.grime), *(w.point(*p) for p in low[::-1]))
    for a, b in ((0, 1), (1, 2), (2, 3)):
        parts.face(sheet, *(w.point(*p) for p in (low[a], low[b], top[b], top[a])))
    for u in (u0+.03, u1-.06):
        parts.prism(('paint', style.trim, style.grime), [w.point(u, n, h) for n, h in ((0, rear), (0, rear-.16), (out*.6, edge+fall*.4-.02))], (.02*w.u[0], .02*w.u[1], 0.))


def _facing(parts, material, w, u, openings, reach=1.3, high=2.78, thick=.015):
    """Tiles on the wall around the door."""
    a, b = max(0., u-reach), min(w.length, u+reach)
    for o in openings:
        start, end = o.u-o.width/2, o.u+o.width/2
        if start < b < end:
            b = start-.05
        if start < a < end:
            a = end+.05
    front = w.part(a, b, thick)
    holes = [((o.u-o.width/2-a, o.u+o.width/2-a), (o.z, o.z+o.height)) for o in openings if a < o.u < b]
    parts.wall(material, front, (BASE, high), holes)
    for v in ((0, .004), (b-a-.004, b-a)):
        parts.box(material, front, v, (-thick, 0), (BASE, high))


def _garage(parts, garage, front, beside, top):
    """The beam over the entry, the outer side wall, ceiling and lamp."""
    w, a, b, deep = garage.wall, garage.start, garage.end, garage.depth
    parts.box(front, w, (a, b), (-.16, 0.), (top-.55, top))
    side = (a, a+.14) if a < 1e-6 else (b-.14, b)
    parts.box(beside, w, side, (-deep, -.02), (0., top))
    parts.box(front, w, side, (-.02, 0.), (0., top-.55))
    ring = [w.point(u, n, 0)[:2] for u, n in ((a, 0), (b, 0), (b, -deep), (a, -deep))]
    parts.polygon(('paint', '#cfcbc1'), ring[::-1], top-.3)
    middle = (a+b)/2
    parts.tube(('lamp', '#fff1d8'), [w.point(middle, -deep/2, top-.3), w.point(middle, -deep/2, top-.34)], .07, 14)


def _sources(w, storey, floors, tops, flat):
    """What sheds water onto a wall from above: sills of the upper storeys, and a parapet."""
    found = []
    for walls, openings, k in floors[storey:]:
        for v in walls:
            if not covers(v, w):
                continue
            a, b = sorted((p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1] for p in (v.a, v.b))
            if k > storey:
                found += [(a+o.u-o.width/2, a+o.u+o.width/2, o.z, True) for o in openings if o.wall is v]
            if flat and not any(shared(v, [x]) for x in (floors[k+1][0] if k+1 < len(floors) else ())):
                found.append((a, b, tops[k]+PARAPET, False))
    return found


PARAPET = .38


def _parapet(parts, storeys, tops, style, wall, high=PARAPET, thick=.14):
    """The walls of a house with a flat roof end in a metal cap above it."""
    for k, outline in enumerate(storeys):
        above = _walls(storeys[k+1]) if k+1 < len(storeys) else ()
        for w in _walls(outline):
            if shared(w, above):
                continue
            parts.box(wall, w, (-.018, w.length+.018), (-thick, .018), (tops[k]-.2, tops[k]+high))
            parts.box(('metal', style.trim), w, (-.03, w.length+.03), (-thick-.02, .03), (tops[k]+high, tops[k]+high+.05))


def _recess(walls, openings, entrance, depth=.91):
    """Set the entrance back below the upper storey, at a corner if it is near one.

    Returns the new walls, the entrance on them, the old wall line above and the area.
    """
    front, u = entrance
    near = [o for o in openings if o.wall is front and abs(o.u-u) < o.width/2+1.05]
    start = min(o.u-o.width/2 for o in near)-.22
    end = max(o.u+o.width/2 for o in near)+.22
    found = _set_back(walls, openings, front, near, start, end, depth)
    if not found:
        return None
    result, back, edge, spot = found
    return result, (back, _along(back, front.point(u, 0, 0))), edge, spot


def _along(w, p):
    return (p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1]


def _loggia(walls, openings, balcony, outline, depth=1.):
    """A balcony below the roof of the house instead of before its wall, or None where the room
    behind it would become too small."""
    front, a, b = balcony
    start, end = max(a, .35), min(b, front.length-.35)
    near = [o for o in openings if o.wall is front and start < o.u < end]
    if not near or end-start < 1.7 or any(not within(outline, front.point(u, -depth-2.2, 0)[:2]) for u in (start, (start+end)/2, end)) \
            or any(o.u-o.width/2 < start+.1 or o.u+o.width/2 > end-.1 for o in near):
        return None
    # Its side walls take up what is left at a corner of the house.
    return _set_back(walls, openings, front, near, start, end, depth, False)


def _set_back(walls, openings, front, near, start, end, depth, corners=True):
    """Move a stretch of a wall with the openings ``near`` it back, at a corner together with it."""
    i = next(k for k, w in enumerate(walls) if w is front)
    before, after = walls[i-1], walls[(i+1) % len(walls)]
    if any(o.wall is front and o not in near and o.u-o.width/2 < end+.1 and o.u+o.width/2 > start-.1 for o in openings):
        return None

    def square(side, last):
        free = all(not (o.u+o.width/2 > side.length-depth-.15 if last else o.u-o.width/2 < depth+.15) for o in openings if o.wall is side)
        return free and side.length > depth+1 and abs(side.u[0]*front.u[0]+side.u[1]*front.u[1]) < .02
    left, right = corners and start < .9 and square(before, True), corners and end > front.length-.9 and square(after, False)
    if left and right:
        return None
    start = 0. if left else max(start, .12)
    end = front.length if right else min(end, front.length-.12)
    p, q = (front.point(v, 0, 0)[:2] for v in (start, end))
    a, b = (front.point(v, -depth, 0)[:2] for v in (start, end))
    back = Wall(a, b)
    result = list(walls)
    new = []
    if left:
        result[i-1] = _shorter(before, 0., before.length-depth, openings)
    else:
        new += [_shorter(front, 0., start, openings, near), Wall(p, a)]
    new.append(back)
    if right:
        result[(i+1) % len(walls)] = _shorter(after, depth, after.length, openings)
    else:
        new += [Wall(b, q), _shorter(front, end, front.length, openings, near)]
    for o in near:
        o.wall, o.u = back, o.u-start
    result[i:i+1] = new
    return result, back, front.part(start, end), (p, q, b, a)


def _shutter_cases(openings):
    """Sliding shutters need a free wall on one side; where there is none a window goes without."""
    for o in openings:
        if o.shutter == 'panel':
            near = [p.stretch(p.case) for p in openings if p is not o and p.wall is o.wall and p.z < o.z+o.height and o.z < p.z+p.height]
            for side in (1, -1):
                a, b = o.stretch(side)
                if a > .05 and b < o.wall.length-.05 and all(d+.04 < a or b < c-.04 for c, d in near):
                    o.case = side
                    break
            else:
                o.shutter = ''


def _shorter(wall, start, end, openings, but=()):
    part = wall.part(start, end)
    for o in openings:
        if o.wall is wall and o not in but and start <= o.u <= end:
            o.wall, o.u = part, o.u-start
    return part


def _walls(outline):
    return [Wall(a, b) for a, b in zip(outline, outline[1:]+outline[:1])]


def _roof_at(w, roofs, below):
    """How high the roofs of lower storeys rise at the wall."""
    points = [tuple(a+b for a, b in zip(v, s.location)) for s in roofs for v in s.vertices]
    return max((z for x, y, z in points if z < below and abs((x-w.a[0])*w.n[0]+(y-w.a[1])*w.n[1]) < .25
                and -.5 < (x-w.a[0])*w.u[0]+(y-w.a[1])*w.u[1] < w.length+.5), default=0.)


def _inset(w, depth):
    return Wall(w.point(depth, -depth, 0)[:2], w.point(w.length-depth, -depth, 0)[:2])


def _corner(parts, walls, i, color, bottom, top, thick=.012):
    """Mouldings cover the ends of the boards; those of two walls close the corner between them."""
    w, after = walls[i], walls[(i+1) % len(walls)]
    outward = w.u[0]*after.u[1]-w.u[1]*after.u[0] > 0
    for u in ((0, .04), (w.length-.04, w.length+(thick if outward else 0.))):
        parts.box(('paint', color), w, u, (0, thick), (bottom, top))


class _Row:
    """Windows on the walls of a storey without overlaps."""
    def __init__(self, parts, walls, style, site, base, sills=None):
        self.parts, self.walls, self.style, self.site, self.base = parts, walls, style, site, base
        # Windows above a lower roof start above it.
        self.sills = sills or {}
        self.head = base+style.head+.04
        self.found, self.used = [], {}

    def clear(self, i, u):
        w = self.walls[i]
        return self.site.clear(w.point(u, 0, 0)[:2], w.n)

    def rank(self, room, sun=1.):
        """Outer walls of a room, best for light first: sun, distance, length."""
        def value(part):
            i, a, b = part
            n = self.walls[i].n
            return (sun*(n[0]*self.site.sun[0]+n[1]*self.site.sun[1])
                    + min(self.clear(i, (a+b)/2), 4.)*.5+min(b-a, 3.)*.3)
        return sorted(room.walls, key=value, reverse=True)

    def add(self, part, size, kind, where=.5, z=None, margin=.2, ahead=0., **more):
        """The largest of the sizes that still has room, and as much of the lot ``ahead`` of it;
        None without one."""
        i, a, b = part
        w = self.walls[i]
        a, b = max(a, .28), min(b, w.length-.28)
        for width, height in size if isinstance(size[0], tuple) else (size,):
            if b-a < width+margin or self.head-height < self.sills.get(i, 0.):
                continue
            u = a+(margin+width)/2+(b-a-margin-width)*where
            for shift in (0., .3, -.3, .6, -.6, .9, -.9):
                v = u+shift
                if not a+width/2 <= v <= b-width/2 or ahead and any(self.site.own(w.point(v+s, 0, 0)[:2], w.n) < ahead for s in (-.6, 0., .6)):
                    continue
                base = self.head-height if z is None else z
                if all(abs(v-o) > (width+k)/2+.18 for o, k in self.used.get(i, ())) \
                        and self.parts.clear(w.before(v-width/2-.03, v+width/2+.03, .12), base-.03, base+height):
                    self.used.setdefault(i, []).append((v, width))
                    self.found.append(Window(w, v, base, width, height, kind, **more))
                    return self.found[-1]
        return None

    def face_the_road(self, rooms, r):
        """No builder leaves a wide wall at the road blank."""
        for room in rooms:
            for part in room.walls:
                i, a, b = part
                n = self.walls[i].n
                if n[0]*self.site.road[0]+n[1]*self.site.road[1] < .7 or b-a < 1.2:
                    continue
                if all(not a-.8 < u < b+.8 for u, _ in self.used.get(i, ())):
                    if room.kind in ('bedroom', 'living', 'tatami') and r.random() < .5:
                        self.add(part, WAIST[1:3], 'slide', r.choice((.4, .5, .6)))
                    else:
                        self.small(part, r, glass='clear' if room.kind in ('bedroom', 'living', 'stairs') else 'frosted')

    def small(self, part, r, **more):
        width, height, kind = r.choice(self.style.small)
        return self.add(part, (width, height), kind, r.choice((.3, .5, .7)), **more)


def _ground_openings(parts, rooms, walls, style, site, r):
    row = _Row(parts, walls, style, site, FLOOR)
    entrance = None
    room = next(x for x in rooms if x.kind == 'entrance')
    by_road = sorted(room.walls, key=lambda p: -(walls[p[0]].n[0]*site.road[0]+walls[p[0]].n[1]*site.road[1])*4-(p[2]-p[1]))
    # Nobody steps out against a fence, unless the lot leaves no other way.
    for part, ahead in [(p, n) for n in (.9, 0.) for p in by_road]:
        w = row.add(part, ((1.24, 2.3), (.94, 2.3)) if style.door else ((1.69, 2.1), (1.24, 2.1)), 'door', r.choice((.35, .5, .65)), z=BASE, margin=.1, ahead=ahead)
        if w:
            entrance = w.wall, w.u
            if style.small[0][2] == 'casement':
                row.add(part, (.365, 1.17), 'casement', r.choice((0., 1.)), glass='frosted', margin=.1)
            break
    if entrance is None:
        raise ValueError('the entrance has no outer wall')
    grille = {'grille': style.grille} if style.grille else {}
    for room in rooms:
        stretches = row.rank(room)
        if room.kind in ('living', 'tatami') and stretches:
            open_side = [p for p in stretches if row.clear(p[0], (p[1]+p[2])/2) > 1.1] or stretches
            row.add(open_side[0], TERRACE, 'slide', .5, shutter=style.shutter)
            for part in [p for p in stretches if p is not open_side[0]][:2]:
                if row.clear(part[0], (part[1]+part[2])/2) > 1.3:
                    row.add(part, WAIST, 'slide', r.choice((.35, .5, .65)), shutter=style.shutter if r.random() < .6 else '',
                            **(grille if r.random() < .3 else {}))
                else:
                    row.small(part, r, **grille)
        elif room.kind == 'bedroom' and stretches:
            row.add(stretches[0], WAIST, 'slide', r.choice((.35, .5, .65)), shutter=style.shutter, **(grille if r.random() < .4 else {}))
        elif room.kind == 'bath' and stretches:
            row.add(stretches[-1], (.74, .77), 'slide', .5, glass='frosted', **grille)
        elif room.kind == 'wash' and stretches:
            row.add(stretches[-1], (.64, .77), 'slide', .5, glass='frosted', **grille)
        elif room.kind == 'toilet' and stretches:
            row.add(stretches[-1], ((.405, .77) if style.small[0][2] == 'casement' else (.64, .5)),
                    style.small[0][2], .5, glass='frosted', **grille)
        elif room.kind == 'stairs' and stretches and style.small[0][2] == 'casement':
            row.add(stretches[-1], (.365, .97), 'casement', .5)
    row.face_the_road(rooms, r)
    return row.found, entrance


def _upper_openings(parts, rooms, walls, style, site, r, lower_roof, floor):
    row = _Row(parts, walls, style, site, floor, lower_roof)
    balcony = None

    def hangs_free(wall, a, b):
        return parts.clear(wall.before(a, b, .7), floor-.5, floor+1.)
    rooms = sorted(rooms, key=lambda x: (x.kind not in ('bedroom', 'living'), -area(x.outline)))
    for room in rooms:
        stretches = row.rank(room)
        if room.kind in ('bedroom', 'living') and stretches:
            first = True
            for part in stretches[:2]:
                i, a, b = part
                if balcony and balcony[0] is walls[i] and first and a < balcony[2]+1.5 and b > balcony[1]-1.5:
                    # A second garden door lengthens the balcony.
                    longer = max(min(a, balcony[1]), 0.), min(max(b, balcony[2]), walls[i].length)
                    if hangs_free(walls[i], *longer) and row.add(part, TERRACE[1:], 'slide', .5, shutter=style.shutter):
                        balcony = walls[i], *longer
                        first = False
                        continue
                sunny = walls[i].n[0]*site.sun[0]+walls[i].n[1]*site.sun[1] > .6
                room_out = row.clear(i, (a+b)/2)
                if first and balcony is None and i not in lower_roof and room_out > 1.75 and (sunny or room_out > 3) and b-a > 2.1 and hangs_free(walls[i], a, b) \
                        and site.own(walls[i].point((a+b)/2, 0, 0)[:2], walls[i].n) > .7:
                    w = row.add(part, TERRACE[1:], 'slide', .5, shutter=style.shutter)
                    if w:
                        reach = min(b, walls[i].length) if b-a < 4.6 else a+3.64
                        balcony = walls[i], max(a, 0.), reach
                elif first:
                    bay = style.bay and r.random() < style.bay and i not in lower_roof and room_out > 1.2
                    row.add(part, WAIST if i not in lower_roof else WAIST[1:3], 'bay' if bay else 'slide', r.choice((.4, .5, .6)),
                            shutter=style.shutter if r.random() < .35 and not bay else '', grille='guard' if style.guard and not bay else '')
                elif r.random() < .85:
                    row.small(part, r)
                first = False
        elif room.kind == 'toilet' and stretches:
            row.add(stretches[-1], (.405, .77) if style.small[0][2] == 'casement' else (.64, .5), style.small[0][2], .5, glass='frosted')
        elif room.kind == 'stairs' and stretches:
            row.small(stretches[-1], r)
    row.face_the_road(rooms, r)
    return row.found, balcony and _beside_windows(balcony, row.found)


def _beside_windows(balcony, openings):
    """No balcony ends before the middle of a window: it takes the window in or stops beside it."""
    w, *ends = balcony
    doors = [o for o in openings if o.wall is w and o.height > 1.7 and ends[0]-.1 < o.u < ends[1]+.1]
    for k, turn in ((0, -1), (1, 1)):
        for o in sorted((o for o in openings if o.wall is w), key=lambda o: turn*o.u):
            near, far = (o.u-turn*(o.width/2+.2), o.u+turn*(o.width/2+.2))
            if (near-ends[k])*turn < 0 < (far-ends[k])*turn:
                keeps = all((near-d.u)*turn > d.width/2+.1 for d in doors) and abs(near-ends[1-k]) > 1.8
                ends[k] = near if keeps and abs(near-ends[k]) < abs(far-ends[k]) else min(max(far, 0.), w.length)
    return w, *ends


def _porch(parts, entrance, style, recess, site, indoors, r):
    wall, u = entrance
    tiles = 'tiles', '#a39a8c' if style.year >= 2001 else '#8f857a'
    # Steps end before what stands on the boundary; where that is near, one has to do.
    room = site.own(wall.point(u, 0, 0)[:2], wall.n)-DEPTH
    lower = .3 if room > .9 else 0.
    # Beside the car a small step has to do.
    deep = .35 if indoors else max(min(1.15, room-lower), .3)
    # A side wall of the house or the garage may stand beside a door that is set back.
    # Close to the road they are no wider than the path, which leads between the posts of the gate.
    a, b = (u+turn*next((s for s in (1., .8) if room > 1.5 and site.own(wall.point(u+turn*s, 0, 0)[:2], wall.n) > deep+.4), .62) for turn in (-1, 1))
    if recess or room < 1.1:
        a, b = max(a, 0.), min(b, wall.length)
    parts.box(tiles, wall, (a, b), (0, deep), (0, BASE-.04))
    if lower:
        parts.box(tiles, wall, (a, b), (deep, deep+lower), (0, .2))
    # The wall that carries a roof stands before a door that is set back.
    front, middle, half = (recess[2], recess[2].length/2, recess[2].length/2+.12) if recess else (wall, u, 1.15)
    ahead = site.own(front.point(middle, 0, 0)[:2], front.n)-.05
    # Below a balcony or the roof of a lower storey nothing more is needed to keep the rain off.
    out = min(1.35 if not recess else .9, ahead)
    if not indoors and parts.clear(front.before(middle-half-.1, middle+half+.1, max(out, .1)+.1), 2.66, 2.92+.36*max(out, .1)) and style.roofs != ('flat',) and style.year < 2011 and ahead > .7 and r.random() < (.7 if not recess else .5):
        # Roofed like the house, on two posts where it reaches out far.
        gabled = half < 1.6 and r.random() < .45 and parts.clear(front.before(middle-.4, middle+.4, out), 2.66, 2.92+.42*half)
        porch_roof(parts, front, middle-half, middle+half, 2.82, out, style, gabled)
        if out > 1.2:
            for v in (middle-half+.14, middle+half-.26):
                parts.box((*style.walls, style.grime) if gabled else ('paint', style.trim, style.grime), front, (v, v+.12), (out-.335, out-.215), (BASE-.1, 2.72))
    elif not (recess or indoors or not parts.clear(wall.before(u-.9, u+.9, .9), 2.72, 3.1)):
        out = min(.9, ahead)
        if style.canopy:
            canopy(parts, wall, u-.9, u+.9, 2.8, out, style)
        else:
            parts.box(('paint', style.trim, style.grime), wall, (u-.85, u+.85), (0, out), (2.86, 2.98))
            parts.box(('metal', style.sash, style.worn), wall, (u-.87, u+.87), (0, out+.02), (2.98, 3.))
            parts.fill(wall.before(u-.87, u+.87, out), 2.86, 3.)
    # The steps, and the way through the door.
    parts.fill(wall.before(a, b, deep+lower), 0., BASE)
    parts.fill(wall.before(u-.6, u+.6, 1.2), 0., 2.3)
    z = 2.35
    v = min(u+.78, wall.length-.1)
    parts.box(('metal', '#2f2d2c'), wall, (v, v+.09), (0, .1), (z, z+.2))
    parts.box(('lamp', '#fff1d8'), wall, (v+.01, v+.08), (.02, .108), (z+.03, z+.12))


def _eaves(roofs):
    """Horizontal lower edges of the covering: (start, end, outward)."""
    found = []
    for spec in roofs:
        covering = spec.group_names.index('covering')
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        for face, group in zip(spec.faces, spec.face_groups):
            if group != covering:
                continue
            ring = [points[i] for i in face]
            low = min(p[2] for p in ring)
            if max(p[2] for p in ring)-low < .02:
                continue
            for a, b in zip(ring, ring[1:]+ring[:1]):
                if a[2]-low < 1e-4 and b[2]-low < 1e-4 and math.dist(a, b) > .3:
                    c = tuple(sum(p[k] for p in ring)/len(ring) for k in (0, 1, 2))
                    size = math.dist(a, b)
                    n = (b[1]-a[1])/size, (a[0]-b[0])/size
                    if (c[0]-a[0])*n[0]+(c[1]-a[1])*n[1] > 0:
                        a, b, n = b, a, (-n[0], -n[1])
                    run = math.dist(c[:2], a[:2]) and abs((c[0]-a[0])*n[0]+(c[1]-a[1])*n[1])
                    found.append((a, b, n, (c[2]-low)/run))
    return found


def _gutters(parts, roofs, storeys, tops, style, site, seed, floors, entrance, voids, garage):
    material, feet = ('plastic', style.gutter, style.grime), []
    for index, (a, b, n, pitch) in enumerate(_eaves(roofs)):
        eave = Wall(a[:2], b[:2])
        z = a[2]-.05
        # Half round channel with thickness, hanging just outside the edge.
        inside, outside = ([(.06-q*math.cos(t), -q*math.sin(t)) for t in (math.pi*k/8 for k in range(9))] for q in (.058, .064))
        parts.prism(material, [eave.point(0, n, z+y) for n, y in outside+inside[::-1]], (eave.u[0]*eave.length, eave.u[1]*eave.length, 0.))
        for u in (0., eave.length-.004):
            parts.prism(material, [eave.point(u, n, z+y) for n, y in inside], (eave.u[0]*.004, eave.u[1]*.004, 0.))
        # Snow guards: small metal angles in a row above the eave.
        if style.roof[0] in ('slate', 'seam'):
            count = int(eave.length/.45)
            for k in range(1, count):
                u, up = eave.length*k/count, .55+(.18 if k % 2 else 0)
                if not up+.1 < u < eave.length-up-.1:
                    continue
                parts.box(('metal', '#2c2c2d'), eave, (u-.02, u+.02), (-up-.02, -up), (a[2]+pitch*up-.01, a[2]+pitch*up+.05))
        if eave.length < 1.6:
            continue
        high = min(range(len(storeys)), key=lambda k: abs(tops[k]-a[2]))
        walls = floors[high][0]
        r = chance(seed, f'pipe {index}')
        ends = [(.35, 1), (eave.length-.35, -1)]
        if entrance[0].n[0]*n[0]+entrance[0].n[1]*n[1] > .9:
            ends.sort(key=lambda e: -math.dist(eave.point(e[0], 0, 0)[:2], entrance[0].point(entrance[1], 0, 0)[:2]))
        elif r.random() < .5:
            ends.reverse()
        # At an end of the gutter, or else as near to one as something leaves it room.
        for u in (u+turn*.4*k for k in range(int(eave.length/2/.4)+1) for u, turn in ends):
            top = eave.point(u, .06, z-.05)
            wall = max((w for w in walls if w.n[0]*n[0]+w.n[1]*n[1] > .95), key=lambda w: w.length, default=None)
            if wall is None:
                break
            along = (top[0]-wall.a[0])*wall.u[0]+(top[1]-wall.a[1])*wall.u[1]
            along = min(max(along, .1), wall.length-.1)
            if any(o.wall is wall and abs(along-o.u) < o.width/2+.12 for o in floors[high][1]):
                continue
            if garage and high and carries(garage.wall, wall, along):
                p = wall.point(along, 0, 0)
                if garage.start-.1 < (p[0]-garage.wall.a[0])*garage.wall.u[0]+(p[1]-garage.wall.a[1])*garage.wall.u[1] < garage.end+.1:
                    continue
            # Nor does it hang free before an entrance or a balcony that is set back.
            if any(k <= high and edge.n[0]*wall.n[0]+edge.n[1]*wall.n[1] > .9 and -.1 < _along(edge, wall.point(along, 0, 0)) < edge.length+.1 for edge, k in voids):
                continue
            if high and any(alike(o.wall, wall) and math.dist(o.wall.point(o.u, 0, 0)[:2], wall.point(along, 0, 0)[:2]) < o.width/2+.12
                            for _, others, _ in floors[:high] for o in others):
                continue
            across = math.dist(top[:2], wall.point(along, .06, 0)[:2])
            if across > 1.2:
                continue
            head = top[2]-.12-.25*across
            # It ends on the roof of a lower storey or goes down to the ground.
            under = [q+.1 for q in parts.roofs_at(wall.point(along, .06, 0)[:2]) if q < head-.6]
            if not under and high and not all(any(carries(v, wall, along) for v in _walls(storeys[k])) for k in range(high)):
                continue
            foot = max(under, default=.05)
            if not parts.clear(wall.before(along-.045, along+.045, .1), foot, head):
                continue
            parts.fill(wall.before(along-.045, along+.045, .1), foot, head)
            # The box below the gutter that gathers the rain.
            parts.box(material, eave, (u-.07, u+.07), (.0, .12), (z-.17, z-.045))
            parts.tube(material, [top, (top[0], top[1], top[2]-.08), wall.point(along, .06, head), wall.point(along, .06, foot)], .031, 10)
            feet += [(w, along_wall(w, wall, along), .05) for w in floors[0][0] if foot < 1. and carries(w, wall, along)]
            for k in range(1, int((head-foot)/.95)+1):
                parts.box(material, wall, (along-.036, along+.036), (0, .04), (head-.95*k, head-.95*k+.025))
            break
    return feet
