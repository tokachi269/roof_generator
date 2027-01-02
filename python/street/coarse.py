# SPDX-License-Identifier: GPL-3.0-or-later
"""A lot as it looks from afar: the same things in the same places with fewer faces.

What was made as a rod stays one, however thin, as strips as wide and as deep as it is. Only what
covers less than about the error squared is left out, and a row of equal rods counts as one thing."""
import math

import numpy as np

from .parts import Parts
from .roofing import BEHIND

COURSES = 'kawara', 'slabs'
# Of the error that is allowed: how far a line may leave its points, and what is too thin to show its side.
FINE = 1/2
THIN = 2/3
# An opening shows its shape, and what it was cut into stays flat around it.
EDGE = 1/8
# What covers less than this many times the error squared is left out, unless it is a line longer
# than so many times the error.
SEEN = .5
LONG = 4.
# A side whose half thickness lies this much along the way out looks straight outwards.
STRAIGHT = .45
# Rods in a row become fewer and wider when they stand closer than this many times the error.
CLOSE = 1.5
# Equal upright rods nearer than this (m) are a row, such as posts.
ROW = 2.5
# A rounded surface is drawn through one point in each cube of this many times the error.
CUBE = 1.5
# What keeps less than this of its surface that way was no rounded surface at that size.
KEPT = .6


def coarse(parts, off):
    """New parts that leave the shape of ``parts`` by about ``off`` metres at most."""
    found = Parts()
    points = {key: np.array(own, float).reshape(-1, 3) for key, (own, _) in parts.faces.items() if key[0] not in COURSES or 'edge' in key}
    middle = np.mean([p[:, :2].mean(0) for p in points.values() if len(p)], 0) if points else np.zeros(2)
    moved = _gathered(parts, points, off)
    for key, (own, faces) in parts.faces.items():
        if key not in points:
            continue
        p, made, gone = points[key], {}, np.zeros(len(faces), bool)
        for first, count, _ in (*parts.rods.get(key, ()), *parts.sheets.get(key, ())):
            gone[first:first+count] = True
        _rods(p, parts.rods.get(key, ()), faces, middle, off, made)
        _sheets(p, parts.sheets.get(key, ()), faces, off, made)
        for first, count in parts.rounded.get(key, ()):
            fewer = _rounded(p, faces[first:first+count], moved[key], off)
            if fewer is not None:
                gone[first:first+count] = True
                made.setdefault(first, []).extend(fewer)
        below = key == ('paint', BEHIND) and parts.covered
        for i in np.flatnonzero(~gone):
            corners = [own[j] for j in faces[i]]
            if not _small(corners, off) and not (below and _upward(corners)):
                made.setdefault(int(i), []).append(corners)
        _write(found, key, parts, made, len(faces))
    for key, ring in parts.covered:
        found.face(key, *ring)
    return found


def _unseen(long, wide, off, reached=None):
    return long*wide < SEEN*off*off and (long if reached is None else reached) < LONG*off


def _small(corners, off):
    return all(max(c)-min(c) <= off/2 for c in zip(*corners))


def _write(found, key, parts, made, count):
    """The faces in their old order, with the water on them and the walls their pattern begins at."""
    begins, water = {}, parts.water.get(key, {})
    first = 0
    for i in sorted(made):
        begins[i] = first
        for ring in made[i]:
            found.face(key, *ring)
            if i in water:
                found.water.setdefault(key, {})[first] = water[i]
            first += 1
    old = np.array(sorted(begins), int)
    new = np.array([*(begins[i] for i in old), first])
    for start, many, wall in parts.laid.get(key, ()):
        a, b = new[np.searchsorted(old, (start, start+many))]
        if b > a:
            found.laid.setdefault(key, []).append((int(a), int(b-a), wall))


def _rods(p, rods, faces, middle, off, made):
    alike = {}
    for rod in rods:
        alike.setdefault((len(rod[2]), len(rod[2][0])), []).append(rod)
    for (rows, corners), same in alike.items():
        if (rows, corners) == (2, 4):
            _bars(p, same, faces, middle, off, made)
        else:
            _pipes(p, same, middle, off, made)


def _pipes(p, rods, middle, off, made):
    """Rods with equally many sections of equally many corners, all at once."""
    s = p[np.fromiter((i for _, _, each in rods for ring in each for i in ring), np.int64).reshape(len(rods), len(rods[0][2]), -1)]
    line = s.mean(2)
    out = _out(line.mean(1), middle)[:, None]
    along = _unit(np.gradient(line, axis=1))
    beside = np.abs((along*out).sum(2, keepdims=True)) > .9
    across = _unit(np.cross(along, np.where(beside, (0., 0., 1.), out)))
    deep = np.cross(across, along)
    reach = s-line[:, :, None]
    spans = [(t.min(2, keepdims=True), t.max(2, keepdims=True)) for t in ((reach*axis[:, :, None]).sum(3) for axis in (across, deep))]
    wide, high = ((top-low).max((1, 2)) for low, top in spans)
    far = np.sqrt((np.diff(line, axis=1)**2).sum(2)).sum(1)
    # A line that curls up is no longer than the room it takes.
    reached = np.sqrt(((line-line[:, :1])**2).sum(2)).max(1)
    for i, (first, count, sections) in enumerate(rods):
        if _unseen(max(far[i], min(wide[i], high[i])), max(wide[i], high[i]), off, reached[i]):
            continue
        # Which ends are closed: what is in an open one is seen from afar too.
        ends = count-(len(sections)-1)*len(sections[0])
        closed = ends > 0, ends > 1
        if far[i] <= off*FINE and min(wide[i], high[i]) > off*FINE:
            # A plate: the end that looks away from the house, or up.
            way = line[i, -1]-line[i, 0]
            last = bool(way @ out[i, 0]+way[2] >= 0)
            if closed[last]:
                end = s[i, -1 if last else 0]
                made[first] = _plain([end[_ring(end[None], off*FINE)]])
                continue
        opening = not any(closed) and min(wide[i], high[i]) > off
        kept = _line(s[i], off*EDGE) if opening else _line(line[i, :, None], off*FINE)
        if opening and far[i] <= off*FINE:
            # A plate with a hole, without the side of the hole.
            size = np.ptp(s[i], 1).sum(1)
            kept = sorted({int(size.argmax()), int(size.argmin())})
            kept = kept if len(kept) > 1 else [0, len(size)-1]
        if min(wide[i], high[i]) <= off:
            # Crossed strips, so that it is as wide from every side.
            rings = []
            for axis, (low, top) in ((across, spans[0]), (deep, spans[1])):
                a, b = ((line[i]+axis[i]*end[i])[kept] for end in (low, top))
                rings.append(np.stack((a[:-1], b[:-1], b[1:], a[1:]), 1))
            made[first] = _plain(np.concatenate(rings))
            continue
        t = s[i][np.ix_(kept, _ring(s[i], off*EDGE, False) if opening else _ring(s[i], off*FINE))]
        u = np.roll(t, 1, 1)
        made[first] = _plain(np.stack((t[:-1], t[1:], u[1:], u[:-1]), 2).reshape(-1, 4, 3))
        made[first] += _plain([ring for ring, shut in zip((t[0], t[-1][::-1]), closed) if shut])


def _bars(p, rods, faces, middle, off, made):
    """Rods with two sections of four corners, all at once."""
    c = p[np.fromiter((i for _, _, each in rods for ring in each for i in ring), np.int64).reshape(-1, 8)]
    # The edges along the three ways of a box, each the mean of four.
    ways = np.stack((c[:, [1, 2, 5, 6]].mean(1)-c[:, [0, 3, 4, 7]].mean(1), c[:, [3, 2, 7, 6]].mean(1)-c[:, [0, 1, 4, 5]].mean(1), c[:, 4:].mean(1)-c[:, :4].mean(1)), 1)
    size = np.sqrt((ways**2).sum(2))
    # From the longest to the thinnest; a square bar is seen from the side that looks outwards.
    order = np.argsort(-size, 1, kind='stable')
    unit = ways/np.maximum(size, 1e-9)[..., None]
    at = c.mean(1)
    out = _out(at, middle)
    n = np.arange(len(at))
    # Posts in a row face across it, everything else away from the middle of the lot.
    step = np.diff(at, axis=0)*(1., 1., 0.)
    upright = np.abs(unit[n, order[:, 0], 2]) > .7
    step[~upright[1:] | ~upright[:-1] | (np.abs(np.diff(size, axis=0)) > 1e-3).any(1) | (np.sqrt((step**2).sum(1)) > ROW)] = 0.
    row = np.zeros_like(at)
    row[1:] = step
    row[:-1] = np.where(step.any(1)[:, None], step, row[:-1])
    across = _unit(row[:, [1, 0, 2]]*(-1., 1., 1.))
    out = np.where(row.any(1)[:, None], np.where(((across*out).sum(1) >= 0)[:, None], across, -across), out)
    away = np.abs((unit*out[:, None]).sum(2))
    square = (size[n, order[:, 2]] > .5*size[n, order[:, 1]]) & (away[n, order[:, 1]] > away[n, order[:, 2]])
    order[square, 1:] = order[square, :0:-1]
    long, wide, deep = (ways[n, order[:, k]] for k in range(3))
    length, width, depth = (size[n, order[:, k]] for k in range(3))
    thin = np.minimum(width, depth) <= off*THIN
    for i, (first, count, _) in enumerate(rods):
        if not thin[i]:
            made[first] = [[tuple(p[j]) for j in f] for f in faces[first:first+count]]
    runs = [(run, step) for run, step, all_ in _rows(at, long, wide, deep, length, width, depth, thin, off)
            if not _unseen(length[run[0]], width[run[0]]*all_, off)]
    if not runs:
        return
    who = np.array([run[len(run)//2] for run, _ in runs])
    q, a, b, d, out = at[who], long[who]/2, wide[who]/2, deep[who]/2, out[who]
    for i, (run, step) in enumerate(runs):
        if len(run) > 1:
            pitch = math.hypot(*step)
            across = abs(b[i] @ step)*depth[who[i]] >= abs(d[i] @ step)*width[who[i]]
            size = (width if across else depth)[who[i]]
            if pitch-size <= FINE*min(off, size):
                # Boards side by side are one sheet.
                q[i], more = (at[run[0]]+at[run[-1]])/2, (pitch*(len(run)-1)+size)/size
            else:
                # As wide together as they were one by one.
                more = len(run)
            (b if across else d)[i] *= more
    thick = 2*np.sqrt((d**2).sum(1))
    level = np.abs(d[:, 2]) > .35*thick
    up = np.where(d[:, 2:] >= 0, d, -d)
    front = np.where(((d*out).sum(1) >= 0)[:, None], d, -d)
    edge = np.where(((b*out).sum(1) >= 0)[:, None], b, -b)
    first = np.array([rods[i][0] for i in who])
    # A level one is its upper side and the edge that looks away from the house. An upright one shows
    # both edges where it is deep, and one where the wide side does not look straight outwards.
    shown, solid = thick > off*FINE/4, thick > off*FINE
    turned = np.abs((d*out).sum(1)) < STRAIGHT*thick
    for which, f, w in ((~level, front, b), (level, up, b), (shown & (level | solid | turned), edge, d), (solid & ~level, -edge, d)):
        # Every one looks away from the middle of the bar.
        w = np.where(((np.cross(a, w)*f).sum(1) >= 0)[:, None], w, -w)
        rings = np.stack((q+f-a-w, q+f+a-w, q+f+a+w, q+f-a+w), 1)[which]
        for i, ring in zip(first[which].tolist(), _plain(rings)):
            made.setdefault(i, []).append(ring)


def _rows(at, long, wide, deep, length, width, depth, thin, off):
    """Thin bars that stand next to each other at equal distances, as many together as the error
    allows, or all where they almost touch: (their numbers, the step between
    them, how many the whole row has)."""
    n, i = len(at), 0
    if n > 1:
        way = long/np.maximum(length, 1e-9)[:, None]
        step = np.diff(at, axis=0)
        slid = (step*way[:-1]).sum(1)
        step -= slid[:, None]*way[:-1]
        far = np.sqrt((step**2).sum(1))
        unit = step/np.maximum(far, 1e-9)[:, None]
        size = np.maximum(np.abs((unit*wide[:-1]).sum(1)), np.abs((unit*deep[:-1]).sum(1)))
        like = thin[:-1] & thin[1:] & (np.abs((way[:-1]*way[1:]).sum(1)) > .999) & (np.abs(np.diff(width)) < 1e-3) & (np.abs(np.diff(depth)) < 1e-3) & (far > 1e-4)
        # One that goes on where the other ends is not beside it.
        like &= np.abs(slid) < .5*length[:-1]
        touch = like & (far-size <= FINE*np.minimum(off, size)) & (far > .9*size) & (np.abs(slid) < off*FINE) & (np.abs(np.diff(length)) < off*FINE)
        like &= touch | (far*2 <= CLOSE*off)
        even = np.sqrt((np.diff(step, axis=0)**2).sum(1)) < .1*far[:-1]
    while i < n:
        j = i
        if i < n-1 and like[i]:
            j = i+1
            while j < n-1 and like[j] and even[j-1] and touch[j] == touch[i]:
                j += 1
        many = 1 if j == i else j-i+1 if touch[i] else int(CLOSE*off/far[i])
        for k in range(i, j+1, many):
            if thin[k]:
                yield range(k, min(k+many, j+1)), step[i] if many > 1 else None, j-i+1
        i = j+1


def _sheets(p, sheets, faces, off, made):
    for first, count, (rows, thick) in sheets:
        s = p[np.array(rows)]
        long, wide = np.sort(np.ptp(s.reshape(-1, 3), 0))[:0:-1]
        if _unseen(long, wide, off):
            continue
        if thick > off:
            made[first] = [[tuple(p[j]) for j in f] for f in faces[first:first+count]]
            continue
        s = _folded(s, off*FINE)
        s = _folded(s.transpose(1, 0, 2), off*FINE).transpose(1, 0, 2)
        made[first] = _plain(np.stack((s[:-1, :-1], s[:-1, 1:], s[1:, 1:], s[1:, :-1]), 2).reshape(-1, 4, 3))


def _folded(s, off):
    """Fewer rows, which lie on the average where all of them lay."""
    kept = _line(s, off)
    at = np.searchsorted(kept, np.arange(len(s)), 'right').clip(1, len(kept)-1)
    a, b = s[kept][at-1], s[kept][at]
    way = b-a
    share = np.clip(((s-a)*way).sum(2)/np.maximum((way**2).sum(2), 1e-12), 0., 1.)
    return s[kept]+(s-a-share[..., None]*way).mean(0)


def _gathered(parts, points, off):
    """For every corner of a rounded surface the middle of those in the same cube, over all materials."""
    used = {key: np.unique([j for first, count in each for f in parts.faces[key][1][first:first+count] for j in f]).astype(int) for key, each in parts.rounded.items() if each and key in points}
    moved = {key: p.copy() for key, p in points.items() if key in used}
    if used:
        p = np.concatenate([points[key][i] for key, i in used.items()])
        cube = np.floor(p/(CUBE*off)).astype(np.int64)
        cube -= cube.min(0)
        _, which, many = np.unique(cube[:, 0] << 42 | cube[:, 1] << 21 | cube[:, 2], return_inverse=True, return_counts=True)
        mean = np.stack([np.bincount(which, p[:, k])/many for k in range(3)], 1)[which]
        start = 0
        for key, i in used.items():
            moved[key][i] = mean[start:start+len(i)]
            start += len(i)
    return moved


def _rounded(p, faces, moved, off):
    """Nothing where the surface would be lost."""
    own = sorted({j for f in faces for j in f})
    long, wide = np.sort(np.ptp(p[own], 0))[:0:-1]
    if _unseen(long, wide, off):
        return []
    old, place = (dict(zip(own, map(tuple, q[own].tolist()))) for q in (p, moved))
    rings, seen = [], set()
    for f in faces:
        ring = [place[j] for j in f]
        ring = [q for k, q in enumerate(ring) if q != ring[k-1]]
        if len(set(ring)) > 2 and frozenset(ring) not in seen:
            seen.add(frozenset(ring))
            rings.append(ring)
    if sum(map(_area, rings)) < KEPT*sum(_area([old[j] for j in f]) for f in faces):
        return None
    return rings


def _line(rows, off):
    """Which of the rows are needed so that no other lies further than ``off`` from the line through them."""
    last = len(rows)-1
    kept, todo = {0, last}, [(0, last)] if last > 1 else []
    lines = rows.transpose(1, 0, 2).tolist() if todo else ()
    while todo:
        a, b = todo.pop()
        most, k = off*off, 0
        for line in lines:
            x, y, z = line[a]
            u, v, w = line[b][0]-x, line[b][1]-y, line[b][2]-z
            long = u*u+v*v+w*w or 1e-12
            for i in range(a+1, b):
                p, q, r = line[i][0]-x, line[i][1]-y, line[i][2]-z
                t = (p*u+q*v+r*w)/long
                t = 0. if t < 0. else 1. if t > 1. else t
                p, q, r = p-t*u, q-t*v, r-t*w
                away = p*p+q*q+r*r
                if away > most:
                    most, k = away, i
        if k:
            kept.add(k)
            todo += [(i, j) for i, j in ((a, k), (k, b)) if j-i > 1]
    return sorted(kept)


def _ring(s, off, solid=True):
    """Which corners of closed sections are needed."""
    # The largest section speaks for all where it hides the others.
    rows = s[np.ptp(s, 1).sum(1).argmax()][:, None] if solid else s.transpose(1, 0, 2)
    half = int(((rows-rows[0])**2).sum(2).max(1).argmax())
    first = _line(rows[:half+1], off)
    second = [half+k for k in _line(np.concatenate((rows[half:], rows[:1])), off)]
    kept = sorted({*first, *(k for k in second if k < len(rows))})
    return kept if len(kept) > 2 else list(range(0, len(rows), max(1, len(rows)//4)))


def _out(p, middle):
    """Level, away from the middle of the lot."""
    return np.concatenate((_unit(p[:, :2]-middle), np.zeros((len(p), 1))), 1)


def _unit(v):
    return v/np.maximum(np.sqrt((v**2).sum(-1, keepdims=True)), 1e-12)


def _plain(rings):
    return [list(map(tuple, ring)) for ring in np.asarray(rings).tolist()]


def _normal(ring):
    x = y = z = 0.
    for (a, b, c), (d, e, f) in zip(ring, ring[1:]+ring[:1]):
        x, y, z = x+(b-e)*(c+f), y+(c-f)*(a+d), z+(a-d)*(b+e)
    return x, y, z


def _area(ring):
    return math.hypot(*_normal(ring))


def _upward(ring):
    n = _normal(ring)
    return n[2] > .3*math.hypot(*n)
