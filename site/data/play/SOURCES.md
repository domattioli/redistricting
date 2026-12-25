# Sources of the playground data

Built by `scripts/build_play_graph.py` on 2026-12-25.

| Input | Used for | Source | Licence |
| --- | --- | --- | --- |
| 2020 block groups: people, centres (`site/data/national.json`) | `pop`, `x`, `y` | U.S. Census Bureau, 2020 Centers of Population | public domain |
| Block-group outlines `cb_2020_us_bg_500k` (sha256 `318e550249833310f32b4752961f3f557d19db5fb199aa9b4316b548dd5fee46`) | `shapes.json` | https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip | public domain |
| Shared borders and water links (`site/data/national_borders.json`) | `a`, `b`, `km` | derived from the outlines above | public domain |
| Places `cb_2020_us_place_500k` (sha256 `0d177eb93798cfbc88cdcbafed401dc0a3e6d9b062f80a3d431d4f903a0fc0e4`) | `place`, `places` | https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_place_500k.zip | public domain |
| Watershed Boundary Dataset, eight-digit units (sha256 of the extracted files `9e02f6a6b0238c4c856e34e7ff87801e33edf48431c732252c393fda92c202b8`) | `ridge` | U.S. Geological Survey, https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/WBD/HU2/Shape/WBD_<01..22>_HU2_Shape.zip | public domain (USGS asks for the credit "U.S. Geological Survey") |
| ACS county-to-county commuting flows 2016-2020, table 1 (sha256 `1dbf52bede8af185ec487e193903e19332c9633cbb3da689afcc382fef7317ee`) | `flow` | U.S. Census Bureau, https://www2.census.gov/programs-surveys/demo/tables/metro-micro/2020/commuting-flows-2020/table1.xlsx | public domain (U.S. government work) |
| Block-group areas (`site/data/shapes/<ST>.json`) | `area` | derived from the outlines above | public domain |
| Rivers and lakes (`site/data/layers/<ST>.json`) | `water` | Natural Earth 10m, nvkelso/natural-earth-vector@ca96624a56 | public domain |
| Commuting zones (`site/data/layers/<ST>.json`) | `cz` | Fowler 2024, csfowler/CommutingZones2020@90109bc2c9 | see that repository |
| 2024 president votes by block group (`site/data/<ST>.json`) | `votes_d`, `votes_r` | estimates; method in each state file, `meta` | CC BY-SA 4.0 (ALARM, DRA); VEST CC BY 4.0 |
| District of each block group today (`site/data/<ST>.json`) | `today` | per state, below | see each source |

## Notes

* `place` holds incorporated places and census designated places. A town that the Census Bureau records only as a
  county subdivision (much of New England) is not a place here.
* `water` is 1 when at least half of the shared border lies between block groups whose centre-to-centre line crosses a
  river or lake, and for every water link. Natural Earth holds large rivers and lakes only.
* `ridge` is 1 when the two units lie mostly in different eight-digit watershed units. It follows the watershed of
  each unit, not the exact divide, and some watershed boundaries follow rivers or coasts rather than high ground.
* `flow` is the commuting tie of the two units' counties, from 0 to 1: workers who live in one and work in the other,
  both directions, divided by the workers living in the county with fewer of them. 1 inside one county. It has no
  signal within a county. It is `null` where it could not be had: 184 edges, all between a
  Connecticut county and another county (the flows use Connecticut's planning regions, the units its old counties).
* `sci` (social ties) is not in this build.
* A unit can hold parts of more than one city or town after small units join; `place` is the one with most people.
* People total 330,759,736: the 2020 count of the 50 states (the District of Columbia is not in the data).
* Outlines are simplified (0.8 km) and rounded (0.1 km); islands under 1 km2 are not drawn.
  Alaska and Hawaii are insets, as in `national.json`. 98.9% of block-group centres of
  `national.json` fall inside their own projected outline (within 50 m).

## Districts of today

| State | Map | As of | Source |
| --- | --- | --- | --- |
| AL | 2023 legislative plan (SB 5), reinstated | 2023-07-21 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| AK | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| AZ | 2021 Independent Redistricting Commission congressional map | 2021-12-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| AR | 2021 enacted congressional plan | 2021-10 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| CA | 2025 Proposition 50 map (legislature-drawn; voter-approved) | 2025-11-04 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| CO | 2021 Independent Congressional Redistricting Commission map | 2021-11-01 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| CT | 2022 court-ordered special master plan | 2022-02-10 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| DE | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| FL | 2026 congressional plan (HB 1-D; plan EOGPCRP2026) | 2026-05-04 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| GA | 2023 remedial legislative plan (SB 2EX) | 2023-12-08 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| HI | 2021 Reapportionment Commission plan | 2022-01-28 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| ID | 2021 Commission for Reapportionment plan (C03) | 2021-11-10 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| IL | 2021 enacted plan (HB 1291) | 2021-11-23 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| IN | 2021 enacted plan (HEA 1581) | 2021-10-04 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| IA | 2021 enacted plan (SF 621; second LSA plan) | 2021-11-04 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| KS | 2022 enacted plan (SB 355 'Ad Astra 2') | 2022-02-09 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| KY | 2022 enacted plan (SB 3) | 2022-01-20 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| LA | 2026 enacted plan (SB 121 / Act 2 of 2026 Regular Session) | 2026-05-29 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| ME | 2021 enacted plan (LD 1739) | 2021-09-29 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MD | 2022 remedial plan (SB 1012) | 2022-04-04 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MA | 2021 enacted plan (H. 4256) | 2021-11-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MI | 2021 MICRC commission plan | 2021-12-28 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MN | 2022 court-drawn plan (Wattson v. Simon special panel) | 2022-02-15 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MS | 2022 enacted plan (HB 384) | 2022-01-24 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MO | 2022 enacted plan (HB 2909) | 2022-05-18 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| MT | 2021 Districting and Apportionment Commission plan (2 districts) | 2021-11-12 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NE | 2021 enacted plan (LB 1) | 2021-09-30 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NV | 2021 enacted plan (SB 1, 33rd Special Session) | 2021-11-16 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NH | 2022 court-adopted plan (Norelli v. Scanlan) | 2022-05-31 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NJ | 2021 Congressional Redistricting Commission plan | 2021-12-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NM | 2021 enacted plan (SB 1) | 2021-12-17 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NY | 2024 enacted plan (legislature's plan after rejecting IRC plans) | 2024-02-28 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| NC | 2025 enacted plan (SB 249 / S.L. 2025-95) | 2025-10-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| ND | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| OH | 2025 Ohio Redistricting Commission plan | 2025-10-31 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| OK | 2021 enacted plan (HB 1002) | 2021-11-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| OR | 2021 enacted plan (SB 881) | 2021-09-27 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| PA | Court-adopted plan (Carter v. Chapman) | 2022-02-23 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| RI | 2022 enacted plan (S 2162) | 2022-02-16 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| SC | 2022 enacted plan (S 865) | 2022-01-26 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| SD | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| TN | 2026 enacted plan (HB 7003; splits Memphis/Shelby County into three districts) | 2026-05-07 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| TX | 2025 enacted plan (HB 4 / PLANC2333) | 2025-08-29 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| UT | Court-ordered remedial map (plaintiffs' Map 1; League of Women Voters of Utah v. Utah Legislature) | 2025-11-10 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| VT | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| VA | 2021 court-adopted map (Supreme Court of Virginia; drawn by special masters) | 2021-12-28 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| WA | 2021 Redistricting Commission plan as amended by the Legislature (HCR 4407) | 2022-02-08 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| WV | 2021 enacted plan (SB 3033; two districts) | 2021-10-22 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| WI | 2022 court-adopted map (Gov. Evers' plan selected in Johnson v. WEC) | 2022-03-03 | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
| WY | Single statewide (at-large) district | at-large | jbeuckm/rednamyrreg@0e52af2 docs/data/enacted.geojson (Census 120th-Congress block equivalency file, simplified 0.35 km); map names from rpivo/gerrymandering-map@1ce47ff data/sources/states.csv |
