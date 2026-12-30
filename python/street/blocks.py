# SPDX-License-Identifier: GPL-3.0-or-later
"""Blocks between roads, read from the edge lines that the road generator wrote.

``tools/wire_roads`` writes them from the roads saved by wire. Which line goes on into
which follows from the numbers of the roads; nothing is joined because it lies near.
"""
from dataclasses import dataclass
import math

VERSION = 1
FLAT = .06      # a curve becomes a chain of straight edges this close to it


@dataclass(frozen=True)
class Side:
    """One straight edge of an outline from ``a``. ``name`` says what lies along it and
    ``s`` where the edge starts and ends on that, in metres along a road. ``ground`` is how high
    people walk there: on a pavement, or on the road itself at 0."""
    a: tuple
    name: tuple
    s: tuple
    road: float = 0.    # width of the road there, 0 beside a neighbour
    ground: float = 0.


def length(ring, i):
    return math.dist(ring[i].a, ring[(i+1) % len(ring)].a)


def area(ring):
    p = [side.a for side in ring]
    return sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(p, p[1:]+p[:1]))/2


def read_blocks(roads):
    """Outlines of the blocks, counterclockwise, and why others are left out."""
    if roads.get('version') != VERSION:
        raise ValueError(f"roads of version {roads.get('version')} are not supported")
    segments = {s['id']: s for s in roads['segments']}
    nodes = {}
    for s in roads['segments']:
        for role, node in zip(('start', 'end'), s['nodes']):
            nodes.setdefault(node, []).append((s['id'], role))
    lines = {(e['segment'], e['side']): e for e in roads['edges']}
    # With the plot on the left a corner is walked from "to" to "from".
    corners = {tuple(c['to']): c for c in roads['corners']}
    blocks, refused, left = [], [], set(lines)
    while left:
        start = here = min(left)
        ring, why = [], ''
        while True:
            left.discard(here)
            number, side = here
            road, line = segments[number], lines[here]
            if not road['on_ground']:
                why = f'road {number} is not on the ground'
            width = road['width']
            points, along = line['points'], line['along']
            if side == 'right':
                points, along = points[::-1], along[::-1]
            # Roads written before they named their pavements have none.
            ground = points[0][2] if points and line.get('pavement') else 0.
            ring += _straight(points, along, ('road', number, side), width, ground)
            role = 'end' if side == 'left' else 'start'
            corner = corners.get((number, role, side))
            if corner:
                ends = corner['to'], corner['from']
                name = 'corner', *ends[0], *ends[1]
                width = max(segments[e[0]]['width'] for e in ends)
                points, step = corner['points'][::-1], [0.]
                for p, q in zip(points, points[1:]):
                    step.append(step[-1]+math.dist(p, q))
                ring += _straight(points, step, name, width)
                number, role, side = corner['from']
            elif len(nodes[road['nodes'][role == 'end']]) == 1:
                # Round the end of a road that stops here.
                side = 'right' if side == 'left' else 'left'
                if points:
                    other = lines[number, side]['points']
                    end = other[-1 if role == 'end' else 0]
                    ring.append(Side(tuple(points[-1][:2]), ('end', number, role), (0., math.dist(points[-1][:2], end[:2])), width))
            else:
                why = f'the edge of road {number} does not go on at its {role}'
                break
            here = number, side
            if here == start:
                break
            if here not in left:
                why = f'the edges at road {number} do not close'
                break
        ring = _clean(ring)
        if why:
            refused.append(why)
        elif len(ring) > 2 and area(ring) > 0:
            blocks.append(ring)
    return blocks, refused


def _straight(points, along, name, width, ground=0.):
    """Sides along a line without its last point."""
    keep = {0, len(points)-1}
    todo = [(0, len(points)-1)] if points else []
    while todo:
        i, j = todo.pop()
        a, b = points[i], points[j]
        size = math.dist(a[:2], b[:2])
        far, at = max(((abs((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))/size if size > 1e-9 else math.dist(a[:2], p[:2]), k)
                       for k, p in enumerate(points[i+1:j], i+1)), default=(0., 0))
        if far > FLAT:
            keep.add(at)
            todo += (i, at), (at, j)
    keep = sorted(keep) if points else []
    return [Side(tuple(points[i][:2]), name, (along[i], along[j]), width, ground) for i, j in zip(keep, keep[1:])]


def _clean(ring):
    """Without edges of no length."""
    return [side for i, side in enumerate(ring) if length(ring, i) > 1e-3]
