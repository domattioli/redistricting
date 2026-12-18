> Exported from the Claude doc "Drawing Fair Maps: Idaho as a Worked Example" on 2026-12-10. The editable original is private to the owner; `Idaho_worked_example.docx` here is the same export with pictures.

# Drawing Fair Maps: Idaho as a Worked Example

Dec 7, 2026 · @Austin Smith

## Abstract

Neutral district maps for Idaho were sampled by computer without partisan data, in seven variants with different preferences for keeping communities whole. The enacted maps were compared with these ensembles and with a single consensus map.

For Congress, all 70,000 sampled maps and the enacted map produce two Republican-leaning districts. The enacted map splits Boise and ranks at the 29th percentile of typicality.

For the legislature, the enacted map ranks at the 86th percentile. It has four Democratic-leaning districts on the 2024 presidential vote, against three in the typical sampled map. Democrats won 7 of 35 state senate seats in 2026.

The same method is being applied to every state's congressional map, every state senate and most state houses.

## 1. Background

District boundaries decide which voters are counted together and so which party wins each seat. The same votes can yield different seat counts under different maps.

Consider 100 voters, 60 for Party A and 40 for Party B, in five districts of 20.

- Uniform split. Every district has 12 A and 8 B voters. A wins all five seats.

- Clustered B voters. Two districts are majority B. A wins three seats and B wins two.

- Packed A voters. A voters fill two districts. B wins the other three narrowly and holds a majority of seats with 40% of the vote.

All three maps meet equal population and contiguity. Ensemble analysis samples a large set of maps that meet the legal constraints and ignore partisan data (DeFord, Duchin & Solomon 2021). The ensemble defines the range of ordinary outcomes. An enacted map is then located within that range.

## 2. Study area

Idaho had 1,839,106 residents in 44 counties at the 2020 Census (U.S. Census Bureau 2021). Each of its 35 legislative districts elects one senator and two representatives, so the senate map is also the house map. Both enacted maps were drawn by the Idaho Commission for Reapportionment in 2021.

Table 1. Idaho districts.

|  | Congress | Legislature |
|---|---|---|
| Districts | 2 | 35 |
| Ideal population | 919,553 | 52,546 |
| Members per district | 1 U.S. Representative | 1 senator, 2 representatives |
| Enacted map | Commission plan C03 (2021) | Commission plan (2021), in use since 2022 |

The unit of analysis is the 2020 census block group (n = 1,284, mean 1,432 residents). Each block group is assigned whole to one district.

Figure 1. Population density and 2024 presidential vote by block group. Population concentrates in the Boise area, Coeur d'Alene, Idaho Falls, Pocatello and Twin Falls. Democratic neighborhoods are limited to Boise, Moscow, Pocatello and the Wood River Valley.

![](img/fig01.png)

## 3. Methods

### 3.1 Constraints

Every sampled map met three constraints. Each district was within 1% of ideal population. Each district was contiguous on the Census shared-border graph. Votes, party registration and incumbent addresses were not used.

### 3.2 Sampling

Maps were sampled with ReCom (DeFord, Duchin & Solomon 2021). Each step merges two adjacent districts, draws a random spanning tree of the merged area and cuts one edge that splits it into two districts of equal population. Repeated steps form a Markov chain that loses memory of its starting map. The first 2,000 steps of each chain were discarded and every 10th map was kept.

Figure 2. One ReCom step on two rural legislative districts in central Idaho. Both new districts are within 1% of ideal population.

![](img/fig02.png)

### 3.3 Convergence

Two chains were run per variant from different starting maps. A variant was classed as settled when the two chains' seat distributions differed by at most 0.10 in total variation and their median district vote shares by at most 1 percentage point. Unsettled variants are rerun with longer chains.

### 3.4 Variants

Seven variants were sampled. Six favor keeping a named unit whole, by giving weight 20 to graph edges inside that unit.

Table 2. Ensemble variants.

| Variant | Preference |
|---|---|
| Plain | None |
| Counties | Keep counties whole |
| Towns | Keep cities and towns whole |
| School districts | Keep school districts whole |
| Zip codes | Keep zip code areas whole |
| Watersheds | Keep USGS 8-digit watersheds whole |
| Natural features | Avoid cutting across ridges, large rivers and lakes |

A finding that holds in all seven variants does not depend on one definition of neutrality.

### 3.5 Partisan lean

Partisan lean is the Democratic share of the two-party vote. A district is Democratic-leaning above 50%. The 2024 presidential vote uses county totals of precinct results (Redistricting Data Hub, via Dave's Redistricting), spread within each county by the 2020 precinct pattern. The 2026 gubernatorial vote uses unofficial county totals (Idaho Secretary of State 2026), spread to block groups in proportion to each block group's 2024 presidential vote for the same party.

### 3.6 Typicality

A map's typicality is the population-weighted share of neutral maps that place each block group in the same district as that map, after aligning district labels. Each neutral map is scored against the others with itself left out. An enacted map's percentile is the share of neutral maps less typical than it. A percentile of 0 means less typical than every neutral map. A percentile of 50 matches the median neutral map.

## 4. Congress

### 4.1 Ensembles

All seven variants settled. Each produced 10,000 maps (70,000 in total), and the two chains of every variant agreed exactly on seat counts.

The maps fall into two families. In the more common one, Boise and the southwest form one district and the north and east form the other. In the second, Boise joins the panhandle and the southern belt from Twin Falls to Idaho Falls forms the other district. The district containing most of Boise is the more Democratic in both.

No sampled map produced a Democratic-leaning district (Table 3). Statewide Democratic two-party share was 31.2% for president in 2024 and 36.2% for governor in 2026.

Table 3. More Democratic district by variant. 2024 values are medians with 5th to 95th percentile ranges over all maps. 2026 values are the range over the three saved maps per variant.

| Variant | Settled | 2024 president | 2026 governor | Counties split (median) |
|---|---|---|---|---|
| Plain | Yes | 36% (32–37%) | 40–42% | 5 |
| Counties | Yes | 36% (32–37%) | 38–41% | 1 |
| Towns | Yes | 35% (32–37%) | 40–42% | 5 |
| School districts | Yes | 35% (33–37%) | 38–42% | 3 |
| Zip codes | Yes | 35% (32–37%) | 42% | 4 |
| Watersheds | Yes | 34% (32–37%) | 37–42% | 3 |
| Natural features | Yes | 34% (31–37%) | 37–44% | 4 |

The 2026 race was scored only on the saved maps (one typical map and the final map of each chain) because its results arrived after sampling. No variant exceeded 45% Democratic in either election.

Figure 3. Typical map per variant, the consensus map and the enacted map. Colors are matched to the consensus, with green the district closest to its Boise and southwest district. Text below each map gives the Democratic two-party share per district.

![](img/fig03.png)

### 4.2 Consensus map

A consensus map gives one reference map in place of tens of thousands. It was built from 21 maps, the typical map and two final maps of each variant. Each variant received equal weight and enacted maps were excluded.

District labels were aligned across maps by maximum shared population (Kuhn 1955). Each block group was then assigned by weighted vote. Weights came from STAPLE, which estimates each input's reliability from its agreement with the others (Warfield, Zou & Wells 2004). The result was repaired to meet the population and contiguity constraints, moving the least certain block groups first. Repair moved 8.0% of residents.

The consensus divides the state into west and east. Mean population-weighted agreement with the inputs was 77.7%. Agreement was lowest in the Wood River Valley and along the district boundary.

Figure 4. Consensus congressional map. Shading gives the share of neutral maps that agree with each block group's district.

![](img/fig04.png)

Table 4. Democratic two-party share of the consensus districts.

| District | 2024 president | 2026 governor (est.) |
|---|---|---|
| Boise and southwest | 36% | 41% |
| North and east | 26% | 31% |

Both districts lean Republican in both elections.

### 4.3 Enacted map

The enacted map lies within the ensemble range. It ranks at the 29th percentile of typicality and yields the same seat outcome as every sampled map. Its main departure is Boise. The enacted map splits Ada County between the two districts, while most sampled maps keep Boise in one district.

Table 5. Enacted congressional map against the ensembles.

| Measure | Enacted | Neutral maps |
|---|---|---|
| Residents in the same district as the consensus | 64% | 82% median (55–96%) |
| Typicality | 0.65 | 0.68 median (minimum 0.46) |
| Typicality percentile | 29 | 50 by definition |
| Democratic-leaning districts, 2024 president | 0 of 2 | 0 of 2 in all 70,000 |
| Democratic-leaning districts, 2026 governor (est.) | 0 of 2 | 0 of 2 in all 21 saved |

Table 6. Democratic two-party share of the enacted districts.

| District | 2024 president | 2026 governor (est.) | 2026 U.S. House (actual) |
|---|---|---|---|
| 1 (north, west, part of Boise) | 29% | 32% | 31% |
| 2 (east, most of Boise) | 34% | 41% | 44% |

Estimated 2026 gubernatorial shares fell within 3 points of the actual 2026 U.S. House results (Idaho Secretary of State 2026).

## 5. Legislature

The enacted legislative map is more typical than 86% of sampled maps. It has one more Democratic-leaning district than the typical sampled map on the 2024 presidential vote (four against three).

### 5.1 Ensembles

Each variant produced 21,000 maps (147,000 in total) under the constraints of Section 3.1. Four variants settled (Plain, School districts, Watersheds, Natural features). Counties, Towns and Zip codes did not. Their chains still differ by up to 0.19 in seat distribution or 1.7 points in vote share, and they will be rerun with longer chains.

Ada County holds nine to ten districts and Canyon County about four. Variants differ mainly in how they divide the Boise and Nampa suburbs.

Figures 5 and 6. Typical map per variant, the consensus map and the enacted map, shaded by 2024 Democratic two-party share. Figure 6 enlarges Ada and Canyon counties.

![](img/fig05.png)

![](img/fig06.png)

![](img/fig07.png)

On the 2024 presidential vote the typical sampled map has three Democratic-leaning districts, nearly all in Boise. Between 13% and 47% of maps per variant have four or more (Figure 7). On the 2026 gubernatorial estimate the 21 saved maps have three to six, most often four or five.

Figure 7. Distribution of Democratic-leaning districts per variant, 2024 president.

![](img/fig08.png)

Idaho legislative ensembles, 21,000 maps per version; 2024 presidential vote (two-party)

### 5.2 Consensus map

The consensus was built as in Section 4.2. Mean agreement was 65.1%, lower than for Congress because 35 districts allow more variation. Repair moved 18.3% of residents. The consensus has four Democratic-leaning districts in both elections.

Figure 8. Consensus legislative map shaded by agreement, statewide and Boise area. Disagreement concentrates along district edges and in the suburbs west of Boise.

![](img/fig09.png)

### 5.3 Enacted map

Table 7. Enacted legislative map against the ensembles.

| Measure | Enacted | Neutral maps |
|---|---|---|
| Residents in the same district as the consensus | 68% | 66% median (62–72%) |
| Typicality | 0.57 | 0.54 median (minimum 0.51) |
| Typicality percentile | 86 | 50 by definition |
| Democratic-leaning districts, 2024 president | 4 | 3 typical |
| Democratic-leaning districts, 2026 governor (est.) | 6 | 3–6 in saved maps, consensus 4 |
| Seats won by Democrats, 2026 state senate | 7 | — |

Idaho law limits county splits in legislative maps (Idaho Const. art. III, §5. Idaho Code §72-1506). Several variants share that preference, which likely explains the high percentile.

The extra Democratic-leaning district is in central Boise. The enacted map has four there (Districts 16 to 19). Typical sampled maps have three and join the rest of central Boise to Republican suburbs. Democrats also won Districts 15 (west Boise), 26 (Wood River Valley) and 29 (Pocatello) in 2026, for 7 of 35 seats.

Figure 9 orders each map's districts from most Republican to most Democratic and compares the enacted map with the Plain ensemble. Enacted districts 22 to 24 (30% Democratic) sit below the neutral range (31–35% median). Enacted districts 30 to 32 sit at the top of it. The 32nd district reaches 50.6% Democratic against a neutral median of 48.0%, which produces the fourth Democratic-leaning district.

Figure 9. Ordered district vote shares, enacted and consensus maps against 21,000 Plain maps, 2024 president.

![](img/fig10.png)

The 2026 gubernatorial estimate predicted the winning party in 34 of 35 senate races. The miss was District 15, estimated at 49.5% Democratic and won by the Democrat with 54.5%.

![](img/fig11.png)

Figure 10. Estimated vs. actual 2026 Democratic two-party share, enacted senate districts. Idaho Secretary of State (2026), unofficial.

## 6. Hypothetical: three congressional districts

This section asks what a third seat would change. Idaho has two seats. The method is the same as in Section 4 with three districts of about 613,000 people each. No enacted map exists to compare.

### 6.1 Ensembles

All seven variants settled. Each kept 10,000 maps. Every map in every variant gives Democrats 0 of 3 districts in 2016, 2020 and 2024. The most Democratic district holds 34% to 42% of the 2024 vote across the middle 90% of maps. In the saved maps it reaches 42% to 45% on the 2026 governor estimate. No neutral map crosses 50%.

The maps share one layout (Figure 11). One district takes the north and most of the rural center. One takes the east, from Twin Falls to Idaho Falls and Pocatello. The third sits in the Treasure Valley. Variants differ mainly in where the Treasure Valley district ends. Plain, Counties and School districts give it the southwest corner. Towns, Zip codes and Watersheds keep it small around Nampa, Meridian and western Boise. The median map splits 2 counties under Counties and 4 to 6 under the rest.

Figure 11. Typical map per variant and the consensus map, three districts. Democratic two-party share under each map.

![](img/fig12.png)

### 6.2 Consensus map

The consensus map agrees with the neutral maps on 90% of residents on average (two-district congress 78%, senate 65%). Repair moved 8.5% of residents. The largest population deviation is 0.8%. The Treasure Valley district covers Nampa, Meridian, Caldwell and western Boise. Central and northern Boise join the northern district (Figure 12). Disagreement concentrates on the line between the Treasure Valley and the north and in the Wood River Valley.

Table 8. Democratic two-party share by district, consensus map, three districts.

| District | 2024 president | 2026 governor (est.) |
|---|---|---|
| Treasure Valley (green) | 37% | 43% |
| North and center (gold) | 30% | 32% |
| East (purple) | 26% | 34% |

Figure 12. Consensus map, Boise close-up and agreement. Darker orange marks block groups where neutral maps disagree.

![](img/fig13.png)

### 6.3 Finding

A third seat does not produce a Democratic-leaning district under neutral rules. Democratic voters are too few and too spread out to make up a majority of one third of the state.

## 7. Limitations

The ensembles describe what is ordinary under the stated constraints. They do not establish whether a map is fair or lawful.

- Atypical is not unlawful. Enacted maps weigh communities of interest, the Voting Rights Act and public testimony, which the sampler ignores.

- Typical is not proportional. Where one party's voters are clustered, neutral maps can still underrepresent it. Idaho's sampled legislatures give Democrats about 3 of 35 districts (9%) on 31% of the 2024 presidential vote.

- Block groups are coarser than census blocks. Enacted lines can be finer than any sampled line.

- The enacted legislative map was reconstructed by assigning each block group to the district containing its population center. Split block groups were assigned whole, giving population deviations up to 10%.

- The 2026 results are unofficial (portal last updated 3 December 2026, 44 of 44 counties) and are estimated below the county level from the 2024 pattern. The 34-of-35 senate validation supports the estimate.

- Third-party votes are excluded. Independent John Stegner received about 8% for governor in 2026.

- A single race reflects its candidates as well as party strength. Two elections are reported for this reason.

## Glossary

| Term | Plain meaning |
|---|---|
| Block group ("neighborhood") | Census area of about 1,400 people. The unit every map is built from |
| Consensus map | The single map the neutral maps agree on most, made legal |
| Democratic-leaning district | A district where the Democrat got more votes than the Republican in the election named |
| Democratic share | Democratic votes divided by Democratic plus Republican votes |
| Ensemble | A large collection of computer-drawn neutral maps |
| Neutral map | A map drawn by computer without votes, party or incumbents, following only the basic rules |
| ReCom | Sampler that merges two districts and re-splits them (DeFord, Duchin & Solomon 2021) |
| Settled | Two independent runs, started from very different maps, agree on the results |
| STAPLE | Weighted vote that favors maps that usually agree with the majority (Warfield, Zou & Wells 2004) |
| Typical map | The saved map whose statistics sit closest to the middle of its version's maps |
| Version | One of the seven ideas of neutral (Plain, Counties, Towns, School districts, Zip codes, Watersheds, Natural features) |

## References

DeFord, D., Duchin, M., & Solomon, J. (2021). Recombination. A family of Markov chains for redistricting. *Harvard Data Science Review*, 3(1). Preprint [arXiv:1911.05725](https://arxiv.org/abs/1911.05725)

Idaho Secretary of State. (2026). *General Election, November 3, 2026. Unofficial results* [Data set]. [https://app.enhancedvoting.com/results/public/id/elections/nov2026](https://app.enhancedvoting.com/results/public/id/elections/nov2026)

Kuhn, H. W. (1955). The Hungarian method for the assignment problem. *Naval Research Logistics Quarterly*, 2(1–2), 83–97.

U.S. Census Bureau. (2021). *2020 Census block groups, centers of population and cartographic boundary files* [Data set].

U.S. Census Bureau. (2026). *TIGERweb Legislative MapServer, 2026 State Legislative Districts, Upper* [Data set]. [https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer](https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer)

Warfield, S. K., Zou, K. H., & Wells, W. M. (2004). Simultaneous truth and performance level estimation (STAPLE). An algorithm for the validation of image segmentation. *IEEE Transactions on Medical Imaging*, 23(7), 903–921.

Election data for 2016 to 2024 come from the Voting and Election Science Team, the ALARM Project and the Redistricting Data Hub via Dave's Redistricting (CC BY and CC BY-SA).

## For AI agents (detailed)

- Repo: C:\Users\austi\Documents\Code\redistricting, branch staple-consensus (PR #4). Units: site/data/ID.json (1,284 block groups, CenPop2020 order; current = 2021 commission plan C03).

- Congress ensembles: site/data/ensembles/ID<suffix>.json, stored maps in site/data/ensembles/maps/; suffixes .census, .county20.census, .town20.census, .school20.census, .zip20.census, .huc20.census, .nature20.census (= Plain, Counties, Towns, School districts, Zip codes, Watersheds, Natural features). 2 chains x 50,000 moves, keep every 10, tol 1%. All seats TV 0.0.

- Senate ensembles: site/data/legislative/senate/ensembles/ID<suffix>.json (2 x 105,000 moves, 21,000 samples each). Not yet passing batch.check(0.10, 0.01): county20 (share diff 0.0167), town20 (TV 0.1253), zip20 (TV 0.1885); queued for legislative --failed --longer.

- Consensus: site/data/consensus/ID.staple.census.json (agree 0.777, repair 7.99% pop); senate site/data/legislative/senate/consensus/ID.staple.census.json (built 2026-12-07 with legislative --chamber senate --states ID --consensus-only; agree 0.651, repair 18.31%).

- Official-map rank: compare_official logic (leave-one-out support over the 21 aligned stored maps, equal weight 1/3 per map within each scheme). Congress: support 0.652 vs median 0.682, rank 0.286, same-as-consensus 0.644. Senate: support 0.566 vs median 0.536, rank 0.857, same-as-consensus 0.682.

- Enacted legislative map: TIGERweb Legislative MapServer layer 1 (2026 SLDU, Idaho = 2022 plan), assigned by CenPop2020 block-group centre (point in polygon, 0 misses); max deviation 9.76% from that approximation.

- 2026 governor: enhancedvoting public API .../api/elections/id/nov2026/data/ballot-item/01000000-70f4-ca87-1a95-08df23ecef0e (unofficial, asOf 2026-12-04T03:20Z). County D (Pickens) and R (Little) spread to block groups by each unit's share of the county's 2024 pres vote for the same party. Statewide two-party D 0.3617 (pres2024 0.3124). Senate and U.S. House results from the same API (one ballot item per contest).

- Validation: estimated 2026 gov lean of the enacted senate districts predicts 34/35 actual 2026 senate winners (miss: SD15, est 0.495 D, actual 0.545).

- Scripts and outputs (copies committed in docs/idaho/scripts and docs/idaho/data; this doc exported to docs/idaho/README.md and .docx; 3-district run cd3.py, cd3_report.py): C:\Users\austi\.cache\redistricting\geo_runner\idaho_explainer\analyze.py (numbers, out/summary.json), draw.py (pictures from cb_2020_us_bg_500k polygons, lon scaled by cos 44.5 deg).

