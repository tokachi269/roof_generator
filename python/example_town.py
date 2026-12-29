# SPDX-License-Identifier: GPL-3.0-or-later
"""Example input for blender_generate_buildings.py: an ordinary Japanese suburb.

    python python/example_town.py town.json --blocks 2 3 --seed 1

Blocks of two rows of lots lie between narrow roads. Houses follow the 0.91 m module,
stand close to their neighbours and mostly have two full storeys; some have a smaller
upper floor, a corner cut out for the entrance or a second volume. The shares of roof
types are plausible choices for modern housing, not survey data.
"""
import argparse
import json
import math
from pathlib import Path
import random

MODULE = .91
ROAD = 5.
STOREY = 2.85
ROOFS = (('gable', 46), ('hip', 20), ('shed', 22), ('flat', 12))
PITCHES = {'gable': (.3, .4, .45, .5), 'hip': (.35, .4, .45), 'shed': (.15, .2, .25), 'flat': (.45,)}


def pick(rng, shares):
    return rng.choices([k for k, _ in shares], [w for _, w in shares])[0]


def rectangle(x, y, w, d):
    return [(x, y), (x+w, y), (x+w, y+d), (x, y+d)]


def without_corner(w, d, cut_w, cut_d, corner):
    """Outline of a w by d rectangle without one corner, in modules."""
    points = [(cut_w, 0), (w, 0), (w, d), (0, d), (0, cut_d), (cut_w, cut_d)]
    if corner in (1, 2):
        points = [(w-x, y) for x, y in points][::-1]
    if corner in (2, 3):
        points = [(x, d-y) for x, y in points][::-1]
    return points


def house(rng, width, depth):
    """Outlines of the storeys in modules; the front lies at y = 0."""
    w = min(int(width/MODULE), rng.randint(7, 10))
    d = min(int(depth/MODULE), rng.randint(8, 10))
    kind = pick(rng, (('full', 45), ('entrance', 25), ('smaller', 25), ('single', 5)))
    whole = rectangle(0, 0, w, d)
    if kind == 'single':
        return [whole]
    if kind == 'full':
        return [whole, whole]
    if kind == 'entrance':
        # The recess stays open on both floors, or only the upper floor has it.
        cut = without_corner(w, d, rng.randint(2, 3), rng.randint(1, 3), rng.choice((0, 1)))
        return [cut if rng.random() < .5 else whole, cut]
    upper_d = d-rng.randint(1, 3)
    upper_w = w-(rng.randint(1, 3) if rng.random() < .5 else 0)
    return [whole, rectangle(rng.choice((0, w-upper_w)), rng.choice((d-upper_d, d-upper_d, 0)), upper_w, upper_d)]


def town(rng, columns, rows):
    buildings, lots = [], []
    top = 0.
    for row in range(rows):
        left = 0.
        depth = rng.uniform(12.5, 14.5)
        for column in range(columns):
            length = rng.uniform(48, 62)
            for side in (0, 1):
                x = left
                while left+length-x > 9:
                    width = rng.uniform(9.5, 12.5)
                    if left+length-x-width < 9:
                        width = left+length-x
                    lots.append((x, top+side*depth, min(width, 14), depth, side))
                    x += width
            left += length+ROAD
        top += 2*depth+ROAD
    for index, (x, y, width, depth, side) in enumerate(lots):
        if rng.random() < .04:
            continue
        storeys = house(rng, width-1.4, depth-3.4)
        w = max(p[0] for p in storeys[0])*MODULE
        d = max(p[1] for p in storeys[0])*MODULE
        # Parking lies between house and road, the rear stands close to the next lot.
        ox, oy = x+rng.uniform(.6, width-w-.6), y+depth-d-rng.uniform(.6, 1.)
        angle = math.radians(rng.gauss(0, .4))
        placed = []
        for outline in storeys:
            points = []
            for px, py in outline:
                u, v = ox+px*MODULE-x-width/2, oy+py*MODULE-y-depth/2
                if side:
                    u, v = -u, -v
                points.append((round(x+width/2+math.cos(angle)*u-math.sin(angle)*v, 4),
                               round(y+depth/2+math.sin(angle)*u+math.cos(angle)*v, 4)))
            placed.append(points)
        roof = pick(rng, ROOFS)
        lower = 'flat' if roof == 'flat' else 'shed' if rng.random() < .5 else 'gable'
        buildings.append({
            'name': f'house_{index}', 'roof_type': roof, 'pitch': rng.choice(PITCHES[roof]),
            'lower_type': lower, 'lower_pitch': .25, 'seed': index,
            # Some houses drain a single slope to the side instead of the front.
            'reference_direction': rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1))),
            'finish': {'eave_overhang': 0.05, 'verge_overhang': 0.05, 'ridge_height': 0} if roof == 'flat'
            else {'eave_overhang': rng.choice((.3, .45, .45, .6)), 'verge_overhang': rng.choice((.15, .3))},
            'storeys': [{'outline': p, 'elevation': round(.45+STOREY*(i+1), 3)} for i, p in enumerate(placed)],
        })
    return {'buildings': buildings, 'lots': [lot[:4] for lot in lots]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path)
    parser.add_argument('--blocks', type=int, nargs=2, default=(2, 3), metavar=('COLUMNS', 'ROWS'))
    parser.add_argument('--seed', type=int, default=1)
    args = parser.parse_args()
    result = town(random.Random(args.seed), *args.blocks)
    args.output.write_text(json.dumps(result), encoding='utf-8')
    print(f"{len(result['buildings'])} buildings on {len(result['lots'])} lots")


if __name__ == '__main__':
    main()
