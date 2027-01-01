# SPDX-License-Identifier: GPL-3.0-or-later
"""A lot and everything on it, without Blender."""
from dataclasses import dataclass, field
from functools import partial
import math

from blender_generate_buildings import building_roofs, plan_house

from . import chance
from .additions import additions
from .belongings import belongings
from .blocks import area, length
from .district import gas_of, on_street, renewed, storeys_of, year_of
from .drops import attachments, stands
from .house import Site, build_house, garage_in
from .parts import Parts, Wall, within
from .foot import Foot
from .roofing import roofing
from .roadside import GROUND, _reach, cars_on, front_uses, garden, has_parking, open_ground
from .styles import style_of

TOPS = 3.3, 6.15, 9.
NORTH = .17, .985
LARGEST = 1.45   # of the usual ground floors, however large the lot is
SETBACK = 6.     # a lot is this many times as deep as its house stands back, or more
BEND = .1       # a road that leaves a straight line by less is straight for who lives there


@dataclass
class Place:
    """One lot: its corners, the road width at each edge on a road, the edge the house
    faces, and the edges along which this lot and not the neighbour puts the fence. What stands
    along a road that bends a little stands in one line, only the ground follows the ``outline``."""
    key: str
    points: list
    roads: dict
    front: int
    fenced: list
    street: int           # road of the front edge
    size: float           # square metres
    outside: dict         # height of the pavement at each edge on one
    outline: list
    sides: list           # per edge which sides of the lot it takes together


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
    stands: list          # where a pole of the house could stand


@dataclass
class Ground:
    """A lot without a house."""
    place: Place
    kind: str             # 'parking' or 'empty'
    parts: Parts
    props: list
    uses: list


def edges(ring):
    """The sides of a lot by the straight edges they make: sides at a road that bends by less than
    ``BEND`` are one, wherever the road was divided."""
    n = len(ring)
    # A run of sides at roads begins behind a neighbour, or where the outline turns most.
    start = next((i for i in range(n) if ring[i].road and not ring[i-1].road), None)
    if start is None:
        start = max(range(n), key=lambda i: math.dist(ring[i-1].a, ring[i].a)+length(ring, i)-math.dist(ring[i-1].a, ring[(i+1) % n].a))
    runs = []
    for i in ((start+k) % n for k in range(n)):
        if runs and ring[i].road and ring[runs[-1][-1]].road:
            runs[-1].append(i)
        else:
            runs.append([i])
    found = []
    while runs:
        run = runs.pop()
        a, b = ring[run[0]].a, ring[(run[-1]+1) % n].a
        size = math.dist(a, b)
        off, at = max(((abs((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))/size if size > BEND else math.dist(a, p), k)
                       for k, p in ((k, ring[i].a) for k, i in enumerate(run) if k)), default=(0., 0))
        if off > BEND:
            runs += run[:at], run[at:]
        else:
            found.append(run)
    return sorted(found)


def _main(ring, run):
    """What an edge lies on is what most of it lies on."""
    return ring[max(run, key=lambda i: (ring[i].name[0] != 'corner', length(ring, i)))]


def front_side(lot):
    """The side of the lot that its front lies on."""
    place = place_of(lot)
    return _main(lot.ring, place.sides[place.front])


def place_of(lot):
    """The lot of a division as a house sees it."""
    ring, sides = lot.ring, edges(lot.ring)
    main = [_main(ring, run) for run in sides]
    roads = {k: s.road for k, s in enumerate(main) if s.road}
    # Of two roads the wider frontage usually gets the door and the car.
    front = max(roads, key=lambda k: (main[k].name[0] != 'corner', sum(length(ring, i) for i in sides[k])))
    fenced = [k for k, s in enumerate(main) if s.name[0] == 'cut' and s.s[0] < s.s[1]]
    return Place(lot.key, [ring[run[0]].a for run in sides], roads, front, fenced, main[front].name[1], area(ring),
                 {k: s.ground for k, s in enumerate(main) if s.ground}, [s.a for s in ring], sides)


def ground_on(place, district):
    """The lot left open."""
    # Nobody paves land on which only a few cars find room.
    kind = 'parking' if chance(place.key, 'open lot').random() < .6 and 25*cars_on(place) > .34*place.size else 'empty'
    parts, props = Parts(), []
    return Ground(place, kind, parts, props, open_ground(parts, props, place, kind, district))


def house_on(place, district, plan=None, builder=None):
    """The finished house of a lot; ``plan`` keeps it when the lot was edited. ``builder``
    names who built a row of houses, which then share their year and style."""
    key, ring = place.key, tuple(place.points)
    # An edit may turn the front of a corner lot to the other road, but not the age of its house.
    # Towns saved before plans named the street go by the one the house faces.
    street = (plan or {}).get('street') or f"{key.rsplit('/', 1)[0]}/{place.street}"
    year = year_of(builder, district) if builder else year_of(key, district, street)
    district = on_street(district, street)
    style = style_of(year, builder or key, key, district.price, district.upkeep, district.now, renewed(key, year, district))
    r = chance(key, 'roof')
    count = len(plan['storeys']) if plan else storeys_of(key, year, place.size, district)
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]
    front = walls[place.front]
    car = chance(key, 'car').random() < district.cars
    # Whoever has more land than others builds larger on it.
    wanted = tuple(size*min(max(1., place.size/(1.15*district.lot)), LARGEST) for size in district.ground)
    # Nobody steps far back from the road on a lot that is not deep.
    depth = place.size/max(walls[i].length for i in place.roads)
    building = {
        'name': key, 'seed': r.randrange(1 << 30), 'roofs': _roofs(style, front, r),
        'lot': {'points': place.points, 'roads': place.roads, 'north': NORTH}, **({'plan': plan} if plan else {}),
        'elevations': TOPS[:count],
        'limits': {'coverage': district.coverage, 'floor_area': district.floor_area, 'gap': district.gap, 'ground': wanted,
                   **({} if car else {'parking': 0.}),
                   'road_slant': district.road_slant, 'north_height': district.north_height,
                   'road_gap': max(min(district.setback), min(chance(key, 'front').choice(district.setback), depth/SETBACK))}}
    building = plan_house(building)
    results = building_roofs(building)
    storeys = tuple(tuple(map(tuple, s['outline'])) for s in building['storeys'])

    def clear(p, d):
        beyond = [w+2 for i, w in place.roads.items() if d[0]*walls[i].n[0]+d[1]*walls[i].n[1] > .7]
        return _reach(ring, p, d)+max(beyond, default=.8)
    site = Site(clear, partial(_reach, ring), (-NORTH[0], -NORTH[1]), front.n, gas_of(key, year, district, street))
    garage = None
    if car and year >= 1988 and len(storeys) > 1 and not has_parking(front, ring, storeys[0]):
        r = chance(key, 'garage')
        garage = garage_in(storeys[0], site, r) if r.random() < .75 else None
    ground = garage.ground if garage else storeys[0]
    specs = [q.spec for _, q in results]
    parts, entrance, meter, foot, balconies, high = build_house(storeys, TOPS, style, site, key, specs, garage)
    roofing(parts, specs, style, key)
    props = []
    uses = front_uses(front, ring, ground, entrance, car)
    lanes = [[front.point(u, -n, 0)[:2] for u, n in ((a, 0), (b, 0), (b, deep), (a, deep))] for kind, a, b, deep in uses if kind != 'garden']
    foot = Foot(parts, *foot, balconies, lambda p: within(ring, p) and not within(ground, p) and not any(within(lane, p) for lane in lanes))
    additions(parts, foot, GROUND, style, chance(key, 'additions'))
    things = []
    belongings(parts, things, foot, entrance, GROUND, style, district.green, chance(key, 'belongings'), key)
    garden(parts, props, place, ground, entrance, style, year, district, uses, foot, site.sun)
    props += things
    return House(place, year, results[-1][0].roof_type, storeys, {**building['plan'], 'street': street}, parts, props, uses,
                 attachments(storeys[-1], TOPS[len(storeys)-1]-.5, high), meter,
                 stands(front, uses, storeys, [p[1:3] for p in props if p[4] > 1.2]))


def _roofs(style, front, r):
    """Roofs in the order in which this house would like them."""
    base = math.atan2(front.u[1], front.u[0])
    eaves, pitch = r.uniform(*style.overhang), r.choice(style.pitch)
    kinds = tuple(dict.fromkeys((r.choice(style.roofs), *style.roofs, 'hip', 'gable')))
    if style.roofs == ('flat',):
        return [{'roof_type': 'flat', 'finish': {'eave_overhang': 0., 'verge_overhang': 0., 'thickness': .16}}]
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
    """Where cars and people cross the gutter: the road, the stretch along it and which of them."""
    result, start = [], 0.
    for i in house.place.sides[house.place.front]:
        side, size = lot.ring[i], length(lot.ring, i)
        for kind, a, b, _ in house.uses:
            a, b = max(a-start, 0.), min(b-start, size)
            if kind != 'garden' and b-a > .05:
                result.append((side.name, *sorted(side.s[0]+u/size*(side.s[1]-side.s[0]) for u in (a, b)), 'car' if kind == 'parking' else 'people'))
        start += size
    return result
