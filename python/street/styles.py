# SPDX-License-Identifier: GPL-3.0-or-later
"""What builders of each period used. Sources and guesses: docs/research/TOWN_PARAMETERS.md."""
from dataclasses import dataclass

from . import chance


@dataclass(frozen=True)
class Style:
    walls: tuple           # materials: (kind, colour)
    second: tuple | None   # another material for the ground floor or the entrance
    second_place: str      # 'ground', 'entrance' or ''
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
    balcony: str           # 'wall' or 'rail'
    fence: str             # 'mesh', 'slats', 'rail' or 'high'
    block: str
    bay: float
    grime: float


SILVER, BRONZE, BLACK, SHINE, WHITE = '#a9aaa6', '#4a3a2e', '#2b2523', '#8f857a', '#d9d8d2'


def style_of(year, seed):
    r = chance(seed, 'style')
    if year < 1988:
        wall = r.choice(('#cfc6b2', '#c9c2b4', '#d3cab8', '#c7b9a2', '#bfb7a6'))
        return Style(('mortar', wall), None, '', None, r.choice((SILVER, SILVER, BRONZE)), r.choice(('#5b4a3f', '#b9b4a6')),
                     r.choice(('#6b574a', '#cfc8b8')), (r.choice(('slate', 'tile')), r.choice(('#5a5652', '#6a4a3c', '#4c5157'))),
                     (.4, .45), ('hip', 'gable'), (.55, .7), '#4b382b', 1.8, 'panel', 'bars',
                     ((.6, .5, 'slide'), (.74, .7, 'slide'), (.74, .9, 'slide')), 'rail', r.choice(('high', 'high', 'rail')),
                     '#9c988f', .1, r.uniform(.55, .9))
    if year < 2001:
        upper, lower = r.choice((('#d9d2c0', '#b39a86'), ('#ddd6c6', '#a08c7c'), ('#d8cfb8', '#d8cfb8'), ('#dcd3c4', '#bfa794')))
        return Style(('mortar', upper), ('mortar', lower), 'ground', r.choice(('#54423a', '#5a4038', '#6b5145')),
                     r.choice((BLACK, BRONZE)), '#3d312c', '#4e3d35', ('slate', r.choice(('#4b4a4b', '#5b4a42', '#54524f'))),
                     (.45, .5), ('hip', 'hip', 'gable'), (.4, .5), r.choice(('#1f1a18', '#4a2f20')), 2., 'roll', 'lattice',
                     ((.6, .9, 'casement'), (.6, .7, 'slide'), (.74, .9, 'slide')), 'wall', 'mesh', '#9a8674', .5, r.uniform(.3, .6))
    if year < 2011:
        wall, other = r.choice((('#d8ccb4', '#a88f76'), ('#d9d1c1', '#8d7a6c'), ('#cdbda4', '#e0d9cb'), ('#6f5a4e', '#d5cbb9')))
        return Style(('siding', wall, 'tile'), ('siding', other, 'brick'), r.choice(('ground', 'entrance')), r.choice((None, '#e2ddd2')),
                     r.choice((BRONZE, SHINE, WHITE)), '#ddd9cf', '#ddd8cd', ('slate', r.choice(('#3f3f42', '#4a4440', '#3b3d42'))),
                     (.4, .45), ('hip', 'gable'), (.35, .45), '#57402f', 2., 'roll', 'bars',
                     ((.405, .9, 'casement'), (.6, .7, 'casement'), (.6, .9, 'slide')), 'wall', 'mesh', '#a7a49d', .15, r.uniform(.12, .3))
    wall, other = r.choice((('#e1ddd4', '#8f8a7c'), ('#dfdad0', '#6d5b4d'), ('#d9d4c8', '#454545'), ('#e4e1da', '#a59a84')))
    return Style(('siding', wall, 'lines'), ('siding', other, 'stone'), 'entrance', None,
                 r.choice((SHINE, SHINE, BLACK)), '#dedbd4', r.choice(('#dad6cc', '#4a4644')), ('slate', r.choice(('#39393c', '#45423f'))),
                 (.35, .4, .45), ('gable', 'gable', 'shed', 'hip'), (.25, .4), r.choice(('#5e3a26', '#6b4a33', '#3a3432')), 2., 'roll', '',
                 ((.365, 1.1, 'casement'), (.6, .6, 'fixed'), (1.195, .5, 'slide'), (.365, .9, 'casement')), 'wall', 'slats', '#9b9a96', 0.,
                 r.uniform(.05, .15))


def year_of(seed, developed, now):
    """Built when the area was developed, or rebuilt later."""
    r = chance(seed, 'year')
    if r.random() < .3:
        return min(now, developed+r.randint(0, 6))
    return min(now, r.randint(developed+12, now))
