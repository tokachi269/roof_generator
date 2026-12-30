# SPDX-License-Identifier: GPL-3.0-or-later
"""Lots and houses on the blocks between the roads of wire.

    python python/build_town.py roads.json town.pickle --plan plan.json

``roads.json`` comes from ``tools/wire_roads``. ``plan.json`` is written on the first run
and read on the next, so that the houses stay when the roads were edited a little. The
same holds for ``--poles``, the input of ``tools/wire_roads/export_wires.mts``.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import pickle
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]/'addon')]

from street.district import DISTRICTS, Zones, zones
from street.poles import routes
from street.town import build


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('roads', type=Path)
    parser.add_argument('town', type=Path)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--openings', type=Path, help='driveways, to be lowered in the roads')
    parser.add_argument('--poles', type=Path, help='where the poles stand')
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--district', default='suburb',
                        help=f"kind of area: {', '.join(DISTRICTS)}, or a JSON file with other values and areas")
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    roads = json.loads(args.roads.read_text(encoding='utf-8'))
    plan = json.loads(args.plan.read_text(encoding='utf-8')) if args.plan and args.plan.exists() else None
    districts = (Zones(DISTRICTS[args.district]) if args.district in DISTRICTS
                 else zones(json.loads(Path(args.district).read_text(encoding='utf-8'))))
    with ProcessPoolExecutor(args.jobs) as pool:
        town = build(roads, args.seed, districts, plan, pool.map)
    args.town.write_bytes(pickle.dumps(town))
    if args.plan:
        args.plan.write_text(json.dumps(town.plan), encoding='utf-8')
    if args.openings:
        args.openings.write_text(''.join('%d %s %.3f %.3f %s\n' % o for o in town.openings), encoding='utf-8')
    if args.poles:
        before = json.loads(args.poles.read_text(encoding='utf-8'))['routes'] if args.poles.exists() else ()
        lines = routes(roads, town.openings, args.seed, before)
        args.poles.write_text(json.dumps({'version': 1, 'routes': lines}), encoding='utf-8')
        served = {i for line in lines for i in line['roads']}
        print('roads without poles:', [s['id'] for s in roads['segments'] if s['id'] not in served])
    print(f'{len(town.houses)} houses and {len(town.grounds)} open lots on {len(town.plan)} blocks')
    for why in town.refused:
        print('left out:', why)


if __name__ == '__main__':
    main()
