# SPDX-License-Identifier: GPL-3.0-or-later
"""What builders of each period used, and what became of it since.
Sources and guesses: docs/research/TOWN_PARAMETERS.md."""
from dataclasses import dataclass, replace

from . import chance


@dataclass(frozen=True)
class Style:
    walls: tuple           # materials: (kind, colour)
    second: tuple | None   # another material for the part of the walls named next
    second_place: str      # 'ground', 'entrance', 'balcony', 'porch', 'door', 'sides' or ''
    band: str | None       # colour of the board between the storeys
    sash: str
    gutter: str
    trim: str
    roof: tuple
    pitch: tuple
    roofs: tuple
    overhang: tuple
    door: str              # colour of the leaf, '' for sliding doors of frosted glass
    head: float
    shutter: str           # 'roll', 'panel' or ''
    grille: str            # 'bars', 'lattice' or ''
    small: tuple           # small windows (width, height, opening)
    balcony: str           # 'wall', 'rail' or 'panel'
    fence: str             # 'mesh', 'slats', 'rail', 'high' or 'plaster'
    block: str
    bay: float
    solar: float = 0.      # share of roofs with solar panels
    rail: str = ''         # colour of a painted steel railing, '' for aluminium
    canopy: str = ''       # colour of small sheet-metal roofs above windows and door
    guard: str = ''        # colour of railings before the upper windows, '' for none
    year: int = 2000
    worn: float = 0.       # dirt on what was never renewed: foundation, garden walls, slabs
    grime: float = 0.      # dirt on the walls since they were last painted


SILVER, BRONZE, BLACK, SHINE, WHITE = '#a9aaa6', '#4a3a2e', '#2b2523', '#8f857a', '#d9d8d2'
NARROW = (.365, 1.1, 'casement'), (.6, .6, 'fixed'), (1.195, .5, 'slide'), (.365, .9, 'casement')
SLIDES = (.6, .5, 'slide'), (.74, .7, 'slide'), (.74, .9, 'slide')
RAILS = '#d6d5ce', '#d6d5ce', '#6b4a3a', '#5f7f6a', '#7f9aa3', '#8b8a84', '#4d4540'
SHEET = '#5f4238', '#4f5f6c', '#5d6b5c', '#7a7a76', '#54382f', '#59534e'
FACING = '#7d4c38', '#9a6a48', '#5b4a40', '#b08a62', '#66705c', '#8a8782', '#a3513c'
# What painters and roofers put on: two tones of one house, most of them close to neutral.
PAINT = (('#e0d8c6', '#b99c80'), ('#ddd6cb', '#8f8b84'), ('#c9bba6', '#c9bba6'), ('#dcd9d0', '#dcd9d0'), ('#d9cfb9', '#7c6a5c'),
         ('#bfc3b8', '#bfc3b8'), ('#e2ddd0', '#5f6670'), ('#c2bfb8', '#c2bfb8'), ('#efece4', '#efece4'), ('#a79d8c', '#a79d8c'))
STRONG = (('#93604f', '#93604f'), ('#c0a294', '#c0a294'), ('#a9b6b6', '#a9b6b6'), ('#98a294', '#98a294'), ('#bba883', '#bba883'),
          ('#84909a', '#84909a'), ('#cfc7b8', '#83594b'), ('#b5bcaa', '#b5bcaa'))


def style_of(year, seed, own=None, price=.4, upkeep=.5, now=2025, renewed=None):
    """``seed`` stands for the builder, who may build a row of houses in one style; ``own``
    for the single house, which then only differs in its colours and in what was renewed."""
    own = own or seed
    r, c = chance(seed, 'style'), chance(own, 'colour')
    if own != seed:
        # Rows of ready-built houses are the cheaper ones.
        price *= .3
    period = _postwar if year < 1971 else _seventies if year < 1988 else _nineties if year < 2001 else _siding if year < 2011 else _recent
    style = period(r, c, price)
    if year >= 1988 and r.random() < price-.5:
        style = replace(style, fence='plaster')
    if year < 1995 and chance(seed, 'guard').random() < (.65 if year < 1988 else .25):
        style = replace(style, guard=chance(own, 'guard').choice(('#dcdad2', '#dcdad2', '#dcdad2', '#7b5a48', '#6f8790', '#3a3634')))
    if renewed:
        style = _renew(style, chance(own, 'renewed'))

    def dirt(since):
        return round(min(1., .014*max(0, now-since)*(1.5-upkeep)), 1)
    return replace(style, year=year, worn=dirt(year), grime=dirt(renewed or year))


def _renew(style, r):
    """The last round of repairs: paint, or new boards and sheet metal on the old wall."""
    upper, lower = r.choice(STRONG if r.random() < .15 else PAINT)
    kind = r.random()
    if r.random() < .3 and style.roof[0] in ('slate', 'seam'):
        style = replace(style, roof=('seam', r.choice(SHEET)))
    painted = {'gutter': r.choice(('#4a3a31', '#d8d4ca', '#6d6a64')), 'trim': r.choice(('#4e3d35', '#e0dbd0', '#5e5a55'))}
    if style.walls[0] == 'facing':
        return replace(style, **painted)
    if style.walls[0] == 'mortar' and kind < .12:
        # Ribbed sheet metal over the walls that the weather hits, the front stays.
        return replace(style, second=('ribs', r.choice(('#8a8f8b', '#7d6a58', '#6f8089', '#a39a86', '#7f8f80', '#8c5a45'))), second_place='sides', band=None)
    if style.walls[0] == 'mortar' and kind < .3:
        return replace(style, walls=('siding', upper, r.choice(('tile', 'brick', 'lines', 'plain'))), second=None, second_place='', band=None, **painted)
    if style.walls[0] == 'ribs' or len(style.walls) > 2 and style.walls[2] == 'panel' or style.second_place in ('door', 'porch'):
        return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), **painted)
    if style.second:
        return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), second=(style.second[0], lower, *style.second[2:]), **painted)
    two = upper != lower and style.walls[0] == 'mortar'
    return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), second=('mortar', lower) if two else None, second_place='ground' if two else '',
                   band=r.choice(('#5a4a40', '#e3dfd5')) if two else None, **painted)


def _postwar(r, c, price):
    """Houses of the first growth: small, often covered with boards or sheet metal by now."""
    style = _seventies(r, c, price)
    style = replace(style, roof=r.choice((('tile', c.choice(('#5a5652', '#4c5157', '#6b6862'))), ('seam', c.choice(SHEET)), ('slate', '#5a5652'))),
                    roofs=('gable', 'gable', 'hip'), overhang=(.4, .6), fence=r.choice(('high', 'high', 'rail')), canopy=c.choice(SHEET),
                    door=c.choice(('', '', '', '#5b4030')))
    kind = r.random()
    if kind < .2:
        # Boards nailed over each other, dark with age.
        return replace(style, walls=('boards', c.choice(('#5e5046', '#6b5a4a', '#4f4a45'))), second=None, second_place='')
    if kind < .45:
        return replace(style, walls=('ribs', c.choice(('#8a8f8b', '#7d6a58', '#6f8089', '#a39a86', '#7f8f80', '#8c5a45'))), second=None, second_place='')
    return style


def _seventies(r, c, price):
    """Sprayed mortar and the first aluminium windows."""
    wall = c.choice(('#cfc6b2', '#c9c2b4', '#d3cab8', '#c7b9a2', '#bfb7a6', '#c4bfb2', '#d8d5cc', '#b9ada0', '#c3a98c'))
    tiled = r.random() < .3
    return Style(('mortar', wall), ('facing', c.choice(FACING), r.choice(('brick', 'square'))) if tiled else None, 'door' if tiled else '',
                 None, r.choice((SILVER, SILVER, BRONZE)), c.choice(('#5b4a3f', '#b9b4a6')), c.choice(('#6b574a', '#cfc8b8')),
                 r.choice((('slate', c.choice(('#5a5652', '#6a4a3c', '#4c5157', '#4a5560'))),
                           ('tile', c.choice(('#5a5652', '#4c5157', '#3f5470', '#6a4a3c', '#8a5a44'))))),
                 (.4, .45), ('hip', 'gable'), (.45, .65), c.choice(('', '', '#4b382b', '#5b4030', '#3a302a')), 1.8, 'panel', 'bars', SLIDES,
                 r.choice(('rail', 'rail', 'wall')), r.choice(('high', 'high', 'rail')), '#9c988f', .1,
                 rail=c.choice(RAILS) if r.random() < .6 else '', canopy=c.choice(SHEET) if r.random() < .75 else '')


def _nineties(r, c, price):
    upper, lower = c.choice((('#d9d2c0', '#b39a86'), ('#ddd6c6', '#a08c7c'), ('#d8cfb8', '#d8cfb8'), ('#dcd3c4', '#bfa794'),
                             ('#d9c9bd', '#957a6d'), ('#d5d5cf', '#94938f'), ('#dcd5c8', '#8b7463')))
    style = Style(('mortar', upper), ('mortar', lower), 'ground', c.choice(('#54423a', '#5a4038', '#6b5145')),
                  r.choice((BLACK, BRONZE)), '#3d312c', '#4e3d35', (r.choice(('slate', 'slate', 'slate', 'tile')), c.choice(('#4b4a4b', '#5b4a42', '#54524f', '#5f4038'))),
                  (.45, .5), ('hip', 'hip', 'gable'), (.4, .5), c.choice(('#1f1a18', '#4a2f20')), 2., 'roll', 'lattice',
                  ((.6, .9, 'casement'), (.6, .7, 'slide'), (.74, .9, 'slide')), 'wall', 'mesh', '#9a8674', .5)
    kind = r.random()
    if kind > .88:
        # Small tiles all over.
        return replace(style, walls=('facing', c.choice(('#8d8a83', '#a58f78', '#c9c0ae', '#77604f')), 'square'), second=None, second_place='', band=None)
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
                  ((.405, .9, 'casement'), (.6, .7, 'casement'), (.6, .9, 'slide')), 'wall', 'mesh', '#a7a49d', .15, .06)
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
                  NARROW, r.choice(('wall', 'wall', 'panel')), 'slats', '#9b9a96', 0., .15)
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
                       second_place='porch', sash=BLACK, gutter='#2e2c2b', trim='#2f2d2c', roof=('seam', '#3a3b3d'), roofs=('shed', 'gable'), overhang=(.15, .3))
    if kind < .52+.28*price:
        return _panels(style, c)
    return style


def _panels(style, c):
    """Prefabricated house of concrete panels with a flat roof."""
    return replace(style, walls=('siding', c.choice(('#dedacf', '#cfc6b6', '#b5aa9a', '#d8d2c6')), 'panel'), second=None, second_place='', band=None,
                   roof=('deck', '#8d8f8c'), pitch=(.45,), roofs=('flat',), overhang=(0., 0.), trim='#6b6560', bay=0.)
