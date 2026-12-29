# What an ordinary Japanese residential street is made of

Basis for `python/street`. Base town: a Tokyo suburb developed in the 1970s, rebuilt house by
house ever since, some ten minutes on foot from the station. Each entry says how it is known:
**measured** (survey or statistics), **specified** (standard or product data), **observed**
(seen in street views) or **assumed**.

## Causes

A house follows from its causes in this order; nothing is attached afterwards.

1. Town: region, year of development, distance to the station, zoning, land price.
2. Lot: shape, roads, north. The house is [fitted to it](../current/LOT_HOUSES.md).
3. Building: year built, builder, price. The year decides materials, colours, windows, roof.
4. Rooms: sunny living room and bedrooms, entrance at the road, wet rooms at the back.
5. Openings: size and type from the room, glass and grilles from the distance to neighbours.
6. Equipment, then age: dirt, plants, weeds, repaired asphalt.

Every decision draws its own random numbers from the lot name and a topic, so that a new
decision or another lot never changes the ones that exist.

## Generator

`python/street` holds one module per cause: `district.py` (kind of area), `blocks.py` and `division.py` (lots), `plan.py`
(house, roof), `styles.py` (period), `rooms.py`, `house.py` and `windows.py`, `roadside.py`,
`car.py`, then `poles.py` and `drops.py`. None of them needs Blender. `materials.py` and
`python/blender_street.py` turn the result into procedural materials and renders. The commands
are listed in [Town design](../current/TOWN.md).

The camera takes position, heading, pitch and field of view, so that a street view of a
similar road can be put beside the picture. The tests `test_street.py`, `test_town.py` and
`test_service.py` cover rooms and houses, blocks and lots, poles and service drops.

Not there yet: roads that slope, apartment buildings, signs, close-up cars, export with baked textures for a game engine.

## Kinds of areas

`district.py` holds what is set for an area: years, share rebuilt, rows by one builder, lots
without a house, lot size, what may be built on a lot, price, greenery, upkeep, open fronts.
The rest follows house by house: storeys from lot size and rules, a garage below the house
where no place is left beside it, no fence where the front is narrower than a metre, plants
from greenery, age and room.

| Name | Meaning | Seen in street views of |
| --- | --- | --- |
| `suburb` | Built up around 1980, most houses replaced since | Nishitokyo, Nagareyama (older part) |
| `estate` | Ready-built rows since 2014: boxes with hardly any eaves, two tones, open fronts with a slender tree, posts and a letter box | Nagareyama (newer part) |
| `inner` | Old streets near the centre: three storeys, garage below the house, no front garden, flower pots, ribbed metal walls | Sumida |
| `villas` | Large lots: old trees, hedges, tall walls, houses of concrete panels | Ota |

A JSON file changes single values and gives parts of a town another district. A block
belongs to the area that holds its middle:

```json
{"like": "suburb", "green": 0.8,
 "areas": [{"like": "estate", "outline": [[0, 0], [100, 0], [100, 80], [0, 80]]}]}
```

| Rule | Basis |
| --- | --- |
| Slant from the north, 5 m and 1.25, only in low-rise residential zones | specified, Building Standards Act, article 56 |
| Houses near the centre may exceed the slant of the road by the rule of the open sky; its test is not modelled, `inner` has a steeper slant instead | specified, same article; the value 2.5 is assumed |
| Wooden houses of three storeys in cities since the amendment of 1987 | specified, same act; shares assumed |
| All shares and sizes in `DISTRICTS` | assumed from the pictures |

## Colours

| Subject | Finding | Basis |
| --- | --- | --- |
| Walls | Hue 2.5YR to 5Y, value mostly 8 to 9, some 6 to 7, chroma .5 to 2 | measured, [Ashiya](https://www.city.ashiya.lg.jp/toshikeikaku/fuzokukikan/documents/keikannsin_siryou1_4h22_2.pdf) |
| Roofs | Mostly achromatic, N3 most often, also N2, N5, N7; some dark reds and browns | measured, same survey |
| Shares per period | See `styles.py` | assumed |

The survey covers one wealthy district with a small sample. It is no average of Japan.

## Walls and windows by period

| Period | Walls | Windows | Basis |
| --- | --- | --- | --- |
| to 1987 | Sprayed mortar, one colour | Silver or bronze aluminium, sliding shutters in a case beside the window, bars | mortar 88 % in 1979 measured in [Hokkaido](https://www.hro.or.jp/upload/50074/1070802.pdf); rest observed |
| 1988 to 2000 | Mortar in two tones with a dark board between | Black or bronze, roller shutters, bay windows, lattice grilles | observed |
| 2001 to 2010 | Ceramic siding with tile or brick pattern | Bronze, champagne, white | siding 75 to 81 % measured in Hokkaido; rest observed |
| from 2011 | Light siding, stone pattern around the entrance | Champagne or black, narrow upright windows, white gutters | observed |

The Hokkaido shares are not those of Tokyo. No comparable series for Tokyo was found.

## Sizes

| Part | Size | Basis |
| --- | --- | --- |
| Aluminium sash, W × H | 1690 × 2030, 2560 × 2030, 1690 × 1170, 1690 × 970, 1235 × 970, 780 × 770, 640 × 770, 405 × 770, 365 × 1170 mm | specified, [JSMA](https://www.jsma.or.jp/Portals/0/images/useful/houreikijun/kikakusunpo(20210426).pdf) |
| Ceramic siding | 455 × 3030 mm | specified, product data |
| Roof slate | 910 × 182 mm visible | specified, product data |
| Concrete block | 390 × 190 × 100 mm, 10 mm joint | specified, common module |
| House grid | 910 mm | specified, common module |
| L-shaped gutter blocks | 600 mm long | observed |
| Floor area | 118.5 m² custom, 100.7 m² ready-built (2024) | measured, secondary source |

## Roadside, observed

Seen in street views of 2019 to 2025 in Nishitokyo, Kashiwa, Ageo and Zama. The pictures are
only looked at for comparison; none is stored or used as a texture.

- Concrete pole every 25 to 30 m with thick bundles of cables below the power lines.
- Asphalt with straight repaired trenches, fine cracks, weeds at the kerb.
- Low wall of two or three block courses with a fence above it; older lots have high walls
  with ornamental blocks and stains that run from the top.
- Garage gates, carports, meters and intercoms at the front, ducts and hoods at the side.
- South fronts carry a balcony as wide as the house, often with two garden doors in a row.
- Metal snow guards in rows on slate roofs, aerials on older ones.

## Open

- Shares of builders, colours and shapes for the Tokyo area.
- Apartment buildings: 44.9 % of all dwellings and 71.6 % in Tokyo are flats (measured, 2023,
  [Statistics Bureau](https://www.stat.go.jp/info/today/pdf/202.pdf)). They are not modelled yet.
