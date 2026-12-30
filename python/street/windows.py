# SPDX-License-Identifier: GPL-3.0-or-later
"""Aluminium windows and doors as they are built: frame, sashes, screen, curtain."""
from dataclasses import dataclass
import math

from .styles import SILVER

OUT, IN = .028, -.07      # the frame stands a little in front of the wall


@dataclass
class Window:
    wall: object
    u: float
    z: float
    width: float
    height: float
    kind: str             # 'slide', 'casement', 'fixed', 'bay' or 'door'
    glass: str = 'clear'
    shutter: str = ''
    grille: str = ''
    case: int = 0         # the side, 1 or -1, where sliding shutters disappear

    def stretch(self, side):
        """From where to where it takes up the wall with the case of its shutters on that side."""
        a, b, case = self.u-self.width/2, self.u+self.width/2, self.width/2+.06
        return (a, b+case) if side > 0 else (a-case, b) if side < 0 else (a, b)

    @property
    def reach(self):
        """Half of the wall it takes up; sliding shutters may stand on either side."""
        return self.width/2+(self.width/2+.06 if self.shutter == 'panel' else .05 if self.shutter else 0.)


def window(parts, o, style, r):
    if o.kind == 'bay':
        return _bay(parts, o, style, r)
    w, metal = o.wall, ('metal', style.sash, style.worn)
    u0, u1, z0, z1 = o.u-o.width/2, o.u+o.width/2, o.z, o.z+o.height
    _frame(parts, w, metal, u0, u1, z0, z1, (IN, OUT), .032)
    # Sloping sill plate that keeps water off the wall.
    parts.box(metal, w, (u0-.012, u1+.012), (0, OUT+.018), (z0-.022, z0))
    closed = o.shutter == 'roll' and r.random() < .3
    if o.shutter == 'roll':
        parts.box(metal, w, (u0-.05, u1+.05), (0, .14), (z1, z1+.24))
        for u in (u0-.05, u1):
            parts.box(metal, w, (u, u+.05), (0, .07), (z0-.02, z1))
        if closed:
            _slats(parts, w, metal, u0, u1, z0, z1)
            return
    elif o.shutter == 'panel':
        _shutter_case(parts, o, metal, u0, u1, z0, z1, style, r)
        if style.shield and r.random() < .2:
            # Closed: nobody uses the room, or it is too sunny.
            skin, middle = ('tin', style.shield, style.grime), (u0+u1)/2
            _ribbed(parts, w, skin, u0+.01, middle+.01, z0, z1, .034)
            _ribbed(parts, w, skin, middle, u1-.01, z0, z1, .05)
            return
    _sashes(parts, o, metal, u0+.03, u1-.03, z0+.03, z1-.03, r)
    _room(parts, o, u0, u1, z0, z1, r)
    if o.grille == 'guard':
        _guard(parts, w, ('tin', style.guard, style.grime), u0, u1, z0)
    elif o.grille:
        _grille(parts, w, metal, u0, u1, z0, z1, o.grille)


def _frame(parts, w, metal, u0, u1, z0, z1, n, size):
    for u in ((u0, u0+size), (u1-size, u1)):
        parts.box(metal, w, u, n, (z0, z1))
    for z in ((z0, z0+size), (z1-size, z1)):
        parts.box(metal, w, (u0+size, u1-size), n, z)


def _sash(parts, w, metal, glass, u0, u1, z0, z1, n, bars=()):
    _frame(parts, w, metal, u0, u1, z0, z1, (n-.012, n+.012), .034)
    for z in bars:
        parts.box(metal, w, (u0, u1), (n-.012, n+.012), (z-.015, z+.015))
    parts.face(('glass', glass), *(w.point(u, n, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))))


def _sashes(parts, o, metal, u0, u1, z0, z1, r):
    w = o.wall
    if o.kind == 'slide':
        middle = (u0+u1)/2
        gap = r.choice((0, 0, 0, 0, .12)) if o.height < 1.5 else 0
        _sash(parts, w, metal, o.glass, u0, middle+.02, z0, z1, -.035)
        _sash(parts, w, metal, o.glass, middle-.02-gap, u1-gap, z0, z1, -.008)
        # The insect screen covers one half, more often the left one from outside.
        a, b = (u0, middle+.01) if r.random() < .7 else (middle-.01, u1)
        _frame(parts, w, metal, a, b, z0, z1, (.008, .02), .02)
        parts.face(('screen', ''), *(w.point(u, .014, z) for u, z in ((a, z0), (b, z0), (b, z1), (a, z1))))
    else:
        _sash(parts, w, metal, o.glass, u0, u1, z0, z1, -.012)


def _slats(parts, w, metal, u0, u1, z0, z1):
    size = .06
    count = round((z1-z0)/size)
    for k in range(count):
        a, b = z0+(z1-z0)*k/count, z0+(z1-z0)*(k+1)/count
        profile = (.018, a), (.034, a+.008), (.034, b-.014), (.018, b)
        for (n, z), (m, y) in zip(profile, profile[1:]):
            parts.face(metal, w.point(u0, n, z), w.point(u1, n, z), w.point(u1, m, y), w.point(u0, m, y))


def _ribbed(parts, w, material, u0, u1, z0, z1, n, step=.044):
    """Steel folded into level ribs, on a case or on the shutters themselves."""
    count = max(1, round((z1-z0)/step))
    for k in range(count):
        a, b = z0+(z1-z0)*k/count, z0+(z1-z0)*(k+1)/count
        profile = (n, a), (n+.012, a+.006), (n+.012, a+.55*(b-a)), (n, b)
        for (p, y), (q, z) in zip(profile, profile[1:]):
            parts.face(material, w.point(u0, p, y), w.point(u1, p, y), w.point(u1, q, z), w.point(u0, q, z))


def _shutter_case(parts, o, metal, u0, u1, z0, z1, style, r):
    """Sliding shutters of older houses in a case beside the window."""
    w, (a, b) = o.wall, o.stretch(o.case)
    a, b = (u1, b) if o.case > 0 else (a, u0)
    size = b-a
    parts.box(metal, w, (a, b), (0, .11), (z0-.03, z1+.05))
    # Folded steel, painted brown, or grey boards that stand upright.
    if style.shield:
        _ribbed(parts, w, ('tin', style.shield, style.grime), a+.02, b-.02, z0-.01, z1+.03, .11)
    for k in range(0 if style.shield else round(size/.09)):
        u = a+size*(k+.5)/round(size/.09)
        parts.box(metal, w, (u-.012, u+.012), (.11, .118), (z0, z1+.02))
    for z in (z0-.045, z1+.005):
        parts.box(metal, w, (min(a, u0), max(b, u1)), (0, .1), (z, z+.045))


def _room(parts, o, u0, u1, z0, z1, r):
    """Curtains and the dark room behind the glass."""
    w = o.wall
    deep = -.1
    if o.glass == 'frosted':
        parts.face(('room', '#77736a'), *(w.point(u, deep-.1, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))))
        return
    big = o.width > 1.
    choice = r.choices(('lace', 'closed', 'half', 'none', 'blind'), (46, 16, 22, 10, 6) if big else (20, 10, 0, 50, 20))[0]
    drape = r.choice(('#b7a78c', '#8f8a80', '#c9bda6', '#7d8a86', '#a08a7c', '#5f6672', '#c4b9a8'))
    if choice in ('lace', 'half'):
        _curtain(parts, w, ('lace', '#e6e4de'), u0, u1, z0+.02, z1, deep-.02, .012, r)
    if choice == 'closed':
        _curtain(parts, w, ('cloth', drape), u0, u1, z0+.02, z1, deep-.05, .022, r)
    if choice == 'half':
        part = (u1-u0)*r.uniform(.12, .28)
        _curtain(parts, w, ('cloth', drape), u0, u0+part, z0+.02, z1, deep-.07, .03, r)
        _curtain(parts, w, ('cloth', drape), u1-part, u1, z0+.02, z1, deep-.07, .03, r)
    if choice == 'blind':
        low = z0+(z1-z0)*r.choice((0., .3, .5))
        parts.face(('cloth', '#cfcabd'), *(w.point(u, deep, z) for u, z in ((u0, low), (u1, low), (u1, z1), (u0, z1))))
    back = deep-1.6
    wall = 'room', '#5d574e'
    for a, b in ((u0-.4, u1+.4),):
        parts.face(wall, *(w.point(u, back, z) for u, z in ((a, z0-.6), (b, z0-.6), (b, z1+.3), (a, z1+.3))))
        parts.face(('room', '#6b5a48'), *(w.point(u, n, z0-.6) for u, n in ((a, back), (b, back), (b, deep), (a, deep))))
        parts.face(('room', '#8a857b'), *(w.point(u, n, z1+.3) for u, n in ((a, back), (b, back), (b, deep), (a, deep))))
        for u in (a, b):
            parts.face(wall, *(w.point(u, n, z) for n, z in ((back, z0-.6), (deep, z0-.6), (deep, z1+.3), (back, z1+.3))))


def _curtain(parts, w, material, u0, u1, z0, z1, n, wave, r):
    count = max(8, int((u1-u0)/.022))
    phase, size = r.uniform(0, 6), r.uniform(.10, .14)
    row = [(u0+(u1-u0)*k/count, n+wave*math.sin(phase+2*math.pi*(u1-u0)*k/count/size)) for k in range(count+1)]
    for (u, a), (v, b) in zip(row, row[1:]):
        parts.face(material, w.point(u, a, z0), w.point(v, b, z0), w.point(v, b*.9+n*.1, z1), w.point(u, a*.9+n*.1, z1))


def _grille(parts, w, metal, u0, u1, z0, z1, kind):
    _frame(parts, w, metal, u0-.03, u1+.03, z0-.03, z1+.03, (.055, .075), .02)
    for u in (u0-.02, u1):
        for z in (z0+.05, z1-.07):
            parts.box(metal, w, (u, u+.02), (0, .06), (z, z+.02))
    if kind == 'bars':
        count = round((u1-u0)/.095)
        for k in range(1, count):
            u = u0+(u1-u0)*k/count
            parts.box(metal, w, (u-.006, u+.006), (.055, .075), (z0-.02, z1+.02))
        return
    # Diagonal lattice.
    step, width, height = .125, u1-u0, z1-z0
    for turn in (1, -1):
        for k in range(int((width+height)/step)+1):
            c = k*step
            a, b = max(0., c-height), min(width, c)
            if b-a < .02:
                continue
            ends = [(u0+x if turn > 0 else u1-x, z0+c-x) for x in (a, b)]
            parts.tube(metal, [w.point(u, .065+.004*turn, z) for u, z in ends], .006, 4, False)


def _guard(parts, w, metal, u0, u1, z0, high=.62, deep=.2):
    """Painted railing before a window of an upper storey, with a shelf for flower pots."""
    a, b, foot = u0-.06, u1+.06, z0-.05
    for z in (foot, foot+high):
        parts.box(metal, w, (a, b), (deep-.022, deep), (z, z+.022))
        for u in (a, b-.022):
            parts.box(metal, w, (u, u+.022), (0, deep), (z, z+.022))
    for n in (.05, .1, .15):
        parts.box(metal, w, (a, b), (n-.006, n+.006), (foot+.004, foot+.014))
    count = round((b-a)/.105)
    for k in range(count+1):
        u = a+.011+(b-a-.022)*k/count
        # The bars bulge outwards at the foot.
        parts.tube(metal, [w.point(u, deep-.011, foot+high), w.point(u, deep-.011, foot+.3), w.point(u, deep+.035, foot+.14), w.point(u, deep-.011, foot+.01)], .0055, 4, False)


def _bay(parts, o, style, r):
    """Bay window: a box on the wall with glass on three sides."""
    w, metal, deep = o.wall, ('metal', style.sash, style.worn), .32
    u0, u1, z0, z1 = o.u-o.width/2, o.u+o.width/2, o.z, o.z+o.height
    parts.box(metal, w, (u0-.03, u1+.03), (0, deep+.03), (z0-.12, z0))
    parts.box(metal, w, (u0-.03, u1+.03), (0, deep+.03), (z1, z1+.14))
    _frame(parts, w, metal, u0, u1, z0, z1, (deep-.05, deep), .04)
    thirds = [u0+.04, u0+o.width*.27, u1-o.width*.27, u1-.04]
    for a, b in zip(thirds, thirds[1:]):
        _sash(parts, w, metal, 'clear', a, b, z0+.03, z1-.03, deep-.025)
    for u in (u0, u1):
        parts.face(('glass', 'clear'), *(w.point(u, n, z) for n, z in ((0, z0), (deep, z0), (deep, z1), (0, z1))[::1 if u == u0 else -1]))
        for n in (0., deep-.04):
            parts.box(metal, w, (u-.02, u+.02), (n, n+.04), (z0, z1))
    _room(parts, o, u0+.03, u1-.03, z0, z1, r)


def door(parts, o, style):
    w, metal = o.wall, ('metal', style.sash, style.worn)
    u0, u1, z0, z1 = o.u-o.width/2, o.u+o.width/2, o.z, o.z+o.height
    _frame(parts, w, metal, u0, u1, z0, z1, (IN, OUT), .04)
    if not style.door:
        # Sliding leaves of frosted glass, one behind the other.
        middle = (u0+u1)/2
        # Upright slats before the glass on the brown ones, cross bars on the plain ones.
        lattice = style.sash != SILVER
        bars = [] if lattice else [z0+(z1-z0)*k for k in (.22, .48, .74)]
        _sash(parts, w, metal, 'frosted', u0+.04, middle+.03, z0+.02, z1-.04, -.045, bars)
        _sash(parts, w, metal, 'frosted', middle-.03, u1-.04, z0+.02, z1-.04, -.015, bars)
        for a, b, n in ((u0+.04, middle+.03, -.045), (middle-.03, u1-.04, -.015)):
            parts.box(metal, w, (a, b), (n-.012, n+.012), (z0+.02, z0+.3))
            count = round((b-a)/.062)
            for k in range(1, count) if lattice else ():
                u = a+(b-a)*k/count
                parts.box(metal, w, (u-.009, u+.009), (n, n+.02), (z0+.3, z1-.06))
            parts.box(('metal', '#3a3836'), w, (b-.045, b-.02) if a == u0+.04 else (a+.02, a+.045), (n, n+.022), (z0+.85, z0+1.05))
        # Shoe cupboard and the light of the hall behind the glass.
        parts.box(('room', '#5b4a3a'), w, (u0+.06, u0+.5), (-.3, -.12), (z0, z0+1.05))
        parts.face(('room', '#77736a'), *(w.point(u, -.35, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))))
        return
    leaf = u0+.04, u0+.9
    skin = 'door', style.door
    n = -.03
    parts.box(skin, w, leaf, (n-.04, n), (z0+.02, z1-.04))
    a, b = leaf
    if style.year >= 2001:
        # A narrow light and grooves in the leaf.
        parts.box(metal, w, (a+.1, a+.2), (n, n+.006), (z0+.35, z1-.3))
        parts.face(('glass', 'frosted'), *(w.point(u, n+.008, z) for u, z in ((a+.115, z0+.37), (a+.185, z0+.37), (a+.185, z1-.32), (a+.115, z1-.32))))
        for u in (a+.32, a+.5, a+.68):
            parts.box(('metal', '#2a211c'), w, (u-.004, u+.004), (n, n+.002), (z0+.04, z1-.06))
    else:
        for z in ((z0+.2, z0+.85), (z0+1.05, z1-.25)):
            for v in ((a+.1, a+.4), (a+.48, a+.76)):
                parts.box(skin, w, v, (n, n+.014), z)
    parts.tube(('metal', '#9d9a93'), [w.point(b-.09, n+q, z0+z) for q, z in ((0, .75), (.05, .78), (.05, 1.35), (0, 1.38))], .011, 8)
    if o.width > 1.:
        parts.box(metal, w, (b, b+.035), (IN, OUT), (z0, z1))
        parts.face(('glass', 'frosted'), *(w.point(u, n, z) for u, z in ((b+.03, z0+.04), (u1-.03, z0+.04), (u1-.03, z1-.04), (b+.03, z1-.04))))
        parts.face(('room', '#77736a'), *(w.point(u, n-.25, z) for u, z in ((b, z0), (u1, z0), (u1, z1), (b, z1))))
