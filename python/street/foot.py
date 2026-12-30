# SPDX-License-Identifier: GPL-3.0-or-later
"""The ground along the walls of a house: who stands there and where there is still room."""
from .parts import along_wall, covers


class Foot:
    def __init__(self, walls, openings, taken, balconies, inside):
        """``taken`` are stretches of the walls (wall, middle, half), ``balconies`` (wall, start, end,
        floor); ``inside`` tells whether a point belongs to the free garden."""
        self.walls, self.openings, self.taken, self.balconies, self.inside = walls, openings, taken, balconies, inside
        self.built = []

    def free(self, w, a, b, out, walk=.3):
        """Whether the ground before a stretch of the wall is free, and a bit more to walk around it."""
        spots = [w.point(a+(b-a)*i/5, n, 0)[:2] for i in range(6) for n in (.06, out/2, out, out+walk)]
        return all(self.inside(p) and not any(within(ring, p) for ring in self.built) for p in spots)

    def bare(self, w, a, b, high):
        """Whether the wall itself is, up to a height, without openings and without equipment."""
        return a > .05 and b < w.length-.05 and not any(o.wall is w and o.z < high and a-.1 < o.u+o.reach and o.u-o.reach < b+.1 for o in self.openings) \
            and not any(v is w and a < u+half and u-half < b for v, u, half in self.taken)

    def below(self, w, a, b):
        """Whether a balcony hangs over it."""
        return any(covers(w, v) and a < along_wall(w, v, d) and along_wall(w, v, c) < b for v, c, d, _ in self.balconies)

    def keep(self, w, a, b, out, near=0.):
        self.built.append([w.point(u, n, 0)[:2] for u, n in ((a, near), (a, out), (b, out), (b, near))])


def within(ring, p):
    odd = False
    for a, b in zip(ring, ring[1:]+ring[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
            odd = not odd
    return odd
