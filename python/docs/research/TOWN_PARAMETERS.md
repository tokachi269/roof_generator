# What an ordinary Japanese residential street is made of

Basis for `python/street`. Base town: a Tokyo suburb filled up and replaced house by house for
decades, some ten minutes on foot from the station. Each entry says how it is known:
**measured** (survey or statistics), **specified** (standard or product data), **observed**
(seen in street views) or **assumed**.

## Causes

A house follows from its causes in this order; nothing is attached afterwards.

1. Town: region, from which years its houses stand, distance to the station, zoning, land price.
2. Lot: shape, roads, north. The house is [fitted to it](../current/LOT_HOUSES.md).
3. Building: year built, builder, price. The year decides materials, colours, windows, roof.
   The last repair decides paint and wall boards again, but not windows, door and garden wall.
4. Rooms: sunny living room and bedrooms, entrance at the road, wet rooms at the back.
5. Openings: size and type from the room, glass and grilles from the distance to neighbours.
6. Equipment, then age: dirt, plants, weeds, repaired asphalt.

Every decision draws its own random numbers from the lot name and a topic, so that a new
decision or another lot never changes the ones that exist.

## Generator

`python/street` holds one module per cause: `district.py` (kind of area), `blocks.py` and `division.py` (lots), `plan.py`
(house, roof), `styles.py` (period), `rooms.py`, `house.py`, `windows.py` and `balcony.py`, `equipment.py`
(where meters, gas and cooling go), `meters.py` and `appliances.py` (what they look like), `additions.py` (what families add later), `belongings.py`
(bicycles, planters, bins), `foot.py` (free ground along the walls), `roofing.py` (courses, ridges, verges),
`skin.py` (strips, laps, cracks), `fittings.py` (vents, dish, telephone line), `planting.py`, `fences.py`, `roadside.py`,
`car.py`, then `poles.py` and `drops.py`. None of them needs Blender. `materials.py` and
`python/blender_street.py` turn the result into procedural materials and renders. The commands
are listed in [Town design](../current/TOWN.md).

The camera takes position, heading, pitch and field of view, so that a street view of a
similar road can be put beside the picture. The tests `test_street.py`, `test_town.py` and
`test_service.py` cover rooms and houses, blocks and lots, poles and service drops.

Not there yet: roads that slope, apartment buildings, signs, close-up cars, export with baked textures for a game engine.

## Kinds of areas

`district.py` holds what is set for an area: how many houses stand from which years, rows by one
builder, lots without a house, lot size and its spread, cars, what may be built on a lot, price, greenery, upkeep, open fronts.
The rest follows house by house: storeys from lot size and rules, a garage below the house
where no place is left beside it, no fence where the front is narrower than a metre, plants
from greenery, age and room.

| Name | Meaning | Seen in street views of |
| --- | --- | --- |
| `suburb` | Houses of every age since the war side by side, half of them from after 1997 | Nishitokyo, Nagareyama (older part), Machida, Kasukabe, Tokorozawa, Kashiwa |
| `estate` | Ready-built rows since 2014: boxes with hardly any eaves, two tones, open fronts with a slender tree, posts and a letter box | Nagareyama (newer part) |
| `inner` | Old streets near the centre: small lots of uneven size, a third of the houses from before 1981 between new ones of three storeys, few cars, flower pots, no front garden | Sumida, Arakawa, Katsushika, Adachi, Kita, Kawasaki |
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
| Slant from a road: a house that stands back may rise as if the far side of the road were that much further away, measured to its eaves | specified, same article; [Gifu](https://www.pref.gifu.lg.jp/uploaded/attachment/510422.pdf) on what is measured, [Nagoya](https://www.city.nagoya.jp/_res/projects/default_project/_page_/001/018/604/03.pdf) for the width plus twice the distance |
| 10 % more coverage at a corner | specified, article 53; each city sets the conditions. Two roads that turn by at least 60° and a third of the outline at roads follow [Ichikawa](https://www.city.ichikawa.lg.jp/common/000285208.pdf), whose ten metres for both roads together are left out |
| No setback beyond a sixth of the depth of the lot | assumed |
| Houses near the centre may exceed the slant of the road by the rule of the open sky; its test is not modelled, `inner` has a steeper slant instead | specified, same article; the value 2.5 is assumed |
| Wooden houses of three storeys in cities since the amendment of 1987 | specified, same act; shares assumed |
| `ages`, `RENEWAL`, `lot` and `spread` of `inner` | measured, see below |
| `FURTHEST` in `division.py`: no lot is wanted further than 1.2 deviations from the usual size | assumed; without it a downtown lot in 200 was four times as large, with an ordinary house and a bare garden |
| `lot` 125 m² in `suburb` | near the mean of detached houses in [Suginami](https://www.city.suginami.tokyo.jp/documents/6464/030-suginaminomachinougoki0603.pdf), 131.6 m² without lots over 500 m²; the value is assumed |
| `smallest`: 70 m² in `suburb` | as [Setagaya](https://www.city.setagaya.lg.jp/documents/3852/4-6_.pdf) asks at 60 % coverage (read in a search result only); the others assumed |
| `PARTED`: land from 1.35 times the usual lot on was sold in two, where both parts are at least as large as `smallest` | assumed |
| `rear`: half of the owners of larger land sold cheap lots behind others, a tenth in `villas` | fitted to the share of such lots, see below |
| `cars`: .4 in `inner`, .85 elsewhere | assumed. There are about .25 registered cars per household in Sumida and 1.03 in the country, but that counts flats and leaves out light cars in Sumida |
| `mains`: a gas main below three of four streets, below all in `inner`; a quarter of the houses since 2001 without gas | assumed; no share per town was found |
| All other shares and sizes in `DISTRICTS` | assumed from the pictures |

## Age of the houses

No area dates from one year. The year of a house is drawn from the detached houses that stood in
the housing survey of 2018, the last period carried on to today.

| Detached houses, 2018 | to 1970 | 1971–80 | 1981–90 | 1991–2000 | 2001–10 | from 2011 | unknown |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [Saitama](https://www.pref.saitama.lg.jp/documents/28426/h30jutakutochitokeichosagaiyo.pdf), thousands | 120.6 | 247.3 | 281.9 | 325.4 | 324.9 | 243.8 | |
| [Sumida](https://www.city.sumida.lg.jp/kurashi/zyuutaku/jyutaku_keikaku/jyuumasu7.files/dai2syou.pdf), % | 14.4 | 18.1 | 9.2 | 13.0 | 18.3 | 13.1 | 13.9 |

12.7 to 16.1 % of the owned houses from before 2001 had their roof or outer walls repaired between
2019 and September 2023 ([national survey](https://www.stat.go.jp/data/jyutaku/2023/pdf/kouzou_gaiyou.pdf)),
some 3 % each year. An old house therefore mostly shows newer paint or boards.

Houses of one street were built around the same time and are kept alike. `streets` says how much
the street decides (.4, assumed). It moves years between streets, not the shares of the town.

Lots in the old quarters of Sumida (Mukojima, Kyojima, Oshiage), same source: under 50 m² 27.5 %, to 60 m²
10.1 %, to 80 m² 17.8 %, to 100 m² 17.1 %, to 200 m² 17.0 %, more 2.4 %. A block is divided into
holdings first and each holding for lots of its own size. The generator still makes too few
lots below 50 m² (14 %). 3.2 % of the dwellings in Sumida are combined with a shop; shops are not modelled.

The common picture of old downtown, shopping streets and tiled entrances, is not the axis of
`inner`. Tiles around the entrance are one style of the 1970s among others; their share is assumed.

## Colours

| Subject | Finding | Basis |
| --- | --- | --- |
| Walls | Hue 2.5YR to 5Y, value mostly 8 to 9, some 6 to 7, chroma .5 to 2 | measured, [Ashiya](https://www.city.ashiya.lg.jp/toshikeikaku/fuzokukikan/documents/keikannsin_siryou1_4h22_2.pdf) |
| Roofs | Mostly achromatic, N3 most often, also N2, N5, N7; some dark reds and browns | measured, same survey |
| Roofs from above | 13 % white, 14 % light grey, 37 % grey, 11 % dark, 10 % red and brown, 5 % green, 2 % blue, 4 % beige; the rest unclear | measured on 203 roofs in two aerial pictures of Kohoku, Yokohama. Exposure unknown, so white and light grey may be grey roofs in the sun |
| Repainted roofs | Of the slate and steel roofs of renewed houses a quarter gets new sheet metal and 55 % a coat, mostly grey | assumed, set to meet the row above |
| Black roofs | Hardly any before 2001 | as above |
| Red tiles in the southern style | A few houses of 2001 to 2010, each with its own tile | assumed |
| Cars | White 38 %, black 18 %, silver 10 %, blue 9 %, grey 7 % of new cars | measured, [Axalta, Japan, 2022](https://secure.axalta.com/content/dam/New%20Axalta%20Corporate%20Website/Images/Color/2022-axalta-color-popularity-regional-graphics.pdf) |
| Shares per period | See `styles.py` | assumed |

The survey covers one wealthy district with a small sample. It is no average of Japan.

## Walls and windows by period

| Period | Walls | Windows | Basis |
| --- | --- | --- | --- |
| to 1970 | Mortar, dark boards or ribbed metal, sheet-metal roofs | Silver aluminium, sliding doors of frosted glass, small metal canopies | observed |
| 1971 to 1987 | Sprayed mortar in one colour, some with tiles around the entrance, painted railings | Silver or bronze aluminium, sliding shutters in a case beside the window, bars | mortar 88 % in 1979 measured in [Hokkaido](https://www.hro.or.jp/upload/50074/1070802.pdf); rest observed |
| 1988 to 2000 | Mortar in two tones with a dark board between, some small tiles all over | Black or bronze, roller shutters, bay windows, lattice grilles | observed |
| 2001 to 2010 | Ceramic siding with tile or brick pattern | Bronze, champagne, white | siding 75 to 81 % measured in Hokkaido; rest observed |
| from 2011 | Light siding, stone pattern around the entrance | Champagne or black, narrow upright windows, white gutters | observed |

The Hokkaido shares are not those of Tokyo. No comparable series for Tokyo was found.

## Roofs

A roof is built from what lies on it, not painted: tiles 265 × 235 mm in waves, slabs 455 × 182 mm in courses, sheets
with upright seams. The ridge of a tiled roof is made of flat tiles in mortar below round ones and ends in a carved tile.
Slate and metal roofs end in bent sheets. Below open eaves rafters show on houses to 1977, purlins at the
verges to 1987, and an opening airs the space below the gable to 2010. Sizes of tiles and slabs are product data, the periods observed
in the pictures the user collected in 2025; the shares are assumed.

## Gardens

Every household keeps three trees, three shrubs and two low plants out of what was sold when it was built (`planting.py`):
pines, camellias, persimmons and azaleas to 1987, golden cypresses, roses and red hedges to 2000, ash, olive and photinia since.
Shrubs stand in groups of one kind along every boundary that lies more than 1.4 m from the house, trees before them where a crown
has room, low plants along the edge. They touch but never grow into each other. Nothing stands quite upright, and pots stand
neither in line nor level. Kinds seen in street pictures, shares assumed.

There are about fifty kinds in three shapes each (`plants.py`), and no two plants of one shape have the same size, turn, lean or
green. Leaves are rather pale and dull, as pictures of streets show; only camellias, citrus and yews are dark. The leaves stand
in the order of their use: the first part of them, drawn larger, looks like the whole plant from further away.

Weeds come up where there is earth: in the joint between lot and road, between slabs, along boundaries, never through a slab.
Beside neglected houses nobody walks through the gap to the neighbour any more, and weeds fill it.

Nearer to the house gravel covers the ground, on newer lots without interest in plants all of it.
Lots larger than usual carry larger houses, in proportion to their size up to 1.45 times the usual ones (assumed), so that no garden looks like a vacant lot.

Few grow vegetables: one garden in six with earth, if it has a place in the sun (`openland.py`, share assumed). It is a rectangle of a few
tatami at a boundary with short ridges 74 cm apart and one crop on each, some below black film, at times with boards or blocks around it.

The middle of a block is seldom a garden: houses stand there with gaps to pass. So a house moves away from its road and to the
north until only the usual gap is left behind it, at most 6.5 m where the car stands before it and 2.5 m otherwise (`core/lot.py`,
lengths assumed). In the two test towns the deepest tenth of the land behind the houses shrank from 3.1 to 2.0 m and from 4.0 to
2.6 m. What the sun does not reach there carries no beds, only a plant of the shade here and there (`planting.py`).

## Dirt

Dirt is drawn where its cause is, never as noise laid over everything. Each face knows the edge
that sheds water onto it (`Parts.water`); the materials read the distance from it.

| Cause | Where | Basis |
| --- | --- | --- |
| Water from an upper edge takes soot along | Trails that begin at the edge, each of its own length, thinning out downwards | observed; [builders](https://jl8.jp/exterior-wall-raindrop/) explain it the same way |
| A sill sends its water to its ends | Strongest trails below the ends of windows, also across the next storey | as above |
| Eaves and canopies keep rain off | No trails there, only even dust | observed |
| The ground splashes | Darker band at the foot | observed |
| Damp and shade | Green, in places reddish brown algae on the north side and low down | [builders](https://www.lrtk.lefixea.com/blog-js/exterior-wall-inspection245); the colours and amounts are assumed |
| Bare concrete ages all over | Even film, most below the top and at the foot, without a sharp border | measured in pictures, below |
| Sun on roofs | The coat bleaches towards grey | observed (Adachi, Machida) |
| Water that stays on roofs | Dark green growth at the lower edges of the courses, lichen spots, more to the north | moss after some ten years, [roofers](https://itp.ne.jp/kurashi-column/roof-exterior/article139/); amounts assumed |

| Rust | On ribbed steel, sheets and shutters: from the nails, the cut edges and the laps, running down from there. On roofs left alone for decades also in the middle, but sheet by sheet: one rusted through beside one almost sound, drawn out down the slope and cut off at the seams; not built, as lived-in houses are repainted | observed; the repainting is assumed |

Dirt on walls only darkens the surface, so its texture stays visible. Paint resets the wall, not the
garden wall. Compared with four street views, wall against asphalt in the same light:

| Block wall | Brightness, median | Brightest to darkest 5 % | Top row to middle |
| --- | --- | --- | --- |
| Pictures in the sun (Adachi, Kawasaki) | 1.1 to 1.4 | 3.0 to 3.2 | .63 to .73 |
| Pictures in the shade (Katsushika; Arakawa is rendered and blacker) | 2.1 | 4.5 | .56 |
| Render, in the sun | 1.3 | 4.8 | .47 |

Four pictures of unknown exposure only show the range. The same measure on house walls found
2.4 to 3.2 for white walls in the sun and hardly any unevenness, so those carry little dirt.

Relief is given in millimetres (`relief`): blocks have open pores, worn edges, joints struck back
and small steps from one to the next; sprayed mortar has grains on a wall that is never quite flat.
The depths are assumed.

Shine follows one rule for every surface (`Graph.finish`): it varies by about a fifth within a surface,
and dirt is dull whatever it lies on. Thin sheets and mouldings carry long, shallow waves that
only reflections show. All amounts are assumed; compare them against the sun, where they matter.

## Equipment and additions

| Part | Rule | Basis |
| --- | --- | --- |
| Air conditioners | One outdoor unit per cooled room: living room 95 %, bedrooms 66 %, tatami rooms 50 % | set so that a town has 2.4 (`inner`) to 3.0 (`suburb`) per house; measured 2.89 per household of two or more, [Cabinet Office, March 2023](https://www.esri.cao.go.jp/jp/stat/shouhi/honbun202303.pdf) |
| Their pipes | Covered or taped, down the wall where no window is in the way | observed |
| Gas | Meter with pipes on a main, two bottles elsewhere, a tank and heat pump without gas | observed; shares assumed |
| Electricity meter | One that is read from afar, 15 cm wide and 21 cm high, in a moulded case with a window; on half of the houses before 1988 on a board with its cables in the open, a quarter of those still with a disc | size of the meter: [Mitsubishi Electric](https://www.mitsubishielectric.co.jp/fa/products/pmng/pmd/pmerit/whm_smart/index.html); case and board observed in pictures, shares assumed |
| Water meter | A lid of 29 x 18 or 37 x 23 cm near the road, in the slab, the path or the earth, of blue, black, grey or green plastic or iron, and the small round one of the stop cock | sizes of spare lids for 13 and 20 mm as sold for boxes by Maezawa; colours observed, shares assumed |
| Gas heater | On the wall, 35 or 46 cm wide; its pipes hang in the open or, on half of the houses since 2001, behind a cover. A third of those before 1988 stand on the ground with a chimney | observed; shares assumed |
| Washing outside | 41 % of the houses on a day | measured, [Panasonic, 2026](https://panasonic.jp/topics/2026/05/000001201.html) |
| Quilts over the balustrade | 12 % | assumed |
| Railings before upper windows | 65 % before 1988, 25 % to 1994 | observed; shares assumed |
| Plastic roofs over balconies | 40 % before 2001, 15 % to 2014 | observed; share assumed |
| Before a garden door | Step, deck (from 1988), plastic roof (before 2011) or poles for washing (before 2001) | observed; shares in `additions.py` assumed |
| Room built on later | One storey, before 1988, 22 % where wall and garden have room for it | observed; share assumed |
| Vents | A hood for bath, toilet and most washrooms, one for every living room and bedroom since 2003, half of them since 1988; a large one for the kitchen, with a box over the fan before 1995 | ventilation of all rooms specified since 2003 (Building Standards Act); rest observed, shares assumed |
| Satellite dish | 22 %, towards the southwest | assumed |
| Aerial | To 2008: 60 % on the roof, half of these with their analogue rods, 12 % on a bracket; since then 18 %, 10 % and 30 % flat on the wall. All look at one transmitter | kinds observed; analogue ended in July 2011; shares assumed |
| Balcony within the house | 30 % of the balconies since 1978 that do not reach a corner and leave the room behind 2.2 m | observed; share assumed |
| Waste pipes on the wall | From toilets and baths upstairs, 65 % before 2001, 12 % since; every balcony with room for one has a rain pipe | observed; shares assumed |
| Small tiled roof over a wide window | 40 % of 1978 to 2010 on houses with tiles or slates | observed; share assumed |
| Telephone line on the wall | 75 % before 2001 | observed; share assumed |
| Canopies above windows, shutters of ribbed steel | to 1987, a fifth of the shutters closed | observed; shares assumed |
| Upright strip around windows | a third of the houses since 2001 | observed; share assumed |
| Cracks at the corners of windows | mortar from before 1995 that was not painted for long, 40 % of them filled | assumed |
| Bicycles 55 %, a third below a cover, planters and pots, bins, a tap with its hose | Before bare stretches of wall, nearest to the door first | observed in most views; shares in `belongings.py` assumed |

Additions and belongings take only ground that is free: inside the lot, off the house, the way to the door and
the parking, and never below a balcony or before a window.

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

## Lots without a house, and behind others

- A lot at the road and one behind it with a strip of 2.5 to 3.1 m, where the land is too narrow for two fronts (`division.py`).
  A strip needs two metres by law (Building Standards Act, article 43); how much less such a lot is worth is assumed.
- Owners also laid such strips on purpose, to offer cheap lots. In [Machida](https://kanazawa-u.repo.nii.ac.jp/record/1205/files/ED-PR-FUJISAWA-M-73.pdf)
  5.42 % of 108,149 houses stand behind others, 4.9 to 6.9 % where the land was readjusted and a tenth or more in 24 of its quarters (measured).
  In the sample town of `wire` 5.2 % of 515 lots do; there were 2.7 % of 443 before.
- Rented parking only where the cars take at least a third of the land. Otherwise the land is cut now and then, overgrown, covered
  with black cloth, or with a small plot of vegetables, some with a shack of steel sheets (`openland.py`). Shares assumed.
- One lot in fifteen or so has the garbage of its street at the end of its fence (share assumed; Ikoma asks for a place for about
  [15 households](https://www.city.ikoma.lg.jp/cmsfiles/contents/0000016/16017/settikijyun.pdf)). Six kinds (`garbage.py`): three walls about a
  metre high with a concrete floor, open to the road, as [Kitamoto](https://www.city.kitamoto.lg.jp/material/files/group/47/kaihatsu-youkou08.pdf)
  asks of new estates; a net alone, held down by bricks and bottles, as cities [sell it](https://www.city.hiratsuka.kanagawa.jp/common/200084980.pdf);
  a net on a pipe; a folding cage of net; a galvanised cage with a lid; a cabinet with sliding doors. New estates have the solid
  ones, old streets mostly nets (shares assumed). Bags of 45 litres are 65 cm wide when flat, so some 40 cm across when full. They are white
  or clear; one in fourteen has the colour of a city that sells its own (share assumed). The net lies on them, sags between them and ends on
  the ground. On half of them it is collection day; on the others the net is rolled up, the
  cage folded flat and the bottle crates stacked.
- Nothing is put out on a road where cars could not pass beside it. [Ichinomiya](https://www.city.ichinomiya.aichi.jp/_res/projects/default_project/_page_/001/074/536/kijun2026.pdf)
  allows a folding cage at a road up to 70 cm deep, where about five metres are left for cars, and wants it folded at other times;
  [Saitama](https://www.city.saitama.lg.jp/001/006/010/003/p002021_d/fil/itijiriyousarerukatae.docx) wants it put away on private land.
  In a lane the place is therefore a bay in the lot; where there is none, the cage is folded and the net rolled up against the fence.
  Where a road has no pavement, things stand beyond the kerb of its gutter, which takes 10 cm along the boundary.
- Small things stand around a house for a reason (`trifles.py`): kerosene cans, a stepladder, brooms and shovels, blocks and roof
  tiles left over, crates, a tub, bottles of water against cats, a scooter with a ball, a milk box, winter tyres, a watering can,
  an old chair, umbrellas, a traffic cone, and foam boxes from the fishmonger as planters.
  No animals, by decision.
  Kinds known from street pictures, except for the [bottles](https://newsable.asianetnews.com/lifestyle/the-mystery-of-water-bottles-on-japanese-streets-explained-sui7kt)
  without a source; shares assumed.

## Roadside, observed

Seen in street views of 2019 to 2025 in Nishitokyo, Kashiwa, Ageo and Zama. The pictures are
only looked at for comparison; none is stored or used as a texture.

- Concrete pole every 25 to 30 m with thick bundles of cables below the power lines.
- Asphalt with straight repaired trenches, fine cracks, weeds at the kerb.
- What closes a lot at the road is put together from a wall, what stands on it, a gate and its post (`fences.py`):
  to 1970 pierced blocks, Oya stone, boards or ribbed steel; to 1987 also bars, forged iron, planks and rendered walls;
  to 2000 split blocks and brick with cast panels or mesh; since then low blocks with mesh, slats or milky panels,
  slats from the ground up, and a free wall or a pole for bell and letters: a post, a slab, a frame with a board, or sleepers. A quarter of the older fronts was renewed.
  Kinds observed in street pictures, their shares and periods assumed
- A pole beside a gate stands before a leaf that does not open, so the front stays closed (assumed)
- Nothing stands quite as it was built. Corners of walls lean by up to half a degree, posts between them by a third more, panels sit up to 5 mm
  too high or low, and the free end of a gate has sunk by up to 11 mm; new ones hardly (`fences.py`; asked for after comparing with pictures, values assumed).
- Gates have two leaves, at times of unequal width, forged ones with a curved top; since 2001 often none (shares assumed)
- 40 % of the parking places of 1981 to 2015 have a gate, folding or lifted; half of the folding ones stand open (assumed)
  with ornamental blocks and stains that run from the top.
- Garage gates, carports, meters and intercoms at the front, ducts and hoods at the side.
- South fronts carry a balcony as wide as the house, often with two garden doors in a row.
- Metal snow guards in rows on slate roofs, aerials on older ones.

## Open

- Thirteen of 204 houses in the downtown test town and two of 139 in the suburb have a small pole of their own for the
  service line; four downtown get no line even so, as the walls of neighbours leave no gap. The length of 6.9 m is from
  [TEPCO](https://www.tepco.co.jp/service/custom/koujiten/naisen/images/01-j.pdf) (read in a search result only), 5 m over
  roads and the way on below the ground from [Panasonic](https://www2.panasonic.biz/jp/densetsu/haikan/sukkiripole/technique/framework.html);
  the thickness and the change from concrete to steel in 1990 are assumed. Newer houses also choose such a pole for its
  looks, which is not modelled.
- Shares of builders, colours and shapes for the Tokyo area.
- Apartment buildings: 44.9 % of all dwellings and 71.6 % in Tokyo are flats (measured, 2023,
  [Statistics Bureau](https://www.stat.go.jp/info/today/pdf/202.pdf)). They are not modelled yet.
