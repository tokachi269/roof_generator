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
        self._uv = None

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
        """Position on the surface: along the horizontal, and up the slope."""
        if self._uv is None:
            g = self.node('NewGeometry')
            across = self.vector('NORMALIZE', self.vector('CROSS_PRODUCT', (0, 0, 1), g.outputs['True Normal']))
            up = self.vector('CROSS_PRODUCT', g.outputs['True Normal'], across)
            p = g.outputs['Position']
            self._uv = self.vector('DOT_PRODUCT', p, across), self.vector('DOT_PRODUCT', p, up), p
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

    def finish(self, color, rough=.6, normal=None, **more):
        n = self.node('BsdfPrincipled', {'Base Color': color, 'Roughness': rough, **{k.replace('_', ' '): v for k, v in more.items()}})
        if normal is not None:
            self.set(n.inputs['Normal'], normal)
        self.set(self.out.inputs[0], n.outputs[0])
        return self.material


def weathered(g, color, grime):
    """Dirt: soot runs down in streaks, rain splashes from below, shade stays dark."""
    if not grime:
        return color
    u, v, p = g.surface()
    streak = g.noise(g.combine(g.math('MULTIPLY', u, 16.), g.math('MULTIPLY', v, .5)), 1., 6., .7)
    patch = g.noise(p, .55, 3.)
    streak = g.math('MULTIPLY', g.math('MULTIPLY', g.ramp(streak, .5, .85), .6), g.ramp(patch, .4, .7))
    z = g.node('SeparateXYZ', {0: p}).outputs[2]
    splash = g.math('MULTIPLY', g.ramp(g.math('ADD', z, g.math('MULTIPLY', g.noise(p, 6., 4.), .5)), 1.05, .3), .7)
    near = g.node('AmbientOcclusion', {'Distance': .35}, samples=4, only_local=False).outputs['AO']
    shade = g.math('MULTIPLY', g.ramp(near, .75, .25), .8)
    dirt = g.math('MINIMUM', g.math('MULTIPLY', g.math('ADD', g.math('ADD', streak, splash), shade), grime), .8)
    return g.mix(dirt, color, linear('#4a463d'))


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
    normal = g.bump(g.noise(p, 170., 3., .7), .0045, .9)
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


def _ribs(g, _, color, grime):
    """Upright ribs of sheet metal."""
    u, v, p = g.surface()
    wave = g.math('FRACT', g.math('DIVIDE', u, .06))
    base = g.mix(g.noise(p, 1.2, 4.), *_tones(color, .9, 1.08))
    base = g.mix(g.math('MULTIPLY', g.ramp(wave, .3, .1), .45), base, linear(color, .45))
    rust = g.math('MULTIPLY', g.ramp(g.noise(p, 2.2, 6., .7), .62, .78), g.math('MINIMUM', g.math('MULTIPLY', grime, .7), 1.))
    base = g.mix(rust, base, linear('#5f3b26'))
    return g.finish(weathered(g, base, grime), .5, g.bump(g.ramp(wave, .1, .35), .009, .9), Metallic=.15)


def _seam(g, _, color):
    """Metal roof with standing seams along the slope."""
    u, v, p = g.surface()
    wave = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.math('DIVIDE', u, .333)), .5))
    line = g.ramp(wave, .47, .49)
    base = g.mix(g.noise(p, .7, 4.), *_tones(color, .9, 1.1))
    return g.finish(g.mix(line, base, linear(color, .6)), .42, g.bump(line, .025, 1.), Metallic=.3)


def _deck(g, _, color):
    """Sealed sheet of a flat roof."""
    u, v, p = g.surface()
    return g.finish(g.mix(g.noise(p, .8, 6., .7), *_tones(color, .7, 1.1)), .85)


def _slate(g, _, color):
    u, v, p = g.surface()
    uv = g.combine(u, v)
    tone, fac = g.bricks(uv, .455, .182, .0025, *_tones(color, .78, 1.2), linear(color, .3), .5)
    tone = g.mix(g.math('MULTIPLY', g.noise(p, .5, 5.), .5), tone, linear(color, 1.2))
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 400., 2.), .2), tone, linear('#8a8783', .6))
    step = g.math('FRACT', g.math('DIVIDE', v, .182))
    tone = g.mix(g.math('LESS_THAN', step, .035), tone, linear(color, .22))
    return g.finish(tone, .8, g.bump(g.math('SUBTRACT', 1., step), .007, 1.))


def _tile(g, _, color):
    u, v, p = g.surface()
    tone, fac = g.bricks(g.combine(u, v), .3, .28, .003, *_tones(color, .8, 1.25), linear(color, .4), .0)
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 1.5, 5.), .6), tone, linear('#6e6a5d'))
    step = g.math('FRACT', g.math('DIVIDE', v, .28))
    wave = g.math('SINE', g.math('MULTIPLY', u, 20.94))
    tone = g.mix(g.math('LESS_THAN', step, .05), tone, linear(color, .2))
    return g.finish(tone, .7, g.bump(g.math('ADD', g.math('MULTIPLY', wave, .8), g.math('SUBTRACT', 1., step)), .018, 1.))


def _metal(g, _, color):
    _u, _v, p = g.surface()
    return g.finish(g.mix(g.noise(p, 3., 4.), *_tones(color, .88, 1.05)), .38, Metallic=.35)


def _iron(g, *_):
    u, v, p = g.surface()
    n = g.node('NewGeometry')
    cells = g.node('TexVoronoi', {'Vector': p, 'Scale': 28.}, distance='CHEBYCHEV').outputs['Distance']
    return g.finish(g.mix(g.ramp(cells, .3, .5), linear('#6f6a63'), linear('#3a3735')), .5, g.bump(g.ramp(cells, .5, .35), .005), Metallic=.4)


def _concrete(g, _, color, grime):
    u, v, p = g.surface()
    base = g.mix(g.noise(p, 1.6, 6., .65), *_tones(color, .72, 1.12))
    base = g.mix(g.math('MULTIPLY', g.noise(p, 140., 2.), .4), base, linear(color, .7))
    blot = g.math('MULTIPLY', g.ramp(g.noise(p, .9, 6., .7), .5, .75), min(1., grime+.15))
    base = g.mix(blot, base, linear(color, .42))
    return g.finish(base, .9, g.bump(g.noise(p, 120., 3.), .002, .7))


def _block(g, _, color, grime):
    u, v, p = g.surface()
    uv = g.combine(u, g.math('SUBTRACT', v, .07))
    tone, fac = g.bricks(uv, .4, .2, .005, *_tones(color, .84, 1.1), linear(color, .75), 0., .2)
    if color == '#9a8674':
        # Split ribs.
        rib = g.math('FRACT', g.math('DIVIDE', u, .0333))
        height = g.math('ADD', g.ramp(rib, .1, .35), g.math('MULTIPLY', g.noise(p, 60., 3.), .8))
        tone = g.mix(g.ramp(rib, .3, .05), tone, linear(color, .5))
        depth = .008
    else:
        height, depth = g.noise(p, 150., 3.), .003
    tone = g.mix(g.math('MULTIPLY', g.noise(p, 180., 2.), .4), tone, linear(color, .6))
    height = g.math('SUBTRACT', height, g.math('MULTIPLY', fac, 1.5))
    z = g.node('SeparateXYZ', {0: p}).outputs[2]
    streak = g.noise(g.combine(g.math('MULTIPLY', u, 5.), g.math('MULTIPLY', v, .6)), 1., 5., .65)
    # Water runs from the top, moss grows from the ground.
    black = g.math('MULTIPLY', g.ramp(streak, .42, .72), min(1., .25+grime))
    tone = g.mix(black, tone, linear('#37352f'))
    moss = g.math('MULTIPLY', g.ramp(g.math('ADD', z, g.math('MULTIPLY', g.noise(p, 5., 5.), .6)), .62, .3), grime*.8)
    tone = g.mix(moss, tone, linear('#4c4f38'))
    return g.finish(tone, .95, g.bump(height, depth, .9))


def _asphalt(g, _, tone):
    u, v, p = g.surface()
    base = {'': '#525250', 'dark': '#474746', 'light': '#5e5d5a', 'new': '#3f3f3f'}[tone]
    grain = g.node('TexVoronoi', {'Vector': p, 'Scale': 130.})
    level = g.node('RGBToBW', {0: grain.outputs['Color']}).outputs[0]
    color = g.mix(level, *_tones(base, .5, 1.5))
    wear = g.noise(p, .35, 6., .6)
    color = g.mix(g.math('MULTIPLY', g.ramp(wear, .4, .7), .45), color, linear(base, 1.45))
    spots = g.math('MULTIPLY', g.ramp(g.noise(p, 1.7, 5., .7), .55, .75), .5)
    color = g.mix(spots, color, linear(base, .5))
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
    if kind == 'field':
        color = g.mix(g.noise(p, .06, 6., .65), linear('#4a5236'), linear('#6f6c4c'))
        return g.finish(g.mix(level, color, linear('#5a5f3e')), .95)
    color = g.mix(level, linear('#5e4c39'), linear('#7a6750'))
    color = g.mix(g.ramp(g.noise(p, 1.3, 5.), .45, .6), color, linear('#5c5538'))
    return g.finish(color, .95, g.bump(g.noise(p, 30., 5.), .02))


def _tiles(g, _, color):
    _u, _v, p = g.surface()
    tone, fac = g.bricks(p, .3, .3, .005, *_tones(color, .88, 1.08), linear(color, .6), 0.)
    return g.finish(tone, .6, g.bump(g.math('MULTIPLY', fac, -1.), .003))


def _plain(g, kind, color='#808080', *_):
    rough = {'plastic': .45, 'paint': .6, 'rubber': .5, 'ceramic': .2, 'stone': .3, 'cloth': .95, 'room': 1.}.get(kind, .6)
    _u, _v, p = g.surface()
    return g.finish(g.mix(g.noise(p, 2., 4.), *_tones(color, .9, 1.05)), rough)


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
        through = g.node('BsdfPrincipled', {'Base Color': linear('#b9c4c2'), 'Roughness': .35, 'Transmission Weight': .55, 'Normal': normal}).outputs[0]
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


def _leaf(g, _, color):
    island = g.node('NewGeometry').outputs['Random Per Island']
    tone = g.mix(island, *_tones(color, .55, 1.5))
    tone = g.mix(g.math('GREATER_THAN', island, .94), tone, linear('#8d8a45'))
    n = g.node('BsdfTranslucent', {'Color': tone}).outputs[0]
    s = g.node('BsdfPrincipled', {'Base Color': tone, 'Roughness': .45}).outputs[0]
    g.set(g.out.inputs[0], g.node('MixShader', {0: .68, 1: n, 2: s}).outputs[0])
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
