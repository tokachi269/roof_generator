# SPDX-License-Identifier: GPL-3.0-or-later
"""Lots along a road and everything on them, without Blender."""
from dataclasses import dataclass
import math

from blender_generate_buildings import building_roofs, plan_house

from . import chance
from .house import Site, build_house
from .parts import Parts, Wall
from .roadside import _reach, garden
from .styles import style_of, year_of

TOPS = 3.3, 6.15
WIDTH = 5.
NORTH = .17, .985
DEPTH = 13.6


@dataclass
class Place:
    """One lot; ``front`` is the index of its edge at the road."""
    key: str
    side: int
    row: int
    points: list
    front: int


@dataclass
class House:
    place: Place
    year: int
    roof: str
    storeys: tuple
    plan: dict
    parts: Parts
    props: list
    uses: list
    service: tuple        # where the wires reach the house


def lots(count, seed):
    """Two rows on each side of the road, the second one facing away from it."""
    result = []
    for side in (0, 1):
        for row in (0, 1):
            r = chance(seed, f'lots {side} {row}')
            x, line, lean = 0., 0. if row == 0 else 2*DEPTH+.2, 0.
            for k in range(count):
                w = r.choice((r.uniform(7.2, 9), r.uniform(9, 11.5), r.uniform(9, 12.5)))
                tilt = r.uniform(-.5, .5)
                ring, front = [(x, line), (x+w, line), (x+w+tilt, line+DEPTH), (x+lean, line+DEPTH)], 0
                if row:
                    ring, front = [(p, 2*line-q) for p, q in ring][::-1], 2
                if side:
                    ring, front = [(p, -WIDTH-q) for p, q in ring][::-1], 2-front
                result.append(Place(f'{seed}/{side}/{row}/{k}', side, row, ring, front))
                x, lean = x+w, tilt
    return result


def house_on(place, developed, now, plan=None):
    """The finished house of a lot; ``plan`` keeps it when the lot was edited."""
    key, ring = place.key, tuple(place.points)
    year = year_of(key, developed, now)
    style, r = style_of(year, key), chance(key, 'roof')
    front = Wall(ring[place.front], ring[(place.front+1) % len(ring)])
    building = {
        'name': key, 'seed': r.randrange(1 << 30), 'roofs': _roofs(style, front, r),
        'lot': {'points': place.points, 'roads': {place.front: WIDTH}, 'north': NORTH}, **({'plan': plan} if plan else {}),
        # Low-rise residential zone: half the lot built over, floors as large as the lot.
        'limits': {'coverage': .5, 'floor_area': 1., 'road_gap': chance(key, 'front').choice((1., 1.2, 1.6, 2.5))}}
    building = plan_house(building)
    results = building_roofs(building)
    storeys = tuple(tuple(map(tuple, s['outline'])) for s in building['storeys'])

    def clear(p, d):
        return _reach(ring, p, d)+(WIDTH+2 if d[0]*front.n[0]+d[1]*front.n[1] > .7 else .8)
    specs = [q.spec for _, q in results]
    parts, entrance = build_house(storeys, TOPS, style, Site(clear, (-NORTH[0], -NORTH[1]), front.n), key, specs)
    paint = {'covering': style.roof, 'trim': ('paint', style.trim), 'ridge': ('metal', style.roof[1]),
             'gable': (*style.walls, round(style.grime, 2))}
    for spec in specs:
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        for f, group in zip(spec.faces, spec.face_groups):
            parts.face(paint[spec.group_names[group]], *(points[i] for i in f))
    # Every lot fences its right side, the front rows also the back.
    n = len(ring)
    shared = [i for i in range(n) if i == (place.front+1) % n or (place.row == 0 and i == (place.front+2) % n)]
    props = []
    uses = garden(parts, props, ring, front, storeys[0], entrance, style, key, shared)
    top = max((Wall(a, b) for a, b in zip(storeys[-1], storeys[-1][1:]+storeys[-1][:1])),
              key=lambda w: w.n[0]*front.n[0]+w.n[1]*front.n[1])
    return House(place, year, results[-1][0].roof_type, storeys, building['plan'], parts, props, uses,
                 top.point(top.length*.85, .02, TOPS[len(storeys)-1]-.55))


def _roofs(style, front, r):
    """Roofs in the order in which this house would like them."""
    base = math.atan2(front.u[1], front.u[0])
    eaves, pitch = r.uniform(*style.overhang), r.choice(style.pitch)
    kinds = tuple(dict.fromkeys((r.choice(style.roofs), *style.roofs, 'hip', 'gable')))
    result = []
    # Below a slant plane builders lower the roof and shorten the eaves.
    for slope, longest, lower, low in ((pitch, 1., 'shed', .3), (pitch, 1., 'hip', .3), (pitch, .35, 'hip', .2), (.35, .3, 'shed', .15),
                                       (.3, .2, 'hip', .1), (.25, .1, 'flat', .1)):
        reach = min(eaves, longest)
        for kind in kinds:
            for turn in r.sample(range(4), 4):
                a = base+turn*math.pi/2
                result.append({'roof_type': kind, 'lower_type': lower, 'lower_pitch': low, 'pitch': .15 if kind == 'shed' else slope,
                               'reference_direction': (math.cos(a), math.sin(a)),
                               'finish': {'eave_overhang': reach, 'verge_overhang': reach*.7, 'thickness': .16,
                                          'ridge_width': .2, 'ridge_height': .035}})
    return result


def openings(houses, length):
    """Where cars and people cross the gutter: (side, start, end) along each side."""
    result = []
    for h in houses:
        if h.place.row:
            continue
        ring = h.place.points
        front = Wall(ring[h.place.front], ring[(h.place.front+1) % len(ring)])
        for kind, a, b, _ in h.uses:
            if kind != 'garden':
                p, q = front.point(a, 0, 0)[0], front.point(b, 0, 0)[0]
                result.append((h.place.side, *((p, q) if h.place.side == 0 else (length-p, length-q))))
    return result
