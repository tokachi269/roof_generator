# SPDX-License-Identifier: GPL-3.0-or-later
"""Service drops: from the lines of a street to the houses.

A house only says where a line may arrive and from which directions, and where a small pole
of its own could stand. Lines and poles come from wire and know no houses. What belongs
together is decided here.
"""
from dataclasses import dataclass
import math

from .parts import Wall, along_wall, covers

POWER, PHONE = (102,), (104, 105)     # bundle templates of wire: low voltage; telephone, cable, fibre
LONGEST = 35.
OVER_ROAD = 5.                        # height that a line keeps above a road
CLEAR = .4                            # from the walls of other houses
OWN_POLE = 5.55                       # height at which a line ends on the pole of a house, 6.9 m long
EAVES = .69                           # from a wall; the widest eaves with their gutter
CONCRETE_UNTIL = 1990                 # small poles were of concrete, later ones are of steel
STAY = 4.                             # metres of detour before a drop moves to another pole


@dataclass(frozen=True)
class Attachment:
    point: tuple
    heading: float        # middle of the directions from which a line may arrive
    arc: float


@dataclass(frozen=True)
class Pole:
    point: tuple
    streets: frozenset    # segments of the streets whose lines it carries
    power: tuple          # points at which a drop may leave
    phone: tuple


def attachments(outline, z, kept=()):
    """Below the eaves: three quarters of a turn at an outer corner, half a turn on a long wall,
    where its windows and balconies leave room: ``kept`` are their stretches (wall, start, end)."""
    walls = [Wall(a, b) for a, b in zip(outline, outline[1:]+outline[:1])]
    result = []
    for before, wall in zip(walls[-1:]+walls[:-1], walls):
        turn = before.u[0]*wall.u[1]-before.u[1]*wall.u[0]
        if turn > .3:
            n = before.n[0]+wall.n[0], before.n[1]+wall.n[1]
            size = math.hypot(*n)
            result.append(Attachment((wall.a[0]+.08*n[0]/size, wall.a[1]+.08*n[1]/size, z), math.atan2(n[1], n[0]), 1.5*math.pi))
        if wall.length > 4.:
            used = [sorted(along_wall(wall, w, u) for u in ends) for w, *ends in kept if covers(w, wall)]
            half = wall.length/2
            # The middle, or the edge of a window that is nearest to it.
            spots = [half, *(u for a, b in used for u in (a-.15, b+.15))]
            spots = [u for u in spots if .3 < u < wall.length-.3 and not any(a-.14 < u < b+.14 for a, b in used)]
            if spots:
                u = min(spots, key=lambda u: abs(u-half))
                result.append(Attachment(wall.point(u, .08, z), math.atan2(wall.n[1], wall.n[0]), math.pi))
    return result


def stands(front, uses, walls, stems):
    """Where the house could have a pole of its own: just inside the ``front`` of its lot, at the ends
    of what is neither driveway nor path, and clear of the ``stems`` of trees. It stands before
    the eaves over the ``walls`` if there is a place for it, else close to a wall and up through them."""
    ways = [(a, b) for kind, a, b, _ in uses if kind != 'garden']
    # A canopy over the door is wider than the path.
    ends = [.35, front.length-.35, *(u for kind, a, b, _ in uses if kind != 'garden'
                                     for off in [.2 if kind == 'parking' else .7] for u in (a-off, b+off))]
    free = [u for u in ends if .3 < u < front.length-.3 and not any(a-.15 < u < b+.15 for a, b in ways)]
    # The way to a lot behind others is all path; there the pole stands beside those who walk.
    spots = [[front.part(u-.13, u+.13, -n) for u in free or (.25, front.length-.25)] for n in (.4, .22)]
    spots = [[w for w in row if all(math.dist(w.point(.13, 0., 0.)[:2], s) > .5 for s in stems)] for row in spots]
    clear = ([w for w in row if min(_distance(w.a, w.b, ring) for ring in walls) >= EAVES] for row in spots)
    return next(filter(None, clear), spots[0])


def poles(routes, wires):
    """The poles with the ends of the lines that hang on them."""
    if wires['version'] != 1:
        raise ValueError(f"unknown version {wires['version']} of the wires")
    streets = {}
    for route in routes:
        for p in route['points']:
            streets.setdefault(tuple(p), set()).update(route['roads'])
    found = {p: ([], []) for p in streets}
    for cable in wires['cables']:
        group = 0 if cable['kind'] in POWER else 1 if cable['kind'] in PHONE else None
        if group is None:
            continue
        points = cable['points']
        for run in (points, points[::-1]):
            p = min(found, key=lambda p: math.dist(p[:2], run[0][:2]))
            if math.dist(p[:2], run[0][:2]) > 1.5:
                continue
            # A power drop leaves at the pole, a telephone line anywhere close to it.
            found[p][group].extend([tuple(run[0])] if group == 0 else [tuple(q) for q in run[::4] if .5 < math.dist(q[:2], p[:2]) < 3.])
    return [Pole(p, frozenset(streets[p]), tuple(power), tuple(phone)) for p, (power, phone) in found.items() if power]


def connect(houses, standing, before=None):
    """Drops by lot, and the lots without one. ``before`` is an earlier result to stay with."""
    before = before or {}
    homes = [(h, _middle(h.place.points)) for h in houses]
    result, refused = {}, []
    for house, middle in homes:
        around = [h for h, m in homes if h is not house and math.dist(m, middle) < LONGEST+25.]
        near = [p for p in standing if math.dist(p.point[:2], middle) < LONGEST+10.]
        old = before.get(house.place.key)
        options = [o for p in near for i, spot in enumerate(house.attachments)
                   if (o := _option(house, ('attachment', i), spot, len(house.storeys), p, around, old))]
        # Below the reach of every line, or shut in by others, a house has a pole of its own.
        # That is as high as a house of two storeys.
        options = options or [o for p in near for i, stand in enumerate(house.stands)
                              if (o := _option(house, ('stand', i), Attachment(stand.point(.13, 0., OWN_POLE), 0., 3*math.pi), 2, p, around, old))]
        # The lines of the street at the door come first.
        options = [o for o in options if o[1]] or options
        if not options:
            refused.append(f'lot {house.place.key}: no line within {LONGEST:g} m that clears the houses and the road')
            continue
        _, _, (kind, i), at, pole = min(options, key=lambda o: o[0])
        lines = [_hanging(min(pole.power, key=lambda q: math.dist(q, at)), at)]
        if pole.phone:
            low = at[0], at[1], at[2]-.22
            lines.append(_hanging(min(pole.phone, key=lambda q: math.dist(q, low)), low))
        # From its own pole the line goes on below the ground.
        result[house.place.key] = {'pole': list(pole.point), kind: i, 'lines': lines, **(
            {'run': _run(house, at)} if kind == 'attachment' else
            {'run': [], 'own': {'a': list(house.stands[i].a), 'b': list(house.stands[i].b), 'high': OWN_POLE,
                                 'of': 'concrete' if house.year < CONCRETE_UNTIL else 'steel'}})}
    return result, refused


def _option(house, name, spot, level, pole, around, old):
    """``level``: only houses with as many storeys are in the way."""
    start = min(pole.power, key=lambda q: math.dist(q, spot.point))
    a, b = spot.point[:2], start[:2]
    length = math.dist(a, b)
    off = abs(math.remainder(math.atan2(b[1]-a[1], b[0]-a[0])-spot.heading, 2*math.pi))
    if length > LONGEST or off > spot.arc/2-math.radians(8):
        return None
    if _distance(a, b, house.storeys[-1]) < .04:
        return None
    if any(len(h.storeys) >= level and _distance(a, b, h.storeys[-1]) < CLEAR for h in around):
        return None
    foreign, own = 0, house.place.points
    line = _hanging(start, spot.point)
    for x, y, z in line:
        if _inside((x, y), own):
            continue
        if any(_inside((x, y), h.place.points) for h in around):
            foreign += 1
        elif z < OVER_ROAD:
            return None
    cost = length+4.*foreign*length/len(line)
    if old and old.get(name[0]) == name[1] and math.dist(old['pole'][:2], pole.point[:2]) < 2.5:
        cost -= STAY
    return cost, house.place.street in pole.streets, name, spot.point, pole


def _hanging(a, b, count=16):
    sag = .0009*math.dist(a, b)**2
    return [tuple(round(p+(q-p)*t-(4*sag*t*(1-t) if k == 2 else 0.), 4) for k, (p, q) in enumerate(zip(a, b)))
            for t in (i/count for i in range(count+1))]


def _run(house, start):
    """Along the wall below the eaves to the pipe of the meter, where it reaches that high."""
    end, ring = house.meter, house.storeys[-1]
    if end is None or abs(end[2]-start[2]) > .3:
        return []
    walls = [Wall(a, b) for a, b in zip(ring, ring[1:]+ring[:1])]

    def where(p):
        """Wall and distance along it."""
        return min(((i, min(max((p[0]-w.a[0])*w.u[0]+(p[1]-w.a[1])*w.u[1], 0.), w.length)) for i, w in enumerate(walls)),
                   key=lambda o: math.dist(walls[o[0]].point(o[1], 0, 0)[:2], p[:2]))
    (i, u), (j, v) = where(start), where(end)
    n, z = len(walls), end[2]
    corners = [(w.a[0]+.025*(w.n[0]+q.n[0]), w.a[1]+.025*(w.n[1]+q.n[1]), z) for q, w in zip(walls[-1:]+walls[:-1], walls)]
    ways = []
    if i == j:
        ways.append([])
    else:
        ways.append([corners[(i+1+k) % n] for k in range((j-i) % n)])
        ways.append([corners[(i-k) % n] for k in range((i-j) % n)])
    first, last = walls[i].point(u, .025, z), walls[j].point(v, .025, z)
    runs = [[start, first, *way, last] for way in ways]
    return min(runs, key=lambda r: sum(map(math.dist, r, r[1:])))


def _middle(points):
    return tuple(sum(p[k] for p in points)/len(points) for k in (0, 1))


def _inside(p, ring):
    inside = False
    for (ax, ay), (bx, by) in zip(ring, [*ring[1:], ring[0]]):
        if (ay > p[1]) != (by > p[1]) and p[0] < ax+(p[1]-ay)*(bx-ax)/(by-ay):
            inside = not inside
    return inside


def _distance(a, b, ring):
    """From a stretch to an outline; a stretch wholly inside does not occur here."""
    def point(p, a, b):
        d = b[0]-a[0], b[1]-a[1]
        t = min(max(((p[0]-a[0])*d[0]+(p[1]-a[1])*d[1])/(d[0]**2+d[1]**2), 0.), 1.)
        return math.dist(p, (a[0]+t*d[0], a[1]+t*d[1]))

    def side(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]) > 0
    least = math.inf
    for c, d in zip(ring, [*ring[1:], ring[0]]):
        if side(a, b, c) != side(a, b, d) and side(c, d, a) != side(c, d, b):
            return 0.
        least = min(least, point(a, c, d), point(b, c, d), point(c, a, b), point(d, a, b))
    return least
