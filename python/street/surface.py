# SPDX-License-Identifier: GPL-3.0-or-later
"""What every way of drawing the parts needs to know about their faces, worked out in one place:
where a pattern lies on a face, and how small the thing is that a face belongs to."""
from itertools import chain

import numpy as np

LEVEL = .985          # a face whose normal points up at least this much has no horizontal of its own


class Faces:
    """The faces of one material, corner after corner."""
    def __init__(self, points, faces):
        self.points = np.fromiter(chain.from_iterable(points), float, 3*len(points)).reshape(-1, 3)
        self.count = np.fromiter(map(len, faces), np.int64, len(faces))
        self.corners = np.fromiter(chain.from_iterable(faces), np.int64, int(self.count.sum()))
        self.start = np.cumsum(self.count)-self.count
        self.of = np.repeat(np.arange(len(faces)), self.count)
        after = np.arange(len(self.corners))+1
        after[self.start+self.count-1] = self.start
        self.at = self.points[self.corners]
        self.along = self.at[after]-self.at
        area = np.cross(self.at-self.at[self.start][self.of], self.at[after]-self.at[self.start][self.of])
        self.normal = np.add.reduceat(area, self.start) if len(faces) else np.zeros((0, 3))
        self.size = np.sqrt((self.normal**2).sum(1))
        self.unit = self.normal/np.maximum(self.size, 1e-12)[:, None]


def laid(parts, material, faces=None):
    """For every corner of the faces of a material the place on its pattern, in metres: along the
    horizontal, and up the slope from the height 0.

    A pattern begins at the start of the wall it was laid on, so that the courses of two pieces of
    one wall meet, and its bond at the corner of the wall. A level face without a wall is laid
    along its longest edge, as people do. Everything else is measured from the origin."""
    f = faces or Faces(*parts.faces[material])
    level = np.abs(f.unit[:, 2]) > LEVEL
    begin, way = np.zeros((len(f.count), 2)), np.tile((1., 0.), (len(f.count), 1))
    if level.any():
        long = np.hypot(f.along[:, 0], f.along[:, 1])
        order = np.lexsort((-np.round(long, 4), f.of))
        first = order[f.start]
        way[level] = (f.along[first, :2]/np.maximum(long[first], 1e-9)[:, None])[level]
        begin[level] = f.at[first, :2][level]
    for start, count, wall in parts.laid.get(material, ()):
        begin[start:start+count], way[start:start+count] = wall.a, wall.u
    flat = np.hypot(f.unit[:, 0], f.unit[:, 1])
    across = np.stack((-f.unit[:, 1], f.unit[:, 0]), 1)/np.maximum(flat, 1e-9)[:, None]
    across = np.where(level[:, None], way, across)
    across = np.concatenate((across, np.zeros((len(across), 1))), 1)
    up = np.where(level[:, None], np.stack((-across[:, 1], across[:, 0], across[:, 2]), 1), np.cross(f.unit, across))
    p = f.at-np.concatenate((begin, np.zeros((len(begin), 1))), 1)[f.of]
    return np.stack(((p*across[f.of]).sum(1), (p*up[f.of]).sum(1)), 1)


def rises(faces):
    """For every corner how far up its sheet it is from the lower edge, where rust begins; far for
    a level face, which has none. A sheet is all that hangs together, over all its folds."""
    piece = _pieces(faces)
    low = np.full(len(faces.points), 1e9)
    np.minimum.at(low, piece, faces.at[:, 2])
    steep = np.sqrt(np.maximum(1-faces.unit[:, 2]**2, 1e-9))
    return np.where((np.abs(faces.unit[:, 2]) > LEVEL)[faces.of], 9., (faces.at[:, 2]-low[piece])/steep[faces.of])


def _pieces(faces):
    """For every corner a number that all corners of what hangs together have in common."""
    if not len(faces.corners):
        return faces.corners
    _, same = np.unique(np.round(faces.points, 4), axis=0, return_inverse=True)
    at = same.reshape(-1)[faces.corners]
    least = np.arange(len(faces.points))
    while True:
        # Each face passes on the least number of its corners, and each number the least it knows.
        new = least.copy()
        np.minimum.at(new, at, np.minimum.reduceat(least[at], faces.start)[faces.of])
        new = new[new]
        if (new == least).all():
            return least[at]
        least = new


def sizes(parts):
    """How wide the thing is that each face belongs to: {material: metres per face}. Faces that
    share a corner are one thing. It should be drawn as a whole or not at all, as soon as this
    width would cover a point of the picture."""
    result = {}
    for material, (points, faces) in parts.faces.items():
        if not faces:
            continue
        f = Faces(points, faces)
        _, same = np.unique(np.rint(f.at*1e4).astype(np.int64), axis=0, return_inverse=True)
        same = same.reshape(-1)
        thing = np.arange(len(f.count))
        while True:
            low = np.full(same.max()+1, len(f.count))
            np.minimum.at(low, same, thing[f.of])
            next_ = np.minimum.reduceat(low[same], f.start)
            next_ = np.minimum(next_[next_], next_)
            if (next_ == thing).all():
                break
            thing = next_
        _, thing = np.unique(thing, return_inverse=True)
        thing = thing.reshape(-1)
        area, count = np.bincount(thing, f.size/2), thing.max()+1
        box = []
        for k in range(3):
            high, low = np.full(count, -1e9), np.full(count, 1e9)
            np.maximum.at(high, thing[f.of], f.at[:, k])
            np.minimum.at(low, thing[f.of], f.at[:, k])
            box.append(high-low)
        # A pole of length l and thickness t has the surface 4lt.
        result[material] = (area/np.maximum(4*np.sqrt(sum(b*b for b in box)), 1e-9))[thing]
    return result
