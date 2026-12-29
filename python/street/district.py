# SPDX-License-Identifier: GPL-3.0-or-later
"""What makes one part of a town look different from another.

Only causes are set here: when it was built up, how large the lots are, what may be built
on them, how much was replaced since. Storeys, garages, styles, fences and gardens follow
from them, house by house. Sources and guesses: docs/research/TOWN_PARAMETERS.md.
"""
from dataclasses import dataclass, fields

from . import chance


@dataclass(frozen=True)
class District:
    """Lengths in metres, areas in square metres, shares from 0 to 1."""
    developed: int = 1978
    now: int = 2025
    rebuilt: float = .7                   # houses replaced since the area was built up
    row: float = .3                       # lots that one builder built up in a row
    vacant: float = .04                   # lots without a house
    lot: float = 125.
    front: float = 7.6
    coverage: float = .5                  # of the lot below the house
    floor_area: float = 1.                # of all storeys, as a share of the lot
    ground: tuple = (58., 85.)            # floors of a storey that people want
    gap: float = .6                       # to the neighbours
    setback: tuple = (1., 1.2, 1.6, 2.5)  # to the road, one of them
    road_slant: float = 1.25
    north_height: float = 5.
    price: float = .4                     # how much was spent on the houses
    green: float = .5                     # how much people plant and let grow
    upkeep: float = .5                    # how clean houses and walls are kept
    open: float = .3                      # front gardens without a fence, on newer houses

    def __post_init__(self):
        for name in ('rebuilt', 'row', 'vacant', 'coverage', 'price', 'green', 'upkeep', 'open'):
            if not 0 <= getattr(self, name) <= 1:
                raise ValueError(f'{name} is a share from 0 to 1')
        if self.developed > self.now:
            raise ValueError('the area is developed after today')
        for name in ('ground', 'setback'):
            object.__setattr__(self, name, tuple(getattr(self, name)))


DISTRICTS = {
    # Built up around 1980 in the outskirts, half of it replaced since.
    'suburb': District(),
    # A recent development of ready-built houses.
    'estate': District(developed=2014, rebuilt=0., row=.95, vacant=.03, lot=118., front=8.2, setback=(1.2, 1.6, 2.5),
                       green=.3, upkeep=.85, open=.8),
    # Old streets close to the centre. The rule of the open sky frees narrow houses from
    # the slant of the road, and no slant protects the neighbour in the north.
    'inner': District(developed=1968, rebuilt=.75, row=.35, vacant=.06, lot=64., front=5.2, coverage=.7, floor_area=1.9, ground=(34., 58.),
                      gap=.45, setback=(.3, .5, .5, .8), road_slant=2.5, north_height=20., green=.55, upkeep=.35, open=.5),
    # Large lots of wealthy owners.
    'villas': District(developed=1965, rebuilt=.8, row=0., vacant=.02, lot=240., front=12.5, coverage=.45, floor_area=.9, ground=(85., 125.),
                       gap=1., setback=(1.6, 2.5, 3.2), price=.9, green=.9, upkeep=.8, open=.2),
}


@dataclass(frozen=True)
class Zones:
    """The districts of a town: outlines with their district, and one for everywhere else."""
    other: District
    areas: tuple = ()      # (outline, district)

    def at(self, p):
        for ring, district in self.areas:
            inside = False
            for a, b in zip(ring, [*ring[1:], ring[0]]):
                if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
                    inside = not inside
            if inside:
                return district
        return self.other


def zones(data):
    """From JSON: a district, and ``areas`` with an ``outline`` for districts within the town."""
    data = dict(data)
    areas = [dict(area) for area in data.pop('areas', ())]
    return Zones(read(data), tuple((tuple(map(tuple, area.pop('outline'))), read(area)) for area in areas))


def read(data):
    """A district from JSON: ``{"like": "suburb", "green": 0.8}``."""
    data = dict(data)
    start = DISTRICTS[data.pop('like', 'suburb')]
    unknown = set(data)-{f.name for f in fields(District)}
    if unknown:
        raise ValueError('unknown settings of a district: '+', '.join(sorted(unknown)))
    return District(**{**{f.name: getattr(start, f.name) for f in fields(District)}, **data})


def builders(key, count, district):
    """For every lot of a block the name of the builder of a row, or None."""
    r, result = chance(key, 'rows'), []
    while len(result) < count:
        size, row = r.randint(3, 9), r.random() < district.row
        result += [f'{key} row {len(result)}' if row else None]*size
    return result[:count]


def year_of(seed, district):
    """Built when the area was developed, or later in place of the first house."""
    r = chance(seed, 'year')
    start, now = district.developed, district.now
    if r.random() >= district.rebuilt or start+12 > now:
        return min(now, start+r.randint(0, 6))
    return r.randint(start+12, now)


def storeys_of(key, year, size, district):
    """Three where two give no room for a family; the law has allowed them in wood since 1988."""
    two = 2*.9*district.coverage*size
    if year >= 1988 and two < 95 and district.floor_area*size >= 1.25*two:
        return 3
    return 1 if year < 1988 and chance(key, 'storeys').random() < .1 else 2
