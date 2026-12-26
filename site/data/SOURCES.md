# Sources and third-party notices of the site data

Every input of the playground, with its licence, is listed in `play/SOURCES.md`. Below: today's districts and the
notice that travels with the map names.

## Everything under site/

| Source | Licence | Used by |
| --- | --- | --- |
| U.S. Census Bureau: 2020 block groups, centres of population, boundary and places files, AREAWATER, state geocodes, gazetteer, population estimates, ACS commuting flows 2016-2020, TIGER/Line 2026 cd120 | U.S. government work, public domain (17 U.S.C. 105) | every page |
| U.S. Geological Survey, Watershed Boundary Dataset | public domain | play |
| Natural Earth 10m rivers and lakes | public domain | play, draw, fair-lines |
| us-atlas 3.0.1 (state outlines, from Census files) | ISC, Copyright 2013-2019 Michael Bostock | state outlines in `<ST>.json` |
| VEST precinct results, through the ALARM Project (alarm-redist/census-2020) | VEST CC BY 4.0; ALARM data CC BY-SA 4.0 | votes on draw, fair-lines, state, regions, play |
| Dave's Redistricting / Redistricting Data Hub (dra2020/vtd_data) | CC BY-SA 4.0 (the repository adds: not to be sold) | 2024 votes on the same pages |
| Meta, Social Connectedness Index | CC0 (`other-pd-nr`) | play |
| rpivo/gerrymandering-map, map names and dates | MIT (below) | draw, fair-lines |
| Neighbour lists `graphs/` by GitHub user Meme-Bo22 (pull request #3 of this repository), checked equal to the Census borders | this repository's Apache-2.0 | fair-lines and builders |
| Latin Modern fonts | GUST Font License (`../fonts/GUST-FONT-LICENSE.TXT`) | every page |
| Alegreya fonts | SIL Open Font License 1.1 (`../fonts/ALEGREYA-OFL.txt`) | pages with `skin.css` |

## Today's districts

`current` in `<ST>.json` (and in `regions/`, `maps/`, `us_districts.json`, `play/`): U.S. Census Bureau,
TIGER/Line 2026, 120th Congressional Districts, https://www2.census.gov/geo/tiger/TIGER2026/CD/. U.S. government work,
public domain. Built by `scripts/build_current_districts.py`; a block group takes the district that holds its 2020
centre of population.

## Map names and dates

`current_meta.label` and `current_meta.as_of` in `<ST>.json` are from https://github.com/rpivo/gerrymandering-map at
`1ce47ff`, `data/sources/states.csv`, under the MIT License:

    MIT License
    
    Copyright (c) 2026 Ryan Pivovar
    
    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:
    
    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.
    
    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.
