# SPDX-License-Identifier: GPL-3.0-or-later
"""Procedural Cycles materials; every pattern is laid out in metres on the surface."""
import bpy


def linear(color, factor=1.):
    values = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    return (*((c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4)*factor for c in values), 1.)


class Graph:
    """Short notation for node trees. Values are numbers, tuples or sockets."""
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.tree.nodes.clear()
        self.out = self.node('OutputMaterial')
        self._uv = self._soil = None

    def node(self, kind, inputs=None, **settings):
        n = self.tree.nodes.new('ShaderNode'+kind)
        for k, v in settings.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            self.set(n.inputs[k], v)
        return n

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=0., c=0.):
        return self.node('Math', {0: a, 1: b, 2: c}, operation=op).outputs[0]

    def vector(self, op, a, b=(0, 0, 0)):
        n = self.node('VectorMath', {0: a, 1: b}, operation=op)
        return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    def mix(self, factor, a, b, blend='MIX'):
        n = self.node('Mix', data_type='RGBA', blend_type=blend)
        self.set(n.inputs[0], factor)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def ramp(self, value, low, high, a=0., b=1.):
        return self.node('MapRange', {0: value, 1: low, 2: high, 3: a, 4: b}, interpolation_type='SMOOTHSTEP').outputs[0]

    def surface(self):
        """Position on the pattern, along the horizontal and up the slope as ``surface.laid`` puts it,
        and in space."""
        if self._uv is None:
            at = self.node('SeparateXYZ', {0: self.node('Attribute', attribute_name='laid').outputs['Vector']}).outputs
            self._uv = at[0], at[1], self.node('NewGeometry').outputs['Position']
        return self._uv

    def combine(self, x, y, z=0.):
        return self.node('CombineXYZ', {0: x, 1: y, 2: z}).outputs[0]

    def noise(self, vector, scale, detail=3., rough=.5):
        return self.node('TexNoise', {'Vector': vector, 'Scale': scale, 'Detail': detail, 'Roughness': rough}).outputs[0]

    def bricks(self, vector, width, height, joint, a, b, mortar, offset=.5, smooth=.1):
        n = self.node('TexBrick', {'Vector': vector, 'Color1': a, 'Color2': b, 'Mortar': mortar, 'Scale': 1., 'Mortar Size': joint,
                                   'Mortar Smooth': smooth, 'Bias': 0., 'Brick Width': width, 'Row Height': height}, offset=offset, squash=1.)
        return n.outputs['Color'], n.outputs['Fac']

    def bump(self, height, distance, strength=1., normal=None):
        n = self.node('Bump', {'Height': height, 'Distance': distance, 'Strength': strength})
        if normal is not None:
            self.set(n.inputs['Normal'], normal)
        return n.outputs[0]

    def soil(self, amount):
        """Dirt on the surface, from 0 to 1, is dull whatever it lies on."""
        self._soil = amount if self._soil is None else self.math('MAXIMUM', self._soil, amount)

    def finish(self, color, rough=.6, normal=None, **more):
        """No surface shines evenly: hands, rain and age leave it duller here than there."""
        p = self.surface()[2]
        rough = self.math('MULTIPLY', rough, self.ramp(self.noise(p, 2.3, 6., .65), .3, .7, .82, 1.2))
        rough = self.math('MULTIPLY', rough, self.ramp(self.noise(p, 85., 3., .6), .3, .7, .9, 1.1))
        if self._soil is not None:
            rough = self.math('ADD', rough, self.math('MULTIPLY', self._soil, self.math('SUBTRACT', .95, rough)))
        rough = self.math('MINIMUM', rough, 1.)
        n = self.node('BsdfPrincipled', {'Base Color': color, 'Roughness': rough, **{k.replace('_', ' '): v for k, v in more.items()}})
        if normal is not None:
            self.set(n.inputs['Normal'], normal)
        self.set(self.out.inputs[0], n.outputs[0])
        return self.material


def relief(g, *layers):
    """Sum of (height from 0 to 1, millimetres)."""
    total = 0.
    for height, size in layers:
        total = g.math('ADD', total, g.math('MULTIPLY', height, size))
    return g.bump(total, .001, 1.)


def sheet(g, waves, *layers):
    """Thin sheets and mouldings are never flat: long waves (millimetres) that only the
    reflections show, and the fine skin of the paint."""
    p = g.surface()[2]
    return relief(g, (g.noise(p, 2.1, 2.), waves), (g.noise(p, 420., 2.), .12), *layers)


def pores(g, p, scale, share):
    """Open holes between the grains, in patches."""
    holes = g.ramp(g.node('TexVoronoi', {'Vector': p, 'Scale': scale}).outputs['Distance'], .42, .12)
    return g.math('MULTIPLY', holes, g.ramp(g.noise(p, scale*.22, 3., .6), .62-share*.4, .72-share*.3))


def runs(g, along, fall, width, reach, thin=.05):
    """Water from the upper edge: every trail begins there, has its own length and thins out below it."""
    x = g.math('DIVIDE', along, width)
    # Trails lean a little, and the noise hardly changes on the way down.
    where = g.combine(g.math('ADD', x, g.math('MULTIPLY', g.noise(g.combine(x, fall), .4, 2.), .8)), g.math('MULTIPLY', fall, .35))
    length = g.math('MULTIPLY', g.math('POWER', g.ramp(g.noise(where, 1., 3., .6), .3, .75), 1.6), reach)
    body = g.ramp(fall, length, g.math('MULTIPLY', length, thin))
    return g.math('MULTIPLY', body, g.ramp(g.noise(g.combine(x, 7.), .6, 2.), .25, .65, .3, 1.))


def weathered(g, color, grime, film=0.):
    """What years of rain leave behind, each kind of dirt where it comes from.

    Rain washes soot off sills and upper edges and leaves it in trails below them. Where an
    eave keeps the rain off, dust stays instead. The ground splashes up, and algae
    live on the side without sun and near the ground. ``film`` is the share of the black
    growth that covers bare concrete from its top. All of it only darkens the surface and sits in its
    pores, so the material stays visible.
    """
    if not grime:
        return color
    u, p_v, p = g.surface()
    flow = g.node('Attribute', attribute_name='flow')
    fall, left, right = (g.node('SeparateXYZ', {0: flow.outputs['Vector']}).outputs[k] for k in range(3))
    sill = flow.outputs['Alpha']
    z = g.node('SeparateXYZ', {0: p}).outputs[2]
    open_sky = g.ramp(g.node('AmbientOcclusion', {'Distance': 1.3, 'Normal': (0., 0., 1.)}, samples=3).outputs['AO'], .35, .9)
    pores = g.ramp(g.noise(p, 75., 4., .7), .3, .7, .75, 1.12)
    rough = g.noise(p, 3.5, 6., .7)

    trails = g.math('ADD', g.math('MULTIPLY', runs(g, u, fall, .03, 2.2), .3), g.math('MULTIPLY', runs(g, u, fall, .13, 1.5), .3))
    # A sill sends its water to its ends.
    end = g.ramp(g.math('MINIMUM', left, right), .16, .02)
    trails = g.math('ADD', trails, g.math('MULTIPLY', g.math('MULTIPLY', sill, end), g.math('MULTIPLY', runs(g, u, fall, .02, 1.9), .8)))
    # Where no rain comes the dust stays, evenly.
    dust = g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', 1., open_sky), .16), .05)
    soot = g.math('ADD', g.math('MULTIPLY', trails, g.math('ADD', g.math('MULTIPLY', open_sky, .85), .15)), dust)
    # Corners and the undersides of ledges are never wiped.
    near = g.node('AmbientOcclusion', {'Distance': .12}, samples=3).outputs['AO']
    soot = g.math('ADD', soot, g.math('MULTIPLY', g.ramp(near, .7, .3), .3))
    splash = g.math('MULTIPLY', g.ramp(g.math('ADD', z, g.math('MULTIPLY', rough, .35)), .62, .2), .55)

    north = g.ramp(g.node('SeparateXYZ', {0: g.node('NewGeometry').outputs['Normal']}).outputs[1], -.1, .8, .12, 1.)
    damp = g.ramp(g.math('ADD', z, g.math('MULTIPLY', rough, 1.6)), 3.2, .6, .25, 1.)
    # They climb from the ground in upright tongues, as far as the wall stays wet.
    tongue = g.noise(g.combine(g.math('MULTIPLY', u, 2.6), g.math('MULTIPLY', p_v, .5)), 1., 6., .7)
    algae = g.math('MULTIPLY', g.math('MULTIPLY', north, damp), g.ramp(g.math('ADD', tongue, g.math('MULTIPLY', damp, .12)), .46, .72))

    def lay(color, tint, amount):
        amount = g.math('MINIMUM', g.math('MULTIPLY', g.math('MULTIPLY', amount, pores), grime), .95)
        g.soil(amount)
        return g.mix(amount, color, linear(tint), 'MULTIPLY')
    color = lay(color, '#6f6a60', soot)
    color = lay(color, '#8a7862', splash)
    # Mostly green, reddish brown in places.
    kind = g.ramp(g.noise(p, .13, 2.), .56, .62)
    color = lay(color, '#7f8a66', g.math('MULTIPLY', algae, g.math('SUBTRACT', 1., kind)))
    color = lay(color, '#957056', g.math('MULTIPLY', algae, kind))
    if film:
        # Bare concrete darkens everywhere, most below its top and above the ground. It fades out
        # downwards without an edge and is flaked off in spots.
        crust = g.math('ADD', g.math('MULTIPLY', runs(g, u, fall, .25, 1.6), .7), g.math('MULTIPLY', runs(g, u, fall, .06, 1.1), .35))
        crust = g.math('ADD', crust, g.math('MULTIPLY', g.ramp(fall, .28, .0), .22))
        crust = g.math('ADD', crust, g.math('MULTIPLY', g.ramp(g.math('ADD', z, g.math('MULTIPLY', rough, .3)), .5, .12), .6))
        crust = g.math('ADD', crust, .16)
        film = g.math('MULTIPLY', g.ramp(g.noise(p, .17, 2.), .35, .62, .55, 1.), film)
        flaked = g.ramp(g.noise(p, 7., 7., .75), .58, .74, 1., .4)
        color = lay(color, '#59554c', g.math('MULTIPLY', g.math('MULTIPLY', crust, flaked), film))
        color = lay(color, '#59554c', g.math('MULTIPLY', runs(g, u, fall, .035, 1.8), g.math('MULTIPLY', film, .4)))
    return color


def rusted(g, color, grime, nails=0.):
    """Steel rusts where its coat ends: at the cut edge below, where drops hang longest, and at
    ``nails`` a given distance apart below the upper edge, from where the rust runs down."""
    u, _v, p = g.surface()
    fall = g.node('SeparateXYZ', {0: g.node('Attribute', attribute_name='flow').outputs['Vector']}).outputs[0]
    rise = g.node('Attribute', attribute_name='rise').outputs['Fac']
    old = max(0., min(1., 1.4*grime-.25))
    if not old:
        return color
    # It eats its way up from the cut in pits, dense at the edge and few further up, so it never has
    # an outline. How far it has come changes along the edge and not across the sheet.
    far = g.ramp(g.noise(g.combine(u, 0.), 1.3, 4., .65), .35, .75, .012, .012+.2*old)
    dense = g.ramp(g.math('DIVIDE', rise, far), 1., 0.)
    dense = g.math('MULTIPLY', dense, dense)
    pits = g.ramp(g.noise(g.combine(g.math('MULTIPLY', u, 95.), g.math('MULTIPLY', rise, 38.)), 1., 4., .7), .3, .7)
    rust = g.ramp(g.math('SUBTRACT', dense, pits), -.04, .16)
    if nails:
        off = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.math('DIVIDE', u, nails)), .5))
        row = g.math('FLOOR', g.math('DIVIDE', u, nails))
        own = g.node('TexWhiteNoise', {'W': row}, noise_dimensions='1D').outputs[0]
        long = g.math('MULTIPLY', g.math('MULTIPLY', own, own), .9*old+.05)
        wide = g.ramp(fall, 0., g.math('ADD', long, .02), .07, .16)
        trail = g.math('MULTIPLY', g.ramp(off, wide, 0.), g.ramp(fall, long, 0.))
        rust = g.math('MAXIMUM', rust, g.math('MULTIPLY', trail, g.ramp(g.noise(g.combine(g.math('MULTIPLY', u, 60.), g.math('MULTIPLY', fall, 6.)), 1., 4., .7), .25, .6, .3, .95)))
    g.soil(rust)
    # Its water stains the coat around it a little. Old rust is brown to almost black.
    color = g.mix(g.math('MULTIPLY', dense, .45*old), color, linear('#a58c74'), 'MULTIPLY')
    return g.mix(g.math('MULTIPLY', rust, .9), color, g.mix(g.noise(p, 45., 4., .7), linear('#533a2c'), linear('#2f241d')))


def overgrown(g, color, grime, edge=0.):
    """Roofs: the sun bleaches the coat, dust trails down the slope, and lichen and moss settle
    where water stays longest: at the lower edges of the courses, to the north, in patches."""
    if not grime:
        return color
    u, _v, p = g.surface()
    fall = g.node('SeparateXYZ', {0: g.node('Attribute', attribute_name='flow').outputs['Vector']}).outputs[0]
    grey = g.node('RGBToBW', {0: color}).outputs[0]
    bleached = .5*grime
    chalk = g.mix(.55, g.combine(grey, grey, grey), linear('#726e65'))
    color = g.mix(bleached, color, chalk)
    color = g.mix(g.math('MULTIPLY', runs(g, u, fall, .09, 2.5), .45*grime), color, linear('#6f6a60'), 'MULTIPLY')
    north = g.ramp(g.node('SeparateXYZ', {0: g.node('NewGeometry').outputs['Normal']}).outputs[1], -.35, .2, .15, 1.)
    # Further down more water has passed, and it dries last.
    patch = g.ramp(g.math('ADD', g.noise(p, 6., 6., .7), g.math('MULTIPLY', g.ramp(fall, .3, 5.), .22)), .48, .74)
    grown = g.math('MULTIPLY', g.math('MULTIPLY', north, patch), g.math('ADD', .5, g.math('MULTIPLY', edge, .6)))
    fine = g.ramp(g.noise(p, 38., 4., .7), .3, .6, .25, 1.)
    moss = g.math('MINIMUM', g.math('MULTIPLY', g.math('MULTIPLY', grown, fine), 1.5*grime), .8)
    color = g.mix(moss, color, linear('#4f523c'))
    g.soil(g.math('MAXIMUM', moss, bleached))
    spots = g.math('MULTIPLY', g.ramp(g.node('TexVoronoi', {'Vector': p, 'Scale': 13.}).outputs['Distance'], .24, .14), g.ramp(g.noise(p, 1.9, 4.), .5, .62))
    return g.mix(g.math('MULTIPLY', g.math('MULTIPLY', spots, north), .5*grime), color, linear('#a09f8e'))


def make(key):
    kind, *rest = key
    g = Graph(' '.join(map(str, key)))
    return globals().get('_'+kind.replace(' ', '_'), _plain)(g, kind, *rest)


def picture(path):
    """A printed sign from an image file."""
    g = Graph(path.name)
    return g.finish(g.node('TexImage', image=bpy.data.images.load(str(path))).outputs[0], .5)


def _tones(color, low, high):
    return linear(color, low), linear(color, high)


def _mortar(g, _, color, grime):
    u, v, p = g.surface()
    base = g.mix(g.noise(p, .8, 4.), *_tones(color, .9, 1.06))
    base = g.mix(g.math('MULTIPLY', g.noise(p, 260., 2.), .35), base, linear(color, .55))
    # Sprayed grains on a wall that a trowel levelled by hand.
    normal = relief(g, (g.noise(p, 170., 3., .7), 4.5), (g.noise(p, 45., 3., .6), 3.), (g.noise(p, 2.2, 2.), 7.))
    return g.finish(weathered(g, base, grime), .93, normal)


def _stucco(g, _, color, grime):
    """Mortar thrown on in lumps and pressed a little: dust stays between them."""
    _u, _v, p = g.surface()
    lumps = g.ramp(g.noise(p, 62., 4., .62), .36, .62)
    base = g.mix(g.noise(p, .8, 4.), *_tones(color, .92, 1.05))
    base = g.mix(g.math('MULTIPLY', g.math('SUBTRACT', 1., lumps), .3+.35*grime), base, linear(color, .45))
    normal = relief(g, (lumps, 5.), (g.noise(p, 170., 3., .7), 2.), (g.noise(p, 1.7, 2.), 8.))
    return g.finish(weathered(g, base, grime), .93, normal)


def _siding(g, _, color, pattern, grime):
    u, v, p = g.surface()
    uv = g.combine(u, v)
    a, b = _tones(color, .97, 1.02)
    panel, _f = g.bricks(uv, 3.03, .455, .0, a, b, a, .0)
    lap = g.math('FRACT', g.math('DIVIDE', v, .455))
    joint = g.math('LESS_THAN', lap, .011)
    if pattern == 'lines':
        wave = g.math('FRACT', g.math('DIVIDE', v, .0228))
        height = g.math('ADD', g.ramp(wave, 0., .3), g.math('MULTIPLY', g.noise(g.combine(g.math('MULTIPLY', u, 25.), g.math('MULTIPLY', v, 90.)), 1., 3.), .5))
        dark = g.math('MULTIPLY', g.ramp(wave, .22, .0), .4)
        depth = .004
    else:
        width, row, gap = {'tile': (.2275, .0455, .004), 'brick': (.21, .065, .007), 'stone': (.26, .035, .003), 'wood': (1.82, .1517, .004),
                           'plain': (3.03, .455, .003), 'panel': (.606, 3.03, .012)}[pattern]
        low, high = {'tile': (.88, 1.08), 'brick': (.74, 1.15), 'stone': (.5, 1.5), 'wood': (.78, 1.18), 'plain': (.98, 1.02), 'panel': (.97, 1.03)}[pattern]
        tone, fac = g.bricks(uv, width, row, gap, *_tones(color, low, high), linear(color, .8), 0. if pattern in ('plain', 'panel') else .5)
        if pattern == 'wood':
            grain = g.noise(g.combine(g.math('MULTIPLY', u, 2.5), g.math('MULTIPLY', v, 60.)), 1., 5., .6)
            tone = g.mix(.6, tone, g.mix(grain, *_tones(color, .6, 1.35)))
        panel = g.mix(.85, panel, tone)
        # Blocks of a stone pattern stand out differently.
        rise = g.node('RGBToBW', {0: tone}).outputs[0] if pattern == 'stone' else .5
        height = g.math('ADD', g.math('SUBTRACT', 1., fac), g.math('ADD', g.math('MULTIPLY', rise, 1.5 if pattern == 'stone' else 0.), g.math('MULTIPLY', g.noise(p, 28. if pattern == 'panel' else 90., 3.), 2.2 if pattern == 'panel' else .25)))
        dark, depth = g.math('MULTIPLY', fac, .35), .006 if pattern in ('stone', 'panel') else .0035
    if pattern == 'panel':
        joint = 0.
    shade = g.math('MAXIMUM', dark, g.math('MULTIPLY', joint, .55))
    base = g.mix(shade, panel, linear(color, .4))
    # Vertical sealing between boards.
    seal = g.math('LESS_THAN', g.math('ABSOLUTE', g.math('SUBTRACT', g.math('MULTIPLY', g.math('FRACT', g.math('DIVIDE', g.math('ADD', u, 1.1), 3.03)), 3.03), 1.5)), .005)
    base = g.mix(seal, base, linear(color, .8))
    height = g.math('SUBTRACT', height, g.math('MULTIPLY', g.math('MAXIMUM', joint, seal), 2.))
    return g.finish(weathered(g, base, grime), .62, g.bump(height, depth, .9))


def _boards(g, _, color, grime):
    """Overlapping boards, bleached and dark in turn."""
    u, v, p = g.surface()
    tone, fac = g.bricks(g.combine(u, v), 1.82, .18, .002, *_tones(color, .7, 1.25), linear(color, .4), .37)
    grain = g.noise(g.combine(g.math('MULTIPLY', u, 2.), g.math('MULTIPLY', v, 70.)), 1., 5., .65)
    tone = g.mix(.55, tone, g.mix(grain, *_tones(color, .5, 1.5)))
    lap = g.math('FRACT', g.math('DIVIDE', v, .18))
    tone = g.mix(g.math('LESS_THAN', lap, .06), tone, linear(color, .25))
    return g.finish(weathered(g, tone, grime), .9, g.bump(g.math('SUBTRACT', 1., lap), .014, .9))


def _facing(g, _, color, pattern, grime):
    """Ceramic tiles set in mortar, without the joints of boards."""
    u, v, p = g.surface()
    width, row, offset = {'brick': (.237, .07, .5), 'square': (.0975, .0475, 0.)}[pattern]
    tone, fac = g.bricks(g.combine(u, v), width, row, .007 if pattern == 'brick' else .004, *(_tones(color, .7, 1.25) if pattern == 'brick' else _tones(color, .86, 1.1)), linear('#a39d92'), offset)
    # Tiles are pressed in one by one.
    step = g.node('RGBToBW', {0: g.bricks(g.combine(u, v), width, row, .004, (0., 0., 0., 1.), (1., 1., 1., 1.), (.5, .5, .5, 1.), offset)[0]}).outputs[0]
    rough = g.math('ADD', .4, g.math('MULTIPLY', fac, .45))
    return g.finish(weathered(g, tone, grime), rough, relief(g, (fac, -4.), (step, 1.5), (g.noise(p, 40., 4., .6), 2.5 if pattern == 'brick' else 1.)))


def _tin(g, _, color, grime):
    """Painted steel: the paint fades and rust comes through from the edges."""
    _u, _v, p = g.surface()
    base = g.mix(g.noise(p, 2.5, 5.), *_tones(color, .92, 1.06))
    return g.finish(rusted(g, weathered(g, base, .6*grime), grime), .5, sheet(g, 3.), Metallic=.1)


def _ribs(g, _, color, grime):
    """Upright ribs of sheet metal, nailed in every second valley."""
    u, v, p = g.surface()
    wave = g.math('FRACT', g.math('DIVIDE', u, .065))
    base = g.mix(g.noise(p, 1.2, 4.), *_tones(color, .9, 1.08))
    base = g.mix(g.math('MULTIPLY', g.ramp(wave, .3, .1), .45), base, linear(color, .45))
    return g.finish(rusted(g, weathered(g, base, grime), grime, .13), .5, sheet(g, 5., (g.ramp(wave, .1, .35), 8.)), Metallic=.15)


def _seam(g, _, color, grime=0.):
    """Sheets of a metal roof; the seams between them are built (`roofing.py`)."""
    _u, _v, p = g.surface()
    base = g.mix(g.noise(p, .7, 4.), *_tones(color, .9, 1.1))
    base = rusted(g, overgrown(g, base, grime*.7), grime-.1)
    return g.finish(base, .42+.3*grime, sheet(g, 9.), Metallic=.3*(1-grime))


def _deck(g, _, color, grime=0.):
    """Sheets a metre wide, sealed over each other on a flat roof. Dust is washed against the
    seams and the foot of the walls, and lies in rings where water stood."""
    u, v, p = g.surface()
    tone, _f = g.bricks(g.combine(u, v), 8., 1., 0., *_tones(color, .96, 1.03), linear(color), .3)
    seam = g.math('MULTIPLY', g.math('FRACT', v), 1.)
    line = g.ramp(seam, .012, .004)
    beside = g.math('MULTIPLY', g.ramp(seam, .16, .0), g.ramp(g.noise(p, 5., 5., .7), .3, .7))
    foot = g.math('MULTIPLY', g.ramp(g.node('AmbientOcclusion', {'Distance': .45}, samples=3).outputs['AO'], .98, .6), g.ramp(g.noise(p, 4., 6., .7), .25, .65))
    # Hollows of a few centimetres fill after rain; each time the edge of the water leaves its dust.
    hollow = g.noise(p, .33, 2., .4)
    pond = g.math('MULTIPLY', g.ramp(hollow, .62, .66), .25)
    for level in (.62, .66, .69):
        pond = g.math('ADD', pond, g.math('MULTIPLY', g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', hollow, level)), .006, .0), .3))
    dust = g.math('MINIMUM', g.math('ADD', g.math('ADD', g.math('MULTIPLY', beside, .35), g.math('MULTIPLY', foot, .8)), pond), .85)
    dust = g.math('MULTIPLY', dust, .35+.5*grime)
    g.soil(dust)
    tone = g.mix(dust, tone, linear('#5f594e'))
    return g.finish(g.mix(g.math('MULTIPLY', line, .5), tone, linear(color, .5)), .8, sheet(g, 12., (g.ramp(seam, .0, .02), 2.5)))


def _slate(g, _, color, grime=0.):
    u, v, p = g.surface()
    uv = g.combine(u, v)
    tone, fac = g.bricks(uv, .455, .182, .0025, *_tones(color, .82, 1.12), linear(color, .4), .5)
    tone = g.mix(g.math('MULTIPLY', g.noise(p, .5, 5.), .5), tone, linear(color, 1.1))
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 400., 2.), .2), tone, linear('#8a8783', .6))
    step = g.math('FRACT', g.math('DIVIDE', v, .182))
    tone = overgrown(g, tone, grime, g.ramp(step, .4, .04))
    tone = g.mix(g.math('LESS_THAN', step, .035), tone, linear(color, .22))
    return g.finish(tone, .8, g.bump(g.math('SUBTRACT', 1., step), .007, 1.))


def _tile(g, _, color, grime=0.):
    u, v, p = g.surface()
    tone, fac = g.bricks(g.combine(u, v), .3, .28, .003, *_tones(color, .8, 1.25), linear(color, .4), .0)
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 1.5, 5.), .6), tone, linear('#6e6a5d'))
    step = g.math('FRACT', g.math('DIVIDE', v, .28))
    wave = g.math('SINE', g.math('MULTIPLY', u, 20.94))
    tone = overgrown(g, tone, grime*.8, g.ramp(wave, .2, -.9))
    tone = g.mix(g.math('LESS_THAN', step, .05), tone, linear(color, .2))
    return g.finish(tone, .7, g.bump(g.math('ADD', g.math('MULTIPLY', wave, .8), g.math('SUBTRACT', 1., step)), .018, 1.))


def _slabs(g, _, color, grime=0.):
    """Slabs that lie there one by one: only their colour and their skin are left to draw."""
    _u, _v, p = g.surface()
    tone = g.mix(g.noise(p, 5., 2.), *_tones(color, .84, 1.12))
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 400., 2.), .25), tone, linear('#8a8783', .6))
    return g.finish(overgrown(g, tone, grime, .4), .8, relief(g, (g.noise(p, 220., 3., .7), 1.2), (g.noise(p, 8., 3.), 2.)))


def _kawara(g, _, color, grime=0., of=''):
    """Clay tiles, in courses or at the ``edge`` of a slope."""
    _u, _v, p = g.surface()
    tone = g.mix(g.noise(p, 3.4, 2.), *_tones(color, .8, 1.2))
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 1.5, 5.), .35), tone, linear('#6e6a5d'))
    return g.finish(overgrown(g, tone, grime*.8, .5), .55, relief(g, (g.noise(p, 90., 3.), .8), (g.noise(p, 6., 3.), 2.5)))


def _metal(g, _, color, worn=0.):
    """Coated aluminium: with the years it turns dull and chalky."""
    _u, _v, p = g.surface()
    base = g.mix(g.noise(p, 3., 4.), *_tones(color, .88, 1.05))
    return g.finish(weathered(g, base, worn*.8), .38+.25*worn, sheet(g, 2.5), Metallic=.35-.25*worn)


def _iron(g, *_):
    u, v, p = g.surface()
    cells = g.node('TexVoronoi', {'Vector': p, 'Scale': 28.}, distance='CHEBYCHEV').outputs['Distance']
    return g.finish(g.mix(g.ramp(cells, .3, .5), linear('#6f6a63'), linear('#3a3735')), .5, g.bump(g.ramp(cells, .5, .35), .005), Metallic=.4)


def _concrete(g, _, color, grime):
    u, v, p = g.surface()
    base = g.mix(g.noise(p, 1.6, 6., .65), *_tones(color, .86, 1.08))
    base = g.mix(g.math('MULTIPLY', g.noise(p, 140., 2.), .4), base, linear(color, .7))
    holes = pores(g, p, 38., .25)
    base = g.mix(g.math('MULTIPLY', holes, .6), base, linear(color, .3))
    normal = relief(g, (g.noise(p, 120., 4., .65), 2.5), (g.noise(p, 9., 4., .6), 4.), (holes, -3.))
    return g.finish(weathered(g, base, min(1., grime+.15), .7), .9, normal)


def _block(g, _, color, grime):
    """Blocks of crushed stone and little cement: open pores, worn edges, joints struck back,
    and none laid quite flush with the next."""
    u, v, p = g.surface()
    # Broken edges.
    shake = g.math('MULTIPLY', g.math('SUBTRACT', g.noise(p, 60., 4., .65), .5), .011)
    uv = g.combine(g.math('ADD', u, shake), g.math('ADD', g.math('SUBTRACT', v, .07), shake))
    tone, joint = g.bricks(uv, .4, .2, .005, *_tones(color, .7, .98), linear(color, .62), 0., .35)
    step, _f = g.bricks(uv, .4, .2, .005, (0., 0., 0., 1.), (1., 1., 1., 1.), (.5, .5, .5, 1.), 0., .35)
    step = g.node('RGBToBW', {0: step}).outputs[0]
    grain, crumbs, holes = g.noise(p, 190., 3., .7), g.noise(p, 62., 4., .7), pores(g, p, 160., .6)
    # The stones that close a wall at its top are cast finer.
    fine = g.node('SeparateXYZ', {0: g.node('NewGeometry').outputs['True Normal']}).outputs[2]
    fine = g.ramp(fine, .8, .95, 1., .3)
    crumbs = g.math('ADD', .5, g.math('MULTIPLY', g.math('SUBTRACT', crumbs, .5), fine))
    holes = g.math('MULTIPLY', holes, fine)
    layers = [(grain, g.math('MULTIPLY', 3.5, fine)), (crumbs, 7.), (holes, -4.), (joint, -7.), (step, 3.)]
    if color == '#9a8674':
        # Split ribs.
        rib = g.math('FRACT', g.math('DIVIDE', u, .0333))
        layers.append((g.ramp(rib, .1, .35), 8.))
        tone = g.mix(g.ramp(rib, .3, .05), tone, linear(color, .5))
    # Single stones are lighter and darker than the cement.
    tone = g.mix(g.math('MULTIPLY', g.ramp(grain, .5, .68), .5), tone, linear(color, .48))
    tone = g.mix(g.math('MULTIPLY', g.ramp(crumbs, .55, .72), .35), tone, linear(color, 1.15))
    tone = g.mix(g.math('MULTIPLY', holes, .5), tone, linear(color, .35))
    return g.finish(weathered(g, tone, min(1., .25+grime), 1.), .95, relief(g, *layers))


def _asphalt(g, _, tone):
    u, v, p = g.surface()
    base = {'': '#525250', 'dark': '#474746', 'light': '#5e5d5a', 'new': '#3f3f3f'}[tone]
    grain = g.node('TexVoronoi', {'Vector': p, 'Scale': 130.})
    level = g.node('RGBToBW', {0: grain.outputs['Color']}).outputs[0]
    color = g.mix(level, *_tones(base, .5, 1.5))
    # Drops of oil below the engines of those who stopped here.
    drop = g.node('TexVoronoi', {'Vector': p, 'Scale': .9})
    here = g.math('GREATER_THAN', g.node('RGBToBW', {0: drop.outputs['Color']}).outputs[0], .62)
    size = g.math('ADD', drop.outputs['Distance'], g.math('MULTIPLY', g.noise(p, 14., 4., .7), .1))
    color = g.mix(g.math('MULTIPLY', g.math('MULTIPLY', here, g.ramp(size, .16, .06)), .5), color, linear(base, .4))
    height = g.math('MULTIPLY', grain.outputs['Distance'], -1.)
    if tone in ('', 'light'):
        wander = g.vector('ADD', p, g.node('TexNoise', {'Vector': p, 'Scale': 2.5, 'Detail': 5.}).outputs['Color'])
        edge = g.node('TexVoronoi', {'Vector': wander, 'Scale': .8}, feature='DISTANCE_TO_EDGE').outputs[0]
        crack = g.math('MULTIPLY', g.math('LESS_THAN', edge, g.math('MULTIPLY', g.noise(p, 5., 2.), .005)), g.ramp(g.noise(p, .22, 2.), .4, .55))
        color = g.mix(crack, color, linear('#33312f'))
        height = g.math('SUBTRACT', height, g.math('MULTIPLY', crack, 2.))
    return g.finish(color, .9, g.bump(height, .003, .8))


def _paintline(g, *_):
    _u, _v, p = g.surface()
    worn = g.math('MAXIMUM', g.ramp(g.noise(p, 9., 6., .75), .5, .62), g.ramp(g.noise(p, 170., 2.), .55, .7))
    paint = g.node('BsdfDiffuse', {'Color': linear('#cfcdc4')}).outputs[0]
    clear = g.node('BsdfTransparent').outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: worn, 1: paint, 2: clear}).outputs[0])
    return g.material


def _soil(g, _, kind):
    _u, _v, p = g.surface()
    stones = g.node('TexVoronoi', {'Vector': p, 'Scale': 45. if kind == 'gravel' else 60.})
    level = g.node('RGBToBW', {0: stones.outputs['Color']}).outputs[0]
    if kind == 'gravel':
        color = g.mix(level, linear('#6a6864'), linear('#b4b1aa'))
        return g.finish(color, .9, g.bump(g.math('MULTIPLY', stones.outputs['Distance'], -1.), .02))
    if kind == 'tilled':
        clods = relief(g, (g.noise(p, 26., 5., .7), 14.), (g.noise(p, 7., 3.), 12.))
        return g.finish(g.mix(level, linear('#4f4031'), linear('#6d5b46')), .97, clods)
    if kind == 'field':
        color = g.mix(g.noise(p, .06, 6., .65), linear('#4a5236'), linear('#6f6c4c'))
        return g.finish(g.mix(level, color, linear('#5a5f3e')), .95)
    # Trodden earth with grit, dry on top; moss and seedlings hold on to its hollows.
    color = g.mix(level, linear('#6c6455'), linear('#8a8170'))
    grit = g.node('TexVoronoi', {'Vector': p, 'Scale': 19.})
    color = g.mix(g.math('MULTIPLY', g.math('LESS_THAN', grit.outputs['Distance'], .16), .6), color, g.mix(g.node('RGBToBW', {0: grit.outputs['Color']}).outputs[0], linear('#77726a'), linear('#aaa598')))
    hollow = g.noise(p, 11., 6., .72)
    moss = g.math('MULTIPLY', g.ramp(hollow, .56, .44), g.ramp(g.noise(p, .7, 3.), .3, .62, .15, .75))
    color = g.mix(moss, color, g.mix(level, linear('#5d5f44'), linear('#77775a')))
    return g.finish(color, .97, relief(g, (hollow, 16.), (g.noise(p, 60., 4., .7), 5.)))


def _tiles(g, _, color):
    u, v, p = g.surface()
    tone, fac = g.bricks(g.combine(u, v), .3, .3, .005, *_tones(color, .86, 1.06), linear(color, .45), 0.)
    # Trodden dirt keeps to the edges, where nobody walks, and to old spills.
    near = g.ramp(g.node('AmbientOcclusion', {'Distance': .5}, samples=3).outputs['AO'], .95, .5)
    edge = g.math('MULTIPLY', near, g.ramp(g.noise(p, 6., 6., .7), .3, .7))
    # What is swept into the joints stays there.
    wear = g.math('MULTIPLY', fac, .5)
    gum = g.math('MULTIPLY', g.math('LESS_THAN', g.node('TexVoronoi', {'Vector': p, 'Scale': 1.6}).outputs['Distance'], .035), .5)
    dirt = g.math('MINIMUM', g.math('ADD', g.math('ADD', g.math('MULTIPLY', edge, .7), wear), gum), .85)
    tone = g.mix(dirt, tone, linear('#6d675c'), 'MULTIPLY')
    return g.finish(tone, .6, g.bump(g.math('MULTIPLY', fac, -1.), .003))


def _plain(g, kind, color='#808080', grime=0.):
    rough = {'plastic': .45, 'paint': .6, 'rubber': .5, 'ceramic': .2, 'stone': .3, 'cloth': .95, 'room': 1.}.get(kind, .6)
    _u, _v, p = g.surface()
    return g.finish(weathered(g, g.mix(g.noise(p, 2., 4.), *_tones(color, .9, 1.05)), grime), rough, sheet(g, 1.5))


def _net(g, _, color):
    """Threads with holes between them: nearby one sees through it."""
    u, v, _p = g.surface()
    holes = g.math('MULTIPLY', *(g.math('LESS_THAN', g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.math('DIVIDE', x, .018)), .5)), .34) for x in (u, v)))
    s = g.node('BsdfPrincipled', {'Base Color': linear(color), 'Roughness': .7}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: holes, 1: s, 2: g.node('BsdfTransparent').outputs[0]}).outputs[0])
    return g.material


def _bag(g, _, color):
    """Thin film with folds; what is inside shows as a darker cloud."""
    _u, _v, p = g.surface()
    tone = g.mix(g.ramp(g.noise(p, 9., 3.), .42, .62), *_tones(color, .62, 1.))
    folds = relief(g, (g.noise(p, 26., 4., .6), 16.), (g.noise(p, 9., 2.), 20.))
    s = g.node('BsdfPrincipled', {'Base Color': tone, 'Roughness': .28, 'Normal': folds}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: .3, 1: s, 2: g.node('BsdfTranslucent', {'Color': tone}).outputs[0]}).outputs[0])
    return g.material


def _panel(g, _, color):
    """Solar cells behind glass."""
    u, v, p = g.surface()
    tone, fac = g.bricks(g.combine(u, v), .16, .16, .003, *_tones(color, .9, 1.15), linear('#565b63'), 0.)
    return g.finish(tone, .12, Coat_Weight=1., Coat_Roughness=.03)


def _door(g, _, color):
    u, v, p = g.surface()
    grain = g.noise(g.combine(g.math('MULTIPLY', u, 45.), g.math('MULTIPLY', v, 2.5)), 1., 5., .6)
    return g.finish(g.mix(grain, *_tones(color, .6, 1.5)), .45)


def _mirror(g, *_):
    return g.finish(linear('#dfe5e8'), .03, Metallic=1.)


def _car(g, _, color):
    return g.finish(linear(color), .32, Coat_Weight=1., Coat_Roughness=.03, Metallic=.0 if color == '#e4e4e2' else .35)


def _tarp(g, _, color):
    """Coated cloth over a frame, creased and faded where the sun reaches it."""
    p = g.surface()[2]
    up = g.node('SeparateXYZ', {0: g.node('NewGeometry').outputs['Normal']}).outputs[2]
    tone = g.mix(g.math('MULTIPLY', g.ramp(up, 0., .8), .35), g.mix(g.noise(p, 5., 4.), *_tones(color, .85, 1.08)), linear('#c9cbc8'))
    return g.finish(tone, .42, relief(g, (g.noise(p, 9., 3.), 6.), (g.noise(p, 400., 2.), .2)), Metallic=.25)


def _tyre(g, _, color):
    return g.finish(linear(color), .85)


def _headlamp(g, *_):
    return g.finish(linear('#c9ced2'), .08, Metallic=.6, Coat_Weight=1.)


def _lamp(g, _, color):
    return g.finish(linear(color), .3, Emission_Color=linear(color), Emission_Strength=.05)


def _glass(g, _, kind):
    if kind == 'dark':
        return g.finish(linear('#1a1d1f'), .1)
    _u, _v, p = g.surface()
    fresnel = g.node('Fresnel', {'IOR': 1.62})
    if kind == 'frosted':
        normal = g.bump(g.node('TexVoronoi', {'Vector': p, 'Scale': 130.}, feature='SMOOTH_F1').outputs[0], .004)
        through = g.node('BsdfPrincipled', {'Base Color': linear('#a9b3b0'), 'Roughness': .3, 'Transmission Weight': .85, 'Normal': normal}).outputs[0]
    else:
        # Panes are never perfectly flat.
        normal = g.bump(g.noise(p, .9, 1.), .004)
        through = g.node('BsdfTransparent', {'Color': (.72, .78, .77, 1)}).outputs[0]
    mirror = g.node('BsdfGlossy', {'Color': (.95, .97, 1, 1), 'Roughness': .01 if kind == 'clear' else .2, 'Normal': normal}).outputs[0]
    g.set(fresnel.inputs['Normal'], normal)
    share = g.math('MINIMUM', g.math('MULTIPLY', fresnel.outputs[0], 1.8), 1.)
    g.set(g.out.inputs[0], g.node('MixShader', {0: share, 1: through, 2: mirror}).outputs[0])
    return g.material


def _car_glass(g, *_):
    return g.finish(linear('#0c0f10'), .02, Coat_Weight=1.)


def _see(g, color, share, rough=.8):
    solid = g.node('BsdfPrincipled', {'Base Color': color, 'Roughness': rough}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: share, 1: g.node('BsdfTransparent').outputs[0], 2: solid}).outputs[0])
    return g.material


def _screen(g, *_):
    return _see(g, linear('#262829'), .52)


def _lace(g, _, color):
    return _see(g, linear(color), .8)


def _sheet(g, _, color):
    n = g.node('BsdfTranslucent', {'Color': linear(color)}).outputs[0]
    s = g.node('BsdfPrincipled', {'Base Color': linear(color), 'Roughness': .25}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: .45, 1: n, 2: s}).outputs[0])
    return g.material


def _leaf(g, *_):
    """The colour comes with each leaf. No two plants of a kind are quite the same green, and the
    whole crown turns to the light more than the single leaf does."""
    tone = g.node('Attribute', attribute_name='tone').outputs['Color']
    own = g.node('ObjectInfo').outputs['Random']
    tone = g.node('HueSaturation', {'Hue': g.math('ADD', .488, g.math('MULTIPLY', own, .024)), 'Saturation': g.ramp(g.math('FRACT', g.math('MULTIPLY', own, 7.3)), 0., 1., .78, 1.05),
                                    'Value': g.ramp(g.math('FRACT', g.math('MULTIPLY', own, 13.7)), 0., 1., .86, 1.14), 'Color': tone}).outputs[0]
    turned = g.node('VectorTransform', {'Vector': g.node('Attribute', attribute_name='towards').outputs['Vector']}, vector_type='NORMAL', convert_from='OBJECT', convert_to='WORLD').outputs[0]
    normal = g.vector('NORMALIZE', g.vector('ADD', turned, g.node('NewGeometry').outputs['Normal']))
    n = g.node('BsdfTranslucent', {'Color': tone}).outputs[0]
    s = g.node('BsdfPrincipled', {'Base Color': tone, 'Roughness': .5, 'Specular IOR Level': .35, 'Normal': normal}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: .7, 1: n, 2: s}).outputs[0])
    return g.material


def _bark(g, _, color):
    _u, _v, p = g.surface()
    return g.finish(g.mix(g.noise(p, 25., 5.), *_tones(color, .5, 1.3)), .95, g.bump(g.noise(p, 40., 4.), .01))


def sky(sun_elevation, sun_heading, clouds, strength):
    world = bpy.context.scene.world or bpy.data.worlds.new('Sky')
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    new = tree.nodes.new
    out, back, air = new('ShaderNodeOutputWorld'), new('ShaderNodeBackground'), new('ShaderNodeTexSky')
    air.sky_type = 'NISHITA'
    air.sun_elevation, air.sun_rotation = sun_elevation, sun_heading
    air.sun_intensity, air.sun_size = .45, .0095
    air.air_density, air.dust_density, air.ozone_density = 1., 1.2, 1.2
    where, split = new('ShaderNodeTexCoord'), new('ShaderNodeSeparateXYZ')
    link = tree.links.new
    link(where.outputs['Generated'], split.inputs[0])
    # Clouds lie on a flat layer above the town.
    def calc(op, a, b):
        n = new('ShaderNodeMath')
        n.operation = op
        for i, x in enumerate((a, b)):
            link(x, n.inputs[i]) if isinstance(x, bpy.types.NodeSocket) else setattr(n.inputs[i], 'default_value', x)
        return n.outputs[0]
    up = calc('ADD', calc('MAXIMUM', split.outputs[2], 0.), .12)
    flat = new('ShaderNodeCombineXYZ')
    link(calc('DIVIDE', split.outputs[0], up), flat.inputs[0])
    link(calc('DIVIDE', split.outputs[1], up), flat.inputs[1])
    noise = new('ShaderNodeTexNoise')
    link(flat.outputs[0], noise.inputs['Vector'])
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = .75, 9.
    noise.inputs['Roughness'].default_value, noise.inputs['Distortion'].default_value = .56, .3
    cover = new('ShaderNodeMapRange')
    cover.interpolation_type = 'SMOOTHSTEP'
    link(noise.outputs[0], cover.inputs[0])
    cover.inputs[1].default_value, cover.inputs[2].default_value = .72-.45*clouds, 1.02-.45*clouds
    mix = new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    link(cover.outputs[0], mix.inputs[0])
    link(air.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (7.4, 7.4, 7.5, 1)
    link(mix.outputs[2], back.inputs[0])
    back.inputs[1].default_value = strength
    link(back.outputs[0], out.inputs[0])
