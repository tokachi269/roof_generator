# SPDX-License-Identifier: GPL-3.0-or-later
"""What builders of each period used, and what became of it since.
Sources and guesses: docs/research/TOWN_PARAMETERS.md."""
from dataclasses import dataclass, replace

from . import chance


@dataclass(frozen=True)
class Style:
    walls: tuple           # materials: (kind, colour)
    second: tuple | None   # another material for the part of the walls named next
    second_place: str      # 'ground', 'entrance', 'balcony', 'porch', 'door', 'sides', 'strip' or ''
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
    fence: str             # between neighbours 'mesh' or 'high'; 'plaster' where the house hides behind a wall
    block: str
    bay: float
    solar: float = 0.      # share of roofs with solar panels
    rail: str = ''         # colour of a painted steel railing, '' for aluminium
    canopy: str = ''       # colour of small sheet-metal roofs above windows and door
    guard: str = ''        # colour of railings before the upper windows, '' for none
    shield: str = ''       # colour of ribbed sliding shutters, '' for plain ones
    year: int = 2000
    worn: float = 0.       # dirt on what was never renewed: foundation, garden walls, slabs
    grime: float = 0.      # dirt on the walls since they were last painted


SILVER, BRONZE, BLACK, SHINE, WHITE = '#a9aaa6', '#4a3a2e', '#2b2523', '#8f857a', '#d9d8d2'
NARROW = (.365, 1.1, 'casement'), (.6, .6, 'fixed'), (1.195, .5, 'slide'), (.365, .9, 'casement')
SLIDES = (.6, .5, 'slide'), (.74, .7, 'slide'), (.74, .9, 'slide')
RAILS = '#d6d5ce', '#d6d5ce', '#6b4a3a', '#5f7f6a', '#7f9aa3', '#8b8a84', '#4d4540'
SHEET = '#5f4238', '#4f5f6c', '#5d6b5c', '#7a7a76', '#8f9290', '#a5a8a6', '#59534e'
RIBS = '#a3a7a3', '#8d7a68', '#7f9099', '#b3aa96', '#8f9f90', '#8c5a45'
# Coats for roofs: mostly grey, the light ones reflect the heat, green and blue were common once.
COAT = ('#8d8f8e', '#8d8f8e', '#7b7e80', '#a9aba8', '#a9aba8', '#b9bbb8', '#b9bbb8', '#d0d2ce', '#d0d2ce', '#6b6e71', '#54575a',
        '#6f5346', '#7d5c4b', '#7f9f93', '#5f7f74', '#9fb8ad', '#55697c')
SEALED = '#c9cbc7', '#b6b8b4', '#a3a5a1', '#8d8f8c'
SHUTTERS = '#5f4b41', '#5f4b41', '#6c574b', '#51433b', '#8f8c84', '#b9b3a4', '#5c5a55'
FACING = '#7d4c38', '#9a6a48', '#5b4a40', '#b08a62', '#66705c', '#8a8782', '#a3513c'
# What painters and roofers put on: two tones of one house, most of them close to neutral.
PAINT = (('#e6dfd0', '#b99c80'), ('#e3ddd3', '#8f8b84'), ('#dccfba', '#dccfba'), ('#e5e4e0', '#e5e4e0'), ('#e4dbc8', '#8a786a'),
         ('#d3d5cc', '#d3d5cc'), ('#e6e2d8', '#6a717a'), ('#d6d4ce', '#d6d4ce'), ('#ebe8e0', '#ebe8e0'), ('#cdc2b0', '#cdc2b0'),
         ('#e0d3ae', '#e0d3ae'), ('#d9c3b4', '#d9c3b4'), ('#cbb79c', '#8f7862'))
STRONG = (('#84675c', '#84675c'), ('#c0a294', '#c0a294'), ('#a9b6b6', '#a9b6b6'), ('#98a294', '#98a294'), ('#bba883', '#bba883'),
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
    if style.shutter == 'panel' and chance(seed, 'shutters').random() < .75:
        style = replace(style, shield=chance(own, 'shutters').choice(SHUTTERS))
    if renewed:
        style = _renew(style, chance(own, 'renewed'))

    def dirt(since):
        return round(min(1., .014*max(0, now-since)*(1.5-upkeep)), 1)
    return replace(style, year=year, worn=dirt(year), grime=dirt(renewed or year))


def _renew(style, r):
    """The last round of repairs: paint, or new boards and sheet metal on the old wall."""
    upper, lower = r.choice(STRONG if r.random() < .1 else PAINT)
    kind = r.random()
    if style.roof[0] in ('slate', 'seam'):
        # New sheet metal over the old roof, or a coat of paint; some roofs are left alone.
        work = r.random()
        if work < .8:
            style = replace(style, roof=('seam', r.choice(SHEET)) if work < .25 else (style.roof[0], r.choice(COAT)))
    elif style.roof[0] == 'deck':
        style = replace(style, roof=('deck', r.choice(SEALED)))
    painted = {'gutter': r.choice(('#4a3a31', '#d8d4ca', '#6d6a64')), 'trim': r.choice(('#4e3d35', '#e0dbd0', '#5e5a55'))}
    if style.walls[0] == 'facing':
        return replace(style, **painted)
    if style.walls[0] in ('mortar', 'stucco') and kind < .12:
        # Ribbed sheet metal over the walls that the weather hits, the front stays.
        return replace(style, second=('ribs', r.choice(RIBS)), second_place='sides', band=None)
    if style.walls[0] in ('mortar', 'stucco') and kind < .3:
        return replace(style, walls=('siding', upper, r.choice(('tile', 'brick', 'lines', 'plain'))), second=None, second_place='', band=None, **painted)
    if style.walls[0] == 'ribs' or len(style.walls) > 2 and style.walls[2] == 'panel' or style.second_place in ('door', 'porch'):
        return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), **painted)
    if style.second:
        return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), second=(style.second[0], lower, *style.second[2:]), **painted)
    two = upper != lower and style.walls[0] in ('mortar', 'stucco')
    return replace(style, walls=(style.walls[0], upper, *style.walls[2:]), second=(style.walls[0], lower) if two else None, second_place='ground' if two else '',
                   band=r.choice(('#5a4a40', '#e3dfd5')) if two else None, **painted)


def _postwar(r, c, price):
    """Houses of the first growth: small, often covered with boards or sheet metal by now."""
    style = _seventies(r, c, price)
    style = replace(style, roof=r.choice((('tile', c.choice(('#6b6862', '#74787b', '#85888a'))), ('seam', c.choice(SHEET)), ('slate', '#74716b'))),
                    roofs=('gable', 'gable', 'hip'), overhang=(.4, .6), fence=r.choice(('high', 'high', 'mesh')), canopy=c.choice(SHEET),
                    door=c.choice(('', '', '', '#5b4030')))
    kind = r.random()
    if kind < .2:
        # Boards nailed over each other, dark with age.
        return replace(style, walls=('boards', c.choice(('#5e5046', '#6b5a4a', '#4f4a45'))), second=None, second_place='')
    if kind < .45:
        return replace(style, walls=('ribs', c.choice(RIBS)), second=None, second_place='')
    return style


def _seventies(r, c, price):
    """Sprayed mortar and the first aluminium windows."""
    wall = c.choice(('#dcd4c2', '#d6d0c4', '#ddd5c4', '#d3c6b0', '#cfc8b8', '#d5d1c6', '#e3e0d8', '#cabfb2', '#cfb79c'))
    tiled = r.random() < .3
    return Style((r.choice(('mortar', 'mortar', 'stucco')), wall), ('facing', c.choice(FACING), r.choice(('brick', 'square'))) if tiled else None, 'door' if tiled else '',
                 None, r.choice((SILVER, SILVER, BRONZE)), c.choice(('#5b4a3f', '#b9b4a6')), c.choice(('#6b574a', '#cfc8b8')),
                 r.choice((('slate', c.choice(('#74716b', '#75594b', '#7e8184', '#5f7078', '#66786c'))),
                           ('tile', c.choice(('#6b6862', '#74787b', '#85888a', '#74787b', '#3f5470', '#6a4a3c'))))),
                 (.4, .45), ('hip', 'gable'), (.45, .65), c.choice(('', '', '#4b382b', '#5b4030', '#3a302a')), 1.8, 'panel', 'bars', SLIDES,
                 r.choice(('rail', 'rail', 'wall')), r.choice(('high', 'high', 'mesh')), '#9c988f', .1,
                 rail=c.choice(RAILS) if r.random() < .6 else '', canopy=c.choice(SHEET) if r.random() < .75 else '')


def _nineties(r, c, price):
    upper, lower = c.choice((('#e2dbca', '#bba28e'), ('#e4ddce', '#a89484'), ('#e0d7c1', '#e0d7c1'), ('#e2dacc', '#c6af9c'),
                             ('#e0d2c7', '#a08678'), ('#dfdfda', '#9c9b97'), ('#e3dcd0', '#988170')))
    style = Style(('mortar', upper), ('mortar', lower), 'ground', c.choice(('#54423a', '#5a4038', '#6b5145')),
                  r.choice((BLACK, BRONZE)), '#3d312c', '#4e3d35', (r.choice(('slate', 'slate', 'slate', 'tile')), c.choice(('#6e6f70', '#66594f', '#7b7a76', '#6b4c42', '#83868a'))),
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
    wall, other = c.choice((('#dfd4bd', '#a88f76'), ('#e0d9ca', '#8d7a6c'), ('#d6c7af', '#e4ddd0'), ('#6f5a4e', '#ddd4c3'),
                            ('#dccdb1', '#8e7060'), ('#e3e0d9', '#85817d'), ('#d2c2a9', '#d2c2a9')))
    style = Style(('siding', wall, 'tile'), ('siding', other, 'brick'), r.choice(('ground', 'entrance', 'balcony', 'strip')), c.choice((None, '#e2ddd2')),
                  r.choice((BRONZE, SHINE, WHITE)), '#ddd9cf', '#ddd8cd', ('slate', c.choice(('#5b5c5e', '#5f564f', '#6f7071', '#4c4d50', '#66503f'))),
                  (.4, .45), ('hip', 'gable'), (.35, .45), c.choice(('#57402f', '#3c2a20', '#6e4a30')), 2., 'roll', 'bars',
                  ((.405, .9, 'casement'), (.6, .7, 'casement'), (.6, .9, 'slide')), 'wall', 'mesh', '#a7a49d', .15, .06)
    kind = r.random()
    if kind < .15:
        # Plaster and mixed tiles as if from the south of Europe, seldom really red. The houses
        # of a row differ in their tiles.
        return replace(style, walls=('mortar', c.choice(('#e2d3b2', '#e6dcc8', '#dec5a0'))), second=None, second_place='', band=None,
                       roof=('tile', c.choice(('#96634c', '#7d5a4a', '#7a6a5c', '#6b625a', '#8a8078'))), sash=r.choice((WHITE, BRONZE)), door='#7a4a2c')
    if kind < .15+.25*price:
        return _panels(style, c)
    return style


def _recent(r, c, price):
    light = ('#e6e4de', '#8f8a7c'), ('#dfdad0', '#6d5b4d'), ('#d9d4c8', '#454545'), ('#e4e1da', '#a59a84'), ('#d5cfc3', '#9a7f63')
    dark = ('#3b3c3e', '#a39b8f'), ('#4a4541', '#c8bfb0'), ('#3a4048', '#d9d6cf'), ('#58493e', '#cfc6b6'), ('#5c5e60', '#e0ddd6')
    wall, other = c.choice(light)
    style = Style(('siding', wall, r.choice(('lines', 'plain'))), ('siding', other, 'stone'), r.choice(('entrance', 'entrance', 'strip')), None,
                  r.choice((SHINE, SHINE, BLACK)), '#dedbd4', c.choice(('#dad6cc', '#4a4644')), ('slate', c.choice(('#39393c', '#4a4744', '#5c5e60', '#77797a'))),
                  (.35, .4, .45), ('gable', 'gable', 'shed', 'hip'), (.25, .4), c.choice(('#5e3a26', '#6b4a33', '#3a3432')), 2., 'roll', '',
                  NARROW, r.choice(('wall', 'wall', 'panel')), 'mesh', '#9b9a96', 0., .15)
    kind = r.random()
    if kind < .4:
        # A plain box with hardly any eaves; dark walls and a light part, or the reverse.
        wall, other = c.choice(dark) if c.random() < .5 else c.choice(light)
        return replace(style, walls=('siding', wall, 'plain'), second=('siding', other, r.choice(('wood', 'lines', 'plain'))),
                       second_place=r.choice(('balcony', 'strip', 'entrance')), sash=BLACK, gutter=c.choice(('#2e2c2b', '#dedbd4')),
                       trim='#2f2d2c', roof=('seam', c.choice(('#3a3b3d', '#4b4845', '#8d9091', '#b4b7b6'))), pitch=(.15,), roofs=('shed', 'shed', 'gable'), overhang=(.12, .25))
    if kind < .52:
        # Upright metal cladding with wood at the entrance.
        return replace(style, walls=('ribs', c.choice(('#34373a', '#6e7376', '#d8d8d4', '#2f3a46'))), second=('siding', c.choice(('#8a6a4e', '#6f5443')), 'wood'),
                       second_place='porch', sash=BLACK, gutter='#2e2c2b', trim='#2f2d2c', roof=('seam', c.choice(('#3a3b3d', '#8d9091', '#b4b7b6'))), roofs=('shed', 'gable'), overhang=(.15, .3))
    if kind < .52+.28*price:
        return _panels(style, c)
    return style


def _panels(style, c):
    """Prefabricated house of concrete panels with a flat roof."""
    return replace(style, walls=('siding', c.choice(('#e3dfd5', '#d6cebf', '#c1b6a6', '#dfdace')), 'panel'), second=None, second_place='', band=None,
                   roof=('deck', c.choice(SEALED)), pitch=(.45,), roofs=('flat',), overhang=(0., 0.), trim='#6b6560', bay=0.)
