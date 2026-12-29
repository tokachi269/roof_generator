# SPDX-License-Identifier: GPL-3.0-or-later
"""What builders of each period used. Sources and guesses: docs/research/TOWN_PARAMETERS.md."""
from dataclasses import dataclass, replace

from . import chance


@dataclass(frozen=True)
class Style:
    walls: tuple           # materials: (kind, colour)
    second: tuple | None   # another material for the ground floor, the entrance or the balcony
    second_place: str      # 'ground', 'entrance', 'balcony', 'porch' or ''
    band: str | None       # colour of the board between the storeys
    sash: str
    gutter: str
    trim: str
    roof: tuple
    pitch: tuple
    roofs: tuple
    overhang: tuple
    door: str
    head: float
    shutter: str           # 'roll', 'panel' or ''
    grille: str            # 'bars', 'lattice' or ''
    small: tuple           # small windows (width, height, opening)
    balcony: str           # 'wall', 'rail' or 'panel'
    fence: str             # 'mesh', 'slats', 'rail', 'high' or 'plaster'
    block: str
    bay: float
    grime: float
    solar: float = 0.      # share of roofs with solar panels


SILVER, BRONZE, BLACK, SHINE, WHITE = '#a9aaa6', '#4a3a2e', '#2b2523', '#8f857a', '#d9d8d2'
NARROW = (.365, 1.1, 'casement'), (.6, .6, 'fixed'), (1.195, .5, 'slide'), (.365, .9, 'casement')


def style_of(year, seed, own=None, price=.4, upkeep=.5):
    """``seed`` stands for the builder, who may build a row of houses in one style; ``own``
    for the single house, which then only differs in its colours."""
    r, c = chance(seed, 'style'), chance(own or seed, 'colour')
    if own and own != seed:
        # Rows of ready-built houses are the cheaper ones.
        price *= .3
    period = _old if year < 1988 else _nineties if year < 2001 else _siding if year < 2011 else _recent
    style = period(r, c, price)
    if year >= 1988 and r.random() < price-.5:
        style = replace(style, fence='plaster')
    return replace(style, grime=round(min(1., style.grime*(1.5-upkeep)), 2))


def _old(r, c, price):
    wall = c.choice(('#cfc6b2', '#c9c2b4', '#d3cab8', '#c7b9a2', '#bfb7a6', '#c4bfb2'))
    style = Style(('mortar', wall), None, '', None, r.choice((SILVER, SILVER, BRONZE)), c.choice(('#5b4a3f', '#b9b4a6')),
                  c.choice(('#6b574a', '#cfc8b8')), (r.choice(('slate', 'tile')), c.choice(('#5a5652', '#6a4a3c', '#4c5157', '#4a5560'))),
                  (.4, .45), ('hip', 'gable'), (.55, .7), '#4b382b', 1.8, 'panel', 'bars',
                  ((.6, .5, 'slide'), (.74, .7, 'slide'), (.74, .9, 'slide')), 'rail', r.choice(('high', 'high', 'rail')),
                  '#9c988f', .1, r.uniform(.55, .9))
    kind = r.random()
    if kind < .45:
        # Painted anew since, often in two colours.
        upper, lower = c.choice((('#e0d8c6', '#b99c80'), ('#ddd6cb', '#8f8b84'), ('#cdb79b', '#cdb79b'), ('#dcd9d0', '#dcd9d0'),
                                 ('#d9cfb9', '#7c6a5c'), ('#bfc3b8', '#bfc3b8'), ('#d3b8a2', '#d3b8a2'), ('#e2ddd0', '#5f6670')))
        two = upper != lower
        return replace(style, walls=('mortar', upper), second=('mortar', lower) if two else None, second_place='ground' if two else '',
                       band=c.choice(('#5a4a40', '#e3dfd5')) if two else None, trim=c.choice(('#4e3d35', '#e0dbd0')), gutter=c.choice(('#4a3a31', '#d8d4ca')),
                       grime=style.grime*.4)
    if kind < .45+.22*(1-price):
        # Ribbed sheet metal nailed over the first wall.
        return replace(style, walls=('ribs', c.choice(('#8a8f8b', '#7d6a58', '#6f8089', '#a39a86', '#7f8f80'))))
    return style


def _nineties(r, c, price):
    upper, lower = c.choice((('#d9d2c0', '#b39a86'), ('#ddd6c6', '#a08c7c'), ('#d8cfb8', '#d8cfb8'), ('#dcd3c4', '#bfa794'),
                             ('#d9c9bd', '#957a6d'), ('#d5d5cf', '#94938f'), ('#dcd5c8', '#8b7463')))
    style = Style(('mortar', upper), ('mortar', lower), 'ground', c.choice(('#54423a', '#5a4038', '#6b5145')),
                  r.choice((BLACK, BRONZE)), '#3d312c', '#4e3d35', (r.choice(('slate', 'slate', 'slate', 'tile')), c.choice(('#4b4a4b', '#5b4a42', '#54524f', '#5f4038'))),
                  (.45, .5), ('hip', 'hip', 'gable'), (.4, .5), c.choice(('#1f1a18', '#4a2f20')), 2., 'roll', 'lattice',
                  ((.6, .9, 'casement'), (.6, .7, 'slide'), (.74, .9, 'slide')), 'wall', 'mesh', '#9a8674', .5, r.uniform(.3, .6))
    kind = r.random()
    if kind < .35*price:
        return replace(style, walls=('siding', upper, 'tile'), second=None, second_place='', band=None, block='#a7a49d')
    if kind < .35:
        return replace(style, walls=('siding', upper, 'brick'), second=('siding', lower, 'brick'), band=c.choice((None, '#e2ddd2')))
    if kind < .35+.2*price:
        return _panels(style, c)
    return style


def _siding(r, c, price):
    wall, other = c.choice((('#d8ccb4', '#a88f76'), ('#d9d1c1', '#8d7a6c'), ('#cdbda4', '#e0d9cb'), ('#6f5a4e', '#d5cbb9'),
                            ('#d4c3a4', '#8e7060'), ('#dcd8cf', '#7a7672'), ('#c9b79c', '#c9b79c')))
    style = Style(('siding', wall, 'tile'), ('siding', other, 'brick'), r.choice(('ground', 'entrance', 'balcony')), c.choice((None, '#e2ddd2')),
                  r.choice((BRONZE, SHINE, WHITE)), '#ddd9cf', '#ddd8cd', ('slate', c.choice(('#3f3f42', '#4a4440', '#3b3d42', '#59443a'))),
                  (.4, .45), ('hip', 'gable'), (.35, .45), c.choice(('#57402f', '#3c2a20', '#6e4a30')), 2., 'roll', 'bars',
                  ((.405, .9, 'casement'), (.6, .7, 'casement'), (.6, .9, 'slide')), 'wall', 'mesh', '#a7a49d', .15, r.uniform(.12, .3), .06)
    kind = r.random()
    if kind < .15:
        # Plaster and red tiles as if from the south of Europe.
        return replace(style, walls=('mortar', c.choice(('#e2d3b2', '#e6dcc8', '#dec5a0'))), second=None, second_place='', band=None,
                       roof=('tile', c.choice(('#a4654a', '#8f5a48', '#b07a58'))), sash=r.choice((WHITE, BRONZE)), door='#7a4a2c')
    if kind < .15+.25*price:
        return _panels(style, c)
    return style


def _recent(r, c, price):
    light = ('#e1ddd4', '#8f8a7c'), ('#dfdad0', '#6d5b4d'), ('#d9d4c8', '#454545'), ('#e4e1da', '#a59a84'), ('#d5cfc3', '#9a7f63')
    dark = ('#3b3c3e', '#a39b8f'), ('#4a4541', '#c8bfb0'), ('#3a4048', '#d9d6cf'), ('#58493e', '#cfc6b6'), ('#5c5e60', '#e0ddd6')
    wall, other = c.choice(light)
    style = Style(('siding', wall, r.choice(('lines', 'plain'))), ('siding', other, 'stone'), 'entrance', None,
                  r.choice((SHINE, SHINE, BLACK)), '#dedbd4', c.choice(('#dad6cc', '#4a4644')), ('slate', c.choice(('#39393c', '#45423f'))),
                  (.35, .4, .45), ('gable', 'gable', 'shed', 'hip'), (.25, .4), c.choice(('#5e3a26', '#6b4a33', '#3a3432')), 2., 'roll', '',
                  NARROW, r.choice(('wall', 'wall', 'panel')), 'slats', '#9b9a96', 0., r.uniform(.05, .15), .15)
    kind = r.random()
    if kind < .4:
        # A plain box with hardly any eaves; dark walls and a light part, or the reverse.
        wall, other = c.choice(dark) if c.random() < .7 else c.choice(light)
        return replace(style, walls=('siding', wall, 'plain'), second=('siding', other, r.choice(('wood', 'lines', 'plain'))),
                       second_place=r.choice(('balcony', 'balcony', 'entrance')), sash=BLACK, gutter=c.choice(('#2e2c2b', '#dedbd4')),
                       trim='#2f2d2c', roof=('seam', c.choice(('#3a3b3d', '#4b4845'))), pitch=(.15,), roofs=('shed', 'shed', 'gable'), overhang=(.12, .25))
    if kind < .52:
        # Upright metal cladding with wood at the entrance.
        return replace(style, walls=('ribs', c.choice(('#34373a', '#6e7376', '#d8d8d4', '#2f3a46'))), second=('siding', c.choice(('#8a6a4e', '#6f5443')), 'wood'),
                       second_place='porch',                       sash=BLACK, gutter='#2e2c2b', trim='#2f2d2c', roof=('seam', '#3a3b3d'), roofs=('shed', 'gable'), overhang=(.15, .3))
    if kind < .52+.28*price:
        return _panels(style, c)
    return style


def _panels(style, c):
    """Prefabricated house of concrete panels with a flat roof."""
    return replace(style, walls=('siding', c.choice(('#dedacf', '#cfc6b6', '#b5aa9a', '#d8d2c6')), 'panel'), second=None, second_place='', band=None,
                   roof=('deck', '#8d8f8c'), pitch=(.45,), roofs=('flat',), overhang=(0., 0.), trim='#6b6560', bay=0.)
