# SPDX-License-Identifier: GPL-3.0-or-later
"""What people plant around their houses, and what comes up by itself."""
from dataclasses import dataclass
import math

from . import chance

# The plants that ``plants.py`` draws: how many shapes of each kind, and how wide it is in metres.
SHAPES = 3
WIDE = {'azalea': .9, 'boxwood': .58, 'enkianthus': .88, 'hydrangea': 1.02, 'nandina': .59, 'fatsia': .91, 'aucuba': .84, 'rose': .69,
        'lavender': .42, 'fern': .57, 'camellia': 1.41, 'osmanthus': 1.54, 'photinia': 1.05, 'olive': 1.44, 'maple': 2.21, 'citrus': 1.77,
        'persimmon': 2.89, 'plum': 2.43, 'pine': 1.96, 'podocarp': 1.37, 'ash': 1.78, 'holly': 1.5, 'oak': 3.93, 'bamboo': 1.09, 'palm': 1.54,
        'cypress': .78, 'golden cypress': .87, 'juniper': .58, 'hedge': .63, 'red hedge': .63, 'photinia hedge': .63, 'privet hedge': .63, 'podocarp hedge': .63, 'coral hedge': .63, 'camellia hedge': .63, 'cypress hedge': .63,
        'abelia': 1., 'silver privet': .9, 'spiraea': 1.1, 'rosemary': .64, 'loropetalum': 1., 'dogwood': 2., 'crape myrtle': 2.17, 'loquat': 2.36,
        'lilyturf': .34, 'agave': .8, 'yucca': .9, 'ivy': 1.05, 'weed': .17, 'dandelion': .17, 'plantain': .22, 'horseweed': .21, 'goldenrod': .45,
        'miscanthus': 1.17, 'bindweed': .91, 'cabbage': .25, 'leek': .15, 'taro': .76, 'tomato': .37, 'potted pansy': .26, 'potted geranium': .31, 'potted shrub': .38, 'potted olive': .63,
        'potted aloe': .23, 'potted grass': .32, 'empty pot': .16}
PASSAGE = 1.4         # beside a house: too narrow and too much used to plant
PIECE = .36           # of a hedge
LEAN = .045           # nothing grows quite upright, and no pot stands quite level

# What nurseries sold: trees, shrubs, what covers the ground, hedges.
OLD = (('pine', 'podocarp', 'camellia', 'osmanthus', 'maple', 'plum', 'persimmon', 'citrus', 'camellia', 'osmanthus', 'palm', 'oak', 'crape myrtle', 'loquat'),
       ('azalea', 'azalea', 'nandina', 'aucuba', 'fatsia', 'hydrangea', 'enkianthus', 'camellia', 'spiraea'), ('lilyturf', 'fern', 'lilyturf', 'agave'),
       ('hedge', 'camellia hedge', 'cypress hedge', 'podocarp hedge', 'podocarp hedge', 'coral hedge'))
MIDDLE = (('cypress', 'golden cypress', 'golden cypress', 'olive', 'holly', 'camellia', 'osmanthus', 'maple', 'juniper', 'citrus', 'dogwood', 'dogwood', 'crape myrtle'),
          ('azalea', 'boxwood', 'rose', 'hydrangea', 'enkianthus', 'photinia', 'nandina', 'abelia', 'silver privet', 'spiraea'), ('lilyturf', 'lavender', 'fern', 'yucca'),
          ('red hedge', 'photinia hedge', 'photinia hedge', 'cypress hedge', 'hedge', 'privet hedge'))
NEW = (('ash', 'ash', 'holly', 'olive', 'olive', 'maple', 'juniper', 'dogwood'),
       ('boxwood', 'nandina', 'enkianthus', 'silver privet', 'hydrangea', 'azalea', 'abelia', 'loropetalum', 'rosemary'), ('lilyturf', 'lilyturf', 'lavender', 'fern', 'agave', 'yucca'),
       ('photinia hedge', 'hedge', 'privet hedge'))
POTTED = ('potted pansy', 'potted pansy', 'potted geranium', 'potted shrub', 'potted shrub', 'potted olive', 'potted aloe', 'potted grass', 'empty pot')
SHADE = 'aucuba', 'fern', 'fatsia', 'nandina', 'lilyturf', 'fern'
WEEDS = 'weed', 'weed', 'weed', 'weed', 'dandelion', 'dandelion', 'plantain'
WILD = 'weed', 'weed', 'plantain', 'horseweed', 'horseweed', 'bindweed', 'goldenrod', 'miscanthus'


@dataclass(frozen=True)
class Taste:
    """The few kinds that one household keeps."""
    trees: tuple
    shrubs: tuple
    low: tuple
    hedge: str


def taste_of(year, r):
    trees, shrubs, low, hedges = OLD if year < 1988 else MIDDLE if year < 2001 else NEW
    return Taste(tuple(r.sample(trees, 3)), tuple(r.sample(shrubs, 3)), tuple(r.sample(low, 2)), r.choice(hedges))


def grown(kind, p, z, size, r):
    """One plant as (name, x, y, z, size, turn, lean), in one of its shapes."""
    return f'{kind} {r.randrange(SHAPES)}', p[0], p[1], z, size*r.uniform(.88, 1.12), r.uniform(0, 2*math.pi), r.gauss(0., LEAN)


class Beds:
    """Plants of one lot that leave each other room. ``free`` tells whether the ground around a
    point is neither built on nor walked on."""

    def __init__(self, props, free, ground):
        self.props, self.free, self.ground = props, free, ground
        self.trees, self.shrubs = [], []

    def tree(self, kind, p, size, r):
        half = WIDE[kind]*size/2
        if not self.free(p, min(.7*half, 1.1)) or any(math.dist(p, q) < .8*(half+other) for q, other in self.trees):
            return False
        self.trees.append((p, half))
        self.shrubs.append((p, .16))
        self.props.append(grown(kind, p, self.ground, size, r))
        return True

    def shrub(self, kind, p, size, r, close=.82):
        """They may stand below a tree, and touch each other but do not grow into one."""
        half = WIDE[kind]*size/2
        if not self.free(p, min(.75*half, .5)) or any(math.dist(p, q) < close*(half+other) for q, other in self.shrubs):
            return False
        self.shrubs.append((p, half))
        self.props.append(grown(kind, p, self.ground, size, r))
        return True


def hedge(props, kind, w, a, b, ground, r):
    """Pieces that join, and one across at each end to close it."""
    turn, high = math.atan2(w.u[1], w.u[0]), r.uniform(.9, 1.12)
    count = max(1, round((b-a-.5)/PIECE))
    for k in range(count):
        props.append((f'{kind} {r.randrange(SHAPES)}', *w.point(a+.25+(b-a-.5)*(k+.5)/count, -.42, ground), high*r.uniform(.98, 1.02), turn+r.choice((0, math.pi)), 0.))
    for u in (a+.26, b-.26):
        props.append((f'{kind} {r.randrange(SHAPES)}', *w.point(u, -.42, ground), high, turn+math.pi/2, 0.))


def front_bed(beds, taste, front, a, b, deep, lush, r):
    """A tree where it has room, before it stretches of one shrub each, and low plants in what is left."""
    if lush <= 0 or b-a < .7 or deep < .6:
        return
    if b-a > 1.3 and deep > 1.4 and r.random() < .35+.6*lush:
        kind = r.choice(taste.trees)
        size = r.uniform(.75, 1.1)*min(1., .75*min(2*deep, b-a+1.2)/WIDE[kind])
        if size > .45:
            beds.tree(kind, front.point(r.uniform(a+.4, b-.4), -min(max(.55, deep*.5), 1.7), 0)[:2], size, r)
    u = a+.12
    while u < b-.25:
        end, kind, kept = min(b-.1, u+r.uniform(.9, 2.4)), r.choice(taste.shrubs), r.random() < .3+.7*lush
        size = r.uniform(.65, 1.)*min(1., deep/WIDE[kind])
        step = WIDE[kind]*size*.86
        u += step/2
        while kept and u < end-.3*step:
            beds.shrub(kind, front.point(u+r.uniform(-.05, .05), -.3-step/2*r.uniform(.9, 1.15), 0)[:2], size, r)
            u += step
        u = max(u, end if not kept else u)+r.uniform(0., .25)
    # What covers the ground stands in a loose line at the edge.
    kind, u = r.choice(taste.low), a+.2
    while u < b-.15 and r.random() < .55+.45*lush:
        beds.shrub(kind, front.point(u, -r.uniform(.2, .32), 0)[:2], r.uniform(.7, 1.05), r, .6)
        u += WIDE[kind]*r.uniform(.75, 1.3)


def garden_beds(beds, taste, key, walls, roads, depth, light, lush, size, tall):
    """Everything behind and beside the house. Where the sun gets in, shrubs line the boundaries in
    groups, trees stand before them where a crown has room, and a deep garden holds more of both.
    What lies in the shade behind a house is a way to pass, with a few plants that came with it.
    ``depth`` is how far it is from a place on a boundary to the house and ``light`` how much sun
    gets there; ``tall`` is the size of the trees. Every spot draws for itself, so that a longer
    boundary only adds plants at its end."""
    for i, w in enumerate(walls):
        if i in roads:
            continue
        for k in range(int((w.length-.6)/.55)):
            r, u = chance(key, f'bed {i} {k}'), .5+.55*k
            deep, group = depth(w, u), chance(key, f'group {i} {k//4}')
            if deep < PASSAGE:
                continue
            sun = light(w, u)
            if r.random() > sun:
                if r.random() < .1*lush:
                    beds.shrub(group.choice(SHADE), w.point(u, -r.uniform(.25, .4), 0)[:2], r.uniform(.6, .95), r)
                continue
            shrub, dense = group.choice(taste.shrubs), group.random() < .35+.6*lush
            if deep > 2. and r.random() < .06*lush+.008:
                kind = r.choice(taste.trees)
                big = r.uniform(.8, 1.15)*tall*min(1., 1.3*deep/WIDE[kind])
                if beds.tree(kind, w.point(u, -max(.6, min(.42*WIDE[kind]*big, deep*.5)), 0)[:2], big, r):
                    continue
            if dense:
                half = WIDE[shrub]*size/2
                beds.shrub(shrub, w.point(u+r.uniform(-.12, .12), -.22-half*r.uniform(.9, 1.2), 0)[:2], size*r.uniform(.85, 1.1), r)
            elif r.random() < .5*lush:
                beds.shrub(r.choice(taste.low), w.point(u, -r.uniform(.25, .5), 0)[:2], r.uniform(.7, 1.1), r)
            # Behind the first row lies the open middle of the garden.
            for row in range(1, 1+int((min(deep, 12.)-1.6)/1.7)):
                if r.random() < .16*lush:
                    beds.shrub(r.choice(taste.shrubs), w.point(u+r.uniform(-.25, .25), -1.7*row+r.uniform(-.5, .5), 0)[:2], size*r.uniform(.8, 1.2), r)


def in_joint(props, p, q, z, often, r, kinds=WEEDS, size=1.):
    """Weeds along the joint between two hard things: a few together, then a long gap. ``often``
    is how many groups there are on ten metres."""
    long = math.dist(p, q)
    if long < .05 or often <= 0:
        return
    at = r.expovariate(often/10)
    while at < long:
        for _ in range(r.choice((1, 1, 2, 3, 5))):
            t = min(max(at+r.gauss(0., .12), 0.), long)/long
            props.append(grown(r.choice(kinds), (p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t), z, size*r.choice((.35, .5, .7, 1.)), r))
        at += r.expovariate(often/10)


def on_soil(props, walls, soil, z, often, r, kinds=WEEDS, reach=1.1):
    """Weeds where nobody walks: thickest along the boundaries, only where there is ``soil``."""
    for w in walls:
        for _ in range(int(w.length*often)):
            u, n, kind = r.uniform(0, w.length), min(.06+r.expovariate(3/reach), 3*reach), r.choice(kinds)
            for _ in range(r.choice((1, 2, 4))):
                p = w.point(u+r.gauss(0, .13), -max(.05, n+r.gauss(0, .1)), 0)[:2]
                if soil(p):
                    props.append(grown(kind, p, z, r.uniform(.5, 1.3), r))


def pots(props, w, a, b, n, ground, r, full):
    """Pots along a wall as people put them down: not in a line, and not all level."""
    u, last = a+r.uniform(.12, .6), None
    while u < b-.15:
        if r.random() < full:
            # Who has one of a kind often has a second beside it.
            last = last if last and r.random() < .35 else r.choice(POTTED)
            name, x, y, z, size, turn, lean = grown(last, w.point(u, n+r.uniform(-.05, .05), 0), ground, r.uniform(.75, 1.15), r)
            props.append((name, x, y, z, size, turn, max(-.12, min(.12, lean*r.choice((.3, .5, 1., 2.))))))
        u += r.choice((.3, .34, .42, .9, 1.6))


def ivy(props, w, a, b, high, ground, r):
    """Mats that grow together on the outer side of a wall, taller than it here and there."""
    u, turn = a+.5, math.atan2(w.u[1], w.u[0])
    while u < b-.4:
        props.append((f'ivy {r.randrange(SHAPES)}', *w.point(u, .0, ground), high/1.05*r.uniform(.75, 1.15), turn, 0.))
        u += r.uniform(.45, .8)
