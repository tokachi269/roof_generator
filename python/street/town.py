# SPDX-License-Identifier: GPL-3.0-or-later
"""From the edges of the roads to the houses on every lot."""
from dataclasses import dataclass

from . import chance
from .blocks import read_blocks
from .district import builders
from .division import Wanted, divide
from .plan import Ground, ground_on, house_on, openings, place_of


@dataclass
class Town:
    houses: list
    grounds: list       # lots without a house
    openings: list      # road, side, the stretch along it, and whether for a 'car' or only 'people'
    plan: dict          # per block: the division and the houses
    refused: list


def build(roads, seed, zones, plan=None, each=map):
    """A block belongs to the zone of its middle. ``each`` maps over blocks and lots and may run them side by side."""
    blocks, refused = read_blocks(roads)
    plan = plan or {}
    keys = [_key(ring, seed, plan) for ring in blocks]
    districts = [zones.at(_middle(ring)) for ring in blocks]
    divisions = list(each(_divide, districts, blocks, keys, [plan.get(k, {}).get('division') for k in keys]))
    work = [(key, lot, plan.get(key, {}).get('houses', {}).get(lot.key) if kept else None)
            for key, (lots, _, kept) in zip(keys, divisions) for lot in lots]
    rows = [name for key, (lots, _, _), district in zip(keys, divisions, districts) for name in builders(key, len(lots), district)]
    around = [district for (lots, _, _), district in zip(divisions, districts) for _ in lots]
    # Lots without a house: on purpose, or because none fits.
    results = list(each(_house, around, [lot for _, lot, _ in work], [p for _, _, p in work], rows))
    new = {key: {'division': division, 'houses': {}} for key, (_, division, _) in zip(keys, divisions)}
    houses, grounds, stretches = [], [], []
    for (key, lot, _), (house, why) in zip(work, results):
        if why:
            refused.append(f'lot {lot.key} stays open: {why}')
        if isinstance(house, Ground):
            grounds.append(house)
        else:
            houses.append(house)
            new[key]['houses'][lot.key] = house.plan
        stretches += [(name[1], name[2], a, b, kind) for name, a, b, kind in openings(house, lot) if name[0] == 'road']
    return Town(houses, grounds, _joined(stretches), new, refused)


def _middle(ring):
    return tuple(sum(side.a[k] for side in ring)/len(ring) for k in (0, 1))


def _joined(stretches, ramps=1.3):
    """Openings of a kind so close that the kerb between them would not come up again are one."""
    result = []
    for road, side, a, b, kind in sorted(stretches, key=lambda s: (s[0], s[1], s[4], s[2])):
        last = result[-1] if result else None
        if last and (*last[:2], last[4]) == (road, side, kind) and a < last[3]+ramps:
            result[-1] = road, side, last[2], max(b, last[3]), kind
        else:
            result.append((road, side, a, b, kind))
    return sorted(result)


def _key(ring, seed, plan):
    """A block keeps its name while one of its roads does; new ones take the lowest."""
    names = sorted(f'{side.name[1]}{side.name[2][0]}' for side in ring if side.name[0] == 'road')
    keys = [f'{seed}/{name}' for name in names]
    return next((k for k in keys if k in plan), keys[0])


def _divide(district, ring, key, plan):
    lots, new = divide(ring, key, Wanted(district.lot, district.front, spread=district.spread, smallest=district.smallest, usual=district.lot, rear=district.rear), plan)
    return lots, new, plan is not None and new is plan


def _house(district, lot, plan, builder):
    place = place_of(lot)
    if chance(lot.key, 'vacant').random() < district.vacant:
        return ground_on(place, district), ''
    try:
        return house_on(place, district, plan, builder), ''
    except ValueError as error:
        return ground_on(place, district), str(error)
