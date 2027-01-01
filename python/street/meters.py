# SPDX-License-Identifier: GPL-3.0-or-later
"""What counts electricity, gas and water, as seen close by. Where it goes is decided elsewhere.

Sizes: docs/research/TOWN_PARAMETERS.md."""
import math

INK, PAPER = ('paint', '#26282a'), ('paint', '#dcdcd5')
SMART = 'plastic', '#43474b'
SCREWS = 'metal', '#9d9f9d'
# Between the side of the case and its middle, and how far it stands out.
HALF, DEEP = .1, .14


def electric(parts, w, u, top, year, grime, r, back=0.):
    """The meter below its pipe, which ends at ``top``. Since 2024 nearly all are read from afar, but
    they hang in the old cases, and in the oldest houses without one."""
    if year < 1988 and r.random() < .5:
        _on_board(parts, w, u, top, grime, r, back)
        return
    tones = ('#c9c1ab', '#bdb9ac', '#cdc8ba', '#a9a9a4') if year < 2001 else ('#d8d6cf', '#c4c5c2', '#cfcabd', '#4b4845', '#3c3e40')
    tone, high = ('plastic', r.choice(tones), grime), r.choice((.37, .37, .42))
    low, front = top-high, back+DEEP
    pane = (u-.064, u+.064), (top-.235, top-.055)
    parts.case(tone, w, (u-HALF, u+HALF), (back, front), (low, top), .035, .018, (*pane, .018, .06))
    _smart(parts, w, u, top-.24, front-.06, front-.03)
    parts.box(('glass', 'clear'), w, (u-.062, u+.062), (front-.006, front-.003), (top-.233, top-.057))
    # The lower part comes off: a seam, a screw and the seal of the company.
    parts.box(INK, w, (u-HALF+.02, u+HALF-.02), (front-.001, front+.0006), (top-.266, top-.262))
    parts.tube(SCREWS, [w.point(u, front-.001, low+.045), w.point(u, front+.005, low+.045)], .009, 10)
    if high > .4:
        parts.box(tone, w, (u-.045, u+.045), (front-.001, front+.004), (low+.075, low+.115))
    if year < 2001 and r.random() < .6:
        # The cable to the board inside comes out below.
        side = r.choice((-.05, .05))
        parts.pipe(('plastic', '#bdb8ab', grime), [w.point(u+side, back+.05, low+.01), w.point(u+side, back+.05, low-.15), w.point(u+side, back-.005, low-.15)], .013, 8, .045)
        parts.tube(('plastic', '#d2cdbf', grime), [w.point(u+side, back, low-.15), w.point(u+side, back+.012, low-.15)], .026, 12)


def _smart(parts, w, u, low, back, front):
    """The face of a meter that is read from afar: display, plate with its number, and the button."""
    parts.box(SMART, w, (u-.066, u+.066), (back, front), (low, low+.19))
    parts.box(('paint', '#1d2022'), w, (u-.046, u+.046), (front, front+.002), (low+.122, low+.168))
    parts.box(('paint', '#a3ac9c'), w, (u-.034, u+.03), (front+.002, front+.003), (low+.133, low+.158))
    for k, lit in enumerate((1, 1, 0, 1)):
        parts.box(INK, w, (u-.027+.013*k, u-.027+.013*k+.007*lit+.003), (front+.003, front+.0035), (low+.138, low+.153))
    parts.box(PAPER, w, (u-.046, u+.046), (front, front+.002), (low+.078, low+.112))
    parts.box(INK, w, (u-.04, u+.012), (front+.002, front+.0025), (low+.084, low+.092))
    parts.box(('paint', '#8c2f2a'), w, (u+.022, u+.04), (front+.002, front+.0025), (low+.096, low+.106))
    parts.tube(('metal', '#c3c4bf'), [w.point(u-.03, front, low+.05), w.point(u-.03, front+.004, low+.05)], .013, 12)


def _on_board(parts, w, u, top, grime, r, back):
    """Screwed to a board on the wall, with its cables in the open."""
    board = r.choice((('plastic', '#b5b2a7', grime), ('boards', '#8b7a62', .5), ('plastic', '#8f908c', grime)))
    low, face = top-.4, back+.02
    parts.box(board, w, (u-.095, u+.095), (back, face), (low, top-.05))
    for x in (-.08, .08):
        for z in (low+.02, top-.07):
            parts.tube(SCREWS, [w.point(u+x, face, z), w.point(u+x, face+.004, z)], .006, 8)
    body = low+.07
    if r.random() < .25:
        # A disc turns behind glass and moves the figures above it.
        base = 'plastic', '#2f3234'
        parts.case(base, w, (u-.075, u+.075), (face, face+.07), (body, body+.25), .03, .01)
        parts.box(PAPER, w, (u-.056, u+.056), (face+.07, face+.073), (body+.1, body+.23))
        parts.box(INK, w, (u-.042, u+.042), (face+.073, face+.076), (body+.18, body+.204))
        for k in range(5):
            parts.box(('paint', '#9c3a30') if k == 4 else PAPER, w, (u-.038+.0156*k, u-.027+.0156*k), (face+.076, face+.077), (body+.184, body+.2))
        parts.box(INK, w, (u-.036, u+.036), (face+.073, face+.075), (body+.132, body+.144))
        parts.box(('metal', '#c9cac6'), w, (u-.035, u+.035), (face+.075, face+.08), (body+.1355, body+.1415))
        parts.case(('glass', 'clear'), w, (u-.066, u+.066), (face+.07, face+.12), (body+.09, body+.24), .025, .01)
        parts.case(base, w, (u-.07, u+.07), (face+.07, face+.09), (body+.005, body+.085), .02, .007)
    else:
        parts.case(SMART, w, (u-.078, u+.078), (face, face+.085), (body+.02, body+.25), .025, .01)
        _smart(parts, w, u, body+.055, face+.07, face+.087)
        parts.case(('plastic', '#5b6064'), w, (u-.078, u+.078), (face+.01, face+.1), (body, body+.085), .022, .01)
        for x in (-.05, .05):
            parts.tube(SCREWS, [w.point(u+x, face+.1, body+.05), w.point(u+x, face+.104, body+.05)], .007, 8)
    # From the pipe down beside the board and up into it, and again down to the board inside.
    hang = low-r.uniform(.1, .165)
    cable = 'rubber', r.choice(('#77756d', '#8e8b80', '#3d3d3b'))
    parts.tube(('plastic', '#c4beae', grime), [w.point(u, back+.03, top+.01), w.point(u, back+.03, top-.03)], .019, 10)
    for x, more in ((.032, 0.), (.05, .014)):
        parts.pipe(cable, [w.point(u, back+.035, top-.02), w.point(u+.1, back+.04, top-.045), w.point(u+.114+more, back+.04, low), w.point(u+.1, back+.05, hang-more),
                           w.point(u+x, back+.06, hang-more), w.point(u+x, back+.065, body+.01)], .0065, 6, .06)
    for x, more in ((-.03, 0.), (-.048, .012)):
        parts.pipe(cable, [w.point(u+x, back+.065, body+.01), w.point(u+x-.004, back+.06, hang+.03-more), w.point(u-.1-more, back+.04, hang+.03-more),
                           w.point(u-.11, back+.03, hang+.09), w.point(u-.11, back-.005, hang+.1)], .0065, 6, .05)
    parts.tube(('plastic', '#d2cdbf', grime), [w.point(u-.11, back, hang+.1), w.point(u-.11, back+.011, hang+.1)], .022, 10)


def entrance_cap(parts, pipe, w, u, n, z):
    """The pipe bends over at its upper end, so that no rain follows the cable."""
    parts.pipe(pipe, [w.point(u, n, z-.07), w.point(u, n, z+.02), w.point(u, n+.05, z+.02), w.point(u, n+.05, z-.02)], .019, 10, .03)


def gas(parts, w, u, top, r, grime, feed='ground'):
    """The meter hangs in two pipes that come over its ``top``. The left one brings the gas, out of the
    ground or from a regulator to the left, the right one leads it into the wall or the ground."""
    skin = 'plastic', r.choice(('#d6d3c8', '#dcdad2', '#cfcbbd')), .5*grime
    pipe = 'plastic', r.choice(('#d3c7a6', '#d8d0ba', '#c9c3b2', '#b9b9b4')), .5*grime
    n = .115
    parts.case(skin, w, (u-.087, u+.087), (n-.055, n+.04), (top-.29, top-.03), .075, .03, steps=4)
    parts.case(skin, w, (u-.098, u+.098), (n-.05, n+.055), (top-.135, top), .025, .012)
    front = n+.055
    parts.box(('paint', '#202326'), w, (u-.055, u+.055), (front-.001, front+.003), (top-.088, top-.045))
    for k in range(7):
        parts.box(('paint', '#8f3a32') if k > 4 else PAPER, w, (u-.046+.0135*k, u-.0365+.0135*k), (front+.003, front+.004), (top-.076, top-.058))
    # The button that lets the gas flow again after an earthquake hangs on its cord.
    parts.tube(INK, [w.point(u-.074, front, top-.03), w.point(u-.074, front+.014, top-.03)], .011, 10)
    parts.box(('paint', '#c8ccd0'), w, (u-.036, u+.05), (front-.001, front+.0015), (top-.122, top-.097))
    parts.box(('paint', '#c8ccd0'), w, (u-.04, u+.04), (n+.039, n+.0415), (top-.215, top-.165))
    parts.box(('paint', '#a8382e'), w, (u-.034, u+.0), (n+.0415, n+.042), (top-.182, top-.174))
    over, wide = top+.15, r.uniform(.15, .175)
    left = [w.point(u-wide, n, .02)] if feed == 'ground' else [w.point(u-wide-.12, n, over)]
    parts.pipe(pipe, [w.point(u-.055, n, top), w.point(u-.055, n, over), *([w.point(u-wide, n, over)] if feed == 'ground' else ()), *left], .017, 10, .035, .006)
    down = r.random()
    if feed == 'ground' and down < .6:
        right = [w.point(u+wide, n, over), w.point(u+wide, n, .02)]
    elif feed == 'ground' and down < .85:
        # It turns into the wall just above the foundation.
        right = [w.point(u+wide, n, over), w.point(u+wide, n, .56), w.point(u+wide, -.01, .56)]
    else:
        right = [w.point(u+.055, -.01, over)]
    parts.pipe(pipe, [w.point(u+.055, n, top), w.point(u+.055, n, over), *right], .017, 10, .035, .006)
    for x in (-.055, .055):
        parts.tube(('metal', '#8b8c88', .3), [w.point(u+x, n, top+.004), w.point(u+x, n, top+.034)], .027, 8)
        parts.tube(pipe, [w.point(u+x, n, top+.034), w.point(u+x, n, top+.05)], .022, 10)
    # The cock on the way in, turned with a key.
    parts.case(pipe, w, (u-.083, u-.027), (n-.02, n+.026), (top+.056, top+.1), .016, .006)
    parts.box(('metal', '#a58a4b'), w, (u-.064, u-.046), (n+.026, n+.038), (top+.068, top+.09))
    for z in (.3, top-.16) if feed == 'ground' else ():
        for x in (-wide, wide) if down < .6 else (-wide,):
            parts.box(('metal', '#a3a5a2', .2), w, (u+x-.023, u+x+.023), (0., n+.02), (z, z+.022))
    if r.random() < .5:
        # Whoever moves in finds a tag at the cock.
        tag = r.choice(('#d6c63f', '#e3e1d8', '#d99a3a'))
        a, lean = u-.1, r.uniform(-.015, .02)
        parts.prism(('paint', tag), [w.point(a+x+lean*(z < 0), n+.032+.004*(z < 0), top+.055+z) for x, z in ((-.025, -.085), (.025, -.085), (.025, 0.), (-.025, 0.))], tuple(.0015*k for k in (*w.n, 0.)))


# The lid of a box for a pipe of 13 and of 20 mm, and what it is made of: shares never counted.
LIDS = (.291, .181), (.367, .227)
TONES = (('plastic', '#3c678a'), .3), (('plastic', '#557a90'), .2), (('plastic', '#3b3e40'), .22), (('plastic', '#7d9b94'), .08), (('metal', '#57514a', .5), .2)
LETTERS = ((((.9, .95), (.08, .05)), ((.22, .72), (.82, .2))), (((.04, .5), (.96, .5)),),
           (((.42, 1.), (.08, .48)), ((.34, .78), (.86, .78)), ((.86, .78), (.3, .0)), ((.32, .5), (.68, .3))), (((.04, .5), (.96, .5)),))


def water(parts, w, u, n, top, r):
    """The lid over the meter in the ground at ``top``, lengthwise along ``w``, and nearer to the
    road the small round one of the stop cock."""
    pick, tone = r.random(), TONES[-1][0]
    for made, share in TONES:
        if pick < share:
            tone = made
            break
        pick -= share
    long, wide = r.choice(LIDS)
    turn, way = r.gauss(0., .025), r.choice((-1, 1))
    c, s = math.cos(turn), math.sin(turn)

    def at(x, y, z):
        # Read from above, so ``y`` runs away from the road.
        return w.point(u+way*(c*x-s*y), n-way*(s*x+c*y), top+z)

    def plate(material, a, b, x, y, low, high):
        parts.beam(material, [at(i, j, z) for z in (low, high) for j in y for i in x])
    a, b = long/2, wide/2
    dull, worn = ('plastic', '#4b4d4d', .2), _lighter(tone, 1.18)
    plate(dull, a, b, (-a-.022, a+.022), (-b-.022, b+.022), -.03, .006)
    plate(('paint', '#151616'), a, b, (-a-.004, a+.004), (-b-.004, b+.004), 0., .008)
    plate(tone, a, b, (-a, a), (-b, b), 0., .012)
    # Ribs against slipping, rubbed bright, around the name and the flap one reads through.
    flap = tone[0] == 'plastic' and long > .3
    for i in range(round(long/.032)):
        for j in range(round(wide/.032)):
            x, y = (i+.5)*.032-.016*round(long/.032), (j+.5)*.032-.016*round(wide/.032)
            if abs(x) < .085 and -.026 < y+.045 < .026 or flap and abs(x) < .075 and -.03 < y-.04 < .045:
                continue
            tilt = (-1, 1)[(i+j) % 2]
            _up(parts, worn, [at(x+.0078*p-.0028*tilt*q, y+.0078*tilt*p+.0028*q, .0137) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for k, strokes in enumerate(LETTERS):
        x0, y0 = -.073+.038*k, -.06
        for p, q in strokes:
            p, q = ((x0+.031*x, y0+.031*y) for x, y in (p, q))
            d = math.dist(p, q)
            e = (p[1]-q[1])/d*.003, (q[0]-p[0])/d*.003
            _up(parts, worn, [at(p[0]+m*e[0], p[1]+m*e[1], .0137) for m in (-1, 1)]+[at(q[0]+m*e[0], q[1]+m*e[1], .0137) for m in (1, -1)])
    if flap:
        plate(('paint', '#1b1c1c'), a, b, (-.066, .066), (.012, .085), .01, .013)
        plate(tone, a, b, (-.0625, .0625), (.0155, .0815), .01, .0155)
        plate(('paint', '#1b1c1c'), a, b, (-.014, .014), (.0155, .0235), .012, .0165)
    plate(('paint', '#151616'), a, b, (a-.018, a-.002), (-.02, .02), .01, .0132)
    x, y, _ = at(r.uniform(-.1, .1), -(b+r.uniform(.14, .2))*way, 0.)
    round_lid(parts, x, y, top, .055, r.choice((tone, ('metal', '#57514a', .5))))


def round_lid(parts, x, y, top, radius, tone):
    """A lid in its rim, with a slot on either side to lift it and the cross that stiffens it."""
    def disc(material, size, high):
        parts.tube(material, [(x, y, top-.01), (x, y, top+high)], size, 20 if radius > .07 else 14)
    disc(_lighter(tone, .86), radius, .006)
    disc(('paint', '#151616'), .88*radius, .008)
    disc(tone, .84*radius, .011)
    if radius > .07:
        for s in (-1, 1):
            _up(parts, ('paint', '#151616'), [(x+a*radius, y+s*b*radius, top+.0125) for a, b in ((-.16, .6), (.16, .6), (.16, .7), (-.16, .7))[::s]])
        for a, b in ((.5, .035), (.035, .5)):
            _up(parts, _lighter(tone, 1.16), [(x+i*a*radius, y+j*b*radius, top+.0125) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def _lighter(tone, by):
    color = tone[1]
    return tone[0], '#'+''.join(f'{min(round(int(color[i:i+2], 16)*by), 255):02x}' for i in (1, 3, 5)), *tone[2:]


def _up(parts, material, ring):
    """A flat face that looks up."""
    turn = sum(p[0]*q[1]-q[0]*p[1] for p, q in zip(ring, ring[1:]+ring[:1]))
    parts.face(material, *(ring if turn > 0 else ring[::-1]))
