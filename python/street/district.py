# SPDX-License-Identifier: GPL-3.0-or-later
"""What makes one part of a town look different from another.

Only causes are set here: how many houses stand from which years, how large the lots are,
what may be built on them. Storeys, garages, styles, fences and gardens follow from
them, house by house. Sources and guesses: docs/research/TOWN_PARAMETERS.md.
"""
from dataclasses import dataclass, fields, replace
import math
from statistics import NormalDist

from . import chance

# Detached houses by first year of construction, in thousands; the last period runs to today.
# Prefecture of Saitama and ward of Sumida, housing survey of 2018. Later years continue
# the last measured rate. The first year is a guess, the survey only says 1970 and before.
SAITAMA = (1955, 120.6), (1971, 247.3), (1981, 281.9), (1991, 325.4), (2001, 324.9), (2011, 441.)
SUMIDA = (1950, 14.4), (1971, 18.1), (1981, 9.2), (1991, 13.), (2001, 18.3), (2011, 20.)
# Share of owned houses with new outer walls or roof per year: 12.7 to 16 % of those built
# before 2001 had them between 2019 and September 2023, housing survey of 2023.
RENEWAL = .03


@dataclass(frozen=True)
class District:
    """Lengths in metres, areas in square metres, shares from 0 to 1."""
    ages: tuple = SAITAMA                 # (first year of a period, houses that stand from it)
    now: int = 2025
    row: float = .3                       # lots that one builder built up in a row
    vacant: float = .04                   # lots without a house
    streets: float = .4                   # how much of a house its street decides: age, care, plants
    lot: float = 125.
    spread: float = .3                    # of the lot sizes from one holding to the next
    front: float = 7.6
    smallest: float = 70.                 # lot that may come from parting a larger one
    coverage: float = .5                  # of the lot below the house
    floor_area: float = 1.                # of all storeys, as a share of the lot
    ground: tuple = (58., 85.)            # floors of a storey that people want
    rear: float = .5                      # owners of larger land who sold cheap lots behind others
    gap: float = .6                       # to the neighbours
    setback: tuple = (1., 1.2, 1.6, 2.5)  # to the road, one of them
    road_slant: float = 1.25
    north_height: float = 5.
    cars: float = .85                     # houses planned with a place for a car
    mains: float = .75                    # streets with a gas main, elsewhere houses have bottles
    price: float = .4                     # how much was spent on the houses
    green: float = .5                     # how much people plant and let grow
    upkeep: float = .5                    # how clean houses and walls are kept
    open: float = .3                      # front gardens without a fence, on newer houses

    def __post_init__(self):
        for name in ('row', 'mains', 'streets', 'vacant', 'coverage', 'cars', 'price', 'green', 'upkeep', 'open', 'rear'):
            if not 0 <= getattr(self, name) <= 1:
                raise ValueError(f'{name} is a share from 0 to 1')
        object.__setattr__(self, 'ages', tuple(map(tuple, self.ages)))
        years = [year for year, _ in self.ages]
        if years != sorted(set(years)) or years[-1] > self.now or min(n for _, n in self.ages) < 0:
            raise ValueError('ages are periods in order of time, none after today')
        for name in ('ground', 'setback'):
            object.__setattr__(self, name, tuple(getattr(self, name)))


DISTRICTS = {
    # The outskirts, filled up and replaced house by house for decades.
    'suburb': District(),
    # A recent development of ready-built houses.
    'estate': District(ages=((2014, 1.), (2020, 0.)), row=.95, vacant=.03, lot=118., spread=0., front=8.2, smallest=100., setback=(1.2, 1.6, 2.5),
                       green=.3, upkeep=.85, open=.8),
    # Old streets close to the centre. The rule of the open sky frees narrow houses from
    # the slant of the road, and no slant protects the neighbour in the north.
    'inner': District(ages=SUMIDA, row=.35, vacant=.06, lot=56., spread=.55, front=5.2, smallest=40., coverage=.7, floor_area=1.9, ground=(34., 58.),
                      gap=.45, setback=(.3, .5, .5, .8), mains=1., road_slant=2.5, north_height=20., cars=.4, green=.55, upkeep=.35, open=.5),
    # Large lots of wealthy owners.
    'villas': District(row=0., vacant=.02, lot=240., front=12.5, smallest=165., rear=.1, coverage=.45, floor_area=.9, ground=(85., 125.),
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


def year_of(seed, district, street=None):
    """Drawn from the houses that stand today. Houses of a street were built around the same
    time, without a change to how many of the town come from which years."""
    place = chance(seed, 'year').gauss(0., 1.)
    if street is not None:
        place = math.sqrt(1-district.streets)*place+math.sqrt(district.streets)*chance(street, 'year').gauss(0., 1.)
    left = NormalDist().cdf(place)*sum(n for _, n in district.ages)
    ends = [year for year, _ in district.ages[1:]]+[district.now+1]
    for (start, n), end in zip(district.ages, ends):
        if left < n:
            break
        left -= n
    return min(int(start+(end-start)*left/n), end-1) if n else start


def on_street(district, street):
    """Neighbours follow each other in how they plant, keep and fence their places."""
    r = chance(street, 'neighbours')

    def like(value):
        return min(max(value+r.gauss(0., .35*district.streets), 0.), 1.)
    return replace(district, green=like(district.green), upkeep=like(district.upkeep), open=like(district.open))


def gas_of(seed, year, district, street):
    """A main lies below a street or it does not; a newer house may do without gas."""
    if year >= 2001 and chance(seed, 'electric').random() < .25:
        return 'none'
    return 'mains' if chance(street, 'gas main').random() < district.mains else 'bottles'


def renewed(seed, year, district):
    """When walls and roof were last painted or covered anew, or None. A long life brings
    several rounds, of which only the last one shows."""
    last = district.now-chance(seed, 'renewal').expovariate(RENEWAL*(.5+district.upkeep))
    return int(last) if last >= year+12 else None


def storeys_of(key, year, size, district):
    """Three where two give no room for a family; the law has allowed them in wood since 1988."""
    two = 2*.9*district.coverage*size
    if year >= 1988 and two < 95 and district.floor_area*size >= 1.25*two:
        return 3
    return 1 if chance(key, 'storeys').random() < (.25 if year < 1971 else .08 if year < 1988 else 0.) else 2
