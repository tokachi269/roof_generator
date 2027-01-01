# SPDX-License-Identifier: GPL-3.0-or-later
"""What lies on a roof and ends it: tiles or slabs in courses, seams, ridges, verges, and the
timber that shows below."""
from bisect import bisect
import math

from . import chance
from .parts import BOX

THICK = .16           # of the roof below its covering
BEHIND = '#2b2927'
# One tile, as wide and as long as it shows, and its section: (share of the width, height).
JAPANESE = .265, .235, ((0., .030), (.12, .010), (.4, .0), (.68, .010), (.85, .046), (1., .030))
SPANISH = .30, .34, ((0., .008), (.15, .0), (.38, .006), (.55, .044), (.75, .060), (.92, .036), (1., .008))
SLAB = .455, .182
SEAMS = .455


class Slope:
    """One slope with coordinates along the eave and up the slope, measured in metres."""
    def __init__(self, ring):
        n = [sum((p[(k+1) % 3]-q[(k+1) % 3])*(p[(k+2) % 3]+q[(k+2) % 3]) for p, q in zip(ring, ring[1:]+ring[:1])) for k in range(3)]
        size = math.sqrt(sum(x*x for x in n))*(1 if n[2] > 0 else -1)
        self.n = tuple(x/size for x in n)
        self.ring = ring if n[2] > 0 else ring[::-1]
        flat = math.hypot(*self.n[:2])
        self.steep = flat > .02
        self.along = (-self.n[1]/flat, self.n[0]/flat, 0.) if self.steep else (1., 0., 0.)
        self.up = tuple(self.n[(k+1) % 3]*self.along[(k+2) % 3]-self.n[(k+2) % 3]*self.along[(k+1) % 3] for k in range(3))
        self.flat = [(_dot(p, self.along), _dot(p, self.up)) for p in self.ring]
        self.off = _dot(self.ring[0], self.n)
        self.low = min(t for _, t in self.flat)

    def at(self, s, t, h=0.):
        return tuple(s*self.along[k]+t*self.up[k]+(self.off+h)*self.n[k] for k in range(3))


def porch_roof(parts, w, a, b, z, out, style, gabled):
    """A small roof before a wall, covered like the large one: it leans on the wall, or its
    ridge points to the road above a gable."""
    trim, thick = ('paint', style.trim, style.grime), .11
    parts.fill(w.before(a, b, out), z-thick-.05, z+(.42*(b-a)/2 if gabled else .36*out)+.1)
    if gabled:
        middle, rise = (a+b)/2, .42*(b-a)/2
        front, high = w.point(middle, out, z+rise), w.point(middle, 0, z+rise)
        rings = [[w.point(a, out, z), front, high, w.point(a, 0, z)][::-1], [front, w.point(b, out, z), w.point(b, 0, z), high][::-1]]
        face = [w.point(u, out-.16, h-thick) for u, h in ((a+.1, z), (b-.1, z), (middle, z+rise-.05))]
        parts.prism((*style.walls, style.grime), face, (-.05*w.n[0], -.05*w.n[1], 0.))
        parts.shelter((*style.walls, style.grime), None, 5)
    else:
        rise = .36*out
        rings = [[w.point(a, out, z), w.point(b, out, z), w.point(b, 0, z+rise), w.point(a, 0, z+rise)]]
    slopes = [Slope(ring) for ring in rings]
    for ring in (s.ring for s in slopes):
        lower = [(x, y, h-thick) for x, y, h in ring]
        parts.face(trim, *lower[::-1])
        for i in range(4):
            j = (i+1) % 4
            parts.face(trim, lower[i], lower[j], ring[j], ring[i])
    _cover(parts, slopes, style)


def _cover(parts, slopes, style):
    """Courses, seams and edges on slopes that belong together."""
    kind, tone = style.roof
    paint = {'covering': (*style.roof, style.grime), 'trim': ('paint', style.trim, style.grime), 'ridge': ('metal', tone, style.grime)}
    for slope in slopes:
        if kind == 'tile':
            _tiles(parts, slope, SPANISH if _southern(style) else JAPANESE, ('kawara', tone, style.grime))
        elif kind == 'slate':
            _slabs(parts, slope, ('slabs', tone, style.grime))
        else:
            parts.face(paint['covering'], *slope.ring)
            if kind == 'seam':
                _seams(parts, slope, paint['covering'])
    _edges(parts, slopes, style, paint)


def _southern(style):
    return style.year >= 2001 and style.walls[0] == 'mortar'


def roofing(parts, specs, style, seed):
    """The faces of the finished roofs, with what the spec only says in outline."""
    kind, tone = style.roof
    paint = {'covering': (*style.roof, style.grime), 'trim': ('paint', style.trim, style.grime), 'ridge': ('metal', tone, style.grime),
             'gable': (*style.walls, style.grime)}
    r = chance(seed, 'roofing')
    for spec in specs:
        points = [tuple(a+b for a, b in zip(v, spec.location)) for v in spec.vertices]
        slopes, gables = [], []
        for f, group in zip(spec.faces, spec.face_groups):
            name, ring = spec.group_names[group], [points[i] for i in f]
            if name == 'covering':
                slopes.append(Slope(ring))
                if not slopes[-1].steep:
                    parts.face(paint[name], *ring)
            elif name != 'ridge' or kind != 'tile':
                parts.face(paint[name], *ring)
                if name == 'gable':
                    parts.shelter(paint[name])
                    gables.append(ring)
        _cover(parts, [s for s in slopes if s.steep], style)
        if style.year < 2011 and r.random() < .7:
            for ring in gables:
                _louver(parts, ring, style)


def _tiles(parts, slope, shape, material):
    """Every course is a sheet of waves whose lower edge lies on the course below and shows how
    thick a tile is."""
    wide, long, section = shape
    parts.face(('paint', BEHIND), *slope.ring)
    parts.covered.append((('tile', *material[1:]), [slope.at(s, t, .04) for s, t in slope.flat]))
    stops = [x for x, _ in section]

    def high(s, t, start):
        x = s/wide % 1.
        k = min(max(bisect(stops, x), 1), len(stops)-1)
        (a, p), (b, q) = section[k-1], section[k]
        return p+(q-p)*(x-a)/(b-a)+.012+.032*(1-(t-start)/long)
    for start, band in _bands(slope, long):
        s0, s1 = min(s for s, _ in band), max(s for s, _ in band)
        rings = []
        cuts = [wide*(k+x) for k in range(math.floor(s0/wide), math.floor(s1/wide)+1) for x in stops[:-1]]
        for a, b in zip(cuts, cuts[1:]+[cuts[-1]+wide*(1-stops[-2])]):
            cell = _between(band, 0, a, b)
            if len(cell) < 3:
                continue
            # The wave has a kink at both sides of the cell; inside it is straight.
            rings.append([slope.at(s, t, high(min(max(s, a+1e-7), b-1e-7), t, start)) for s, t in cell])
            front = [(s, t) for s, t in cell if t < start+1e-6]
            if len(front) == 2:
                (p, t), (q, _) = sorted(front)
                over = high(p+1e-7, t, start), high(q-1e-7, t, start)
                under = (-.012, -.012) if start < slope.low+1e-6 else [h-.02 for h in over]
                rings.append([slope.at(p, t, under[0]), slope.at(q, t, under[1]), slope.at(q, t, over[1]), slope.at(p, t, over[0])])
        parts.surface(material, rings, slope.n)


def _slabs(parts, slope, material):
    """Thin slabs, each course on the one below, the joints half a slab apart."""
    wide, long = SLAB
    lip = .011
    parts.covered.append((('slate', *material[1:]), [slope.at(s, t, .01) for s, t in slope.flat]))
    for row, (start, band) in enumerate(_bands(slope, long)):
        s0, s1 = min(s for s, _ in band), max(s for s, _ in band)
        shift = .5*(row % 2)
        for k in range(math.floor(s0/wide-shift), math.floor(s1/wide-shift)+1):
            a = wide*(k+shift)
            cell = _between(band, 0, a+.0025, a+wide-.0025)
            if len(cell) >= 3:
                parts.face(material, *(slope.at(s, t, .004+lip*(1-(t-start)/long)) for s, t in cell))
        edge = sorted(s for s, t in band if t < start+1e-6)
        if len(edge) > 1:
            parts.face(material, *(slope.at(s, start, h) for s, h in ((edge[0], 0.), (edge[-1], 0.), (edge[-1], .004+lip), (edge[0], .004+lip))))
            parts.face(('paint', BEHIND), *(slope.at(s, t, .0015) for s, t in band))


def _seams(parts, slope, material):
    """Sheets of metal, folded into each other in upright seams."""
    s0, s1 = min(s for s, _ in slope.flat), max(s for s, _ in slope.flat)
    for k in range(math.floor(s0/SEAMS)+1, math.ceil(s1/SEAMS)):
        a = SEAMS*k
        t = [t for _, t in _between(slope.flat, 0, a-.012, a+.012)]
        if len(t) < 3 or max(t)-min(t) < .1:
            continue
        low, high = min(t), max(t)-.02
        c = [slope.at(a+s, u, h) for u in (low, high) for h in (0., .032) for s in (-.012, .012)]
        parts.beam(material, c, (BOX[3], BOX[4], BOX[5], BOX[0]), slope.n)


def _edges(parts, slopes, style, paint):
    """Where slopes meet and where they end."""
    found = {}
    for slope in slopes:
        for p, q in zip(slope.ring, slope.ring[1:]+slope.ring[:1]):
            if math.dist(p, q) > .05:
                found.setdefault(frozenset((_key(p), _key(q))), []).append((p, q, slope))
    kind = style.roof[0]
    # From afar one face stands for all courses of a slope, but not for what lies on its edges.
    clay, metal = ('kawara', style.roof[1], style.grime, 'edge'), paint['ridge']
    for sides in found.values():
        a, b, slope = sides[0]
        level = abs(a[2]-b[2]) < .02
        if len(sides) == 2:
            other = sides[1][2]
            middle = [sum(p[k] for p in slope.ring)/len(slope.ring) for k in range(3)]
            if kind == 'tile' and _dot(middle, other.n) < other.off:
                _ridge(parts, clay, a, b, level, style)
            continue
        low = min(a[2], b[2]) < min(p[2] for p in slope.ring)+.02
        # From the edge into the roof, level.
        d = [b[k]-a[k] for k in (0, 1)]
        size = math.hypot(*d) or 1.
        inward = -d[1]/size, d[0]/size, 0.
        if level:
            if low:
                if style.year < 1978:
                    _rafters(parts, a, b, slope, paint['trim'])
                if kind != 'tile':
                    # The first sheet is bent over the edge of the roof.
                    _bar(parts, metal, a, b, inward, (0., 0., 1.), (-.014, .05), (-.05, .006))
            else:
                _bar(parts, metal, a, b, inward, (0., 0., 1.), (-.01, .1), (.0, .06))
            continue
        if kind == 'tile':
            _bar(parts, clay, a, b, inward, (0., 0., 1.), (-.03, -.005), (-.1, .06))
            _round(parts, clay, a, b, inward, .03, .055, .068)
        else:
            _bar(parts, metal, a, b, inward, (0., 0., 1.), (-.016, .055), (-.07, .034))
        if style.year < 1988:
            _purlins(parts, a, b, inward, paint['trim'])


def _ridge(parts, clay, a, b, level, style):
    """Flat tiles in mortar with round ones on top; a carved tile closes each open end."""
    if a[2] > b[2]:
        a, b = b, a
    d = [b[k]-a[k] for k in (0, 1)]
    size = math.hypot(*d) or 1.
    left, up = (-d[1]/size, d[0]/size, 0.), (0., 0., 1.)
    courses = 0 if _southern(style) else (3 if level else 2) if style.year < 1988 else (2 if level else 1)
    z = -.03
    for k in range(courses):
        half = .135-.012*k
        _bar(parts, clay, a, b, left, up, (-half, half), (z, z+.05+(.05 if not k else 0.)))
        # Each course stands back below the next one.
        z += .056+(.05 if not k else 0.)
        _bar(parts, ('paint', BEHIND), a, b, left, up, (-half+.02, half-.02), (z-.006, z))
    _round(parts, clay, a, b, left, 0., z+.01 if courses else .035, .085)
    ends = (a, -1), (b, 1)
    for p, way in ends if level else ends[:1]:
        u = tuple((b[k]-a[k])/math.dist(a, b)*way for k in range(3))
        face = [(-.15, -.05), (.15, -.05), (.12, z-.02), (.105, z+.07), (.05, z+.13), (-.05, z+.13), (-.105, z+.07), (-.12, z-.02)] if courses else \
            [(.1*math.cos(t), .03+.1*math.sin(t)) for t in (math.pi*k/6 for k in range(7))]
        parts.prism(clay, [tuple(p[k]-.02*u[k]+left[k]*x+up[k]*y for k in range(3)) for x, y in face], [.065*x for x in u])


def _round(parts, material, a, b, left, off, z, radius, long=.3):
    """Half round tiles in a row, each a little wider where it covers the next."""
    size = math.dist(a, b)
    count = max(1, round(size/long))
    arc = [(math.cos(t), math.sin(t)) for t in (math.pi*k/6 for k in range(7))]

    def ring(share, grow):
        p = [a[k]+(b[k]-a[k])*share+left[k]*off+(z if k == 2 else 0.) for k in range(3)]
        return [tuple(p[k]+left[k]*radius*grow*x+(radius*grow*y if k == 2 else 0.) for k in range(3)) for x, y in arc]
    first, ends = len(parts.faces.get(material, ((), ()))[1]), []
    for i in range(count):
        low, high = ring(i/count, 1.07), ring((i+1)/count, .96)
        at = parts.surface(material, [(low[k], low[k+1], high[k+1], high[k]) for k in range(len(arc)-1)]+[low[::-1]], (0., 0., 1.))
        ends.append([[at(p) for p in end] for end in (low, high)])
    parts.rod(material, first, (ends[0][0], ends[-1][1]))


def _purlins(parts, a, b, inward, paint):
    """The timbers that carry the roof reach out to the verge."""
    if a[2] > b[2]:
        a, b = b, a
    run = math.dist(a[:2], b[:2])
    count = int((run-.25)/.91)
    for k in range(count+1):
        share = (.3+.91*k)/run
        if share > .97:
            break
        p = tuple(a[i]+(b[i]-a[i])*share for i in range(3))
        q = tuple(p[i]+inward[i]*.62 for i in range(3))
        side = inward[1], -inward[0], 0.
        _bar(parts, paint, tuple(p[i]+inward[i]*.05 for i in range(3)), q, side, (0., 0., 1.), (-.05, .05), (-THICK-.14, -THICK+.02))


def _rafters(parts, a, b, slope, paint):
    """Rafters below open eaves."""
    size = math.dist(a, b)
    count = int(size/.455)
    along = [(b[k]-a[k])/size for k in range(3)]
    for k in range(1, count):
        p = tuple(a[i]+along[i]*size*k/count for i in range(3))
        p, q = (tuple(p[i]+slope.up[i]*t for i in range(3)) for t in (.03, .75))
        _bar(parts, paint, p, q, along, (0., 0., 1.), (-.022, .022), (-THICK-.06, -THICK+.01))


def _louver(parts, ring, style):
    """An opening below the ridge that airs the roof."""
    top = max(ring, key=lambda p: p[2])
    low = min(p[2] for p in ring)
    base = [p for p in ring if p[2] < low+.05]
    if top[2]-low < 1. or len(base) < 2:
        return
    a, b = max(((p, q) for p in base for q in base), key=lambda e: math.dist(*e))
    size = math.dist(a, b)
    u = [(b[k]-a[k])/size for k in range(3)]
    n = u[1], -u[0], 0.
    n = n if _dot(_normal(ring), n) > 0 else tuple(-x for x in n)
    middle = (top[0], top[1], top[2]-.62)
    metal, half, high = ('metal', '#8f8d86' if style.year < 1988 else style.sash, style.worn), .17, .2

    def bar(x, y, out):
        _bar(parts, metal, *(tuple(middle[k]+u[k]*v+(y[0] if k == 2 else 0.) for k in range(3)) for v in x), n, (0., 0., 1.), out, (0., y[1]-y[0]))
    bar((-half, half), (-high, -high+.03), (0., .035))
    bar((-half, half), (high-.03, high), (0., .045))
    for x in ((-half, -half+.025), (half-.025, half)):
        bar(x, (-high, high), (0., .035))
    parts.surface(('paint', BEHIND), [[tuple(middle[k]+u[k]*x+n[k]*.004+(y if k == 2 else 0.) for k in range(3)) for x, y in ((-half, -high), (half, -high), (half, high), (-half, high))]], n)
    for k in range(7):
        y = -high+.05+.044*k
        parts.surface(metal, [[tuple(middle[i]+u[i]*x+n[i]*o+(z if i == 2 else 0.) for i in range(3))
                               for x, o, z in ((-half, .03, y), (half, .03, y), (half, .006, y+.036), (-half, .006, y+.036))]], n)


def _bar(parts, material, a, b, left, up, x, y):
    """A box from a to b with its section given across and up."""
    c = [tuple(p[k]+left[k]*v+up[k]*w for k in range(3)) for p in (a, b) for w in y for v in x]
    parts.beam(material, c)


def _bands(slope, long):
    """The slope cut into courses from the eave up: (start, outline)."""
    t = slope.low
    top = max(t for _, t in slope.flat)
    while t < top-.004:
        band = _between(slope.flat, 1, t, t+long)
        if len(band) >= 3:
            yield t, band
        t += long


def _between(ring, axis, low, high):
    """The part of a flat outline between two lines across an axis."""
    for limit, sign in ((low, 1), (high, -1)):
        result = []
        for p, q in zip(ring, ring[1:]+ring[:1]):
            s, t = sign*(p[axis]-limit), sign*(q[axis]-limit)
            if s >= 0:
                result.append(p)
            if s*t < 0:
                f = s/(s-t)
                result.append((p[0]+f*(q[0]-p[0]), p[1]+f*(q[1]-p[1])))
        ring = result
        if len(ring) < 3:
            return []
    return ring


def _normal(ring):
    return [sum((p[(k+1) % 3]-q[(k+1) % 3])*(p[(k+2) % 3]+q[(k+2) % 3]) for p, q in zip(ring, ring[1:]+ring[:1])) for k in range(3)]


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _key(p):
    return tuple(round(x, 3) for x in p)
