# SPDX-License-Identifier: GPL-3.0-or-later
"""From the edges of the roads to the houses on every lot."""
from dataclasses import dataclass
from functools import partial

from .blocks import read_blocks
from .division import divide
from .plan import house_on, openings, place_of


@dataclass
class Town:
    houses: list
    openings: list      # road, side and the stretch along it
    plan: dict          # per block: the division and the houses
    refused: list


def build(roads, seed, developed, now, plan=None, each=map):
    """``each`` maps over blocks and lots and may run them side by side."""
    blocks, refused = read_blocks(roads)
    plan = plan or {}
    keys = [_key(ring, seed, plan) for ring in blocks]
    divisions = list(each(_divide, blocks, keys, [plan.get(k, {}).get('division') for k in keys]))
    work = [(key, lot, plan.get(key, {}).get('houses', {}).get(lot.key) if kept else None)
            for key, (lots, _, kept) in zip(keys, divisions) for lot in lots]
    results = list(each(partial(_house, developed, now), [lot for _, lot, _ in work], [p for _, _, p in work]))
    new = {key: {'division': division, 'houses': {}} for key, (_, division, _) in zip(keys, divisions)}
    houses, stretches = [], []
    for (key, lot, _), (house, why) in zip(work, results):
        if why:
            refused.append(f'lot {lot.key}: {why}')
            continue
        houses.append(house)
        new[key]['houses'][lot.key] = house.plan
        stretches += [(name[1], name[2], a, b) for name, a, b in openings(house, lot) if name[0] == 'road']
    return Town(houses, _joined(stretches), new, refused)


def _joined(stretches, ramps=1.3):
    """Openings so close that the kerb between them would not come up again are one."""
    result = []
    for road, side, a, b in sorted(stretches):
        if result and result[-1][:2] == (road, side) and a < result[-1][3]+ramps:
            result[-1] = road, side, result[-1][2], max(b, result[-1][3])
        else:
            result.append((road, side, a, b))
    return result


def _key(ring, seed, plan):
    """A block keeps its name while one of its roads does; new ones take the lowest."""
    names = sorted(f'{side.name[1]}{side.name[2][0]}' for side in ring if side.name[0] == 'road')
    keys = [f'{seed}/{name}' for name in names]
    return next((k for k in keys if k in plan), keys[0])


def _divide(ring, key, plan):
    lots, new = divide(ring, key, plan=plan)
    return lots, new, plan is not None and new is plan


def _house(developed, now, lot, plan):
    try:
        return house_on(place_of(lot), developed, now, plan), ''
    except ValueError as error:
        return None, str(error)
