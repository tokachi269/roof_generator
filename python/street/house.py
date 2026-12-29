# SPDX-License-Identifier: GPL-3.0-or-later
"""One house: walls, windows, balcony, gutters and equipment around given storeys."""
from dataclasses import dataclass
import math

from roof_generator.core.footprint import area

from . import chance
from .parts import Parts, Wall
from .rooms import plan_rooms, program_of
from .windows import Window, door, window

BASE = .4            # top of the foundation
FLOOR = .58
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
    """Parts of the house and its entrance: (wall frame, middle along it)."""
    parts = Parts()
    ground = garage.ground if garage else storeys[0]
    # Upper walls stand on these; a garage only takes away what is below them.
    carry = [_walls(o) for o in storeys]
    floors, balconies, stairs = [], [], None
    for k, outline in enumerate((ground, *storeys[1:])):
        name = ('ground', 'upper')[k] if k < 2 else f'storey {k}'
        rooms = plan_rooms(outline, program_of(k, len(storeys), area(outline)), site.sun, site.road, chance(seed, name), stairs)
        ring = next(r for r in rooms if r.kind == 'stairs').outline
        stairs = tuple(sum(p[j] for p in ring)/len(ring) for j in (0, 1))
        r = chance(seed, 'windows' if k == 0 else f'{name} windows')
        if k == 0:
            walls = _walls(ground)
            openings, entrance = _ground_openings(rooms, walls, style, site, r)
        else:
            walls = carry[k]
            lower_roof = {i: _roof_at(w, roofs, tops[k]-.8)+.12 for i, w in enumerate(walls) if not _shared(w, carry[k-1])}
            openings, balcony = _upper_openings(rooms, walls, style, site, r, lower_roof, tops[k-1]+STOREY)
            if balcony:
                balconies.append((*balcony, tops[k-1]))
        floors.append((walls, openings, k))
    below = floors[0][0]
    upper = len(storeys) > 1
    recess = None
    # Where the steps have no room before the wall the door stands back in it.
    tight = site.own(entrance[0].point(entrance[1], 0, 0)[:2], entrance[0].n) < 1.4
    if upper and any(_shared(w, [entrance[0]]) for w in floors[1][0]) and (tight or chance(seed, 'recess').random() < .75):
        recess = _recess(below, floors[0][1], entrance)
        if recess:
            floors[0] = recess[0], floors[0][1], 0
            entrance = recess[1]
    wall = (*style.walls, style.grime)
    second = (*style.second, style.grime) if style.second else wall
    for walls, openings, storey in floors:
        bottom, top = (BASE, tops[0]) if not storey else (tops[storey-1]-.25, tops[storey])
        for i, w in enumerate(walls):
            material = second if (style.second_place == 'ground' and not storey) or (
                style.second_place == 'porch' and recess and w is entrance[0]) or (
                style.second_place == 'sides' and w.n[0]*site.road[0]+w.n[1]*site.road[1] < .7) or (
                style.second_place == 'entrance' and w.n[0]*entrance[0].n[0]+w.n[1]*entrance[0].n[1] > .9) else wall
            bottom_here = tops[storey-1] if storey and _shared(w, carry[storey-1]) else bottom
            holes = [((o.u-o.width/2, o.u+o.width/2), (o.z, o.z+o.height)) for o in openings if o.wall is w]
            parts.wall(material, w, (bottom_here, top), holes, sources=_sources(w, storey, floors, tops, style.roofs == ('flat',)))
            for o in openings:
                if o.wall is w:
                    if o.kind == 'door':
                        door(parts, o, style)
                    else:
                        window(parts, o, style, chance(seed, f'{storey}/{i}/{o.u:.1f}'))
                        if style.canopy and not storey and o.kind == 'slide' and o.width > 1. and not any(
                                b[0].n == w.n and b[1] < o.u < b[2] for b in balconies if _covers(b[0], w)):
                            canopy(parts, w, o.u-o.width/2-.12, o.u+o.width/2+.12, o.z+o.height+.08, .38, style)
            if not storey:
                if style.second_place == 'door' and w is entrance[0]:
                    _facing(parts, second, w, entrance[1], [o for o in openings if o.wall is w])
                parts.wall(('concrete', '#a5a39c', style.worn), _inset(w, .02), (0, BASE))
                # Drip edge between wall and foundation.
                parts.box(('metal', style.sash, style.worn), w, (-.012, w.length+.012), (0, .012), (BASE-.012, BASE+.01))
                if style.band and (not upper or any(_covers(a, w) for a in carry[1])):
                    parts.box(('paint', style.band), w, (-.03, w.length+.03), (-.01, .03), (tops[0]-.2, tops[0]))
            if style.walls[0] == 'siding':
                _corner(parts, w, material[1], bottom_here, top)
    if recess:
        edge, spot = recess[2], recess[3]
        front = second if style.second_place not in ('', 'door', 'sides') else wall
        parts.wall(front, edge, (tops[0]-.3, tops[0]))
        for u in ((0, .1), (edge.length-.1, edge.length)):
            parts.box(front, edge, u, (-.9, 0), (tops[0]-.3, tops[0]-.02))
        parts.polygon(('paint', '#cfcbc1'), spot[::-1], tops[0]-.28)
    if garage:
        _garage(parts, garage, second if style.second_place in ('ground', 'entrance') else wall,
                second if style.second_place == 'ground' else wall, tops[0])
    for balcony in balconies:
        _balcony(parts, *balcony, style, second if style.second_place in ('ground', 'balcony') else wall, site)
    if style.roofs == ('flat',):
        _parapet(parts, storeys, tops, style, wall)
    _porch(parts, entrance, style, [b for b in balconies if b[3] == tops[0]], recess, site,
           not recess and garage and not _shared(entrance[0], carry[0]))
    _gutters(parts, roofs, storeys, tops, style, site, seed, floors, entrance, recess, garage)
    meter = _equipment(parts, floors, style, site, seed, tops, entrance)
    if chance(seed, 'aerial').random() < (.6 if style.year < 2011 else .15):
        _aerial(parts, roofs, chance(seed, 'aerial place'))
    if chance(seed, 'solar').random() < style.solar:
        _solar(parts, roofs, site.sun)
    return parts, entrance, meter


def canopy(parts, w, u0, u1, z, out, style):
    """Small sheet-metal roof on the wall, sloping away from it."""
    sheet, fall, thick = ('tin', style.canopy, style.grime), .3*out, .035
    rear, edge = z+fall, z
    top = [(u0, 0, rear+thick), (u0, out, edge+thick), (u1, out, edge+thick), (u1, 0, rear+thick)]
    low = [(u, n, h-thick) for u, n, h in top]
    parts.face(sheet, *(w.point(*p) for p in top))
    parts.face(('paint', style.trim, style.grime), *(w.point(*p) for p in low[::-1]))
    for a, b in ((0, 1), (1, 2), (2, 3)):
        parts.face(sheet, *(w.point(*p) for p in (low[a], low[b], top[b], top[a])))
    for u in (u0+.03, u1-.06):
        parts.face(('paint', style.trim, style.grime), *(w.point(u, n, h) for n, h in ((0, rear), (0, rear-.16), (out*.6, edge+fall*.4-.02))))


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
            if not _covers(v, w):
                continue
            a, b = sorted((p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1] for p in (v.a, v.b))
            if k > storey:
                found += [(a+o.u-o.width/2, a+o.u+o.width/2, o.z, True) for o in openings if o.wall is v]
            if flat and not any(_shared(v, [x]) for x in (floors[k+1][0] if k+1 < len(floors) else ())):
                found.append((a, b, tops[k]+PARAPET, False))
    return found


PARAPET = .38


def _parapet(parts, storeys, tops, style, wall, high=PARAPET, thick=.14):
    """The walls of a house with a flat roof end in a metal cap above it."""
    for k, outline in enumerate(storeys):
        above = _walls(storeys[k+1]) if k+1 < len(storeys) else ()
        for w in _walls(outline):
            if _shared(w, above):
                continue
            parts.box(wall, w, (-.012, w.length+.012), (-thick, .012), (tops[k]-.2, tops[k]+high))
            parts.box(('metal', style.trim), w, (-.03, w.length+.03), (-thick-.02, .03), (tops[k]+high, tops[k]+high+.05))


def _recess(walls, openings, entrance, depth=.91):
    """Set the entrance back below the upper storey, at a corner if it is near one.

    Returns the new walls, the entrance on them, the old wall line above and the area.
    """
    front, u = entrance
    i = next(k for k, w in enumerate(walls) if w is front)
    before, after = walls[i-1], walls[(i+1) % len(walls)]
    near = [o for o in openings if o.wall is front and abs(o.u-u) < o.width/2+1.05]
    start = min(o.u-o.width/2 for o in near)-.22
    end = max(o.u+o.width/2 for o in near)+.22
    if any(o.wall is front and o not in near and o.u-o.width/2 < end+.1 and o.u+o.width/2 > start-.1 for o in openings):
        return None

    def square(side, last):
        free = all(not (o.u+o.width/2 > side.length-depth-.15 if last else o.u-o.width/2 < depth+.15) for o in openings if o.wall is side)
        return free and side.length > depth+1 and abs(side.u[0]*front.u[0]+side.u[1]*front.u[1]) < .02
    left, right = start < .9 and square(before, True), end > front.length-.9 and square(after, False)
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
    return result, (back, u-start), front.part(start, end), (p, q, b, a)


def _shorter(wall, start, end, openings, but=()):
    part = wall.part(start, end)
    for o in openings:
        if o.wall is wall and o not in but and start <= o.u <= end:
            o.wall, o.u = part, o.u-start
    return part


def _walls(outline):
    return [Wall(a, b) for a, b in zip(outline, outline[1:]+outline[:1])]


def _shared(w, walls):
    """The wall stands directly on a wall of the lower storey."""
    return any(_covers(w, v) for v in walls)


def _covers(w, v):
    offsets = [((p[0]-v.a[0])*v.n[0]+(p[1]-v.a[1])*v.n[1]) for p in (w.a, w.b)]
    middle = ((w.a[0]+w.b[0])/2-v.a[0])*v.u[0]+((w.a[1]+w.b[1])/2-v.a[1])*v.u[1]
    return max(map(abs, offsets)) < .02 and 0 < middle < v.length and w.n[0]*v.n[0]+w.n[1]*v.n[1] > .99


def _carries(w, v, u):
    """The wall w has the point u of the wall v below or on it."""
    x, y, _ = v.point(u, 0, 0)
    along, off = ((x-w.a[0])*d[0]+(y-w.a[1])*d[1] for d in (w.u, w.n))
    return abs(off) < .02 and 0 < along < w.length and w.n[0]*v.n[0]+w.n[1]*v.n[1] > .99


def _roof_at(w, roofs, below):
    """How high the roofs of lower storeys rise at the wall."""
    points = [tuple(a+b for a, b in zip(v, s.location)) for s in roofs for v in s.vertices]
    return max((z for x, y, z in points if z < below and abs((x-w.a[0])*w.n[0]+(y-w.a[1])*w.n[1]) < .25
                and -.5 < (x-w.a[0])*w.u[0]+(y-w.a[1])*w.u[1] < w.length+.5), default=0.)


def _inset(w, depth):
    return Wall(w.point(depth, -depth, 0)[:2], w.point(w.length-depth, -depth, 0)[:2])


def _corner(parts, w, color, bottom, top):
    for u in ((0, .04), (w.length-.04, w.length)):
        parts.box(('paint', color), w, u, (0, .012), (bottom, top))


class _Row:
    """Windows on the walls of a storey without overlaps."""
    def __init__(self, walls, style, site, base, sills=None):
        self.walls, self.style, self.site, self.base = walls, style, site, base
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

    def add(self, part, size, kind, where=.5, z=None, margin=.2, **more):
        """The largest of the sizes that still has room; None without one."""
        i, a, b = part
        w = self.walls[i]
        a, b = max(a, .28), min(b, w.length-.28)
        for width, height in size if isinstance(size[0], tuple) else (size,):
            if b-a < width+margin or self.head-height < self.sills.get(i, 0.):
                continue
            u = a+(margin+width)/2+(b-a-margin-width)*where
            for shift in (0., .3, -.3, .6, -.6, .9, -.9):
                v = u+shift
                if not a+width/2 <= v <= b-width/2:
                    continue
                if all(abs(v-o) > (width+k)/2+.18 for o, k in self.used.get(i, ())):
                    self.used.setdefault(i, []).append((v, width))
                    base = self.head-height if z is None else z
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


def _ground_openings(rooms, walls, style, site, r):
    row = _Row(walls, style, site, FLOOR)
    entrance = None
    room = next(x for x in rooms if x.kind == 'entrance')
    for part in sorted(room.walls, key=lambda p: -(walls[p[0]].n[0]*site.road[0]+walls[p[0]].n[1]*site.road[1])*4-(p[2]-p[1])):
        w = row.add(part, ((1.24, 2.3), (.94, 2.3)) if style.door else ((1.69, 2.1), (1.24, 2.1)), 'door', r.choice((.35, .5, .65)), z=BASE, margin=.1)
        if w:
            entrance = w.wall, w.u
            if style.small[0][2] == 'casement':
                row.add(part, (.365, 1.17), 'casement', r.choice((0., 1.)), glass='frosted', margin=.1)
            break
    if entrance is None:
        raise ValueError('the entrance has no outer wall')
    grille = {'grille': style.grille} if style.grille else {}
    for room in rooms:
        parts = row.rank(room)
        if room.kind in ('living', 'tatami') and parts:
            open_side = [p for p in parts if row.clear(p[0], (p[1]+p[2])/2) > 1.1] or parts
            row.add(open_side[0], TERRACE, 'slide', .5, shutter=style.shutter)
            for part in [p for p in parts if p is not open_side[0]][:2]:
                if row.clear(part[0], (part[1]+part[2])/2) > 1.3:
                    row.add(part, WAIST, 'slide', r.choice((.35, .5, .65)), shutter=style.shutter if r.random() < .6 else '',
                            **(grille if r.random() < .3 else {}))
                else:
                    row.small(part, r, **grille)
        elif room.kind == 'bedroom' and parts:
            row.add(parts[0], WAIST, 'slide', r.choice((.35, .5, .65)), shutter=style.shutter, **(grille if r.random() < .4 else {}))
        elif room.kind == 'bath' and parts:
            row.add(parts[-1], (.74, .77), 'slide', .5, glass='frosted', **grille)
        elif room.kind == 'wash' and parts:
            row.add(parts[-1], (.64, .77), 'slide', .5, glass='frosted', **grille)
        elif room.kind == 'toilet' and parts:
            row.add(parts[-1], ((.405, .77) if style.small[0][2] == 'casement' else (.64, .5)),
                    style.small[0][2], .5, glass='frosted', **grille)
        elif room.kind == 'stairs' and parts and style.small[0][2] == 'casement':
            row.add(parts[-1], (.365, .97), 'casement', .5)
    row.face_the_road(rooms, r)
    return row.found, entrance


def _upper_openings(rooms, walls, style, site, r, lower_roof, floor):
    row = _Row(walls, style, site, floor, lower_roof)
    balcony = None
    rooms = sorted(rooms, key=lambda x: (x.kind not in ('bedroom', 'living'), -area(x.outline)))
    for room in rooms:
        parts = row.rank(room)
        if room.kind in ('bedroom', 'living') and parts:
            first = True
            for part in parts[:2]:
                i, a, b = part
                if balcony and balcony[0] is walls[i] and first and a < balcony[2]+1.5 and b > balcony[1]-1.5:
                    # A second garden door lengthens the balcony.
                    if row.add(part, TERRACE[1:], 'slide', .5, shutter=style.shutter):
                        balcony = walls[i], max(min(a, balcony[1]), 0.), min(max(b, balcony[2]), walls[i].length)
                        first = False
                        continue
                sunny = walls[i].n[0]*site.sun[0]+walls[i].n[1]*site.sun[1] > .6
                room_out = row.clear(i, (a+b)/2)
                if first and balcony is None and i not in lower_roof and room_out > 1.75 and (sunny or room_out > 3) and b-a > 2.1 \
                        and site.own(walls[i].point((a+b)/2, 0, 0)[:2], walls[i].n) > .7:
                    w = row.add(part, TERRACE[1:], 'slide', .5, shutter=style.shutter)
                    if w:
                        reach = min(b, walls[i].length) if b-a < 4.6 else a+3.64
                        balcony = walls[i], max(a, 0.), reach
                elif first:
                    bay = style.bay and r.random() < style.bay and i not in lower_roof and room_out > 1.2
                    row.add(part, WAIST if i not in lower_roof else WAIST[1:3], 'bay' if bay else 'slide', r.choice((.4, .5, .6)),
                            shutter=style.shutter if r.random() < .35 and not bay else '')
                elif r.random() < .85:
                    row.small(part, r)
                first = False
        elif room.kind == 'toilet' and parts:
            row.add(parts[-1], (.405, .77) if style.small[0][2] == 'casement' else (.64, .5), style.small[0][2], .5, glass='frosted')
        elif room.kind == 'stairs' and parts:
            row.small(parts[-1], r)
    row.face_the_road(rooms, r)
    return row.found, balcony


def _balcony(parts, wall, a, b, top, style, material, site):
    """Up to the edge of the lot where the house stands close to it."""
    depth = min(.95, *(site.own(wall.point(u, 0, 0)[:2], wall.n)-.08 for u in (a, b)))
    floor, rail = top+.02, 1.12
    if style.balcony == 'panel':
        # Upright boards of dull glass between posts on a low wall.
        metal, low = ('metal', style.sash, style.worn), .3
        for u, v, n, m in ((a, a+.1, 0, depth), (b-.1, b, 0, depth), (a, b, depth-.1, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+low))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.34, floor-.1))
        for start, end, line in ((a, b, Wall(wall.point(a, depth-.05, 0)[:2], wall.point(b, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(a+.05, 0, 0)[:2], wall.point(a+.05, depth-.05, 0)[:2])),
                                 (0, depth-.05, Wall(wall.point(b-.05, 0, 0)[:2], wall.point(b-.05, depth-.05, 0)[:2]))):
            posts = max(1, round(line.length/.95))
            for k in range(posts+1):
                u = (line.length-.04)*k/posts
                parts.box(metal, line, (u, u+.04), (-.02, .02), (floor+low, floor+rail))
            parts.box(metal, line, (0, line.length), (-.03, .03), (floor+rail, floor+rail+.04))
            parts.face(('glass', 'frosted'), *(line.point(u, 0, z) for u, z in ((0, floor+low+.04), (line.length, floor+low+.04), (line.length, floor+rail-.03), (0, floor+rail-.03))))
    elif style.balcony == 'wall':
        for u, v, n, m in ((a, a+.13, 0, depth), (b-.13, b, 0, depth), (a, b, depth-.13, depth)):
            parts.box(material, wall, (u, v), (n, m), (floor-.32, floor+rail))
        parts.box(('metal', style.sash, style.worn), wall, (a-.015, b+.015), (depth-.145, depth+.015), (floor+rail, floor+rail+.035))
        for u in ((a-.015, a+.145), (b-.145, b+.015)):
            parts.box(('metal', style.sash, style.worn), wall, u, (0, depth), (floor+rail, floor+rail+.035))
        parts.box(('paint', '#cfcbc1'), wall, (a+.02, b-.02), (0, depth-.02), (floor-.34, floor-.1))
        parts.tube(('metal', '#b9b8b3'), [wall.point(u, depth-.07, floor+rail+z) for u, z in ((a+.25, .03), (a+.25, .16), (b-.25, .16), (b-.25, .03))], .017, 8)
    else:
        metal = ('tin', style.rail, style.grime) if style.rail else ('metal', style.sash, style.worn)
        parts.box(('paint', '#b8b4aa'), wall, (a, b), (0, depth), (floor-.12, floor))
        for z in (floor+.08, floor+rail-.04):
            parts.box(metal, wall, (a, b), (depth-.04, depth), (z, z+.05))
            for u in (a, b-.04):
                parts.box(metal, wall, (u, u+.04), (0, depth), (z, z+.05))
        count = int((b-a)/.115)
        for k in range(count+1):
            u = a+(b-a-.02)*k/count
            parts.box(metal, wall, (u, u+.02), (depth-.03, depth-.01), (floor+.1, floor+rail))
        for u in (a, b-.02):
            for k in range(1, 8):
                parts.box(metal, wall, (u, u+.02), (depth*k/8, depth*k/8+.02), (floor+.1, floor+rail))
        for u in (a, b-.06):
            parts.box(metal, wall, (u, u+.06), (depth-.07, depth-.01), (.1, floor))
    # Arms for the laundry pole and the pole itself.
    z, long = floor+1.28, min(b-a-.5, 2.7)
    a, b = (a+b-long)/2, (a+b+long)/2
    for u in (a+.4, b-.4):
        parts.box(('metal', SILVER), wall, (u, u+.03), (0, .55), (z, z+.03))
    parts.tube(('metal', '#c4c6c6'), [wall.point(u, .48, z+.045) for u in (a+.2, b-.2)], .016, 8)


SILVER = '#a9aaa6'


def _porch(parts, entrance, style, balconies, recess, site, indoors):
    wall, u = entrance
    tiles = 'tiles', '#a39a8c' if style.year >= 2001 else '#8f857a'
    room = site.own(wall.point(u, 0, 0)[:2], wall.n)-.05
    # Beside the car a small step has to do.
    deep = .35 if indoors else min(1.15, room-.3)
    # A side wall of the house or the garage may stand beside a door that is set back.
    a, b = (max(u-1., 0.), min(u+1., wall.length)) if recess or room < 1.45 else (u-1., u+1.)
    parts.box(tiles, wall, (a, b), (0, deep), (0, BASE-.04))
    parts.box(tiles, wall, (a, b), (deep, deep+.3), (0, .2))
    covered = recess or indoors or any(b[0].n == wall.n and b[1] < u < b[2] for b in balconies)
    if not covered:
        out = min(.9, room)
        if style.canopy:
            canopy(parts, wall, u-.9, u+.9, 2.8, out, style)
        else:
            parts.box(('paint', style.trim, style.grime), wall, (u-.85, u+.85), (0, out), (2.86, 2.98))
            parts.box(('metal', style.sash, style.worn), wall, (u-.87, u+.87), (0, out+.02), (2.98, 3.))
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


def _gutters(parts, roofs, storeys, tops, style, site, seed, floors, entrance, recess, garage):
    material = 'plastic', style.gutter, style.grime
    for index, (a, b, n, pitch) in enumerate(_eaves(roofs)):
        eave = Wall(a[:2], b[:2])
        z = a[2]-.05
        # Half round channel with thickness, hanging just outside the edge.
        profile = [(.06-.058*math.cos(t), -.058*math.sin(t)) for t in (math.pi*k/8 for k in range(9))]
        for (p, q), (s, t) in zip(profile, profile[1:]):
            for grow in (0, .006):
                ring = [eave.point(u, .06+(x-.06)*(1+grow*17), z+y*(1+grow*17)) for u, x, y in ((0, p, q), (eave.length, p, q), (eave.length, s, t), (0, s, t))]
                parts.face(material, *ring)
        for u in (0, eave.length):
            parts.face(material, *(eave.point(u, p, z+q) for p, q in profile))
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
        for u, turn in ends:
            top = eave.point(u, .06, z-.05)
            wall = max((w for w in walls if w.n[0]*n[0]+w.n[1]*n[1] > .95), key=lambda w: w.length, default=None)
            if wall is None:
                break
            along = (top[0]-wall.a[0])*wall.u[0]+(top[1]-wall.a[1])*wall.u[1]
            along = min(max(along, .1), wall.length-.1)
            if any(o.wall is wall and abs(along-o.u) < o.width/2+.12 for o in floors[high][1]):
                continue
            if garage and high and _carries(garage.wall, wall, along):
                p = wall.point(along, 0, 0)
                if garage.start-.1 < (p[0]-garage.wall.a[0])*garage.wall.u[0]+(p[1]-garage.wall.a[1])*garage.wall.u[1] < garage.end+.1:
                    continue
            if recess and recess[2].n[0]*wall.n[0]+recess[2].n[1]*wall.n[1] > .9:
                p = wall.point(along, 0, 0)
                if -.1 < (p[0]-recess[2].a[0])*wall.u[0]+(p[1]-recess[2].a[1])*wall.u[1] < recess[2].length+.1:
                    continue
            if high and any(o.wall.n == wall.n and math.dist(o.wall.point(o.u, 0, 0)[:2], wall.point(along, 0, 0)[:2]) < o.width/2+.12
                            for _, others, _ in floors[:high] for o in others):
                continue
            foot = .05
            for k in range(high):
                if not _shared(wall, _walls(storeys[k])):
                    foot = tops[k]+.75
            head = top[2]-.12-.25*math.dist(top[:2], wall.point(along, .06, 0)[:2])
            parts.tube(material, [top, (top[0], top[1], top[2]-.08), wall.point(along, .06, head), wall.point(along, .06, foot)], .031, 10)
            for k in range(1, int((head-foot)/.95)+1):
                parts.box(material, wall, (along-.036, along+.036), (0, .04), (head-.95*k, head-.95*k+.025))
            break


def _equipment(parts, floors, style, site, seed, tops, entrance):
    """Meters, hoods and air conditioning where the wall is free of windows.

    Returns the upper end of the pipe that rises from the electricity meter."""
    r = chance(seed, 'equipment')
    walls, openings, _ = floors[0]

    def free(w, storey, half, wanted, low=.4):
        here = [o for o in floors[storey][1] if o.wall is w]
        spots = [w.length*k/24 for k in range(1, 24)]
        spots = [u for u in spots if half+.1 < u < w.length-half-.1 and all(abs(u-o.u) > o.width/2+half+.06 for o in here)]
        if w is entrance[0]:
            spots = [u for u in spots if abs(u-entrance[1]) > 1.+half]
        return min(spots, key=lambda u: abs(u-wanted), default=None)

    facing = sorted(walls, key=lambda w: -(w.n[0]*site.road[0]+w.n[1]*site.road[1]))
    meter = None
    for w in facing[:2]:
        u = free(w, 0, .12, entrance[1]+1.3 if w is entrance[0] else w.length*.2)
        if u is None:
            continue
        parts.box(('plastic', '#d8d4c8'), w, (u-.09, u+.09), (0, .11), (1.72, 2.04))
        parts.box(('glass', 'dark'), w, (u-.055, u+.055), (.11, .114), (1.86, 1.98))
        high = max(top for (row, _, _), top in zip(floors, tops) if any(_carries(v, w, u) for v in row))
        meter = w.point(u, .03, high-.5)
        parts.tube(('plastic', '#cfcabd'), [w.point(u, .03, 2.04), meter], .014, 8)
        break
    sides = sorted(walls, key=lambda w: w.n[0]*site.sun[0]+w.n[1]*site.sun[1])
    for w in sides[:2]:
        for k in range(r.randint(1, 3)):
            u, z = r.uniform(.5, w.length-.5), r.choice((2.72, 2.78, 5.5))
            storey = 1 if z > 4 and len(floors) > 1 else 0
            if z > 4 and (storey == 0 or not _shared(floors[1][0][min(walls.index(w), len(floors[1][0])-1)], walls)):
                continue
            if any(o.wall is (floors[storey][0][walls.index(w)] if walls.index(w) < len(floors[storey][0]) else None) and abs(o.u-u) < o.width/2+.2 and o.z+o.height > z-.15 for o in floors[storey][1]):
                continue
            _hood(parts, w, u, z, r.choice((.06, .085)), '#b8b7b2' if style.year < 2001 else style.sash)
        u = free(w, 0, .25, r.uniform(.3, .7)*w.length)
        if u is not None and w is sides[0]:
            _heater(parts, w, u)
    count = 0
    for storey, (row, _, _) in enumerate(floors):
        for w in sorted(row, key=lambda w: -(w.n[0]*site.sun[0]+w.n[1]*site.sun[1]))[:3]:
            if count > 2 or r.random() > .75 or site.clear(w.point(w.length/2, 0, 0)[:2], w.n) < .7:
                continue
            on = next((v for v in walls if _covers(w, v)), None)
            if on is None:
                continue
            u = free(w, storey, .42 if storey == 0 else .1, r.choice((.12, .88))*w.length)
            if u is None:
                continue
            count += 1
            base = on.point(0, 0, 0)
            along = (w.point(u, 0, 0)[0]-base[0])*on.u[0]+(w.point(u, 0, 0)[1]-base[1])*on.u[1]
            if any(o.wall is on and abs(o.u-along) < o.width/2+.45 and o.z < .9 for o in openings) or (on is entrance[0] and abs(along-entrance[1]) < 1.6):
                continue
            high = tops[storey-1]+.05 if storey else 0
            if storey and r.random() < .35 and free(w, storey, .5, u) == u and site.clear(w.point(u, 0, 0)[:2], w.n) < 3.:
                # No room on the ground: on a bracket beside the window.
                _cooler(parts, w, u, tops[storey]-.95, high)
                continue
            _cooler(parts, on, along, 2.35 if storey == 0 else tops[storey]-.95)
    return meter


def _aerial(parts, roofs, r):
    """Television aerial on a mast with guy wires."""
    x, y, z = max((tuple(a+b for a, b in zip(v, s.location)) for s in roofs for v in s.vertices), key=lambda p: (round(p[2], 2), p[0]))
    metal, top = ('metal', '#a7a9a8'), z+r.uniform(1.2, 1.9)
    x -= .4
    parts.tube(metal, [(x, y, z-.3), (x, y, top)], .016, 8)
    for a in (.6, 2.2, 3.7, 5.3):
        parts.tube(metal, [(x, y, z+.8), (x+1.1*math.cos(a), y+1.1*math.sin(a), z-.35)], .002, 3, False)
    turn = -.6
    c, s = math.cos(turn), math.sin(turn)
    for low, size, count in ((0., .3, 13), (.35, .75, 5)):
        long = 1.25 if count > 5 else 1.
        parts.tube(metal, [(x+c*(t-.4)*long, y+s*(t-.4)*long, top-.05-low) for t in (0, 1)], .009, 6)
        for k in range(count):
            t = (k/(count-1)-.4)*long
            half = size*(.5-.12*k/count)
            parts.tube(metal, [(x+c*t-q*s*half, y+s*t+q*c*half, top-.05-low) for q in (-1, 1)], .004, 5)


def _solar(parts, roofs, sun, wide=1.65, tall=1., margin=.35):
    """Panels in rows on the slope that faces the sun best."""
    best = None
    for spec in roofs:
        covering = spec.group_names.index('covering')
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        for face, group in zip(spec.faces, spec.face_groups):
            if group != covering:
                continue
            ring = [points[i] for i in face]
            n = [sum((p[(k+1) % 3]-q[(k+1) % 3])*(p[(k+2) % 3]+q[(k+2) % 3]) for p, q in zip(ring, ring[1:]+ring[:1])) for k in range(3)]
            size = math.sqrt(sum(x*x for x in n))
            flat = math.hypot(n[0], n[1])
            if size < 1e-6 or n[2] < .5*size or flat < .05*size:
                continue
            value = size*(.6*n[2]+n[0]*sun[0]+n[1]*sun[1])/size
            if best is None or value > best[0]:
                best = value, ring, [x/size for x in n]
    if best is None:
        return
    _, ring, n = best
    flat = math.hypot(n[0], n[1])
    along = -n[1]/flat, n[0]/flat, 0.
    up = n[1]*along[2]-n[2]*along[1], n[2]*along[0]-n[0]*along[2], n[0]*along[1]-n[1]*along[0]
    o = ring[0]
    plane = [tuple(sum((p[k]-o[k])*d[k] for k in range(3)) for d in (along, up)) for p in ring]

    def at(u, v, h):
        return tuple(o[k]+u*along[k]+v*up[k]+h*n[k] for k in range(3))

    def inside(u, v):
        turns = [(b[0]-a[0])*(v-a[1])-(b[1]-a[1])*(u-a[0]) for a, b in zip(plane, plane[1:]+plane[:1])]
        sizes = [math.dist(a, b) for a, b in zip(plane, plane[1:]+plane[:1])]
        return all(t > margin*s for t, s in zip(turns, sizes)) or all(t < -margin*s for t, s in zip(turns, sizes))
    low, high = ([f(p[k] for p in plane) for k in (0, 1)] for f in (min, max))
    columns, rows = int((high[0]-low[0]-2*margin)/wide), int((high[1]-low[1]-2*margin)/tall)
    left = (low[0]+high[0]-columns*wide)/2
    for i in range(min(columns, 7)):
        for j in range(min(rows, 4)):
            u, v = left+i*wide, low[1]+margin+.05+j*tall
            corners = (u+.01, v+.01), (u+wide-.01, v+.01), (u+wide-.01, v+tall-.01), (u+.01, v+tall-.01)
            if not all(inside(*c) for c in corners):
                continue
            parts.face(('panel', '#10141c'), *(at(*c, .11) for c in corners))
            for a, b in zip(corners, corners[1:]+corners[:1]):
                parts.face(('metal', '#2a2b2d'), at(*a, .02), at(*b, .02), at(*b, .112), at(*a, .112))


def _hood(parts, w, u, z, radius, color):
    parts.tube(('metal', color), [w.point(u, 0, z), w.point(u, .05, z), w.point(u, .08, z-.01)], [radius, radius, radius*.7], 14)


def _heater(parts, w, u):
    parts.box(('plastic', '#d6d1c4'), w, (u-.23, u+.23), (0, .2), (1.15, 1.75))
    parts.box(('metal', '#6b6862'), w, (u-.06, u+.06), (.2, .215), (1.6, 1.68))
    for k in (-.12, -.04, .05, .13):
        parts.tube(('plastic', '#cfc9bb'), [w.point(u+k, .1, 1.15), w.point(u+k, .1, .3), w.point(u+k, .0, .22)], .014, 6)


def _cooler(parts, w, u, z, low=0.):
    """Outdoor unit on feet, or on a bracket at the height ``low``; the pipe enters at ``z``."""
    body = 'plastic', '#d2cfc6'
    n = .12
    if low:
        for k in (-.3, .3):
            parts.box(('metal', '#9b9c99'), w, (u+k-.02, u+k+.02), (0, n+.33), (low-.04, low))
            parts.box(('metal', '#9b9c99'), w, (u+k-.02, u+k+.02), (0, .04), (low-.4, low))
    parts.box(body, w, (u-.4, u+.4), (n, n+.29), (low+.08, low+.66))
    for k in (-.3, .3):
        parts.box(('plastic', '#8d8c88'), w, (u+k-.04, u+k+.04), (n-.02, n+.31), (low, low+.08))
    # Fan opening behind concentric wires.
    c = u-.1, low+.37
    parts.tube(('metal', '#1f2021'), [w.point(c[0], n+.291, c[1]), w.point(c[0], n+.293, c[1])], .235, 28)
    for radius in (.05, .09, .13, .17, .21, .238):
        ring = [w.point(c[0]+radius*math.cos(t), n+.3, c[1]+radius*math.sin(t)) for t in (math.pi*k/14 for k in range(29))]
        parts.tube(('plastic', '#c9c6bd'), ring, .003, 4)
    for t in range(6):
        e = math.pi*t/6
        parts.tube(('plastic', '#c9c6bd'), [w.point(c[0]+s*.238*math.cos(e), n+.302, c[1]+s*.238*math.sin(e)) for s in (-1, 1)], .003, 4)
    # Pipe cover on the wall.
    cover = 'plastic', '#d9d3c4'
    v = u+.45
    parts.box(cover, w, (v-.037, v+.037), (0, .06), (low+.55, z))
    parts.box(cover, w, (v-.05, v+.05), (0, .075), (z-.02, z+.1))
    parts.tube(('plastic', '#cbc4b4'), [w.point(v, .05, low+.56), w.point(v, .2, low+.4), w.point(u+.38, .3, low+.35)], .022, 8)
