# SPDX-License-Identifier: GPL-3.0-or-later
"""Houses on their lots: rooms, windows and what an edit of a lot may change."""
import python
from dataclasses import replace
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from shapely.geometry import Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street import additions, belongings, chance, equipment, house as builder, plan, roadside, rooms
from street.balcony import _posts, occupy
from street.fences import DEPTH
from street.house import build_house
from street.blocks import Side
from street.division import Lot
from street.parts import Parts, Wall, meet
from street.plan import NORTH, ground_on, house_on, place_of
from street.planting import WEEDS, WILD
from street.district import DISTRICTS, SUMIDA, District, builders, gas_of, read, renewed, storeys_of, year_of, zones
from street.rooms import plan_rooms, program_of
from street.styles import style_of

def add_all(place, district):
    """A house with everything a family may add and keep outside, and the foot it stands at."""
    names = [(m, n) for m, all_ in ((additions, ('ROOF', 'DECK', 'POLES', 'ROOM')), (belongings, ('BICYCLE', 'PLANTERS', 'BINS', 'TAP'))) for n in all_]
    before, make, seen = [getattr(m, n) for m, n in names], plan.Foot, []

    def watched(*rest):
        seen.append(make(*rest))
        return seen[-1]
    try:
        for m, n in names:
            setattr(m, n, 1.)
        plan.Foot = watched
        return house_on(place, district), seen[0]
    finally:
        for (m, n), value in zip(names, before):
            setattr(m, n, value)
        plan.Foot = make


SUN = -NORTH[0], -NORTH[1]
DISTRICT = District()


def lot(key, points, roads):
    ring = [Side(p, ('road', i, 'left') if i in roads else ('cut', i), (0., math.dist(p, q)), roads.get(i, 0.))
            for i, (p, q) in enumerate(zip(points, points[1:]+points[:1]))]
    return place_of(Lot(key, tuple(ring)))


PLACES = [
    lot('plain', [(0, 0), (8.6, 0), (8.6, 14.5), (0, 14.5)], {0: 4.}),
    lot('north', [(0, 0), (9.5, 0), (9.2, 13), (-.4, 13)], {2: 4.}),
    lot('corner', [(1.2, 0), (11, .4), (11, 13.5), (0, 13), (0, 1.2)], {0: 6., 3: 4., 4: 6.}),
    lot('bent', [(0, 0), (4, .2), (9, 1.1), (8, 14.6), (-1, 13.8)], {0: 4., 1: 4.}),
]


class Frontage(unittest.TestCase):
    """A road that hardly bends is one front, wherever it was divided."""
    points = [(0, 0), (5.5, 0), (10.8, .09), (10.8, 15), (0, 15)]

    def lot(self, points):
        names = ('road', 4, 'left'), ('road', 7, 'left')
        ring = [Side(p, names[i] if i < 2 else ('cut', i), (0., math.dist(p, q)), 4. if i < 2 else 0.) for i, (p, q) in enumerate(zip(points, points[1:]+points[:1]))]
        return Lot('bend', tuple(ring))

    def test_the_way_to_the_door_leads_to_the_door(self):
        for k in range(8):
            place = replace(place_of(self.lot(self.points)), key=f'bend {k}')
            seen = []
            with mock.patch.object(plan, 'front_uses', side_effect=lambda front, *more: seen.append((front, more[2])) or roadside.front_uses(front, *more)):
                house = house_on(place, replace(DISTRICT, cars=0.))
            front, (wall, u) = seen[0]
            door = wall.point(u, 0, 0)
            self.assertGreater(front.length, 10.7)
            a, b = next((a, b) for kind, a, b, _ in house.uses if kind == 'path')
            if wall.n[0]*front.n[0]+wall.n[1]*front.n[1] > .9:
                self.assertLess(abs(door[0]-(a+b)/2), .35)

    def test_a_hedge_beside_a_post_that_leaves_it_no_room(self):
        """The post of the gate may fill all of a narrow garden."""
        ring, house = [(0., 0.), (9., 0.), (9., 15.), (0., 15.)], [(.6, 2.), (8.4, 2.), (8.4, 10.), (.6, 10.)]
        place = lot('hedge', ring, {0: 6.})
        uses = [('parking', 0., 5., 1.9), ('path', 5., 6.3, 1.9), ('garden', 6.3, 6.68, 1.9), ('parking', 6.68, 9., 1.9)]
        foot = SimpleNamespace(built=[], inside=lambda p: True)
        for year, wide in ((1960, .4), (1995, .36), (1995, .4)):
            uses[2], uses[3] = ('garden', 6.3, 6.28+wide, 1.9), ('parking', 6.28+wide, 9., 1.9)
            for k in range(25):
                style = style_of(year, f'{k}', f'{k}', .5)
                roadside.garden(Parts(), [], replace(place, key=f'hedge {k}'), house, (Wall(house[0], house[1]), 5.), style, year, replace(DISTRICT, green=1.), uses, foot, SUN)

    def test_what_crosses_the_gutter_is_told_per_road(self):
        lot = self.lot(self.points)
        house = SimpleNamespace(place=place_of(lot), uses=[('garden', 0., 4., 5.), ('parking', 4., 7., 5.), ('path', 8., 9.3, 5.)])
        found = [(name[1], round(a, 2), round(b, 2), kind) for name, a, b, kind in plan.openings(house, lot)]
        self.assertEqual(found, [(4, 4., 5.5, 'car'), (7, 0., 1.5, 'car'), (7, 2.5, 3.8, 'people')])

    def test_no_car_stands_on_the_land_of_the_neighbour(self):
        """Behind half of this front the lot ends after three metres."""
        ring = [(0., 0.), (9., 0.), (9., 3.), (5., 3.), (5., 16.), (0., 16.)]
        house, front = [(.5, 7.), (4.5, 7.), (4.5, 15.), (.5, 15.)], Wall(ring[0], ring[1])
        uses = roadside.front_uses(front, ring, house, (Wall(house[0], house[1]), 3.), True)
        self.assertTrue(any(kind == 'parking' for kind, *_ in uses))
        for kind, a, b, deep in uses:
            if kind == 'parking':
                self.assertTrue(Polygon(ring).buffer(.01).covers(Polygon([(a, 0), (b, 0), (b, deep), (a, deep)])))

    def test_the_ground_has_an_edge_along_the_road(self):
        parts, place = Parts(), place_of(self.lot(self.points))
        roadside._ground(parts, ('soil', 'earth'), place)
        ground, rim = parts.faces['soil', 'earth'][0], next(v for m, (v, _) in parts.faces.items() if m[0] == 'concrete')
        self.assertEqual({p[:2] for p in ground}, {tuple(map(float, p)) for p in self.points})
        self.assertAlmostEqual(max(p[0] for p in rim)-min(p[0] for p in rim), 10.8, places=2)
        self.assertEqual((min(p[2] for p in rim), max(p[2] for p in rim)), (-.1, .12))

    def test_a_road_that_turns_stays_two_edges(self):
        self.assertEqual(place_of(self.lot([(0, 0), (5.5, 0), (10.8, .5), (10.8, 15), (0, 15)])).sides, [[0], [1], [2], [3], [4]])
        place = place_of(self.lot(self.points))
        self.assertEqual((place.sides, place.front, len(place.outline)), ([[0, 1], [2], [3], [4]], 0, 5))
        self.assertEqual(plan.front_side(self.lot(self.points)).name, ('road', 4, 'left'))


class Rooms(unittest.TestCase):
    def test_rooms_fill_the_storey(self):
        outline = (0, 0), (8.19, 0), (8.19, 7.28), (0, 7.28)
        for storey, count in ((0, 2), (1, 2), (0, 3), (1, 3), (2, 3)):
            found = plan_rooms(outline, program_of(storey, count, 59.6), SUN, (0, -1), chance('test', storey))
            shapes = [Polygon(r.outline) for r in found]
            self.assertAlmostEqual(sum(s.area for s in shapes), Polygon(outline).area, places=6)
            for i, s in enumerate(shapes):
                self.assertLess(sum(s.intersection(o).area for o in shapes[:i]), 1e-6)
            for room in found:
                if room.kind in ('living', 'bedroom', 'entrance'):
                    self.assertTrue(room.walls, room.kind)

    def test_plans_given_up_early_could_not_have_won(self):
        outlines = ((0, 0), (8.19, 0), (8.19, 7.28), (0, 7.28)), ((0, 0), (9.1, 0), (9.1, 4.55), (6.4, 4.55), (6.4, 8.2), (0, 8.2)), \
            ((0, 0), (5.5, .6), (5.2, 11.4), (-.3, 10.8))
        cut = rooms._cut
        for i, outline in enumerate(outlines):
            for storey, count in ((0, 2), (1, 2), (0, 3), (1, 3)):
                for stairs in (None, (2., 3.)):
                    def plans():
                        return plan_rooms(outline, program_of(storey, count, 59.6), SUN, (0, -1), chance('early', f'{i} {storey}'), stairs)
                    early = plans()
                    with mock.patch.object(rooms, '_cut', lambda ring, plan, axis, found, spare: cut(ring, plan, axis, found, math.inf)):
                        self.assertEqual(early, plans())


class Water(unittest.TestCase):
    """Dirt starts where water starts to run, so faces name what sheds it."""
    def test_each_face_ends_at_the_edge_above_it(self):
        parts, wall = Parts(), Wall((0, 0), (6, 0))
        parts.wall('wall', wall, (0., 3.), [((1., 2.), (1., 2.)), ((4., 5.), (0., 2.))])
        points, faces = parts.faces['wall']
        front = [[points[i] for i in f] for f in faces if all(abs(points[i][1]) < 1e-9 for i in f)]
        self.assertAlmostEqual(sum(Polygon([(p[0], p[2]) for p in f]).area for f in front), 18-1-2)
        # Only the window has wall below its sill.
        (under, source), = parts.water['wall'].items()
        self.assertEqual((source, max(points[i][2] for i in faces[under])), ((0., True), 1.))

    def test_a_wall_that_goes_on_gets_its_water_from_the_sill_above(self):
        parts, wall = Parts(), Wall((0, 0), (6, 0))
        parts.wall('wall', wall, (0., 3.), sources=[(2., 3., 4., True)])
        self.assertEqual(list(parts.water['wall'].values()), [None, (1., True), None])


class Shutters(unittest.TestCase):
    def test_shutter_cases_cover_no_other_opening(self):
        cases = 0
        for k in range(8):
            placed = []
            draw = builder.window, builder.door
            builder.window = lambda parts, o, *rest: (placed.append(o), draw[0](parts, o, *rest))
            builder.door = lambda parts, o, *rest: (placed.append(o), draw[1](parts, o, *rest))
            try:
                house_on(lot(f'old {k}', [(0, 0), (8.2, 0), (8.2, 12), (0, 12)], {0: 4.}), replace(DISTRICT, ages=((1965, 1),), now=1985))
            finally:
                builder.window, builder.door = draw
            for o in placed:
                if o.shutter == 'panel':
                    cases += 1
                    self.assertIn(o.case, (1, -1))
                    a, b = o.stretch(o.case)
                    self.assertGreater(a, 0.)
                    self.assertLess(b, o.wall.length)
                    for p in placed:
                        if p is not o and p.wall is o.wall and p.z < o.z+o.height and o.z < p.z+p.height:
                            c, d = p.stretch(p.case)
                            self.assertTrue(d < a or b < c)
        self.assertGreater(cases, 8)


class Entrances(unittest.TestCase):
    def test_no_roof_over_the_door_reaches_into_a_balcony(self):
        """On lots at any angle, where the walls of two storeys differ in the last digit."""
        style = next(s for s in (style_of(1985, f'{k}', f'{k}', .4, .5, 2025, None) for k in range(40)) if s.balcony == 'rail' and s.roofs != ('flat',))
        site = SimpleNamespace(own=lambda p, d: 4.)
        always = SimpleNamespace(random=lambda: 0.)
        for k in range(24):
            turn = .1+k*math.pi/12
            u, n = (math.cos(turn), math.sin(turn)), (math.sin(turn), -math.cos(turn))
            at = [(3.+x*u[0]-y*n[0], 7.+x*u[1]-y*n[1]) for x, y in ((0, 0), (8.1, 0), (2.7, 0), (8.1, 0), (8.1, 6.))]
            wall, over, beside = Wall(at[0], at[1]), Wall(at[2], at[3]), Wall(at[3], at[4])
            for balcony, expected in (((over, 0., 3., .95, 3.3), 0), ((over, 3.7, 5.4, .95, 3.3), 1), ((beside, .1, 3., .95, 3.3), 1)):
                parts = Parts()
                occupy(parts, *balcony)
                with mock.patch.object(builder, 'porch_roof') as roof, mock.patch.object(builder, 'canopy') as canopy:
                    builder._porch(parts, (wall, 4.), style, None, site, False, always)
                self.assertEqual((roof.call_count, canopy.call_count), (expected, 0), (k, balcony[1:3]))

    def test_steps_end_before_what_stands_on_the_boundary(self):
        style = next(s for s in (style_of(1985, f'{k}', f'{k}', .4, .5, 2025, None) for k in range(40)) if s.roofs != ('flat',))
        wall = Wall((0., 0.), (8., 0.))
        for room in (.75, .9, 1.2, 1.4, 1.7, 2.2, 4.):
            parts, site = Parts(), SimpleNamespace(own=lambda p, d: room)
            builder._porch(parts, (wall, 4.), style, None, site, False, SimpleNamespace(random=lambda: 1.))
            reach = max(-y for material, (points, _) in parts.faces.items() if material[0] == 'tiles' for _, y, _ in points)
            self.assertLessEqual(reach, room-DEPTH+1e-9, room)
            self.assertGreaterEqual(reach, .3, room)

    def test_the_posts_of_a_balcony_leave_the_way_to_the_door(self):
        wall = Wall((0., 0.), (8., 0.))
        self.assertEqual(list(_posts(wall, 1., 5., .95, (wall, 7.))), [1., 4.94])
        first, second = _posts(wall, 1., 5., .95, (wall, 4.6))
        self.assertEqual(first, 1.)
        self.assertLess(second+.06, 4.6-.7)
        self.assertEqual(list(_posts(wall, 4., 5.2, .95, (wall, 4.6))), [])


class Room(unittest.TestCase):
    def test_a_roof_takes_the_place_along_its_slope(self):
        parts = Parts()
        parts.slope([(0., 0., 3.), (4., 0., 3.), (4., 2., 4.), (0., 2., 4.)])
        spot = [(1., 1.8), (1.5, 1.8), (1.5, 1.95), (1., 1.95)]
        self.assertTrue(parts.clear(spot, 4.1, 5.))
        self.assertFalse(parts.clear(spot, 3.95, 5.))
        self.assertTrue(parts.clear(spot, 1., 3.6))
        self.assertTrue(parts.clear([(x+4., y) for x, y in spot], 3., 5.))

    def test_a_balcony_does_not_end_before_a_window(self):
        wall = Wall((0., 0.), (9., 0.))
        door, window = builder.Window(wall, 3., 3.4, 1.69, 2.03, 'slide'), builder.Window(wall, 5.2, 4.3, 1.2, .97, 'slide')
        for end in (4.7, 5.1, 5.7):
            _, a, b = builder._beside_windows((wall, 1.5, end), [door, window])
            self.assertEqual(a, 1.5)
            self.assertFalse(4.45 < b < 5.95)
            self.assertGreater(b, 3.845)
        self.assertEqual(builder._beside_windows((wall, 1.5, 6.4), [door, window]), (wall, 1.5, 6.4))

    def test_nothing_on_a_house_reaches_into_something_else(self):
        """What is drawn is compared by its size, not by what the house noted about it."""
        size = {
            (equipment, 'cooler'): lambda w, u, low, *_: (w.part(u-.4, u+.4, .12), .8, .29, low, low+.66),
            (equipment, 'heater'): lambda w, u, *_: (w.part(u-.235, u+.235), .47, .235, .2, 1.75),
            (equipment, 'electric'): lambda w, u, top, *_: (w.part(u-.1, u+.1), .2, .14, top-.42, top),
            (equipment, 'gas'): lambda w, u, top, *_: (w.part(u-.2, u+.2), .4, .17, .05, top+.17),
            (equipment, 'bottles'): lambda w, u, *_: (w.part(u-.44, u+.44), .88, .45, .02, 1.68),
            (equipment, 'tank'): lambda w, u, *_: (w.part(u-.71, u-.09, .1), .62, .64, .17, 1.95),
            (builder, 'canopy'): lambda w, a, b, z, out, *_: (w.part(a, b), b-a, out, z, z+.1),
            (builder, 'porch_roof'): lambda w, a, b, z, out, *_: (w.part(a, b), b-a, out, z-.1, z+.1),
            (builder, 'draw_balcony'): lambda w, a, b, top, *_: (w.part(a, b), b-a, .6, top-.1, top+.02),
            (builder, '_porch'): lambda entrance, *_: (entrance[0].part(entrance[1]-.62, entrance[1]+.62), 1.24, .5, 0., .36),
        }
        drawn, patches, within = [], [], []
        for (module, name), of in size.items():
            def watched(parts, *rest, name=name, of=of, draw=getattr(module, name), **more):
                w, long, out, low, high = of(*rest)
                drawn.append((name, w.before(0., long, out), low, high))
                within.append(name)
                try:
                    return draw(parts, *rest, **more)
                finally:
                    within.pop()
            patches.append(mock.patch.object(module, name, watched))
        tube = Parts.tube

        def pipe(parts, material, points, radius, *rest):
            """Every length of a pipe that goes straight up a wall and is no part of something else."""
            for p, q in zip(points, points[1:]) if not within else ():
                if material[0] == 'plastic' and math.dist(p[:2], q[:2]) < .01 and abs(p[2]-q[2]) > 1.:
                    ring = [(p[0]+x*radius, p[1]+y*radius) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    drawn.append(('pipe', ring, min(p[2], q[2]), max(p[2], q[2])))
            return tube(parts, material, points, radius, *rest)
        # The garden and the tiles take most of the time and touch nothing on the walls.
        patches += [mock.patch.object(Parts, 'tube', pipe), mock.patch.object(plan, 'garden'), mock.patch.object(plan, 'roofing')]
        count = 0
        for patch in patches:
            patch.start()
        try:
            for place in PLACES:
                for name in ('inner', 'suburb'):
                    for k in range(4):
                        drawn.clear()
                        house_on(replace(place, key=f'{place.key} {k}'), DISTRICTS[name])
                        count += len(drawn)
                        for i, (a, p, low, high) in enumerate(drawn):
                            for b, q, start, end in drawn[:i]:
                                self.assertFalse(low < end-.02 and start < high-.02 and meet(p, q), (place.key, name, k, a, b))
        finally:
            for patch in patches:
                patch.stop()
        self.assertGreater(count, 150)


class Houses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.places = PLACES
        found = cls.openings = []
        # Watch the openings where they are drawn.
        original = builder.window, builder.door, equipment.cooler, equipment._pipe
        cls.units = []

        def watch(draw):
            def drawn(parts, o, *rest):
                found[-1].append(o)
                return draw(parts, o, *rest)
            return drawn
        builder.window, builder.door = map(watch, original[:2])

        def note(draw, kind):
            def drawn(parts, wall, *rest):
                cls.units[-1].append((kind, wall, *rest))
                return draw(parts, wall, *rest)
            return drawn
        equipment.cooler, equipment._pipe = note(original[2], 'unit'), note(original[3], 'pipe')
        try:
            cls.houses = []
            for place in cls.places:
                found.append([])
                cls.units.append([])
                cls.houses.append(house_on(place, DISTRICT))
        finally:
            builder.window, builder.door, equipment.cooler, equipment._pipe = original

    def test_openings_lie_apart_on_their_wall(self):
        for house, openings in zip(self.houses, self.openings):
            self.assertEqual(sum(o.kind == 'door' for o in openings), 1)
            self.assertGreaterEqual(len(openings), 7)
            for i, o in enumerate(openings):
                self.assertGreater(o.u-o.width/2, .1)
                self.assertLess(o.u+o.width/2, o.wall.length-.1)
                for p in openings[:i]:
                    if p.wall is o.wall and p.z < o.z+o.height and o.z < p.z+p.height:
                        self.assertGreater(abs(o.u-p.u), (o.width+p.width)/2)

    def test_cooling_leaves_windows_and_other_units_free(self):
        self.assertGreater(sum(kind == 'unit' for units in self.units for kind, *_ in units), 2*len(self.houses)-1)
        for openings, units in zip(self.openings, self.units):
            def before(wall, u):
                """Openings on the same plane and how far along it they are from a point."""
                x, y, _ = wall.point(u, 0, 0)
                for o in openings:
                    p = o.wall.point(o.u, 0, 0)
                    if abs((p[0]-x)*wall.n[0]+(p[1]-y)*wall.n[1]) < .02 and o.wall.n[0]*wall.n[0]+o.wall.n[1]*wall.n[1] > .99:
                        yield o, abs((p[0]-x)*wall.u[0]+(p[1]-y)*wall.u[1])
            stand = []
            for kind, wall, u, *rest in units:
                if kind == 'pipe':
                    x, low, top = rest[:3]
                    for o, away in before(wall, x):
                        if low < o.z+o.height and o.z < top:
                            self.assertGreater(away, o.width/2+.03)
                    continue
                low = rest[0]
                for o, away in before(wall, u):
                    if low < .1 and o.z < .7:
                        self.assertGreater(away, o.width/2+.4)
                x, y, _ = wall.point(u, .26, 0)
                self.assertTrue(all(math.dist((x, y), (p, q)) > .8 for p, q, z in stand if z == low))
                stand.append((x, y, low))

    def test_additions_keep_to_the_free_garden(self):
        found = 0
        for k in range(4):
            place = lot(f'garden {k}', [(0, 0), (13.5, 0), (13.5, 16), (0, 16)], {2*(k % 2): 4.})
            house, foot = add_all(place, DISTRICT)
            ring, body = Polygon(place.points), Polygon(house.storeys[0])
            shapes = [Polygon(b) for b in foot.built]
            found += len(shapes)
            for i, s in enumerate(shapes):
                self.assertLess(s.difference(ring).area, 1e-6)
                self.assertLess(s.intersection(body).area, 1e-6)
                self.assertLess(sum(s.intersection(o).area for o in shapes[:i]), 1e-6)
                # The car and the way to the door stay free.
                front = Wall(*(place.points*2)[place.front:place.front+2])
                for kind, a, b, deep in house.uses:
                    if kind != 'garden':
                        lane = Polygon([front.point(u, -n, 0)[:2] for u, n in ((a, 0), (b, 0), (b, deep), (a, deep))])
                        self.assertLess(s.intersection(lane).area, 1e-6)
        self.assertGreaterEqual(found, 16)

    def test_plants_stand_in_the_garden(self):
        count = 0
        for house in self.houses:
            ring, body = Polygon(house.place.points), Polygon(house.storeys[0])
            for name, x, y, *_ in house.props:
                kind = name.rpartition(' ')[0]
                if kind not in WILD+WEEDS+('ivy',):
                    count += 1
                    self.assertTrue(ring.contains(Point(x, y)) and not body.contains(Point(x, y)), (house.place.key, kind))
        self.assertGreater(count, 10*len(self.houses))

    def test_other_plants_change_nothing_else_on_the_lot(self):
        with mock.patch.object(roadside, 'front_bed', lambda *_: None):
            for place, house in list(zip(self.places, self.houses))[:12]:
                bare = house_on(place, DISTRICT)
                self.assertTrue(bare.parts.faces == house.parts.faces, place.key)

    def test_weeds_come_up_in_joints_and_not_through_slabs(self):
        count = 0
        for house in self.houses:
            slabs = []
            for key, (points, faces) in house.parts.faces.items():
                if key[0] == 'asphalt' or key[:2] == ('concrete', '#918f88'):
                    for f in faces:
                        ring = [points[i] for i in f]
                        flat = Polygon([p[:2] for p in ring])
                        if flat.area > .1:
                            slabs.append(flat.buffer(-.045))
            for name, x, y, *_ in house.props:
                if name.rpartition(' ')[0] in WILD+WEEDS:
                    count += 1
                    self.assertFalse(any(s.contains(Point(x, y)) for s in slabs), (house.place.key, name))
        self.assertGreater(count, len(self.houses))

    def test_a_loggia_lies_within_the_house(self):
        found = 0
        for k in range(24):
            try:
                house = house_on(lot(f'loggia {k}', [(0, 0), (11, 0), (11, 14), (0, 14)], {0: 5.}), DISTRICTS['suburb'])
            except ValueError:
                continue
            front = min(p[1] for p in house.storeys[1]) if len(house.storeys) > 1 else 0.
            for key, (points, _) in house.parts.faces.items():
                if key[0] == 'deck' and any(abs(p[2]-3.32) < .005 for p in points):
                    floor = [p for p in points if abs(p[2]-3.32) < .005]
                    found += 1
                    self.assertGreaterEqual(min(p[1] for p in floor), front-1e-6)
        self.assertGreater(found, 0)

    def test_houses_stay_on_their_lot(self):
        for house in self.houses:
            self.assertTrue(Polygon(house.place.points).contains(Polygon(house.storeys[0])))

    def test_everything_is_repeatable(self):
        again = house_on(self.places[0], DISTRICT)
        self.assertEqual(again.parts.faces, self.houses[0].parts.faces)

    def test_plans_saved_before_they_named_the_street_still_build(self):
        house = self.houses[0]
        saved = {k: v for k, v in house.plan.items() if k != 'street'}
        again = house_on(house.place, DISTRICT, saved)
        self.assertEqual((again.plan, again.year, again.storeys), (house.plan, house.year, house.storeys))

    def test_gas_comes_with_the_street(self):
        for street in range(12):
            kinds = {gas_of(f'{street}/{i}', 1975, DISTRICT, f'street {street}') for i in range(8)}
            self.assertEqual(len(kinds), 1)
        self.assertEqual({gas_of(i, 1975, DISTRICTS['inner'], i) for i in range(20)}, {'mains'})

    def test_a_small_edit_keeps_house_and_style(self):
        for place, house in zip(self.places[:3], self.houses):
            moved = [(x+.06*math.cos(i), y+.06*math.sin(i)) for i, (x, y) in enumerate(place.points)]
            new = house_on(replace(place, points=moved), DISTRICT, house.plan)
            self.assertEqual((new.year, new.roof), (house.year, house.roof))
            self.assertEqual({k for k in new.parts.faces if k[0] in ('mortar', 'siding')},
                             {k for k in house.parts.faces if k[0] in ('mortar', 'siding')})
            a, b = Polygon(new.storeys[0]), Polygon(house.storeys[0])
            self.assertGreater(a.intersection(b).area/a.union(b).area, .85)


def spread(faces, kinds):
    return [p for key, (points, _) in faces.items() if key[0] in kinds for p in points]


class Districts(unittest.TestCase):
    """The causes set for an area decide what stands on a lot."""
    @classmethod
    def setUpClass(cls):
        narrow = [(0, 0), (5.4, 0), (5.4, 12.2), (0, 12.2)]
        cls.recent = replace(DISTRICTS['inner'], ages=((2015, 1.),), cars=1., setback=(.5,))
        cls.houses = [house_on(lot(f'narrow {i}', narrow, {0: 4.}), cls.recent) for i in range(4)]

    def test_narrow_lots_near_the_centre_carry_three_storeys(self):
        for house in self.houses:
            self.assertEqual(len(house.storeys), 3)
        size = 125.
        self.assertEqual([storeys_of('a', 2015, size, DISTRICTS[k]) for k in ('suburb', 'estate', 'villas')], [2, 2, 2])
        self.assertLess(storeys_of('a', 1975, 66., DISTRICTS['inner']), 3)

    def test_a_garage_lies_below_the_house(self):
        found = 0
        for house in self.houses:
            for kind, a, b, deep in house.uses:
                if kind == 'parking':
                    found += 1
                    front = min(y for _, y in house.storeys[0])
                    self.assertLess(front, deep-2.)
                    self.assertGreater(deep, 4.4)
                    self.assertGreater(b-a, 2.4)
        self.assertGreater(found, 0)

    def test_nothing_of_a_narrow_house_leaves_the_lot(self):
        for house in self.houses:
            for x, y, z in spread(house.parts.faces, ('mortar', 'siding', 'ribs', 'tiles', 'paint')):
                self.assertGreater(y, -.03)
                self.assertTrue(-.03 < x < 5.43, x)

    def test_lots_without_a_house_get_a_ground(self):
        place = lot('open', [(0, 0), (12, 0), (12, 14), (0, 14)], {0: 4.})
        kinds = set()
        for i in range(6):
            ground = ground_on(replace(place, key=f'open {i}'), DISTRICT)
            kinds.add(ground.kind)
            self.assertTrue(ground.parts.faces)
            self.assertEqual(bool(ground.uses), ground.kind == 'parking')
        self.assertEqual(kinds, {'parking', 'empty'})

    def test_settings_come_from_json(self):
        self.assertEqual(read({'like': 'inner', 'green': .8}), replace(DISTRICTS['inner'], green=.8))
        with self.assertRaises(ValueError):
            read({'colour': 'red'})
        with self.assertRaises(ValueError):
            read({'green': 2})

    def test_a_town_may_hold_several_districts(self):
        town = zones({'like': 'suburb', 'green': .7, 'areas': [{'outline': [[0, 0], [100, 0], [100, 50], [0, 50]], 'like': 'estate'}]})
        self.assertEqual(town.at((50, 20)), DISTRICTS['estate'])
        self.assertEqual(town.at((50, 70)), replace(DISTRICTS['suburb'], green=.7))

    def test_years_follow_the_houses_that_stand(self):
        years = [year_of(i, DISTRICTS['inner']) for i in range(4000)]
        total = sum(n for _, n in SUMIDA)
        for (start, n), end in zip(SUMIDA, [*(y for y, _ in SUMIDA[1:]), 2026]):
            self.assertAlmostEqual(sum(start <= y < end for y in years)/4000, n/total, delta=.025)
        # A street has its own time, the town keeps its shares.
        years = [[year_of(f'{k}/{i}', DISTRICTS['inner'], k) for i in range(20)] for k in range(400)]
        old = [sum(y < 1971 for y in street)/20 for street in years]
        self.assertAlmostEqual(sum(old)/400, SUMIDA[0][1]/total, delta=.03)
        self.assertGreater(sum(x > .4 for x in old), 20)
        with self.assertRaises(ValueError):
            read({'ages': [[1990, 1], [1980, 1]]})

    def test_old_houses_were_renewed_more_often(self):
        def share(year):
            found = [renewed(i, year, DISTRICT) for i in range(1000)]
            self.assertTrue(all(year+12 <= y <= DISTRICT.now for y in found if y))
            return sum(y is not None for y in found)/1000
        self.assertGreater(share(1970), .6)
        self.assertLess(share(1995), .5)
        self.assertEqual(share(2020), 0.)

    def test_without_a_car_nobody_parks(self):
        house = house_on(PLACES[0], replace(DISTRICT, cars=0.))
        self.assertNotIn('parking', [u[0] for u in house.uses])

    def test_rows_share_the_year_and_the_builder(self):
        names = builders('block', 40, DISTRICTS['estate'])
        rows = [n for n in names if n]
        self.assertGreater(len(rows), 25)
        self.assertEqual(names[:20], builders('block', 60, DISTRICTS['estate'])[:20])
        self.assertEqual(builders('block', 9, DISTRICTS['villas']), [None]*9)


class Styles(unittest.TestCase):
    def test_every_period_has_a_style(self):
        for year in range(1970, 2026):
            for seed in range(4):
                style = style_of(year, seed, price=seed/4+.1)
                self.assertLessEqual(0, style.grime)
                self.assertTrue(style.walls[1].startswith('#'))

    def test_paint_cleans_the_walls_but_not_the_garden_wall(self):
        old, painted = style_of(1975, 3), style_of(1975, 3, renewed=2020)
        self.assertLess(painted.grime, old.grime)
        self.assertEqual(painted.worn, old.worn)
        self.assertEqual(painted.door, old.door)


if __name__ == '__main__':
    unittest.main()
