# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the poles of every street stand; what hangs on them is decided by wire."""
import bisect
import math

from . import chance

SPAN, SHORTEST, LONGEST = 29., 14., 44.
INSET = .22           # from the edge of the road, on the gutter
BESIDE = 4.5, 11.     # from the mouth of a street: good, and just possible, for a pole that serves both
STRAIGHT = math.radians(40)


def routes(roads, openings, seed, before=()):
    """One line of poles for each street, in the form ``tools/wire_roads/export_wires.mts``
    reads. ``before`` is the result for the roads as they were, whose poles stay if they can.

    A pole keeps clear of ``openings`` and of the mouths of other streets. Where streets
    meet, the later one starts from or passes over a pole of the earlier one.
    """
    edges = {(e['segment'], e['side']): e for e in roads['edges']}
    segments = {s['id']: s for s in roads['segments'] if s['on_ground']}
    closed = {}
    for road, side, a, b, _ in openings:
        closed.setdefault((road, side), []).append((a-.5, b+.5))
    old = {}
    for route in before:
        for stand in route['stands']:
            old.setdefault(tuple(stand[:2]), []).append(stand[2])
    streets = _streets(segments, edges)
    streets.sort(key=lambda s: (-sum(segments[i]['length'] for i, _ in s), s))
    joints = {}
    for s in segments.values():
        for n in s['nodes']:
            joints.setdefault(n, set()).add(s['id'])
    nodes = _nodes(segments, edges)
    result, standing = [], []
    for street in streets:
        length, passed = _passed(street, segments)
        if length < 16.:
            continue
        here = {i for i, _ in street}
        meetings = [(t, max(segments[o]['width'] for o in joints[n]-here)/2) for t, n in passed if joints[n]-here]
        options = []
        for side in ('left', 'right'):
            candidates = _candidates(street, side, segments, edges, closed, old)
            candidates = [c for c in candidates if all(math.dist(c[1][:2], p[:2]) > 6. for p in standing)]
            candidates = [(*c, 0., {m: gain for m, w in meetings if (gain := sum(4.*(abs(c[0]-m) < w+reach) for reach in BESIDE))})
                          for c in candidates]
            for t, n in passed:
                along = max(segments[i]['width'] for i in joints[n] & here)/2+BESIDE[t in (0., length)]
                across = max((segments[i]['width'] for i in joints[n]-here), default=0.)/2+.5
                near = min(standing, key=lambda p: math.dist(p[:2], nodes[n]), default=None)
                if near and math.dist(near[:2], nodes[n]) < math.hypot(along, across):
                    # Lines that leave the street pass over gardens, so their span is to be short.
                    off = min(math.dist(near[:2], p[:2]) for i in joints[n] & here for q in ('left', 'right') for p in edges[i, q]['points'])
                    candidates.append((t, near, None, -50., max(0., off-3.), {}))
            cost, line = _line(sorted(candidates, key=lambda c: c[0]), length)
            options.append((cost+chance(seed, f'side {street[0][0]} {side}').random(), side, line))
        _, side, line = min(options, key=lambda o: o[0])
        if not line:
            continue
        standing += [p for _, p, stand, *_ in line if stand]
        result.append({'seed': chance(seed, f'wires {street[0][0]}').randrange(1, 1 << 30), 'side': -1 if side == 'left' else 1,
                       'roads': [i for i, _ in street], 'points': [list(p) for _, p, *_ in line],
                       'stands': [list(stand) for _, _, stand, *_ in line if stand]})
    return result


def _end(segment, edges, start):
    """Middle of a road at one end and the direction out of it."""
    i = 0 if start else -1
    j = 1 if start else -2
    a, b = ([sum(edges[segment, side]['points'][k][c] for side in ('left', 'right'))/2 for c in (0, 1)] for k in (i, j))
    return a, math.atan2(a[1]-b[1], a[0]-b[0])


def _nodes(segments, edges):
    found = {}
    for i, s in segments.items():
        for n, start in zip(s['nodes'], (True, False)):
            found.setdefault(n, []).append(_end(i, edges, start)[0])
    return {n: tuple(sum(p[k] for p in points)/len(points) for k in (0, 1)) for n, points in found.items()}


def _streets(segments, edges):
    """Chains of (segment, forward) that go straight on through the nodes."""
    ends = {}
    for i, s in segments.items():
        for n, start in zip(s['nodes'], (True, False)):
            ends.setdefault(n, []).append((i, start))
    follow = {}
    for n, here in ends.items():
        pairs = []
        for k, a in enumerate(here):
            for b in here[:k]:
                turn = abs(math.remainder(_end(a[0], edges, a[1])[1]-_end(b[0], edges, b[1])[1]-math.pi, 2*math.pi))
                if turn < STRAIGHT and a[0] != b[0]:
                    pairs.append((turn, a, b))
        for _, a, b in sorted(pairs):
            if a not in follow and b not in follow:
                follow[a], follow[b] = b, a
    result, done = [], set()
    # Closed loops have no first segment and start at their lowest one.
    firsts = [(i, start) for i in sorted(segments) for start in (True, False) if (i, start) not in follow]
    for i, start in firsts+[(i, True) for i in sorted(segments)]:
        street = []
        while i not in done:
            done.add(i)
            street.append((i, start))
            after = follow.get((i, not start))
            if after is None:
                break
            i, start = after
        if street:
            result.append(street)
    return result


def _passed(street, segments):
    """Length of a street and its nodes with their distance from the start."""
    t, passed = 0., []
    for i, forward in street:
        nodes = segments[i]['nodes']
        passed.append((t, nodes[0 if forward else 1]))
        t += segments[i]['length']
    passed.append((t, nodes[1 if forward else 0]))
    return t, passed


def _candidates(street, side, segments, edges, closed, old):
    result, t = [], 0.
    for i, forward in street:
        here = side if forward else {'left': 'right', 'right': 'left'}[side]
        points, along = edges[i, here]['points'], edges[i, here]['along']
        length = segments[i]['length']
        for k in range(math.ceil(along[0]+1.), math.floor(along[-1]-1.)+1):
            if any(a < k < b for a, b in closed.get((i, here), ())):
                continue
            j = min(max(bisect.bisect_right(along, k), 1), len(along)-1)
            (ax, ay, az), (bx, by, bz) = points[j-1], points[j]
            u, size = (k-along[j-1])/(along[j]-along[j-1]), math.dist((ax, ay), (bx, by))
            inward = INSET/size if here == 'left' else -INSET/size
            p = ax+(bx-ax)*u+inward*(by-ay), ay+(by-ay)*u-inward*(bx-ax), az+(bz-az)*u
            stays = any(abs(k-s) < 1.01 for s in old.get((i, here), ()))
            result.append((t+(k if forward else length-k), tuple(round(c, 3) for c in p), (i, here, k), -3.*stays))
        t += length
    return result


def _line(candidates, length):
    """The cheapest row of poles: even spans, ends close to the ends of the street, and one
    pole, not several, beside every meeting."""
    best = []
    for j, (t, _, _, cost, off, beside) in enumerate(candidates):
        gain = sum(beside.values())
        options = [(max(0., (t-10.)/7)**2-gain, None)]
        for i, (s, *_, away, passed) in enumerate(candidates[:j]):
            if SHORTEST <= t-s <= LONGEST:
                twice = sum(min(passed[m], beside[m]) for m in passed.keys() & beside)
                options.append((best[i][0]+((t-s-SPAN)/7)**2+max(off, away)*(t-s)/8-gain+twice, i))
        least, i = min(options, key=lambda o: o[0])
        best.append((least+cost, i))
    ends = [(c+max(0., (length-candidates[j][0]-10.)/7)**2, j) for j, (c, i) in enumerate(best) if i is not None]
    if not ends:
        return math.inf, []
    total, j = min(ends)
    line = []
    while j is not None:
        line.append(candidates[j])
        j = best[j][1]
    return total, line[::-1]
