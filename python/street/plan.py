# SPDX-License-Identifier: GPL-3.0-or-later
"""A lot and everything on it, without Blender."""
from dataclasses import dataclass
import math

from blender_generate_buildings import building_roofs, plan_house

from . import chance
from .blocks import length
from .drops import attachments
from .house import Site, build_house
from .parts import Parts, Wall
from .roadside import _reach, garden
from .styles import style_of, year_of

TOPS = 3.3, 6.15
NORTH = .17, .985


@dataclass
class Place:
    """One lot: its outline, the road width at each edge on a road, the edge the house
    faces, and the edges along which this lot and not the neighbour puts the fence."""
    key: str
    points: list
    roads: dict
    front: int
    fenced: list
    street: int           # road of the front edge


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
    attachments: list     # where a service drop may arrive
    meter: tuple          # end of the pipe from the electricity meter, or None


def place_of(lot):
    """The lot of a division as a house sees it."""
    ring = lot.ring
    roads = {i: s.road for i, s in enumerate(ring) if s.road}
    # Of two roads the wider frontage usually gets the door and the car.
    front = max((i for i in roads if ring[i].name[0] != 'corner'), key=lambda i: length(ring, i))
    fenced = [i for i, s in enumerate(ring) if s.name[0] == 'cut' and s.s[0] < s.s[1]]
    return Place(lot.key, [s.a for s in ring], roads, front, fenced, ring[front].name[1])


def house_on(place, developed, now, plan=None):
    """The finished house of a lot; ``plan`` keeps it when the lot was edited."""
    key, ring = place.key, tuple(place.points)
    year = year_of(key, developed, now)
    style, r = style_of(year, key), chance(key, 'roof')
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    front = walls[place.front]
    building = {
        'name': key, 'seed': r.randrange(1 << 30), 'roofs': _roofs(style, front, r),
        'lot': {'points': place.points, 'roads': place.roads, 'north': NORTH}, **({'plan': plan} if plan else {}),
        # Low-rise residential zone: half the lot built over, floors as large as the lot.
        'limits': {'coverage': .5, 'floor_area': 1., 'road_gap': chance(key, 'front').choice((1., 1.2, 1.6, 2.5))}}
    building = plan_house(building)
    results = building_roofs(building)
    storeys = tuple(tuple(map(tuple, s['outline'])) for s in building['storeys'])

    def clear(p, d):
        beyond = [w+2 for i, w in place.roads.items() if d[0]*walls[i].n[0]+d[1]*walls[i].n[1] > .7]
        return _reach(ring, p, d)+max(beyond, default=.8)
    specs = [q.spec for _, q in results]
    parts, entrance, meter = build_house(storeys, TOPS, style, Site(clear, (-NORTH[0], -NORTH[1]), front.n), key, specs)
    paint = {'covering': style.roof, 'trim': ('paint', style.trim), 'ridge': ('metal', style.roof[1]),
             'gable': (*style.walls, round(style.grime, 2))}
    for spec in specs:
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        for f, group in zip(spec.faces, spec.face_groups):
            parts.face(paint[spec.group_names[group]], *(points[i] for i in f))
    props = []
    uses = garden(parts, props, place, storeys[0], entrance, style)
    return House(place, year, results[-1][0].roof_type, storeys, building['plan'], parts, props, uses,
                 attachments(storeys[-1], TOPS[len(storeys)-1]-.5), meter)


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
                               'reference_direction': (math.cos(a), math.sin(a)), 'ridge_along': True,
                               'finish': {'eave_overhang': reach, 'verge_overhang': reach*.7, 'thickness': .16,
                                          'ridge_width': .2, 'ridge_height': .035}})
    return result


def openings(house, lot):
    """Where cars and people cross the gutter: the road and the stretch along it."""
    side = lot.ring[house.place.front]
    size, result = length(lot.ring, house.place.front), []
    for kind, a, b, _ in house.uses:
        if kind != 'garden':
            ends = sorted(side.s[0]+u/size*(side.s[1]-side.s[0]) for u in (a, b))
            result.append((side.name, *ends))
    return result
