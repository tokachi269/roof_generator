# SPDX-License-Identifier: GPL-3.0-or-later
"""Service drops from the lines of wire to the houses of a town.

    python python/connect_town.py town.pickle poles.json wires.json drops.json

``poles.json`` comes from ``build_town.py`` and ``wires.json`` from
``tools/wire_roads/export_wires.mts``. An existing ``drops.json`` is read first, so that
small edits leave the drops at their poles.
"""
import argparse
import json
from pathlib import Path
import pickle
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]/'addon')]

from street.drops import connect, poles


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('town', 'poles', 'wires', 'drops'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    town = pickle.loads(args.town.read_bytes())
    routes, wires = (json.loads(p.read_text(encoding='utf-8')) for p in (args.poles, args.wires))
    before = json.loads(args.drops.read_text(encoding='utf-8'))['drops'] if args.drops.exists() else None
    drops, refused = connect(town.houses, poles(routes['routes'], wires), before)
    args.drops.write_text(json.dumps({'version': 1, 'drops': drops}), encoding='utf-8')
    print(f'{len(drops)} of {len(town.houses)} houses connected')
    for why in refused:
        print('left out:', why)


if __name__ == '__main__':
    main()
