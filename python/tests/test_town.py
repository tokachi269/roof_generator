# SPDX-License-Identifier: GPL-3.0-or-later
"""Blocks and lots between roads that wire has drawn.

``roads.json`` holds curved, slanting and dead-end streets, ``roads_moved.json`` the
same roads after wire moved every junction and end by up to 0.5 m each way. Both were written by
``tools/wire_roads`` without the meshes.
"""
import python
import json
import sys
import unittest
from pathlib import Path

from shapely.geometry import Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from street.blocks import Side, area, read_blocks
from street.division import Wanted, _fronts, divide
from street.plan import place_of
from street.town import _joined

FIXTURES = Path(__file__).parent/'fixtures'


def roads(name):
    return json.loads((FIXTURES/f'{name}.json').read_text(encoding='utf-8'))


def shape(ring):
    return Polygon([side.a for side in ring])


class Blocks(unittest.TestCase):
    def test_every_block_is_closed_by_roads(self):
        blocks, refused = read_blocks(roads('roads'))
        self.assertEqual((len(blocks), refused), (6, []))
        shapes = [shape(b) for b in blocks]
        for i, (ring, s) in enumerate(zip(blocks, shapes)):
            self.assertTrue(s.is_valid)
            self.assertTrue(all(side.road > 0 for side in ring))
            self.assertFalse(any(s.intersects(o) for o in shapes[:i]))

    def test_a_missing_corner_is_reported(self):
        data = roads('roads')
        data['corners'] = data['corners'][1:]
        blocks, refused = read_blocks(data)
        self.assertTrue(refused)

    def test_an_unknown_version_is_refused(self):
        with self.assertRaises(ValueError):
            read_blocks({**roads('roads'), 'version': 2})


class Lots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = read_blocks(roads('roads'))[0][:3]
        cls.divisions = [divide(ring, f'block {i}') for i, ring in enumerate(cls.blocks)]

    def test_lots_fill_the_block_and_reach_a_road(self):
        for ring, (lots, _) in zip(self.blocks, self.divisions):
            shapes = [shape(lot.ring) for lot in lots]
            self.assertAlmostEqual(sum(s.area for s in shapes), area(ring), delta=.05)
            self.assertAlmostEqual(unary_union([s.buffer(.001) for s in shapes]).symmetric_difference(shape(ring)).area, 0, delta=.6)
            for lot, s in zip(lots, shapes):
                self.assertTrue(s.is_valid)
                self.assertGreater(s.area, 55)
                self.assertGreaterEqual(s.intersection(shape(ring).exterior.buffer(.01)).area/.01, 2.5)
                self.assertIn(place_of(lot).front, place_of(lot).roads)

    def test_small_lots_of_many_sizes_all_reach_a_road(self):
        wanted = Wanted(56., 5.2, spread=.55)
        sizes = []
        for i, ring in enumerate(self.blocks):
            for lot in divide(ring, f'small {i}', wanted)[0]:
                self.assertGreaterEqual(max(_fronts(lot.ring).values(), default=0.), wanted.access, lot.key)
                sizes.append(area(lot.ring))
        sizes.sort()
        self.assertGreater(sizes[len(sizes)*3//4]/sizes[len(sizes)//4], 1.5)

    def test_only_one_neighbour_fences_a_boundary(self):
        lots, _ = self.divisions[0]
        fences = []
        for lot in lots:
            place = place_of(lot)
            ring = place.points
            fences += [Polygon([ring[i], ring[(i+1) % len(ring)], ring[i]]).buffer(.01) for i in place.fenced]
        whole = sum(f.area for f in fences)
        self.assertAlmostEqual(unary_union(fences).area, whole, delta=.02*whole)

    def test_lots_follow_small_moves_of_the_roads(self):
        moved = read_blocks(roads('roads_moved'))[0]
        for ring, (lots, plan) in zip(self.blocks, self.divisions):
            plan = json.loads(json.dumps(plan))
            old = {s.name for s in ring}
            new = next(r for r in moved if {s.name for s in r} == old)
            again, kept = divide(new, 'other', plan=plan)
            self.assertIs(kept, plan)
            self.assertEqual([lot.key for lot in again], [lot.key for lot in lots])
            for a, b in zip(lots, again):
                a, b = shape(a.ring), shape(b.ring)
                self.assertLess(a.hausdorff_distance(b), 1.2)
            # The first roads bring the first lots back.
            back, _ = divide(ring, 'other', plan=plan)
            for a, b in zip(lots, back):
                self.assertLess(shape(a.ring).symmetric_difference(shape(b.ring)).area, 1e-6)

    def test_land_too_narrow_for_two_fronts_gets_a_lot_behind_the_other(self):
        def land(w, d, lean=0.):
            corners = (0., 0.), (w, 0.), (w+lean, d), (lean, d)
            names = ('road', 1, 'left'), ('side', 1), ('side', 2), ('side', 3)
            long = w, d, w, d
            return [Side(p, name, (0., s), 5. if name[0] == 'road' else 0.) for p, name, s in zip(corners, names, long)]
        ring = land(8.6, 29.)
        lots, plan = divide(ring, 'deep', Wanted(115.))
        self.assertEqual(len(lots), 2)
        rear, ahead = sorted(lots, key=lambda lot: max(_fronts(lot.ring).values()))
        self.assertGreaterEqual(max(_fronts(rear.ring).values()), 2.5)
        self.assertGreaterEqual(max(_fronts(ahead.ring).values()), 4.6)
        self.assertAlmostEqual(area(rear.ring)+area(ahead.ring), 8.6*29., places=6)
        self.assertEqual(len(place_of(rear).fenced)+len(place_of(ahead).fenced), 2)
        plan = json.loads(json.dumps(plan))
        again, kept = divide(land(8.9, 29.3, .4), 'other', Wanted(115.), plan)
        self.assertIs(kept, plan)
        for a, b in zip(lots, again):
            self.assertTrue(shape(b.ring).is_valid)
            self.assertLess(shape(a.ring).hausdorff_distance(shape(b.ring)), 1.)

    def test_large_land_was_sold_in_parts_and_cheap_lots_lie_behind_others(self):
        def lots(deep, **more):
            corners, names = ((0., 0.), (60., 0.), (60., deep), (0., deep)), (('road', 1, 'left'), ('side', 1), ('road', 2, 'left'), ('side', 3))
            ring = [Side(p, name, (0., s), 5. if name[0] == 'road' else 0.) for p, name, s in zip(corners, names, (60., deep, 60., deep))]
            found = [lot.ring for i in range(5) for lot in divide(ring, f's{i}', Wanted(110., 7.5, spread=.3, **more))[0]]
            self.assertGreaterEqual(min(max(_fronts(lot).values()) for lot in found), 2.5)
            return sum(area(lot) > 150. for lot in found), sum(max(_fronts(lot).values()) < 3.2 for lot in found)
        for deep in (25., 42.):
            whole, parted = lots(deep)[0], lots(deep, smallest=70., usual=110.)[0]
            self.assertLess(parted, .6*whole)
        self.assertGreater(lots(30., smallest=70., usual=110., rear=1.)[1], lots(30., smallest=70., usual=110.)[1]+2)

    def test_openings_without_room_for_a_kerb_between_are_one(self):
        self.assertEqual(_joined([(3, 'left', 6., 7., 'car'), (3, 'left', 0., 5., 'car'), (3, 'right', 5.5, 7., 'car'), (3, 'left', 9., 10., 'car')]),
                         [(3, 'left', 0., 7., 'car'), (3, 'left', 9., 10., 'car'), (3, 'right', 5.5, 7., 'car')])

    def test_a_way_for_people_is_not_joined_to_one_for_cars(self):
        # Before a pavement the kerb is lowered for cars only.
        self.assertEqual(_joined([(3, 'left', 0., 3., 'car'), (3, 'left', 3.4, 4.7, 'people'), (3, 'left', 5.2, 8., 'car'), (3, 'left', 5., 6., 'people')]),
                         [(3, 'left', 0., 3., 'car'), (3, 'left', 3.4, 6., 'people'), (3, 'left', 5.2, 8., 'car')])


if __name__ == '__main__':
    unittest.main()
