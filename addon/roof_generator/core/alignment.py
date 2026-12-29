# SPDX-License-Identifier: GPL-3.0-or-later
"""Remove drawing noise from the outlines of one building before a roof is built.

Surveyed, exported or rounded outlines have edges that are almost parallel, square
or on one line. Every edge is put on a common line with the longer edges it agrees
with inside the tolerance, and the corners are the intersections of these lines.
Edges that disagree by more keep their own line, so real angles stay. Parallel lines
lie whole tolerances apart. Widths that are meant to be equal are then exactly
equal, and the roof gets no ridge or valley of a fraction of a millimetre.
"""
from dataclasses import dataclass
import math


@dataclass
class _Line:
    direction: tuple[float, float]
    offset: float

    @property
    def normal(self):
        return -self.direction[1], self.direction[0]


def align(outlines, tolerance):
    """The outlines with common lines; unchanged where a corner would move far."""
    outlines = tuple(tuple((float(x), float(y)) for x, y in o) for o in outlines)
    if tolerance <= 0:
        return outlines
    edges = [(o, i, a, b) for o, ring in enumerate(outlines)
             for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])) if math.dist(a, b) > tolerance]
    edges.sort(key=lambda e: -math.dist(e[2], e[3]))
    directions, lines, owner = [], [], {}
    for o, i, a, b in edges:
        size = math.dist(a, b)
        own = (b[0]-a[0])/size, (b[1]-a[1])/size
        middle = (a[0]+b[0])/2, (a[1]+b[1])/2
        for d in directions:
            # Turn around the middle: neither end may move further than allowed.
            turned = min(((d[0], d[1]), (-d[1], d[0]), (-d[0], -d[1]), (d[1], -d[0])),
                         key=lambda q: math.dist(q, own))
            if math.dist(turned, own)*size/2 <= tolerance:
                own = turned
                break
        else:
            directions.append(own)
        for line in lines:
            along = own[0]*line.direction[0]+own[1]*line.direction[1]
            if abs(abs(along)-1) < 1e-12 and \
                    abs(line.normal[0]*middle[0]+line.normal[1]*middle[1]-line.offset) <= tolerance*.75:
                break
        else:
            line = _Line(own, -own[1]*middle[0]+own[0]*middle[1])
            for other in lines:
                along = own[0]*other.direction[0]+own[1]*other.direction[1]
                if abs(abs(along)-1) < 1e-12:
                    # Measure from the longest parallel line.
                    sign = 1 if along > 0 else -1
                    steps = round((line.offset-sign*other.offset)/tolerance)
                    line.offset = sign*other.offset+steps*tolerance
                    break
            lines.append(line)
        owner[o, i] = line
    return tuple(_corners(ring, [owner.get((o, i)) for i in range(len(ring))], tolerance)
                 for o, ring in enumerate(outlines))


def _corners(ring, lines, tolerance):
    result = []
    for i, p in enumerate(ring):
        first, second = lines[i-1], lines[i]
        if first is None or second is None:
            return ring
        (a, b), (c, d) = first.normal, second.normal
        turn = a*d-b*c
        if first is second:
            miss = a*p[0]+b*p[1]-first.offset
            q = p[0]-miss*a, p[1]-miss*b
        elif abs(turn) < 1e-9:
            return ring
        else:
            q = (first.offset*d-second.offset*b)/turn, (a*second.offset-c*first.offset)/turn
        if math.dist(p, q) > 4*tolerance:
            return ring
        result.append(q)
    return tuple(result)
