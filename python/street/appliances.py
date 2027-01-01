# SPDX-License-Identifier: GPL-3.0-or-later
"""What heats water and cools rooms from outside the house, and the bottles it burns from."""
import math

from .meters import INK, PAPER, SCREWS, gas

WRAP = '#d8d1c0', '#cfc8b6', '#dedace', '#b7b1a2'


def _label(parts, w, u, n, z, wide=.07, high=.045):
    """The plate with type and year."""
    parts.box(('paint', '#c9ccca'), w, (u, u+wide), (n, n+.0012), (z, z+high))
    for k in range(3):
        parts.box(('paint', '#6d7072'), w, (u+.008, u+wide*(.9-.2*(k % 2))), (n+.0012, n+.0017), (z+high*(.2+.27*k), z+high*(.2+.27*k)+.006))


def outlet(parts, w, u, z, grime, cord):
    """A socket under its rain cover, and the cord that hangs to the machine at ``cord``."""
    parts.case(('plastic', '#c9c6bb', grime), w, (u-.036, u+.036), (0., .05), (z, z+.11), .012, .008)
    low = min(z, cord[2])-.07
    parts.pipe(('rubber', '#34352f'), [w.point(u, .03, z+.01), w.point(u, .035, low), w.point(u+.02, .05, low), cord], .0055, 5, .06)


def heater(parts, w, u, year, grime, r):
    """A gas heater on the wall: what it burns leaves by the slot near its top. Below hang its pipes,
    or a cover of the same width hides them. In old houses it stands on the ground by the bath."""
    tone = 'metal' if r.random() < .2 else 'plastic', r.choice(('#d6d1c4', '#dedcd4', '#cdcac0', '#c6c5c0') if year < 2005 else ('#dedcd4', '#d5d0c6', '#c9c8c4', '#b4ada2')), grime
    wide, deep = r.choice(((.175, .17), (.23, .2), (.235, .21)))
    if year < 1988 and r.random() < .35:
        _by_the_bath(parts, w, u, tone, grime, r)
        return
    low, top, front = 1.15, r.choice((1.67, 1.72, 1.75)), .025+deep
    for z in (low+.03, top-.03):
        parts.box(('metal', '#9da09e', .2), w, (u-.08, u+.08), (0., .03), (z-.02, z+.02))
    slot = (u-wide*.55, u+wide*.55), (top-.105, top-.062), .014, .05
    parts.case(tone, w, (u-wide, u+wide), (.025, front), (low, top), .022, .012, slot)
    parts.box(('paint', '#242322'), w, slot[0], (front-.055, front-.05), slot[1])
    parts.box(('metal', '#8f8b84', .3), w, (u-wide*.55, u+wide*.55), (front-.03, front+.004), (top-.087, top-.08))
    if r.random() < .3:
        # A hood turns the hot air away from the neighbours' window.
        parts.prism(('metal', '#b5b3ac', .2), [w.point(u-wide*.62, n, z) for n, z in ((front, top-.05), (front+.06, top-.05), (front+.09, top-.115), (front+.085, top-.115), (front+.055, top-.056), (front, top-.056))],
                    tuple(1.24*wide*x for x in (*w.u, 0.)))
    for row in range(2):
        for k in range(round(2*(wide-.03)/.045)):
            x = u-wide+.035+.045*k
            parts.box(INK, w, (x, x+.03), (front-.001, front+.0008), (low+.045+.02*row, low+.052+.02*row))
    _label(parts, w, u+wide*.2, front, low+.12)
    parts.box(('paint', '#8b8f92'), w, (u-.03, u+.03), (front, front+.001), (top-.15, top-.138))
    for x in (-wide+.025, wide-.025):
        parts.tube(SCREWS, [w.point(u+x, front, low+.022), w.point(u+x, front+.003, low+.022)], .006, 8)
    if year >= 2001 and r.random() < .5:
        foot = r.choice((.2, .55))
        parts.case(tone, w, (u-wide, u+wide), (.0, front-.004), (foot, low-.004), .022, .012)
        for z in (foot+.03, low-.04):
            for x in (-wide+.03, wide-.03):
                parts.tube(SCREWS, [w.point(u+x, front-.005, z), w.point(u+x, front-.001, z)], .006, 8)
        bottom = foot
    else:
        bottom = None
        _bundle(parts, w, u, low, .07+deep/2, wide, year, grime, r)
    side = -1 if r.random() < .5 else 1
    if bottom is None and wide < .2:
        outlet(parts, w, u+side*(wide+.01), .8, grime, w.point(u+side*.1, .1, low+.005))


def _bundle(parts, w, u, low, n, wide, year, grime, r):
    """Cold and hot water, gas, and two for the bath: each in its own wrapping, none quite straight."""
    hole = r.uniform(.4, .55)
    wraps = r.sample(WRAP, 2)
    bath = ('#c98f95', '#8fa9c4') if year >= 1995 and r.random() < .35 else (wraps[0], wraps[0])
    runs = (wraps[0], .021), (wraps[1], .021), ('#c9c0a2', .0135), (bath[0], .014), (bath[1], .014)
    for k, (tone, radius) in enumerate(runs):
        x = (k-2)*wide*.36
        end, turn = x*.8+r.uniform(-.015, .015), hole+.05*abs(k-2)+r.uniform(-.02, .02)
        sway = r.uniform(-.018, .018)
        line = [w.point(u+x, n, low+.005), w.point(u+x+sway, n+r.uniform(-.01, .02), low-.25), w.point(u+end, n-.01, turn), w.point(u+end, -.01, turn-.01)]
        parts.pipe(('plastic', tone, grime), line, radius, 9, .09)
        parts.tube(('metal', '#9b8d63', .2), [w.point(u+x, n, low+.004), w.point(u+x, n, low-.028)], radius+.003 if k != 2 else .018, 8)
        parts.tube(('plastic', '#cfcabd', grime), [w.point(u+end, 0., turn-.009), w.point(u+end, .01, turn-.009)], radius+.014, 12)
        if radius > .02:
            # Tape where the wrapping was pieced together.
            z = low-r.uniform(.3, .36)
            t = (low-.25-z)/max(low-.25-turn, .01)
            p = [a+(b-a)*t for a, b in zip(line[1], line[2])]
            parts.tube(('plastic', '#eae7dd', grime), [(*p[:2], p[2]+.025), (*p[:2], p[2]-.025)], radius+.0025, 9)


def _by_the_bath(parts, w, u, tone, grime, r):
    """The heater of an old bath: a low box on feet, its chimney bent upwards."""
    wide, low, top, front = .215, .2, .84, .24
    parts.box(('concrete', '#a3a19a', .5), w, (u-.23, u+.23), (.01, .27), (.02, .14))
    for x in (-.17, .17):
        parts.box(('metal', '#77746c', .5), w, (u+x-.02, u+x+.02), (.04, .22), (.14, low))
    parts.case(tone, w, (u-wide, u+wide), (.02, front), (low, top), .016, .01)
    for k in range(5):
        parts.box(INK, w, (u-.13, u+.13), (front-.001, front+.001), (low+.07+.022*k, low+.078+.022*k))
    _label(parts, w, u-.02, front, top-.2, .09, .06)
    parts.box(INK, w, (u-wide+.02, u+wide-.02), (front-.001, front+.0008), (top-.262, top-.256))
    flue = 'metal', '#8e8d86', .5
    parts.tube(flue, [w.point(u+.08, .13, top-.005), w.point(u+.08, .13, 1.42)], .05, 14)
    parts.tube(flue, [w.point(u+.08, .13, 1.0), w.point(u+.08, .13, 1.03)], .054, 14)
    parts.tube(flue, [w.point(u+.08, .13, 1.44), w.point(u+.08, .13, 1.47), w.point(u+.08, .13, 1.51)], [.08, .078, .02], 14)
    for x in (-.03, .03):
        parts.box(flue, w, (u+.08+x-.006, u+.08+x+.006), (.125, .135), (1.41, 1.45))
    for k, x in enumerate((-.13, -.085)):
        parts.pipe(('plastic', WRAP[3*k], grime), [w.point(u+x, .12, top-.004), w.point(u+x, .12, top+.12+.06*k), w.point(u+x, -.01, top+.12+.06*k)], .018, 8, .05)


def bottles(parts, w, u, r, grime):
    """Two bottles of liquid gas chained to the wall, on it the regulator and the meter."""
    steel = 'metal', r.choice(('#8b8e8c', '#7f8381', '#969891', '#a3a7a8')), .25
    stand, ring = .135, .172+r.choice((0., .01))
    parts.box(('concrete', '#a3a19a', .4), w, (u-.44, u+.44), (.02, .45), (.02, .13))
    label = r.choice((('#3f6f9e', '#c9ccca'), ('#a83c32', '#dcdcd5'), ('#4f8a5b', '#dcdcd5')))
    for v in (-.2, .2):
        x, y, _ = w.point(u+v+r.uniform(-.008, .008), .235+r.uniform(-.012, .012), 0)

        def turned(rows, sides=20, caps=True, material=steel):
            parts.tube(material, [(x, y, stand+z) for z, _ in rows], [q for _, q in rows], sides, caps)
        # Foot, body welded from two halves, shoulder.
        turned(((0., ring*.86), (.05, ring*.86)), 16, False)
        turned(((.03, ring*.6), (.045, ring*.86), (.085, ring*.985), (.13, ring), (.52, ring)))
        turned(((.514, ring+.0015), (.526, ring+.0015)))
        turned(((.52, ring), (.93, ring), (.985, ring*.97), (1.03, ring*.86), (1.062, ring*.62), (1.075, ring*.3)))
        # The collar is open at two sides, the valve inside.
        way = r.uniform(0., math.pi)
        for s in (0., math.pi):
            turn = [way+s+1.25*t for t in (-1., -.6, -.2, .2, .6, 1.)]
            parts.slab(steel, [[(x+.105*math.cos(t), y+.105*math.sin(t), stand+z) for t in turn] for z in (1.04, 1.19)], (-.004*math.cos(way+s), -.004*math.sin(way+s), 0.))
        parts.tube(('metal', '#a8935a'), [(x, y, stand+1.07), (x, y, stand+1.13)], .017, 8)
        parts.tube(('metal', '#6f7372'), [(x, y, stand+1.13), (x, y, stand+1.145)], .032, 10)
        # A band with the name of the company, and what the law wants to be written there.
        face = math.atan2(w.n[1], w.n[0])+r.uniform(-.5, .5)
        for color, low, high, half in ((label[1], .62, .78, .5), (label[0], .7, .76, .44), ('#7b3b36', .64, .665, .3)):
            out = ring+.001+.003*(color != label[1])
            turn = [face+t for t in (-half, *(.1*k for k in range(-4, 5) if abs(.1*k) < half-.01), half)]
            parts.strip(('paint', color), [((x+out*math.cos(t), y+out*math.sin(t), stand+low), (x+out*math.cos(t), y+out*math.sin(t), stand+high)) for t in turn])
        # The hose goes up to the regulator in a bow.
        side = 1 if v > 0 else -1
        px, py, _ = w.point(u-.2+side*.05, .06, 0)
        parts.pipe(('rubber', r.choice(('#3a3a38', '#8a4a32'))), [(x, y, stand+1.1), (x+.06*w.n[0], y+.06*w.n[1], stand+1.13), (x, y, stand+1.27), (px, py, 1.4), (px, py, 1.47)], .008, 6, .07)
    # Two regulators in one housing, round and flat, above the left bottle.
    c = u-.2, 1.5
    parts.box(('metal', '#9b9d98', .2), w, (c[0]-.06, c[0]+.06), (0., .04), (c[1]-.025, c[1]+.025))
    parts.tube(('metal', '#b9bab3', .2), [w.point(*c[:1], n, c[1]) for n in (.035, .05, .08, .095)], [.05, .072, .072, .04], 16)
    parts.tube(('paint', '#9c3a30'), [w.point(c[0], .095, c[1]), w.point(c[0], .103, c[1])], .018, 10)
    gas(parts, w, u+.17, 1.5, r, grime, 'regulator')
    parts.pipe(('plastic', '#c9c3b2', grime), [w.point(c[0], .065, c[1]+.07), w.point(c[0], .065, 1.65), w.point(c[0]+.06, .115, 1.65), w.point(u+.0, .115, 1.65)], .017, 8, .03, .005)
    for z in (.48, 1.02):
        _chain(parts, w, u, z, ring, r)


def _chain(parts, w, u, z, ring, r):
    """From a hook around both bottles to the other hook, lower where it hangs free."""
    steel, out = ('metal', '#8f908c', .3), ring+.006
    points = [w.point(u-.43, 0., z+.03)]
    for v in (-.2, .2):
        for k in range(7):
            t = math.pi*(.9-.8*k/6)
            points.append(w.point(u+v+out*math.cos(t), .235+out*math.sin(t), z-.02*math.sin(t)))
        if v < 0:
            points += [w.point(u+x, .235+out*.3, z-.02) for x in (-.012, .012)]
    parts.tube(steel, [*points, w.point(u+.43, 0., z+.03)], .0055, 5)
    for x in (-.43, .43):
        parts.tube(steel, [w.point(u+x, 0., z+.03), w.point(u+x, .025, z+.03), w.point(u+x, .025, z+.05)], .006, 5)


def tank(parts, w, u, year, grime, r):
    """The tank of a heat pump, as high as a man, and the pump beside it."""
    body = 'plastic', r.choice(('#d9d5c9', '#d2cfc6', '#c9c5b9', '#dcdad3')), grime
    front, top = .74, r.choice((1.95, 2.02))
    parts.box(('concrete', '#a3a19a', .4), w, (u-.75, u-.05), (.03, .8), (.02, .17))
    legs = r.random() < .5
    if legs:
        for x in (-.66, -.14):
            for n in (.14, .67):
                parts.box(('metal', '#9b9c99', .2), w, (u+x-.025, u+x+.025), (n-.025, n+.025), (.17, .3))
                parts.box(('metal', '#9b9c99', .2), w, (u+x-.045, u+x+.045), (n-.04, n+.04), (.17, .176))
        parts.box(('metal', '#77746c', .2), w, (u-.69, u-.11), (.12, .7), (.285, .3))
    else:
        parts.box(body, w, (u-.7, u-.1), (.11, front-.006), (.172, .3))
        parts.box(INK, w, (u-.68, u-.12), (front-.007, front-.005), (.292, .3))
    parts.case(body, w, (u-.715, u-.085), (.1, front), (.3, top), .03, .014)
    for z in (.78, top-.035):
        parts.box(('paint', '#77756f'), w, (u-.7, u-.1), (front-.001, front+.0008), (z, z+.006))
    parts.case(body, w, (u-.3, u-.12), (front-.003, front+.008), (top-.24, top-.1), .012, .006)
    parts.box(INK, w, (u-.235, u-.185), (front+.008, front+.0095), (top-.225, top-.215))
    _label(parts, w, u-.66, front, 1.28, .12, .09)
    parts.box(PAPER, w, (u-.66, u-.56), (front, front+.001), (1.12, 1.22))
    for x in (-.69, -.11):
        for z in (.325, .75, .82):
            parts.tube(SCREWS, [w.point(u+x, front, z), w.point(u+x, front+.003, z)], .006, 8)
    # Water to the bath and the taps goes into the ground, two pipes lead to the pump.
    if legs:
        for k, tone in enumerate((WRAP[0], WRAP[1], '#c98f95', '#8fa9c4')):
            x, n = u-.6+.09*k+r.uniform(-.01, .01), .3+.06*(k % 2)
            parts.tube(('plastic', tone, grime), [w.point(x, n, .29), w.point(x+r.uniform(-.02, .02), n, .16)], .02 if k < 2 else .014, 8)
    for k in range(2):
        parts.pipe(('plastic', WRAP[2*k], grime), [w.point(u-.1, .24+.07*k, .36+.05*k), w.point(u-.03, .24+.07*k, .36+.05*k), w.point(u-.01, .24+.07*k, .2+.03*k), w.point(u+.1, .26+.07*k, .2+.03*k)], .021, 8, .05)
    outlet(parts, w, u-.02, 1.0, grime, w.point(u-.084, .16, .7))
    cooler(parts, w, u+.45, 0., r, side=-1)


def cooler(parts, w, u, low, r, bracket=False, side=1):
    """Outdoor unit on feet that stand at the height ``low``. Its pipes come in at a ``side``."""
    body = 'plastic', r.choice(('#d2cfc6', '#d2cfc6', '#d9d6cc', '#cbc7ba', '#dcdbd6')), .2
    x0, y0, _ = w.point(u, .26, 0)
    # Nobody put it down quite along the wall.
    c, s = (f(0. if bracket else max(-.03, min(r.gauss(0., .014), .03))) for f in (math.cos, math.sin))
    with parts.moved(lambda p: (x0+c*(p[0]-x0)-s*(p[1]-y0), y0+s*(p[0]-x0)+c*(p[1]-y0), p[2])):
        _unit(parts, w, u, low, body, r, bracket, side)


def _unit(parts, w, u, low, body, r, bracket, side):
    back, front = .12, .41
    if bracket:
        for k in (-.3, .3):
            parts.box(('metal', '#9b9c99', .2), w, (u+k-.02, u+k+.02), (0, front+.04), (low-.04, low))
            parts.box(('metal', '#9b9c99', .2), w, (u+k-.02, u+k+.02), (0, .04), (low-.4, low))
            parts.tube(('metal', '#9b9c99', .2), [w.point(u+k, .03, low-.38), w.point(u+k, front-.02, low-.04)], .012, 6)
    block = ('plastic', '#4a4b4a', .2) if r.random() < .5 else ('concrete', '#a3a19a', .4)
    for k in (-.3, .3):
        parts.box(block, w, (u+k-.045, u+k+.045), (back-.02, front+.02), (low, low+.065))
        parts.box(('metal', '#8f918f', .2), w, (u+k-.03, u+k+.03), (back-.012, front+.012), (low+.065, low+.08))
        parts.tube(SCREWS, [w.point(u+k, front+.003, low+.08), w.point(u+k, front+.003, low+.092)], .008, 6)
    c, size, z = (u-.105, low+.37), .232, (low+.08, low+.66)
    slats = r.random() < .3
    hole = (c[0]-size, c[0]+size), (c[1]-size, c[1]+size), .03 if slats else size-.0005, .035
    parts.case(body, w, (u-.4, u+.4), (back, front), z, .018, .012, hole, 7)
    # The sheet on top is one piece with its rim.
    parts.box(body, w, (u-.404, u+.404), (back-.004, front+.002), (z[1]-.001, z[1]+.004))
    parts.box(INK, w, (c[0]-size-.01, c[0]+size+.01), (front-.12, front-.09), (c[1]-size-.01, c[1]+size+.01))
    blade = 'plastic', '#55595b'
    start = r.uniform(0., 2.)
    for k in range(3):
        t = [start+2*math.pi*k/3+q for q in (-.5, 0., .55)]
        rows = [[w.point(c[0]+q*math.cos(a), front-.075+.03*j, c[1]+q*math.sin(a)) for q in (.05, .2)] for j, a in enumerate(t)]
        parts.slab(blade, rows, tuple(.003*x for x in (*w.n, 0.)))
    parts.tube(blade, [w.point(c[0], n, c[1]) for n in (front-.09, front-.03, front-.02)], [.055, .052, .03], 14)
    wire, n = (body[0], body[1], .3), front+.006
    if slats:
        for k in range(15):
            y = c[1]-size+.012+.0315*k
            parts.box(wire, w, (c[0]-size+.002, c[0]+size-.002), (front-.016, front+.003), (y, y+.009))
        for x in (-.11, .11):
            parts.box(wire, w, (c[0]+x-.006, c[0]+x+.006), (front-.02, front-.006), (c[1]-size, c[1]+size))
    else:
        for k in range(7):
            radius, count = .045+.0322*k, 12+2*k
            parts.tube(wire, [w.point(c[0]+radius*math.cos(t), n, c[1]+radius*math.sin(t)) for t in (2*math.pi*j/count for j in range(count+1))], .0043, 3, False)
        for k in range(4):
            e = math.pi*(k+.5)/4
            for q in (-1, 1):
                parts.tube(wire, [w.point(c[0]+q*a*math.cos(e), n+.003, c[1]+q*a*math.sin(e)) for a in (.045, .238)], .0045, 4, False)
        parts.tube(wire, [w.point(c[0], n-.004, c[1]), w.point(c[0], n+.005, c[1])], .047, 16)
    # Beside the fan: the seam of the panel, the plate, a grip, and at the side the cover of the valves.
    parts.box(('paint', '#8b8983'), w, (u+.158, u+.164), (front-.001, front+.0008), (z[0]+.02, z[1]-.02))
    _label(parts, w, u+.2, front, low+.2, .1, .06)
    parts.box(('paint', '#8b8f92'), w, (u+.2, u+.27), (front, front+.001), (low+.58, low+.592))
    edge = u+side*.4
    parts.box(body, w, (edge, edge+side*.035), (back+.05, front-.05), (low+.13, low+.4))
    parts.box(INK, w, (edge, edge+side*.0365), (back+.1, front-.1), (low+.36, low+.372))
    # Its cooling fins show at the back and at the other side.
    parts.box(('metal', '#6f7476', .2), w, (u-side*.4, u-side*.4015), (back+.02, front-.06), (low+.13, low+.62))
    if not bracket:
        x = u+r.uniform(-.2, .1)
        parts.pipe(('plastic', '#cdc8ba', .3), [w.point(x, .3, low+.085), w.point(x, .3, low+.03), w.point(x+.03, front+.03, low+.02), w.point(x+r.uniform(0., .1), front+.1, low+.013)], .009, 6, .03)
