# SPDX-License-Identifier: GPL-3.0-or-later
"""The plants of Japanese gardens, streets and gaps, each kind in several shapes.

A plant is stems, leaves and fruits. Its leaves stand in the order of their use: the first part of
them, drawn larger by one over the square root of that part, looks like the whole plant from
further away. So a plant can lose leaves with the distance without a step, and need never vanish.
Lengths in metres for the size 1; colours are as on a screen, from 0 to 1."""
from dataclasses import dataclass, field
import math
import zlib

import numpy as np

CLUSTER = 1.6         # one face stands for a leaf and those right behind it
# Half of a leaf: (share of the half width, place along it from its foot at -1 to its tip at 1).
BLADES = {'oval': ((0, -1), (.7, -.55), (1, 0), (.7, .55), (0, 1)),
          'narrow': ((0, -1), (.9, -.4), (.8, .4), (0, 1)),
          'lobed': ((0, -1), (.5, -.75), (1, -.15), (.45, .05), (.75, .6), (.25, .45), (0, 1)),
          'strap': ((0, -1), (1, -1), (.8, .3), (0, 1)),
          'petal': ((0, -1), (.8, -.3), (.9, .5), (0, .9))}


@dataclass
class Leaves:
    """``across`` is as long as half of a leaf is wide, ``along`` as half of it is long; ``out`` is where the
    plant looks to there, which makes a softer light than each leaf by itself."""
    blade: str
    at: np.ndarray
    along: np.ndarray
    across: np.ndarray
    out: np.ndarray
    color: np.ndarray


@dataclass
class Plant:
    width: float                                       # across its crown
    height: float
    stems: list = field(default_factory=list)          # (colour, points, radii, sides)
    leaves: list = field(default_factory=list)         # of Leaves
    fruits: list = field(default_factory=list)         # (colour, x, y, z, radius)


def _rgb(color):
    return np.array([int(color[i:i+2], 16)/255 for i in (1, 3, 5)])


class _Growth:
    def __init__(self, name):
        self.r = np.random.Generator(np.random.PCG64(zlib.crc32(name.encode())))
        self.plant, self.parts = Plant(0., 0.), {}

    def of(self, low, high, *shape):
        return self.r.random(shape)*(high-low)+low if shape else float(self.r.random()*(high-low)+low)

    def stem(self, color, points, radii, sides=6):
        self.plant.stems.append((color, [tuple(map(float, p)) for p in points], [float(q) for q in radii], sides))

    def around(self, count):
        """Directions that point everywhere."""
        up, turn = self.of(-1, 1, count), self.of(0, 2*math.pi, count)
        flat = np.sqrt(1-up*up)
        return np.stack((flat*np.cos(turn), flat*np.sin(turn), up), 1)

    def leaves(self, blade, at, along, out, long, wide, colors, shade=1., cluster=CLUSTER, young=.5):
        """``colors`` are (colour, share) or (colour, share, 'young'); every leaf takes one and differs a little
        from it. ``young`` tells how far a leaf is from the old wood, from 0 to 1: shoots come at the tips of
        twigs that get light, several beside each other."""
        n = len(at)
        p = self.of(0, 6.3, 3)
        beside = np.sin(6.1*at[:, 0]+2.3*at[:, 2]+p[0])+np.sin(6.7*at[:, 1]-3.1*at[:, 2]+p[1])+np.sin(7.9*at[:, 2]+2.*at[:, 0]+p[2])
        young = np.clip(np.asarray(young)*(1+.55*beside), 0, 3)*np.ones(n)
        along = along/np.maximum(np.linalg.norm(along, axis=1), 1e-9)[:, None]
        across = np.cross(along, out+.6*self.around(n))
        across /= np.maximum(np.linalg.norm(across, axis=1), 1e-9)[:, None]
        size = cluster*long*self.of(.72, 1.25, n)[:, None]
        share = np.cumsum([s*(2*young if more else np.ones(n)) for _, s, *more in colors], axis=0)
        pick = (share < self.of(0, 1, n)*share[-1]).sum(0)
        tone = np.stack([_rgb(c) for c, *_ in colors])[np.minimum(pick, len(colors)-1)]
        tone = tone*(np.asarray(shade).reshape(-1, 1)*self.of(.86, 1.14, n)[:, None])
        self.parts.setdefault(blade, []).append((at, along*size/2, across*size*wide/2, out, np.clip(tone, 0, 1)))

    def clump(self, middle, radii, count, blade, long, wide, colors, smooth=0., droop=0., shell=.55):
        """Leaves in a lump of twigs, most of them near its surface; ``smooth`` where it is clipped."""
        n, p = self.around(count), self.of(0, 6.3, 3)
        bump = 1+(1-smooth)*.15*np.sin(4*n[:, 0]+p[0])*np.sin(3.3*n[:, 1]+p[1])*np.sin(3.7*n[:, 2]+p[2])*2
        deep = self.of(shell**2, 1, count)**.5
        at = np.asarray(middle)+n*np.asarray(radii)*(deep*bump)[:, None]
        along = self.around(count)+(.7+smooth)*n+(0, 0, -droop)
        # Little light reaches the inside and the lower side.
        near = (deep-shell)/(1-shell)
        self.leaves(blade, at, along, n+(0, 0, .35), long, wide, colors, .52+.33*near+.17*n[:, 2], young=2.2*near**3*np.clip(.45+.7*n[:, 2], 0, 1))
        return at

    def done(self):
        plant = self.plant
        for blade, parts in self.parts.items():
            whole = [np.concatenate(p) for p in zip(*parts)]
            order = self.r.permutation(len(whole[0]))
            plant.leaves.append(Leaves(blade, *(p[order] for p in whole)))
        spread = [l.at for l in plant.leaves]+[np.array(p) for _, p, _, _ in plant.stems]
        spread = np.concatenate(spread)
        plant.width = 2*float(np.quantile(np.hypot(spread[:, 0], spread[:, 1]), .96))
        plant.height = float(spread[:, 2].max())
        return plant


# --- how they grow ---------------------------------------------------------------------------

def _dome(g, wide, high, count, blade, long, slim, colors, lumps=1, smooth=.8, flowers=None):
    """Clipped or naturally round, down to the ground."""
    for k in range(lumps):
        off = (0., 0.) if lumps == 1 else (g.of(-.28, .28)*wide, g.of(-.28, .28)*wide)
        part = 1. if lumps == 1 else g.of(.55, .75)
        tall = high*(1. if lumps == 1 else g.of(.7, 1.))
        g.clump((*off, tall*.48), (wide/2*part, wide/2*part, tall*.52), count//lumps, blade, long, slim, colors, smooth)
    if flowers:
        g.clump((0, 0, high*.5), (wide*.51, wide*.51, high*.54), flowers[1], 'petal', flowers[2], .9, [(flowers[0], 1.)], smooth, shell=.93)
    for _ in range(4):
        a = g.of(0, 6.3)
        g.stem('#6a5c4c', [(0, 0, 0), (.2*wide*math.cos(a), .2*wide*math.sin(a), high*.5)], [.012, .006], 5)


def _tree(g, trunk, high, crown, clear, count, blade, long, slim, colors, stems=1, bark='#75695a', branches=9, layered=False, fruit=None, droop=0.):
    """Trunks that fork, with a lump of leaves at the end of every branch: ``crown`` is how wide
    it grows and ``clear`` how high the lowest branch stands."""
    ends = []
    for s in range(stems):
        lean = g.of(0, 6.3)
        out = (.05 if stems == 1 else .2)*high*g.of(.6, 1.)
        line = [(out*t*t*math.cos(lean)+g.of(-.02, .02)*high*t, out*t*t*math.sin(lean)+g.of(-.02, .02)*high*t, .86*high*t) for t in (0, .25, .5, .75, 1)]
        size = trunk/math.sqrt(stems)
        g.stem(bark, line, [size, size*.8, size*.62, size*.4, size*.16], 8)
        count_here = max(3, round(branches/stems))
        for k in range(count_here):
            t = clear/high+(1-clear/high)*(k+g.of(.1, .9))/count_here
            i = min(int(t*4), 3)
            f = t*4-i
            foot = [line[i][j]+(line[i+1][j]-line[i][j])*f for j in range(3)]
            a = lean+2.4*k+g.of(-.4, .4)
            reach = crown/2*(1-.75*abs(t-.55))*g.of(.62, .95)*(.75 if stems > 1 else 1.)
            rise = high*(.02 if layered else .1)*g.of(.5, 1.4)
            tip = foot[0]+reach*math.cos(a), foot[1]+reach*math.sin(a), foot[2]+rise
            half = [(p+q)/2+(0, 0, .25*rise)[j] for j, (p, q) in enumerate(zip(foot, tip))]
            g.stem(bark, [foot, half, tip], [size*.38*(1-.6*t), size*.22*(1-.6*t), .004], 5)
            ends += [tip, tuple(half)]
        ends.append(line[-1])
    each = max(1, count//len(ends))
    for p in ends:
        q = crown*g.of(.19, .29)
        found = g.clump((p[0], p[1], p[2]+.02*high), (q, q, q*(.34 if layered else .85)), each, blade, long, slim, colors, .15, droop)
        if fruit:
            for x, y, z in found[:max(1, round(fruit[1]/len(ends)))]:
                g.plant.fruits.append((fruit[0], float(x), float(y), float(z), fruit[2]*g.of(.85, 1.1)))


def _pads(g, trunk, high, crown, pads, count, blade, long, slim, colors, bark='#6f6254'):
    """A tree a gardener has trained for decades: a bent trunk with flat cushions of needles."""
    a, bends = g.of(0, 6.3), []
    for k in range(6):
        t = k/5
        side = .13*crown*math.sin(2.7*t*math.pi+a)
        bends.append((side*math.cos(a)+.1*crown*t, side*math.sin(a), .94*high*t))
    g.stem(bark, bends, [trunk*(1-.75*k/5) for k in range(6)], 9)
    for k in range(pads):
        t = .3+.7*k/(pads-1)
        i = min(int(t*5), 4)
        foot = [bends[i][j]+(bends[i+1][j]-bends[i][j])*(t*5-i) for j in range(3)]
        turn, reach = a+2.3*k, crown/2*(1.05-t)*g.of(.75, 1.)
        tip = foot[0]+reach*math.cos(turn), foot[1]+reach*math.sin(turn), foot[2]+.02*high
        g.stem(bark, [foot, ((foot[0]+tip[0])/2, (foot[1]+tip[1])/2, foot[2]-.02*high), tip], [trunk*.4*(1.2-t), trunk*.3*(1.2-t), trunk*.14], 6)
        wide = crown*(.27-.1*t)*g.of(.85, 1.15)
        up = g.around(count//pads)
        up[:, 2] = np.abs(up[:, 2])
        at = np.array((tip[0], tip[1], tip[2]))+up*(wide, wide, wide*.42)*g.of(.6, 1., count//pads, 1)**.5
        g.leaves(blade, at, up*(.6, .6, .5)+(0, 0, .75)+.45*g.around(len(up)), up+(0, 0, .5), long, slim, colors, .6+.45*up[:, 2], young=up[:, 2]**2)


def _column(g, wide, high, count, blade, long, slim, colors, pointed=1.6):
    """Cypress and its kind: dense from the ground to the tip."""
    t = 1-np.sqrt(g.of(0, 1, count))*.985
    turn, tier = g.of(0, 2*math.pi, count), g.of(0, 6.3)
    half = wide/2*(1-t**pointed)*(.9+.16*np.sin(5*turn+tier+9*t))*g.of(.5, 1., count)**.5
    n = np.stack((np.cos(turn), np.sin(turn), np.full(count, .35)), 1)
    at = np.stack((half*n[:, 0], half*n[:, 1], high*(.03+.97*t)), 1)
    inside = half/np.maximum(wide/2*(1-t**pointed), 1e-6)
    g.leaves(blade, at, n*(.55, .55, 0)+(0, 0, .8)+.5*g.around(count), n, long, slim, colors, .5+.45*inside+.1*t, young=inside**3*(.4+.8*t))
    g.stem('#6f6254', [(0, 0, 0), (0, 0, high*.6)], [.045*high/2, .012], 7)


def _canes(g, canes, high, spread, per, blade, long, slim, colors, stem='#7a6a50', bare=.35, heads=None, droop=.4, fruit=None):
    """Many thin stems from one root with leaves in their upper part."""
    bloom = heads and heads[0][int(g.of(0, len(heads[0])))]
    for _ in range(canes):
        a, tall, out = g.of(0, 6.3), high*g.of(.65, 1.), spread/2*g.of(.25, 1.)
        line = [(out*t**1.5*math.cos(a), out*t**1.5*math.sin(a), tall*(t-.08*t*t)) for t in (0, .35, .7, 1)]
        g.stem(stem, line, [.008, .007, .005, .003], 5)
        t = bare+(1-bare)*g.of(0, 1, per)**.8
        turn = g.of(0, 2*math.pi, per)
        off = np.stack((np.cos(turn), np.sin(turn), np.zeros(per)), 1)
        at = np.stack((out*t**1.5*math.cos(a), out*t**1.5*math.sin(a), tall*(t-.08*t*t)), 1)+off*long*.6*(1+(1-t)[:, None])
        g.leaves(blade, at, off+(0, 0, .25-droop), off*.6+(0, 0, .8), long, slim, colors, .62+.4*t, 1., 1.6*t**4)
        tip = np.array(line[-1])
        if heads and g.of(0, 1) < heads[3]:
            g.clump(tip+(0, 0, .02), (heads[2],)*2+(heads[2]*.7,), heads[1], 'petal', heads[2]*.42, .95, [(bloom, 1.)], .9, shell=.8)
        if fruit and g.of(0, 1) < .5:
            for _ in range(fruit[1]):
                g.plant.fruits.append((fruit[0], *(float(x) for x in tip+(g.of(-.05, .05), g.of(-.05, .05), g.of(-fruit[3], .1))), fruit[2]))


def _tuft(g, count, high, spread, wide, colors, stiff=.5, blade='strap', foot=.05):
    """Long leaves from one root that bend outwards; each is drawn in two parts."""
    turn, lean, tall = g.of(0, 2*math.pi, count), g.of(.05, 1., count)**.7, high*g.of(.6, 1., count)
    out = np.stack((np.cos(turn), np.sin(turn), np.zeros(count)), 1)
    root = out*g.of(0, foot, count, 1)+(0, 0, .01)
    reach = spread/2*lean
    knee = root+out*(reach*.4)[:, None]+np.array((0, 0, 1.))*(tall*(1-.28*lean))[:, None]*.62
    tip = root+out*reach[:, None]+np.array((0, 0, 1.))*(tall*(1-(1-stiff)*lean))[:, None]
    for p, q, w, shade in ((root, knee, 1., .7), (knee, tip, .8, 1.)):
        along, size = q-p, np.linalg.norm(q-p, axis=1)
        across = np.cross(along, out)
        across /= np.maximum(np.linalg.norm(across, axis=1), 1e-9)[:, None]
        tone = np.stack([_rgb(c) for c, *_ in colors])[np.arange(count) % len(colors)]*(shade*(.8+.35*(np.arange(count)*.618 % 1)))[:, None]
        # Both parts of a leaf share its colour and stand in the same order.
        g.parts.setdefault(blade if p is knee else 'strap', []).append((((p+q)/2), along/2*1.04, across*w*wide/2, out*.4+(0, 0, 1.), np.clip(tone, 0, 1)))


def _palm(g, high, fronds, long, colors):
    """A bare trunk with a head of fans."""
    g.stem('#7b6d58', [(0, 0, 0), (.02, .01, high*.5), (.0, .03, high)], [.09, .085, .075], 9)
    for k in range(fronds):
        a, up = 2.4*k, .95-1.7*k/fronds
        d = np.array((math.cos(a)*math.cos(up), math.sin(a)*math.cos(up), math.sin(up)))
        end = np.array((0, .03, high))+d*long*.75
        g.stem('#7d8458', [(0, .03, high), tuple(end)], [.008, .005], 4)
        side = np.cross(d, (0, 0, 1.))
        side /= np.linalg.norm(side)
        fan = np.linspace(-1.35, 1.35, 22)
        along = np.cos(fan)[:, None]*d+np.sin(fan)[:, None]*side+(0, 0, -.28)
        size = long*.55
        g.leaves('strap', end+along*size*.5, along, np.tile(d*.3+(0, 0, 1.), (22, 1)), size, .07, colors, .85 if up > -.3 else .62, 1.)


def _culms(g, count, high, spread, colors):
    for _ in range(count):
        x, y, a = g.of(-spread/2, spread/2), g.of(-.2, .2)*spread, g.of(0, 6.3)
        tall, bow = high*g.of(.7, 1.), g.of(.05, .3)*high*.5
        line = [(x+bow*t**2.5*math.cos(a), y+bow*t**2.5*math.sin(a), tall*(t-.05*t**3)) for t in (0, .25, .5, .75, 1)]
        g.stem('#93a06a', line, [.011, .01, .008, .005, .002], 6)
        for t in (.35, .45, .55, .65, .75, .85, .95):
            i = min(int(t*4), 3)
            p = [line[i][j]+(line[i+1][j]-line[i][j])*(t*4-i) for j in range(3)]
            g.clump((p[0]+g.of(-.12, .12), p[1]+g.of(-.12, .12), p[2]), (.2, .2, .13), 46, 'narrow', .12, .13, colors, 0., .7, .2)


def _climber(g, wide, high, count, blade, long, colors):
    """A mat on a wall: it lies in the plane of x and z, and its back is at y = 0."""
    x = g.of(-.5, .5, count*2)
    t = g.of(0, 1, count*2)
    p = g.of(0, 6.3, 4)
    edge = .72+.16*np.sin(5*x+p[0])+.12*np.sin(13*x+p[1])
    fringe = .5*(.8+.2*np.sin(7*t+p[2]))
    keep = (t < edge) & (np.abs(x) < fringe*(1-.35*t))
    x, t = x[keep][:count], t[keep][:count]
    n = len(x)
    at = np.stack((x*wide, -g.of(.01, .075, n)*(1.2-.6*t), t*high), 1)
    g.leaves(blade, at, np.stack((g.of(-.6, .6, n), np.full(n, -.25), g.of(-1., .1, n)), 1), np.tile((0., -1., .35), (n, 1)), long, .85, colors, .72+.25*g.of(0, 1, n))
    for k in range(3):
        a = g.of(-.35, .35)
        g.stem('#74685a', [(a*wide, -.01, 0), (a*wide+g.of(-.1, .1), -.012, high*.3), (a*wide+g.of(-.2, .2), -.012, high*.6)], [.008, .006, .003], 5)


def _pot(g, shape):
    """The pot below what grows in it; returns its upper edge and how wide it is there."""
    clay, foot, rim, high = {'clay': ('#a0694c', .085, .125, .21), 'white': ('#cfcbc0', .1, .14, .24), 'dark': ('#55534f', .13, .16, .3), 'glazed': ('#5f7078', .11, .15, .2),
                             'plastic': ('#7d5f4c', .09, .13, .2)}[shape]
    g.plant.stems.append((clay, [(0., 0., 0.), (0., 0., high*.86), (0., 0., high*.87), (0., 0., high), (0., 0., high+.0005), (0., 0., high-.03)],
                          [foot, rim, rim*1.08, rim*1.08, rim*.93, rim*.9], 20))
    return high, rim


def _rosette(g, wide, high, count, colors, slim=.17, rise=1.25, blade='strap'):
    """Thick leaves like swords around a middle."""
    k = np.arange(count)
    turn, up = 2.39996*k+g.of(-.16, .16, count), .12+rise*k/count+g.of(-.09, .09, count)
    along = np.stack((np.cos(turn)*np.cos(up), np.sin(turn)*np.cos(up), np.sin(up)), 1)
    size = np.minimum(wide/2/np.maximum(np.cos(up), .3), high*1.1)*g.of(.82, 1.06, count)
    out = np.stack((np.cos(turn)*.3, np.sin(turn)*.3, np.ones(count)), 1)
    at = along*(size*.52)[:, None]+(0, 0, .03)
    tone = np.stack([_rgb(c) for c, *_ in colors])[k % len(colors)]*(.72+.35*k/count)[:, None]
    across = np.cross(along, (0, 0, 1.))
    across /= np.linalg.norm(across, axis=1)[:, None]
    g.parts.setdefault(blade, []).append((at, along*(size/2)[:, None], across*(size*slim/2)[:, None], out, np.clip(tone, 0, 1)))


# --- what grows ------------------------------------------------------------------------------
# Leaves of gardens here are rather pale and dull: dust, strong light and evergreens in their
# second year. Only camellias, citrus and yews are dark.

AZALEA = [('#7f8a5c', 4), ('#6f7a4e', 3), ('#8f9668', 3, 'young'), ('#a08a62', .4)]
BOX = [('#8a9660', 3), ('#7a8652', 4), ('#a2ab70', 2.5, 'young')]
CAMELLIA = [('#4f5f42', 5), ('#5f6f4c', 3), ('#748058', 1.5, 'young')]
# Only its shoots are red, for some weeks; then they turn to a dark green over brown.
PHOTINIA = [('#66744a', 5), ('#5a6a45', 4), ('#7d8156', 2), ('#a5614c', 6, 'young'), ('#a8785a', 3, 'young')]
CLIPPED = [('#66744a', 5), ('#5a6a45', 4), ('#7d8156', 2), ('#8f9660', 2, 'young'), ('#9c6a52', .7, 'young')]
OSMANTHUS = [('#6d7a50', 5), ('#5f6d48', 3), ('#93995f', 2, 'young')]
PRIVET = [('#93a468', 4), ('#839658', 3), ('#abb67c', 3, 'young')]
SILVER = [('#a3ac8a', 3), ('#bcc0a2', 3), ('#8c9874', 2), ('#cfcfb8', 1.5, 'young')]
PURPLE = [('#6b5450', 4), ('#5d5048', 3), ('#707054', 3), ('#7f5558', 1.5, 'young')]
YEW = [('#5c6c46', 5), ('#6a7a4e', 3), ('#93a068', 3, 'young')]
CORAL = [('#6a7a50', 5), ('#7a885c', 3), ('#939c68', 2, 'young')]
ABELIA = [('#7f8c58', 5), ('#6f7c4c', 3), ('#a07a58', 1.5, 'young')]
MAPLE = [('#93a064', 5), ('#a3ac70', 3), ('#b0a066', 1)]
OLIVE = [('#8b9678', 5), ('#a0a88e', 3), ('#76826a', 2)]
PINE = [('#6f7f58', 5), ('#7f8c62', 3), ('#5f6e4c', 2), ('#a08a5c', .5)]
NANDINA = [('#84905c', 5), ('#96a068', 2), ('#a8674e', 1.4, 'young'), ('#b8885c', .8, 'young')]
LARGE = [('#6f8052', 4), ('#7f8f5c', 3), ('#93a068', 1.5, 'young')]
HYDRANGEA = [('#8a9c68', 5), ('#9aa874', 3), ('#a89a66', .6)]
BAMBOO = [('#9aa66e', 5), ('#aab27c', 3), ('#b8ae78', 1.2)]
CYPRESS = [('#6f7d5c', 5), ('#7d8a68', 3), ('#8a8560', .8)]
GOLDEN = [('#8a8a54', 4), ('#a8a25c', 4), ('#b8b070', 5, 'young')]
ASH = [('#93a66c', 4), ('#7f9258', 4), ('#a3b47c', 3, 'young')]
OAK = [('#6f7f52', 5), ('#5f6f46', 3), ('#7f8d5c', 3, 'young')]
CITRUS = [('#566a40', 5), ('#66784a', 3), ('#7c8a54', 1.5, 'young')]
IVY = [('#66784e', 5), ('#7a8a5c', 3), ('#54653f', 2), ('#a3a67c', .7)]
GRASS = [('#8d9862', 1), ('#a0a670', 1), ('#7a8652', 1), ('#b0a878', 1)]
LILYTURF = [('#5f7048', 1), ('#6f7f54', 1), ('#54633f', 1)]
AGAVE = [('#93a38c', 1), ('#a3b09a', 1), ('#84957e', 1)]
WILD = [('#7f8f56', 4), ('#93a066', 3), ('#a89a62', 1)]
HERB = [('#93a07c', 4), ('#a3ae8c', 3)]


def _potted(shape, grow):
    def made(g):
        high, rim = _pot(g, shape)
        stems, first = len(g.plant.stems), {k: len(v) for k, v in g.parts.items()}
        grow(g)
        # What was drawn at the ground stands in the pot.
        g.plant.stems[stems:] = [(c, [(x, y, z+high-.03) for x, y, z in p], q, s) for c, p, q, s in g.plant.stems[stems:]]
        g.plant.fruits = [(c, x, y, z+high-.03, q) for c, x, y, z, q in g.plant.fruits]
        for blade, parts in g.parts.items():
            parts[first.get(blade, 0):] = [(at+(0, 0, high-.03), *rest) for at, *rest in parts[first.get(blade, 0):]]
    return made


KINDS = {
    # Low and round.
    'azalea': lambda g: _dome(g, .95, .62, 5200, 'oval', .032, .42, AZALEA, flowers=('#c06a8a', 110, .03) if g.of(0, 1) < .34 else None),
    'boxwood': lambda g: _dome(g, .62, .6, 4600, 'oval', .021, .6, BOX, smooth=.95),
    'enkianthus': lambda g: _dome(g, .8, .85, 4200, 'oval', .03, .5, [('#94a066', 5), ('#a8ae74', 3), ('#b08a5c', .8)], lumps=5, smooth=.4),
    'hydrangea': lambda g: _canes(g, 15, .95, 1.15, 26, 'oval', .1, .62, HYDRANGEA, bare=.25, droop=.35,
                                  heads=(('#8f9cc0', '#a5a8c4', '#b59cba'), 90, .085, .45)),
    'nandina': lambda g: _canes(g, 13, 1.35, .75, 85, 'narrow', .062, .33, NANDINA, bare=.42, droop=.2, fruit=('#a8402f', 9, .0045, .02)),
    'fatsia': lambda g: _canes(g, 7, 1.25, 1.15, 15, 'lobed', .19, .95, LARGE, bare=.4, droop=.3),
    'aucuba': lambda g: _canes(g, 15, 1.2, 1., 34, 'oval', .1, .4, [('#7a8c56', 5), ('#a8ae70', 1.5), ('#647648', 2)], bare=.25, droop=.35),
    'abelia': lambda g: (_dome(g, .95, .85, 3600, 'oval', .034, .5, ABELIA, lumps=6, smooth=.1),
                         _canes(g, 12, 1.05, 1.05, 60, 'oval', .032, .5, ABELIA, bare=.4, droop=.1, heads=(('#d8d2cc',), 26, .035, .7), stem='#8a6450')),
    'silver privet': lambda g: _dome(g, .85, 1.05, 3600, 'oval', .032, .5, SILVER, lumps=5, smooth=.25),
    'spiraea': lambda g: _canes(g, 64, 1.1, 1.5, 100, 'narrow', .058, .24, [('#93a066', 5), ('#84925a', 3), ('#aab47a', 1.5, 'young')], bare=.05, droop=.5),
    'rosemary': lambda g: _dome(g, .6, .66, 4600, 'narrow', .036, .14, [('#7c8a74', 4), ('#8c9984', 3), ('#a0ab96', 1.5, 'young')], lumps=6, smooth=.0),
    'loropetalum': lambda g: _dome(g, .95, 1.25, 4000, 'oval', .036, .55, PURPLE, lumps=6, smooth=.2),
    'rose': lambda g: _canes(g, 9, 1.05, .8, 70, 'oval', .045, .6, [('#7a8a5c', 5), ('#93a06c', 2), ('#94604c', 1)], bare=.2, droop=.1, heads=(('#c9808c', '#d9b0a8'), 34, .04, .7)),
    'lavender': lambda g: (_tuft(g, 220, .42, .55, .006, HERB, .75), _tuft(g, 46, .55, .55, .011, [('#8f86a8', 1), ('#a098b4', 1)], .85)),
    'fern': lambda g: _tuft(g, 60, .45, .8, .05, [('#8a9c5c', 1), ('#7a8c52', 1), ('#9aa86c', 1)], .2, 'narrow'),
    # Upright shrubs and small trees.
    'camellia': lambda g: _tree(g, .045, 2.3, 1.35, .35, 5600, 'oval', .07, .5, CAMELLIA, branches=16, fruit=('#b04a55', 14, .028)),
    'osmanthus': lambda g: _dome(g, 1.5, 2.2, 8200, 'oval', .07, .38, OSMANTHUS, lumps=6, smooth=.55),
    'photinia': lambda g: _tree(g, .03, 2., 1.05, .2, 5200, 'oval', .06, .42, PHOTINIA if g.of(0, 1) < .5 else CLIPPED, stems=3, branches=15),
    'dogwood': lambda g: _tree(g, .045, 3.1, 1.9, 1.1, 3900, 'oval', .1, .6, [('#8f9c64', 5), ('#7f8d58', 3), ('#a3a870', 1.5, 'young')], branches=15, layered=True, bark='#857c70',
                               fruit=('#a8402f', 22, .008)),
    'crape myrtle': lambda g: _tree(g, .06, 3.2, 2.1, 1.2, 5200, 'oval', .05, .55, [('#8a9a5e', 5), ('#7c8c54', 3), ('#c98aa0', 3.2, 'young')], stems=2, branches=18, bark='#b3a28c'),
    'loquat': lambda g: _tree(g, .07, 3.3, 2.3, .9, 2300, 'narrow', .19, .3, [('#66784c', 5), ('#768656', 3), ('#a0a47c', 2, 'young')], branches=13, bark='#857a6a', fruit=('#d0923c', 34, .019)),
    'olive': lambda g: _tree(g, .03, 2.4, 1.35, .7, 6800, 'narrow', .05, .26, OLIVE, branches=14, bark='#8f8a7c'),
    'maple': lambda g: _tree(g, .05, 2.9, 2.4, .9, 7600, 'lobed', .055, .95, MAPLE, stems=2, branches=14, layered=True, bark='#8a8170'),
    'citrus': lambda g: _tree(g, .05, 2.4, 1.7, .6, 4600, 'oval', .075, .45, CITRUS, branches=12, fruit=('#cf8a34', 26, .034)),
    'persimmon': lambda g: _tree(g, .075, 3.7, 2.8, 1.2, 4300, 'oval', .11, .58, [('#849258', 4), ('#97a066', 2), ('#b0804e', 1.4)], branches=13, fruit=('#c8703a', 30, .036)),
    'plum': lambda g: _tree(g, .065, 2.9, 2.3, .8, 6400, 'oval', .06, .5, [('#8a9864', 5), ('#9ca670', 2)], branches=17, bark='#5f564c'),
    'pine': lambda g: _pads(g, .085, 2.7, 1.9, 8, 13000, 'narrow', .085, .06, PINE),
    'podocarp': lambda g: _pads(g, .07, 2.5, 1.4, 9, 7600, 'narrow', .075, .11, [('#6a7a4e', 5), ('#7f8c5c', 3), ('#93a068', 1)]),
    'ash': lambda g: _tree(g, .035, 3.3, 1.5, 1.1, 7000, 'oval', .05, .48, ASH, stems=4, branches=22, bark='#9a917f'),
    'holly': lambda g: _tree(g, .04, 2.8, 1.25, .8, 6400, 'oval', .055, .5, [('#7a8a58', 5), ('#8c9a66', 3)], stems=3, branches=18, bark='#97907f', fruit=('#a8402f', 30, .007)),
    'oak': lambda g: _tree(g, .13, 5.2, 3.7, 1.7, 15000, 'oval', .1, .42, OAK, branches=24),
    'bamboo': lambda g: _culms(g, 9, 3., .8, BAMBOO),
    'palm': lambda g: _palm(g, 2.3, 17, .75, [('#7d8a5c', 4), ('#8f9a68', 3), ('#a89a6c', 1)]),
    # Conifers.
    'cypress': lambda g: _column(g, .85, 2.7, 8600, 'narrow', .055, .3, CYPRESS),
    'golden cypress': lambda g: _column(g, .95, 2.6, 8600, 'narrow', .055, .3, GOLDEN),
    'juniper': lambda g: _column(g, .6, 2.6, 6800, 'narrow', .05, .28, [('#73856c', 5), ('#859678', 3)], 2.6),
    # Hedges, for a stretch of .36 m along x.
    'hedge': lambda g: _hedge(g, 'oval', .034, .5, BOX, 5200),
    'red hedge': lambda g: _hedge(g, 'oval', .06, .42, PHOTINIA, 2300),
    'photinia hedge': lambda g: _hedge(g, 'oval', .06, .42, CLIPPED, 2300),
    'privet hedge': lambda g: _hedge(g, 'oval', .032, .5, PRIVET, 4600),
    'podocarp hedge': lambda g: _hedge(g, 'narrow', .075, .12, YEW, 5200),
    'coral hedge': lambda g: _hedge(g, 'oval', .12, .46, CORAL, 900),
    'camellia hedge': lambda g: _hedge(g, 'oval', .058, .48, [('#5f7048', 5), ('#6f7f54', 3), ('#84905e', 1)], 2400),
    'cypress hedge': lambda g: _hedge(g, 'narrow', .05, .32, CYPRESS, 3800),
    # Low things between and before the others.
    'lilyturf': lambda g: _tuft(g, 150, .24, .42, .007, LILYTURF, .45),
    'agave': lambda g: _rosette(g, .85, .55, 34, AGAVE),
    'yucca': lambda g: (g.stem('#8a7d68', [(0, 0, 0), (.01, 0, .35)], [.05, .05], 8), _rosette(g, .95, .95, 60, [('#84946c', 1), ('#93a278', 1)], .07)),
    'ivy': lambda g: _climber(g, 1.3, 1.25, 1500, 'lobed', .06, IVY),
    # What nobody planted.
    'weed': lambda g: _tuft(g, 40, .15, .2, .006, [('#93a066', 1), ('#a8ac78', 1), ('#84905c', 1)], .5, foot=.03),
    'dandelion': lambda g: _rosette(g, .2, .12, 17, [('#7f8c58', 1), ('#929c68', 1)], .3, .55, 'lobed'),
    'plantain': lambda g: (_rosette(g, .24, .14, 11, [('#84925c', 1), ('#93a068', 1)], .5, .7, 'oval'), _tuft(g, 5, .2, .12, .004, [('#a09a70', 1)], .9, foot=.02)),
    'horseweed': lambda g: _canes(g, 3, 1.05, .22, 90, 'narrow', .075, .12, WILD, bare=.12, droop=.25, stem='#93a06c'),
    'goldenrod': lambda g: _canes(g, 6, 1.6, .5, 110, 'narrow', .1, .13, WILD, bare=.15, droop=.3, stem='#94986a'),
    'miscanthus': lambda g: _tuft(g, 190, 1.35, 1.6, .012, GRASS, .3, foot=.12),
    'bindweed': lambda g: _dome(g, .9, .28, 1000, 'oval', .06, .85, WILD, lumps=6, smooth=.0),
    # In pots.
    # Vegetables.
    'cabbage': lambda g: (_rosette(g, .5, .26, 15, [('#8fa286', 1), ('#9db08f', 1), ('#829678', 1)], .78, .75, 'oval'), _dome(g, .2, .19, 26, 'oval', .15, .9, [('#a9b894', 1), ('#b6c2a0', 1)])),
    'leek': lambda g: _tuft(g, 15, .55, .2, .016, [('#7f967c', 1), ('#8fa388', 1), ('#a3ad8c', .5)], .85, foot=.025),
    'taro': lambda g: _canes(g, 9, .95, .75, 1, 'oval', .36, .72, [('#869a66', 3), ('#94a672', 2), ('#a8a674', .5)], stem='#94a078', bare=.9, droop=.55),
    'tomato': lambda g: _canes(g, 5, 1.5, .42, 44, 'lobed', .1, .7, [('#84965f', 4), ('#93a26c', 2), ('#a8a070', .7)], stem='#8a9868', bare=.12, droop=.5, fruit=('#a8492f', 5, .024, .8)),
    'potted pansy': _potted('plastic', lambda g: _dome(g, .27, .17, 420, 'oval', .032, .5, HYDRANGEA, flowers=(('#c9a23c', '#8a78a8', '#b8687c')[int(g.of(0, 3))], 42, .042))),
    'potted geranium': _potted('clay', lambda g: _dome(g, .32, .27, 420, 'oval', .05, .85, HYDRANGEA, flowers=('#c0604f', 60, .03))),
    'potted shrub': _potted('white', lambda g: _dome(g, .36, .42, 1300, 'oval', .032, .5, AZALEA, lumps=3, smooth=.3)),
    'potted olive': _potted('dark', lambda g: _tree(g, .012, 1.15, .6, .4, 900, 'narrow', .042, .24, OLIVE, branches=9, bark='#8f8a7c')),
    'potted aloe': _potted('glazed', lambda g: _rosette(g, .42, .36, 26, [('#7f9a76', 1), ('#94a884', 1)], .13)),
    'potted grass': _potted('white', lambda g: _tuft(g, 90, .3, .4, .008, LILYTURF+[('#a3a878', 1)], .4)),
    'empty pot': _potted('clay', lambda g: _tuft(g, 7, .08, .12, .004, GRASS, .6)),
}


def _hedge(g, blade, long, slim, colors, count):
    """A piece of a clipped hedge 1.45 m high, which joins the next one."""
    x, side, t = g.of(-.24, .24, count), g.of(0, 1, count), g.of(0, 1, count)
    top = side > .8
    y = np.where(top, g.of(-.24, .24, count), np.where(side > .4, .25, -.25)*(1-.1*t)*g.of(.72, 1.03, count))
    z = np.where(top, 1.45*g.of(.95, 1.02, count), .06+1.37*t)
    n = np.stack((np.zeros(count), np.where(top, 0., np.sign(y)), np.where(top, 1., .25)), 1)
    g.leaves(blade, np.stack((x, y, z), 1), n*.8+(0, 0, .3)+.8*g.around(count), n, long, slim, colors, np.where(top, 1.02, .66+.28*t),
             young=np.where(top, 1., .75*t**3)*np.where(np.abs(y) > .2, 1., .8))
    for k in range(2):
        a = g.of(-.12, .12)
        g.stem('#6a5c4c', [(a, 0, 0), (a+.05, .02, .8)], [.014, .008], 5)


_grown = {}


def plant(name):
    """A kind and the number of its shape, as in 'azalea 1'."""
    if name not in _grown:
        kind, _, shape = name.rpartition(' ')
        if kind not in KINDS or not shape.isdigit():
            raise KeyError(f'no plant is called {name!r}')
        g = _Growth(name)
        KINDS[kind](g)
        _grown[name] = g.done()
    return _grown[name]


def outline(leaves, share=1.):
    """The leaves as faces: corners (count, 2*half, 3) of each side of a leaf, folded a little
    along its middle, for the first ``share`` of them."""
    count = max(1, round(share*len(leaves.at)))
    grow = 1/math.sqrt(count/len(leaves.at))
    at, along, across = (a[:count] for a in (leaves.at, leaves.along, leaves.across))
    up = np.cross(across, along)
    up *= .3*np.linalg.norm(across, axis=1)[:, None]/np.maximum(np.linalg.norm(up, axis=1), 1e-12)[:, None]
    sides = []
    for way in (1, -1):
        half = [at+grow*(way*s*across+t*along+s*up) for s, t in BLADES[leaves.blade]]
        sides.append(np.stack(half[::way], 1))
    return sides
