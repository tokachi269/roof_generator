# SPDX-License-Identifier: GPL-3.0-or-later
"""Lots and houses on the blocks between the roads of wire.

    python python/build_town.py roads.json town.pickle --plan plan.json

``roads.json`` comes from ``tools/wire_roads``. ``plan.json`` is written on the first run
and read on the next, so that the houses stay when the roads were edited a little.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import pickle
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]/'addon')]

from street.town import build


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('roads', type=Path)
    parser.add_argument('town', type=Path)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--openings', type=Path, help='driveways, to be lowered in the roads')
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--developed', type=int, default=1978)
    parser.add_argument('--now', type=int, default=2025)
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    roads = json.loads(args.roads.read_text(encoding='utf-8'))
    plan = json.loads(args.plan.read_text(encoding='utf-8')) if args.plan and args.plan.exists() else None
    with ProcessPoolExecutor(args.jobs) as pool:
        town = build(roads, args.seed, args.developed, args.now, plan, pool.map)
    args.town.write_bytes(pickle.dumps(town))
    if args.plan:
        args.plan.write_text(json.dumps(town.plan), encoding='utf-8')
    if args.openings:
        args.openings.write_text(''.join('%d %s %.3f %.3f\n' % o for o in town.openings), encoding='utf-8')
    print(f'{len(town.houses)} houses on {len(town.plan)} blocks')
    for why in town.refused:
        print('left out:', why)


if __name__ == '__main__':
    main()
