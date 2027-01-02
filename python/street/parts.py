# SPDX-License-Identifier: GPL-3.0-or-later
"""Collects faces by material. Lengths in metres, z up."""
from contextlib import contextmanager
import math


class Wall:
    """Frame of an upright plane: u along a-b, n to its right, outward for a ccw outline.

    ``mitres`` tell how much further along what is built on the inner side begins and stops for
    each metre it stands back, so that it meets what is built at the next boundary."""
    def __init__(self, a, b, mitres=(0., 0.)):
        self.a, self.b, self.mitres = a, b, mitres
        self.length = math.dist(a, b)
        self.u = (b[0]-a[0])/self.length, (b[1]-a[1])/self.length
        self.n = self.u[1], -self.u[0]

    def point(self, u, n, z):
        return self.a[0]+u*self.u[0]+n*self.n[0], self.a[1]+u*self.u[1]+n*self.n[1], z

    def before(self, a, b, n):
        """The outline on the ground of what reaches out ``n`` metres from a stretch."""
        return [self.point(u, m, 0)[:2] for u, m in ((a, 0), (b, 0), (b, n), (a, n))]

    def part(self, u, v, n=0.):
        return Wall(self.point(u, n, 0)[:2], self.point(v, n, 0)[:2],
                    (self.mitres[0] if u < 1e-6 else 0., self.mitres[1] if v > self.length-1e-6 else 0.))

    def cut(self, u, n):
        """The place ``u`` for something at the distance ``n``, moved to the mitre at an end."""
        if u < 1e-6:
            return u-n*self.mitres[0]
        return u+n*self.mitres[1] if u > self.length-1e-6 else u


def mitred(ring, first, last):
    """The boundaries of a lot; what stands inside ``first`` at its start and inside the one before
    at its end, as ``last`` says, is cut along the line that halves the corner."""
    count, cuts = len(ring), []
    for i, p in enumerate(ring):
        cuts.append(0.)
        if first[i] and last[i-1]:
            (ax, ay), (bx, by) = ((q[0]-p[0], q[1]-p[1]) for q in (ring[i-1], ring[(i+1) % count]))
            turn = math.atan2(bx*ay-by*ax, bx*ax+by*ay) % (2*math.pi)
            # In a corner that is almost a point the pieces simply cross.
            if .5 < turn < 5.8:
                cuts[-1] = 1/math.tan(turn/2)
    return [Wall(a, b, (cuts[i], cuts[(i+1) % count])) for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1]))]


def shared(w, walls):
    """The wall stands directly on a wall of the lower storey."""
    return any(covers(w, v) for v in walls)


def covers(w, v):
    offsets = [((p[0]-v.a[0])*v.n[0]+(p[1]-v.a[1])*v.n[1]) for p in (w.a, w.b)]
    middle = ((w.a[0]+w.b[0])/2-v.a[0])*v.u[0]+((w.a[1]+w.b[1])/2-v.a[1])*v.u[1]
    return max(map(abs, offsets)) < .02 and 0 < middle < v.length and w.n[0]*v.n[0]+w.n[1]*v.n[1] > .99


def alike(w, v):
    """Both walls look the same way. Walls of two storeys never do so to the last digit."""
    return w.n[0]*v.n[0]+w.n[1]*v.n[1] > .99


def meet(p, q):
    """Whether two convex outlines, seen from above, share more than an edge."""
    for ring in (p, q):
        for a, b in zip(ring, [*ring[1:], ring[0]]):
            size = math.dist(a, b)
            if size > 1e-6:
                n = (b[1]-a[1])/size, (a[0]-b[0])/size
                s, t = ([x*n[0]+y*n[1] for x, y in o] for o in (p, q))
                if max(s) < min(t)+.01 or max(t) < min(s)+.01:
                    return False
    return True


def within(ring, p):
    odd = False
    for a, b in zip(ring, ring[1:]+ring[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
            odd = not odd
    return odd


def carries(w, v, u):
    """The wall w has the point u of the wall v below or on it."""
    x, y, _ = v.point(u, 0, 0)
    along, off = ((x-w.a[0])*d[0]+(y-w.a[1])*d[1] for d in (w.u, w.n))
    return abs(off) < .02 and 0 < along < w.length and w.n[0]*v.n[0]+w.n[1]*v.n[1] > .99


def along_wall(w, v, u):
    """How far along the wall w the point u of the wall v is."""
    x, y, _ = v.point(u, 0, 0)
    return (x-w.a[0])*w.u[0]+(y-w.a[1])*w.u[1]


# The sides of a box from its corners, which are counted along u, then n, then z.
BOX = (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)
# How far a roof reaches above and below the plane of its covering.
COVER, DECK = .08, .2


class Parts:
    def __init__(self):
        self.faces = {}
        # Per material and face what sheds water onto it, unless it is the free upper edge of the
        # face: how much higher it is and whether it is a sill, or nothing.
        self.water = {}
        # Where the pattern of a material begins: per material (first face, how many, Wall).
        self.laid = {}
        # How faces were made, from which ``coarse`` makes simpler ones: per material (first face,
        # how many, more). Of a rod the places of the corners of its sections, of a sheet those of
        # its rows and how thick it is, of a rounded surface nothing.
        self.rods, self.sheets, self.rounded = {}, {}, {}
        # Slopes that are covered piece by piece: (material that has the pieces as a pattern, outline).
        self.covered = []
        # What later things must not reach into: upright solids (outline, box around it) and the
        # slopes of roofs (outline, a point, rise along x and y, box around it).
        self.filled, self.slopes = [], []

    @contextmanager
    def moved(self, by):
        """What is built meanwhile is moved afterwards, each point as ``by`` says."""
        before = {k: len(points) for k, (points, _) in self.faces.items()}
        yield
        for k, (points, _) in self.faces.items():
            start = before.get(k, 0)
            points[start:] = map(by, points[start:])

    def fill(self, ring, low, high):
        """A convex outline on the ground is taken between two heights."""
        self.filled.append((ring, _around([(*p, z) for p in ring for z in (low, high)])))

    def slope(self, ring):
        """The covering of a roof is taken; one point of it and what it rises along x and y."""
        n = [0., 0., 0.]
        for p, q in zip(ring, [*ring[1:], ring[0]]):
            n = [a+b for a, b in zip(n, _cross(p, q))]
        if abs(n[2]) > 1e-9:
            self.slopes.append(([p[:2] for p in ring], ring[0], (-n[0]/n[2], -n[1]/n[2]),
                                _around([(*p[:2], p[2]+z) for p in ring for z in (-DECK, COVER)])))

    def roofs_at(self, p):
        """How high the roofs lie over a point."""
        return [o[2]+(p[0]-o[0])*x+(p[1]-o[1])*y for ring, o, (x, y), _ in self.slopes if within(ring, p)]

    def clear(self, ring, low, high):
        """Whether nothing is there yet: ``ring`` are the four corners of an outline on the ground."""
        box = _around([(*p, z) for p in ring for z in (low+.01, high-.01)])

        def near(other):
            return all(box[k] < other[k+3] and other[k] < box[k+3] for k in (0, 1, 2))
        if any(near(o) and meet(ring, outline) for outline, o in self.filled):
            return False
        roofs = [(outline, o, x, y) for outline, o, (x, y), around in self.slopes if near(around)]
        if not roofs:
            return True
        a, b, c, d = ring
        rows, columns = (max(1, math.ceil(math.dist(p, q)/.3)) for p, q in ((a, b), (b, c)))
        for i in range(rows):
            for j in range(columns):
                s, t = (i+.5)/rows, (j+.5)/columns
                p = tuple((a[k]+(b[k]-a[k])*s)*(1-t)+(d[k]+(c[k]-d[k])*s)*t for k in (0, 1))
                for outline, o, x, y in roofs:
                    z = o[2]+(p[0]-o[0])*x+(p[1]-o[1])*y
                    if low < z+COVER and z-DECK < high and within(outline, p):
                        return False
        return True

    def face(self, material, *points):
        vertices, faces = self.faces.setdefault(material, ([], []))
        faces.append(tuple(range(len(vertices), len(vertices)+len(points))))
        vertices.extend(points)

    def box(self, material, wall, u, n, z):
        """A box from three intervals in the frame of a wall."""
        u, n, z = sorted(u), sorted(n), sorted(z)
        self._lay(material, wall, 6)
        c = [wall.point(wall.cut(u[i], n[j]), n[j], z[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
        vertices, faces = self.faces.setdefault(material, ([], []))
        first, start = len(faces), len(vertices)
        for f in BOX:
            self.face(material, *(c[i] for i in f))
        self.rod(material, first, (range(start, start+4), (start+4, start+7, start+6, start+5)))

    def beam(self, material, c, faces=BOX, out=None):
        """A box from its corners; ``faces`` are those of its sides that are there."""
        first, at = self._join(material, [[c[i] for i in f] for f in faces], out)
        self.rod(material, first, [[at(c[i]) for i in f] for f in (BOX[0], (4, 5, 7, 6))])

    def rod(self, material, first, sections):
        """The faces from ``first`` on are one rod with these sections, given as places of corners.
        Its sides come first, then its first end and its last where they are closed."""
        if material in self.rounded:
            self.rounded[material] = [each for each in self.rounded[material] if each[0] < first]
        self.rods.setdefault(material, []).append((first, len(self.faces[material][1])-first, sections))

    def strip(self, material, rows):
        """Folded sheet: flat faces between pairs of points."""
        vertices, faces = self.faces.setdefault(material, ([], []))
        first, start = len(faces), len(vertices)
        for (a, b), (d, c) in zip(rows, rows[1:]):
            self.face(material, a, b, c, d)
        places = [(start+4*k, start+4*k+1) for k in range(len(rows)-1)]
        self.sheets.setdefault(material, []).append((first, len(rows)-1, ([*places, (places[-1][0]+3, places[-1][0]+2)], 0.)))

    def _lay(self, material, wall, count):
        self.laid.setdefault(material, []).append((len(self.faces.get(material, ((), ()))[1]), count, wall))

    def surface(self, material, rings, out=None):
        """Faces that meet in one surface. They share their corners, and so are shaded as one
        where they turn gently. A closed surface looks outwards, an open one towards ``out``.
        Returns how to find the place of a corner."""
        first, at = self._join(material, rings, out)
        self.rounded.setdefault(material, []).append((first, len(self.faces[material][1])-first))
        return at

    def _join(self, material, rings, out=None):
        """Returns the first face, and how to find the place of a corner."""
        vertices, faces = self.faces.setdefault(material, ([], []))
        found, turned, first = {}, [], len(faces)

        def key_of(p):
            return round(p[0], 5), round(p[1], 5), round(p[2], 5)
        for ring in rings:
            face = []
            for p in ring:
                key = key_of(p)
                if key not in found:
                    found[key] = len(vertices)
                    vertices.append(p)
                if not face or face[-1] != found[key]:
                    face.append(found[key])
            if len(face) > 1 and face[0] == face[-1]:
                face.pop()
            if len(face) > 2:
                turned.append(tuple(face))
        middle = [sum(vertices[i][k] for i in found.values())/max(len(found), 1) for k in range(3)]
        side = 0.
        for face in turned:
            o = vertices[face[0]]
            for i, j in zip(face[1:], face[2:]):
                n = _cross([x-y for x, y in zip(vertices[i], o)], [x-y for x, y in zip(vertices[j], o)])
                side += sum(a*b for a, b in zip(n, out or [x-y for x, y in zip(o, middle)]))
        faces += turned if side > 0 else [f[::-1] for f in turned]
        return first, lambda p: found[key_of(p)]

    def slab(self, material, rows, by):
        """A sheet through rows of points with its thickness ``by``, which may be thin."""
        back = [[tuple(a+b for a, b in zip(p, by)) for p in row] for row in rows]
        rings = [(g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1])[::way] for g, way in ((rows, 1), (back, -1)) for i in range(len(rows)-1) for j in range(len(rows[0])-1)]
        rim = [(0, j) for j in range(len(rows[0]))]+[(i, -1) for i in range(1, len(rows))]+[(-1, j) for j in range(len(rows[0])-2, -1, -1)]+[(i, 0) for i in range(len(rows)-2, 0, -1)]
        rings += [(rows[i][j], rows[k][m], back[k][m], back[i][j]) for (i, j), (k, m) in zip(rim, rim[1:]+rim[:1])]
        first, at = self._join(material, rings)
        self.sheets.setdefault(material, []).append((first, len(self.faces[material][1])-first, ([[at(p) for p in row] for row in rows], math.hypot(*by))))

    def prism(self, material, ring, by):
        """A flat outline with its thickness ``by``."""
        back = [tuple(a+b for a, b in zip(p, by)) for p in ring]
        first, at = self._join(material, [ring, back[::-1], *((q, p, a, b) for p, q, a, b in zip(ring, ring[1:]+ring[:1], back, back[1:]+back[:1]))])
        self.rod(material, first, [[at(p) for p in end] for end in (ring, back)])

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
        self._joined(material, rings, caps, caps)

    def pipe(self, material, points, radius, sides=8, bend=.05, sleeve=0.):
        """A pipe that turns in arcs at the points between its ends, in a ``sleeve`` that is so
        much thicker where it is joined there."""
        line, turns = [points[0]], []
        for p, q, r in zip(points, points[1:], points[2:]):
            a, b = (_unit(tuple(y-x for x, y in zip(q, o))) for o in (p, r))
            size = min(bend, .45*math.dist(p, q), .45*math.dist(q, r))
            arc = [tuple(q[k]+size*((1-t)**2*a[k]+t*t*b[k]) for k in range(3)) for t in (0., .25, .5, .75, 1.)]
            line += arc
            turns.append([tuple(x+.5*size*y for x, y in zip(arc[0], a)), *arc, tuple(x+.5*size*y for x, y in zip(arc[-1], b))])
        self.tube(material, [*line, points[-1]], radius, sides)
        for turn in turns if sleeve else ():
            self.tube(material, turn, radius+sleeve, sides)

    def case(self, material, wall, u, n, z, corner=.03, edge=.012, hole=None, steps=3):
        """A moulded case before a wall with round corners and a round edge at its front. A ``hole``
        ((u0, u1), (z0, z1), corner, depth) is open to the front; what is in it is not drawn."""
        def ring(at, u, z, corner):
            middles = (u[1]-corner, z[0]+corner, 0), (u[0]+corner, z[0]+corner, 1), (u[0]+corner, z[1]-corner, 2), (u[1]-corner, z[1]-corner, 3)
            return [wall.point(x+corner*math.cos(t), at, y-corner*math.sin(t)) for x, y, k in middles for t in (math.pi/2*(k+j/steps) for j in range(steps+1))]

        def smaller(by):
            return (u[0]+by, u[1]-by), (z[0]+by, z[1]-by), corner-by
        front = ring(n[1], *smaller(edge))
        rings = [ring(n[0], u, z, corner), ring(n[1]-edge, u, z, corner), ring(n[1]-.3*edge, *smaller(.3*edge)), front]
        self._joined(material, rings, True, not hole)
        if hole:
            self._joined(material, [front, ring(n[1], *hole[:3]), ring(n[1]-hole[3], *hole[:3])], False, False)

    def _joined(self, material, rings, first_cap, last_cap):
        """A rod through rings of equally many points, which turn to the left seen from its end."""
        sides = len(rings[0])
        vertices, faces = self.faces.setdefault(material, ([], []))
        start, first = len(vertices), len(faces)
        vertices.extend(v for ring in rings for v in ring)
        for i in range(len(rings)-1):
            for j in range(sides):
                k = (j+1) % sides
                a = start+i*sides
                faces.append((a+j, a+sides+j, a+sides+k, a+k))
        if first_cap:
            faces.append(tuple(range(start, start+sides)))
        if last_cap:
            faces.append(tuple(reversed(range(start+(len(rings)-1)*sides, start+len(rings)*sides))))
        self.rod(material, first, [range(k, k+sides) for k in range(start, len(vertices), sides)])

    def shelter(self, material, source=None, count=1):
        """Name what sheds water onto the last faces."""
        last = len(self.faces[material][1])
        self.water.setdefault(material, {}).update((k, source) for k in range(last-count, last))

    def wall(self, material, wall, z, holes=(), reveal=.09, u=None, sources=None, laps=()):
        """A wall face with rectangular holes ((u0, u1), (z0, z1)) and their sides.

        ``sources`` are the edges (u0, u1, z, sill) that shed water from above a wall that
        goes on there or ends below a roof; without them its upper edge is free. At the ``laps``
        (u0, u1, z) one sheet ends over the next."""
        u = u or (0., wall.length)
        start = len(self.faces.get(material, ((), ()))[1])
        self._lay(material, wall, 0)
        us = sorted({*u, *(x for h in holes for x in h[0]), *(x for s in (*(sources or ()), *laps) for x in s[:2] if u[0] < x < u[1])})
        for u0, u1 in zip(us, us[1:]):
            # One face from each edge that sheds water down to the next opening.
            low = z[0]
            for z0, z1 in [*sorted([*(h[1] for h in holes if h[0][0] < (u0+u1)/2 < h[0][1]), *((s[2], s[2]) for s in laps if s[0] < (u0+u1)/2 < s[1])]), (z[1], None)]:
                if z0-low > 1e-6:
                    self.face(material, *(wall.point(a, 0, b) for a, b in ((u0, low), (u1, low), (u1, z0), (u0, z0))))
                    if z1 is not None and z1 > z0:
                        self.shelter(material, (0., True))
                    elif z1 is None and sources is not None:
                        above = [(s[2]-z0, s[3]) for s in sources if s[0] < (u0+u1)/2 < s[1]]
                        self.shelter(material, min(above, default=None))
                low = max(low, z1 or low)
        for (u0, u1), (z0, z1) in holes:
            ring = (u0, z0), (u1, z0), (u1, z1), (u0, z1)
            for (a, b), (c, d) in zip(ring, ring[1:]+ring[:1]):
                self.face(material, wall.point(a, 0, b), wall.point(c, 0, d),
                          wall.point(c, -reveal, d), wall.point(a, -reveal, b))
        self.laid[material][-1] = start, len(self.faces[material][1])-start, wall

    def polygon(self, material, outline, z):
        self.face(material, *((x, y, z) for x, y in outline))


def _around(points):
    """The box around points: the lowest and the highest of each coordinate."""
    return *map(min, zip(*points)), *map(max, zip(*points))


def _cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def _unit(v):
    size = math.sqrt(sum(x*x for x in v)) or 1.
    return tuple(x/size for x in v)
