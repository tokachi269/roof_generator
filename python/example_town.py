# SPDX-License-Identifier: GPL-3.0-or-later
"""Example input for blender_generate_buildings.py: an ordinary Japanese suburb.

    python python/example_town.py town.json --blocks 2 3 --seed 1

Narrow roads that are not quite parallel enclose blocks with two rows of lots. Lots
are slanted, cut off at crossings, or lie behind another lot with a narrow access.
Only the lots are laid out here; the generator fits every house to its lot. The shares
of roof types are plausible choices for modern housing, not survey data.
"""
import argparse
import json
import math
from pathlib import Path
import random

ROOFS = (('gable', 46), ('hip', 20), ('shed', 24), ('flat', 10))
PITCHES = {'gable': (.3, .4, .45, .5), 'hip': (.35, .4, .45), 'shed': (.1, .15, .2), 'flat': (.45,)}
CORNER_CUT = 2.
ACCESS = 2.3


def between(a, b, t):
    return a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t


def inset(ring, gaps):
    """Move the sides of a convex block inward, each by its own distance."""
    lines = []
    for a, b, gap in zip(ring, ring[1:]+ring[:1], gaps):
        size = math.dist(a, b)
        n = (a[1]-b[1])/size, (b[0]-a[0])/size
        lines.append((n, n[0]*a[0]+n[1]*a[1]+gap))
    result = []
    for (n, c), (m, d) in zip(lines[-1:]+lines[:-1], lines):
        turn = n[0]*m[1]-n[1]*m[0]
        result.append(((c*m[1]-d*n[1])/turn, (n[0]*d-m[0]*c)/turn))
    return result


def row(rng, a, b, c, d, roads):
    """Lots along the road a-b with the back line d-c; roads right, front, left."""
    right, front, left = roads
    cuts, used, length = [0.], 0., math.dist(a, b)
    deep = (math.dist(b, c)+math.dist(a, d))/2 > 18
    while length-used > 8:
        width = rng.uniform(12.5, 15.5) if deep else rng.choice((rng.uniform(6, 8.5), *(rng.uniform(9, 12.5) for _ in range(3))))
        if length-used-width < 7.5:
            width = length-used
        used += width
        cuts.append(used/length)
    lean = [0., *(rng.uniform(-.8, .8)/length for _ in cuts[2:]), 0.]
    for i, (s, t) in enumerate(zip(cuts, cuts[1:])):
        p, q = between(a, b, s), between(a, b, t)
        r, o = between(d, c, t+lean[i+1]), between(d, c, s+lean[i])
        first, last = i == 0, i == len(cuts)-2
        if deep and math.dist(p, q) > 11 and not last:
            # Two lots behind each other; the rear one keeps a narrow access.
            k = ACCESS/math.dist(p, q)
            half = rng.uniform(.46, .52)
            m, n = between(p, o, half), between(q, r, half)
            door, inner = between(p, q, k), between(m, n, k)
            sides = {5: left} if first else {}
            yield [p, door, inner, n, r, o], {0: front, **sides}
            yield [door, q, n, inner], {0: front}
            continue
        points, sides = [p, q, r, o], {0: front}
        if last:
            sides[1] = right
        if first:
            sides[3] = left
        if last and right:
            u, v = CORNER_CUT/math.dist(p, q), CORNER_CUT/math.dist(q, r)
            points[1:2] = [between(q, p, u), between(q, r, v)]
            sides = {0: front, 1: front, 2: right, **({4: left} if first else {})}
        yield points, sides


def town(rng, columns, rows):
    corners, y = [], 0.
    for j in range(rows+1):
        x, line = 0., []
        for i in range(columns+1):
            line.append((x+rng.uniform(-3, 3), y+rng.uniform(-2.5, 2.5)))
            x += rng.uniform(46, 62)
        corners.append(line)
        y += rng.choice((30., 32., 45.))
    across = [rng.choice((4., 5., 6.)) for _ in range(rows+1)]
    along = [rng.choice((4., 4., 5.)) for _ in range(columns+1)]
    lots = []
    for j in range(rows):
        for i in range(columns):
            ring = [corners[j][i], corners[j][i+1], corners[j+1][i+1], corners[j+1][i]]
            roads = across[j], along[i+1], across[j+1], along[i]
            a, b, c, d = inset(ring, [w/2 for w in roads])
            left, right = between(a, d, .5), between(b, c, .5)
            lots += row(rng, a, b, right, left, (roads[1], roads[0], roads[3]))
            lots += row(rng, c, d, left, right, (roads[3], roads[2], roads[1]))
    angle = rng.uniform(-.5, .5)
    north = round(math.sin(angle), 4), round(math.cos(angle), 4)
    buildings = []
    for index, (points, roads) in enumerate(lots):
        if rng.random() < .04:
            continue
        buildings.append({
            'name': f'house_{index}', 'seed': index,
            'lot': {'points': [(round(x, 4), round(y, 4)) for x, y in points], 'roads': roads, 'north': north},
            'lower_type': rng.choice(('shed', 'gable')), 'lower_pitch': .25,
            'roofs': roof_choices(rng, points),
        })
    return {'buildings': buildings,
            'lots': [{'points': p, 'roads': r} for p, r in lots]}


def roof_choices(rng, points):
    """Every roof type once, in the order in which this house would like it."""
    order = sorted(ROOFS, key=lambda r: -rng.random()**(1/r[1]))
    angle = math.atan2(points[1][1]-points[0][1], points[1][0]-points[0][0])
    overhang = rng.choice((.25, .35, .45))
    choices = []
    for kind, _ in order:
        turns = rng.sample(range(4), 4) if kind == 'shed' else rng.sample(range(2), 2) if kind == 'gable' else (0,)
        pitch = rng.choice(PITCHES[kind])
        for turn in turns:
            a = angle+turn*math.pi/2
            choices.append({
                'roof_type': kind, 'pitch': pitch,
                'reference_direction': (round(math.cos(a), 6), round(math.sin(a), 6)),
                **({'lower_type': 'flat'} if kind == 'flat' else {}),
                'finish': {'eave_overhang': .05, 'verge_overhang': .05, 'ridge_height': 0} if kind == 'flat'
                else {'eave_overhang': overhang, 'verge_overhang': min(.25, overhang)},
            })
    return choices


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
