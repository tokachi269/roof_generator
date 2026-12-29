# SPDX-License-Identifier: GPL-3.0-or-later
"""Collects faces by material. Lengths in metres, z up."""
import math


class Wall:
    """Frame of an upright plane: u along a-b, n to its right, outward for a ccw outline."""
    def __init__(self, a, b):
        self.a, self.b = a, b
        self.length = math.dist(a, b)
        self.u = (b[0]-a[0])/self.length, (b[1]-a[1])/self.length
        self.n = self.u[1], -self.u[0]

    def point(self, u, n, z):
        return self.a[0]+u*self.u[0]+n*self.n[0], self.a[1]+u*self.u[1]+n*self.n[1], z

    def part(self, u, v, n=0.):
        return Wall(self.point(u, n, 0)[:2], self.point(v, n, 0)[:2])


class Parts:
    def __init__(self):
        self.faces = {}

    def face(self, material, *points):
        vertices, faces = self.faces.setdefault(material, ([], []))
        faces.append(tuple(range(len(vertices), len(vertices)+len(points))))
        vertices.extend(points)

    def box(self, material, wall, u, n, z):
        """A box from three intervals in the frame of a wall."""
        c = [wall.point(u[i], n[j], z[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.face(material, *(c[i] for i in f))

    def tube(self, material, points, radius, sides=10, caps=True):
        """A round pipe along a polyline; the radius may change per point."""
        radii = radius if isinstance(radius, (tuple, list)) else [radius]*len(points)
        rings, side = [], None
        for i, p in enumerate(points):
            q, r = points[max(i-1, 0)], points[min(i+1, len(points)-1)]
            t = _unit(tuple(b-a for a, b in zip(q, r)))
            if side is None:
                side = _unit(_cross(t, (0, 0, 1) if abs(t[2]) < .9 else (1, 0, 0)))
            up = _unit(_cross(side, t))
            side = _unit(_cross(t, up))
            rings.append([tuple(p[k]+radii[i]*(math.cos(a)*side[k]+math.sin(a)*up[k]) for k in range(3))
                          for a in (2*math.pi*j/sides for j in range(sides))])
        vertices, faces = self.faces.setdefault(material, ([], []))
        start = len(vertices)
        vertices.extend(v for ring in rings for v in ring)
        for i in range(len(rings)-1):
            for j in range(sides):
                k = (j+1) % sides
                a = start+i*sides
                faces.append((a+j, a+sides+j, a+sides+k, a+k))
        if caps:
            faces.append(tuple(range(start, start+sides)))
            faces.append(tuple(reversed(range(start+(len(rings)-1)*sides, start+len(rings)*sides))))

    def wall(self, material, wall, z, holes=(), reveal=.09, u=None):
        """A wall face with rectangular holes ((u0, u1), (z0, z1)) and their sides."""
        u = u or (0., wall.length)
        us = sorted({*u, *(x for h in holes for x in h[0])})
        zs = sorted({*z, *(x for h in holes for x in h[1])})
        for u0, u1 in zip(us, us[1:]):
            for z0, z1 in zip(zs, zs[1:]):
                x, y = (u0+u1)/2, (z0+z1)/2
                if any(h[0][0] < x < h[0][1] and h[1][0] < y < h[1][1] for h in holes):
                    continue
                self.face(material, *(wall.point(a, 0, b) for a, b in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))))
        for (u0, u1), (z0, z1) in holes:
            ring = (u0, z0), (u1, z0), (u1, z1), (u0, z1)
            for (a, b), (c, d) in zip(ring, ring[1:]+ring[:1]):
                self.face(material, wall.point(a, 0, b), wall.point(a, -reveal, b),
                          wall.point(c, -reveal, d), wall.point(c, 0, d))

    def polygon(self, material, outline, z):
        self.face(material, *((x, y, z) for x, y in outline))


def _cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def _unit(v):
    size = math.sqrt(sum(x*x for x in v)) or 1.
    return tuple(x/size for x in v)
