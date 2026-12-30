# SPDX-License-Identifier: GPL-3.0-or-later
"""Small things that only show when one stops to look: put down for a day and still there years later.

Each has a reason to be there: what a household uses, keeps for later or forgot. Kinds seen in
street pictures, their shares never counted."""
import math

from .garbage import CRATES, bottle, box

WOOD = '#8a7357', '#a98a5f', '#6f5d49'


def _jerrycans(parts, w, a, z, style, r):
    """Kerosene for the heater, in red or blue; the empty ones wait for the van."""
    for k in range(r.choice((1, 2, 2))):
        tone = 'plastic', r.choice(('#a4483f', '#a4483f', '#58779d')), .3
        u, n = a+.03+.33*k, .06+r.uniform(0, .05)
        parts.box(tone, w, (u, u+.3), (n, n+.17), (z, z+.34))
        parts.prism(tone, [w.point(u+x, n, z+y) for x, y in ((0, .34), (.3, .34), (.26, .375), (.04, .375))], (.17*w.n[0], .17*w.n[1], 0.))
        parts.tube(tone, [w.point(u+.09, n+.085, z+.375), w.point(u+.1, n+.085, z+.415), w.point(u+.2, n+.085, z+.415), w.point(u+.21, n+.085, z+.375)], .012, 7)
        parts.tube(('plastic', '#e2e0d8'), [w.point(u+.045, n+.085, z+.36), w.point(u+.045, n+.085, z+.4)], .026, 12)


def _ladder(parts, w, a, z, style, r):
    """A stepladder folded up and leant against the wall."""
    metal, high, foot = ('metal', '#b9bcba', .4), r.choice((1.15, 1.7)), .26
    for back in (0., .045):
        def at(u, t):
            return w.point(a+u, .03+back+foot*(1-t), z+high*t)
        for u in (.02, .46):
            parts.tube(metal, [at(u, 0), at(u, 1)], .014, 4)
        for k in range(1, int(high/.28)):
            parts.tube(metal, [at(.02, .28*k/high), at(.46, .28*k/high)], .012, 6)


def _tools(parts, w, a, z, style, r):
    """A broom, a shovel, a rake: whatever was used last stands in front."""
    for k in range(r.randint(2, 4)):
        u, lean, high = a+.08+.13*k, r.uniform(-.05, .05), r.uniform(1.1, 1.35)
        def at(x, y, t):
            return w.point(u+x+lean*t, .03+.2*(1-t)+y, z+high*t)
        kind = r.randrange(3)
        parts.tube(('door', r.choice(WOOD)) if kind < 2 else ('metal', r.choice(('#4f7f5a', '#8f9396'))), [at(0, 0, .12), at(0, 0, 1)], .012, 7)
        if kind == 0:
            rows = [[at(x, y, t) for x, y in ((-q, -.02), (q, -.02), (q, .03), (-q, .03))] for q, t in ((.12, 0.), (.03, .24))]
            parts.surface(('door', '#8a6f45'), [rows[0][::-1], rows[1], *([rows[0][i], rows[0][(i+1) % 4], rows[1][(i+1) % 4], rows[1][i]] for i in range(4))])
        elif kind == 1:
            parts.slab(('metal', '#6f7376', .7), [[at(x*(1-.25*(t < .05)), .012*abs(x)/.1, t) for x in (-.1, -.05, 0, .05, .1)] for t in (.0, .06, .26)], (.003*w.n[0], .003*w.n[1], 0.))
        else:
            parts.tube(('metal', '#8f9396'), [at(-.14, 0, .06), at(.14, 0, .06)], .008, 6)
            for j in range(9):
                parts.tube(('metal', '#8f9396'), [at(-.14+.035*j, 0, .06), at(-.14+.035*j, .05, 0.)], .003, 4)


def _blocks_left(parts, w, a, z, style, r):
    """Left over when the wall was built, and roof tiles kept for the next storm."""
    if r.random() < .5:
        for k in range(r.randint(2, 5)):
            t = r.uniform(-.03, .03)
            parts.box(('concrete', '#96948c', .8), w, (a+.05+t, a+.44+t), (.08+t, .18+t), (z+.195*k, z+.19+.195*k))
        return
    clay = 'kawara', r.choice(('#56595c', '#7a4f3f', '#5f6a66')), .6
    for k in range(r.randint(5, 11)):
        t = .012*(k % 3)
        rows = [[w.point(a+.05+t+.3*i/8, .06+n, z+.02+.035*k+.022*math.cos(2*math.pi*i/8)) for i in range(9)] for n in (0., .3)]
        parts.slab(clay, rows, (0., 0., -.014))


def _crates(parts, w, a, z, style, r):
    """Beer crates make a seat, a step and a shelf."""
    if r.random() < .5:
        box(parts, w, a+.04, .06, z, r.choice(('#b8952f', '#8a2f2a', '#4f7a55')), r.randint(1, 3), r, .44, .36, .31)
    else:
        box(parts, w, a+.03, .06, z, r.choice(CRATES), r.randint(1, 2), r)


def _tub(parts, w, a, z, style, r):
    """A bucket or a washtub, upside down or full of rain."""
    x, y, _ = w.point(a+.24, .27, 0)
    tone, wide, high = r.choice(((('plastic', '#7f9fb5', .3), .15, .24), (('metal', '#a5a8a6', .6), .2, .2), (('plastic', '#4a6f9a', .3), .14, .23)))
    if r.random() < .5:
        parts.tube(tone, [(x, y, z), (x, y, z+high)], [wide, wide*.8], 20)
    else:
        parts.tube(tone, [(x, y, z), (x, y, z+high), (x, y, z+high+.002), (x, y, z+.012+.6*high)], [wide*.8, wide, wide*.96, wide*.9], 20)
        parts.tube(('glass', 'dark'), [(x, y, z+.6*high), (x, y, z+.6*high+.004)], wide*.89, 20)


def _cat_bottles(parts, w, a, z, style, r):
    """Water in bottles is said to keep cats away."""
    for k in range(r.randint(3, 6)):
        bottle(parts, w.point(a+.06+.12*k+r.uniform(-.015, .015), .07+r.uniform(0, .04), z), r)


def _scooter(parts, w, a, z, style, r):
    """A child's scooter and a ball, dropped on the way in."""
    tone = 'metal', r.choice(('#3f7fae', '#b84f7a', '#5fa06f', '#c9803c'))
    parts.box(tone, w, (a+.14, a+.6), (.2, .3), (z+.085, z+.105))
    parts.tube(tone, [w.point(a+.62, .25, z+.09), w.point(a+.72, .17, z+.42), w.point(a+.76, .1, z+.72)], .014, 8)
    parts.tube(('rubber', '#2a2a2b'), [w.point(a+.7, .0+.015, z+.72), w.point(a+.82, .25, z+.72)], .014, 8)
    for u in (.1, .68):
        parts.tube(('rubber', '#2a2a2b'), [w.point(a+u, .235, z+.055), w.point(a+u, .265, z+.055)], .055, 14)
    x, y, _ = w.point(a+.95, .2, 0)
    turns = [math.pi*k/9 for k in range(10)]
    parts.tube(('rubber', r.choice(('#c9a83c', '#b85f4f', '#d9d6cc', '#4f86ae'))), [(x, y, z+.1-.1*math.cos(t)) for t in turns], [max(.1*math.sin(t), 1e-4) for t in turns], 16, False)


def _milk_box(parts, w, a, z, style, r):
    """Milk used to be brought every morning; the box is still there."""
    if r.random() < .5:
        parts.box(('door', '#c9b98f'), w, (a+.05, a+.31), (.03, .2), (z, z+.3))
        parts.prism(('door', '#b8a67c'), [w.point(a+.03, n, z+h) for n, h in ((.02, .3), (.23, .3), (.23, .31), (.02, .34))], (.3*w.u[0], .3*w.u[1], 0.))
        parts.box(('paint', '#4f7fae'), w, (a+.1, a+.26), (.2, .2015), (z+.13, z+.2))
    else:
        parts.box(('plastic', '#d9d8cf', .3), w, (a+.04, a+.36), (.03, .27), (z, z+.27))
        parts.box(('plastic', '#4f86b5', .3), w, (a+.03, a+.37), (.02, .28), (z+.27, z+.31))


def _tyres(parts, w, a, z, style, r):
    """The other set of tyres waits for its season, under a cover where someone takes care."""
    x, y, _ = w.point(a+.34, .36, 0)
    if r.random() < .35:
        parts.tube(('tarp', r.choice(('#8f9aa3', '#6f7a82'))), [(x, y, z), (x, y, z+.74), (x, y, z+.8), (x, y, z+.815)], [.335, .33, .27, .02], 20)
        return
    for k in range(r.choice((2, 4, 4))):
        px, py, low = x+r.uniform(-.02, .02), y+r.uniform(-.02, .02), z+.19*k
        profile = (.0, .2), (.004, .27), (.03, .305), (.16, .305), (.186, .27), (.19, .2), (.1, .19), (.0, .2)
        parts.tube(('tyre', '#26262a'), [(px, py, low+h) for h, _ in profile], [q for _, q in profile], 24, False)


def _watering_can(parts, w, a, z, style, r):
    """Left where the last pot was watered."""
    tone = 'plastic', r.choice(('#4f7f5f', '#4a6f9a', '#7f8f8a', '#b86f5f')), .3
    turn = r.choice((-1, 1))
    def at(u, h, n=.17):
        return w.point(a+.27+turn*u, n, z+h)
    parts.tube(tone, [at(0, 0), at(0, .2), at(.01, .23)], [.085, .08, .055], 16)
    parts.tube(tone, [at(.07, .05), at(.16, .16), at(.22, .29)], [.02, .013, .011], 9)
    parts.tube(tone, [at(.215, .28), at(.235, .315)], [.012, .034], 12)
    parts.tube(tone, [at(.03, .21), at(-.02, .31), at(-.1, .29), at(-.13, .19), at(-.08, .08)], .009, 7)


def _chair(parts, w, a, z, style, r):
    """It was too good to throw away, and now one sits on it to take off the boots."""
    wood = 'door', r.choice(WOOD)
    parts.box(wood, w, (a+.03, a+.43), (.06, .46), (z+.4, z+.43))
    for u in (.04, .385):
        parts.box(wood, w, (a+u, a+u+.035), (.42, .455), (z, z+.4))
        parts.box(wood, w, (a+u, a+u+.035), (.065, .1), (z, z+.4))
        parts.box(wood, w, (a+u, a+u+.035), (.065, .1), (z+.43, z+.8))
        parts.box(wood, w, (a+u+.008, a+u+.027), (.1, .42), (z+.16, z+.185))
    for h in (.55, .72):
        parts.box(wood, w, (a+.075, a+.385), (.075, .09), (z+h, z+h+.06))


def _umbrellas(parts, w, a, z, style, r):
    """Put down beside the door to dry."""
    for k in range(r.choice((1, 1, 2, 3))):
        u, lean = a+.07+.11*k, r.uniform(-.03, .03)
        def at(t):
            return w.point(u+lean*t, .05+.17*(1-t), z+.86*t)
        parts.tube(('plastic', r.choice(('#cfd6d8', '#cfd6d8', '#2f3a4f', '#33302e', '#7a3f45')), .1), [at(t) for t in (.07, .1, .45, .68, .74)], [.006, .017, .03, .022, .009], 9)
        parts.tube(('metal', '#a5a8a6'), [at(0), at(.08)], .004, 6)
        x, y, h = at(.98)
        parts.tube(('plastic', r.choice(('#e0e0dc', '#4a3a2e'))), [at(.73), (x, y, h), (x+.02*w.u[0], y+.02*w.u[1], h+.02), (x+.045*w.u[0], y+.045*w.u[1], h+.005), (x+.05*w.u[0], y+.05*w.u[1], h-.03)], .007, 7)


def _cone(parts, w, a, z, style, r):
    """Nobody knows from which building site it came. It keeps a place free."""
    x, y, _ = w.point(a+.2, .22, 0)
    tone = 'plastic', r.choice(('#a8604a', '#a8604a', '#5a708c')), .6
    parts.box(tone, w, (a+.03, a+.37), (.05, .39), (z, z+.03))
    for low, high, skin in ((.03, .22, tone), (.22, .36, ('plastic', '#cfccc2', .6)), (.36, .62, tone)):
        parts.tube(skin, [(x, y, z+low), (x, y, z+high)], [.13-.17*low, .13-.17*high], 18)


# (share of the houses, first and last year they were built, width, depth, height, near the door, how)
THINGS = ((.3, 0, 2011, .72, .3, .5, False, _jerrycans), (.16, 0, 2030, .5, .4, 1.75, False, _ladder), (.28, 0, 2030, .6, .3, 1.4, False, _tools),
          (.2, 0, 2001, .5, .42, 1., False, _blocks_left), (.2, 0, 2030, .56, .48, .7, False, _crates), (.2, 0, 2030, .5, .5, .4, False, _tub),
          (.1, 0, 2001, .8, .2, .4, True, _cat_bottles), (.12, 1995, 2030, 1.1, .36, .8, True, _scooter),
          (.12, 0, 2030, .42, .3, .4, True, _milk_box), (.1, 0, 2030, .7, .7, .85, False, _tyres), (.14, 0, 2030, .54, .3, .4, False, _watering_can),
          (.05, 0, 2001, .47, .5, .9, False, _chair), (.16, 0, 2030, .4, .26, .95, True, _umbrellas), (.04, 0, 2030, .4, .42, .7, False, _cone))


def trifles(parts, place, ground, style, chance_of):
    """``place`` finds a bare stretch of wall with free ground before it, ``chance_of`` gives each
    thing its own luck, so that a new kind changes nothing about the others."""
    for share, first, last, long, out, high, near, draw in THINGS:
        r = chance_of(draw.__name__.strip('_'))
        if first <= style.year < last and r.random() < share:
            spot = place(long, out, high, near, r)
            if spot:
                draw(parts, *spot, ground, style, r)
