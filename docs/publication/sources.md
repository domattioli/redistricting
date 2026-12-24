# Sources

All opened on 2026-12-24. The second source in the table was found while the pilot was running. It did not change the plan. "Opened" means that the full text was fetched and the passage was found in it. Journal details
come from Crossref (api.crossref.org).

## Opened

| Source | Address | What it says that matters here |
| --- | --- | --- |
| Najt, DeFord, Solomon, *Complexity and Geometry of Sampling Connected Graph Partitions*, 2019 | arxiv.org/abs/1908.08881, section 4.3.1 | Changing links on a 36 by 36 grid changes the drawn plans and their seats. Names water links and rook or queen neighbours as choices. "No comprehensive analysis has been done to understand the impacts of these decisions." |
| Najt, DeFord, Solomon, *Empirical Sampling of Connected Graph Partitions for Redistricting*, 2020; Physical Review E 104, 2021 (the arXiv version was read) | arxiv.org/abs/2012.04564, section V | Again on grids, changing links can have "significant effects on the number of seats won". On real maps of New Hampshire and Kansas at four sizes of building block, the places where district lines fall change, less than on the grids. No seat counts for those two states, and no comparison of water or corner rules. |
| DeFord, Duchin, Solomon, *Recombination: A Family of Markov Chains for Redistricting*, 2019; Harvard Data Science Review, 2021 | arxiv.org/abs/1911.05725 | Defines ReCom. Future work: "Study the stability of ReCom summary statistics to perturbations of the underlying graph." Contiguity "has subtleties in practice, because of water, corner adjacency, and the presence of disconnected pieces". |
| Caldera, DeFord, Duchin, Gutekunst, Nix, *Mathematics of Nested Districts: The Case of Alaska*, Statistics and Public Policy, 2020 | arxiv.org/abs/2005.12732, sections 3.1, 4 and 5.2 | Three neighbour lists for Alaska precincts (1,105, 1,109 and 1,151 links). A fourth majority-Native House district in 1,358, 1,878 and 45,960 of 100,000 plans. Average Senate seats differ by up to 0.4 between the lists. |
| Tapp, Proebsting, Ramsay, *Parameter Effects in ReCom Ensembles*, 2025 | arxiv.org/abs/2505.21326 | 315 baselines, 7 states, 3 chambers. Varies population tolerance, county rule and method, not the neighbour list. Tolerance has "virtually no effect". County rules change seats "in a manner that is inconsistent". A distance above 0.1 "roughly corresponds to the eyeball test". |
| Anderson, Cannon, Feinberg, Friedman, *Census Dual Graphs: Properties and Random Graph Models*, 2026 | arxiv.org/abs/2604.04960 | Measures neighbour lists of counties, tracts and block groups, and compares them with random models, some based on triangulations. Draws no baselines. |
| Kenny, McCartan, Simko, Kuriwaki, Imai, *Widespread Partisan Gerrymandering Mostly Cancels Nationally, but Reduces Electoral Competition*, PNAS, 2023 | arxiv.org/abs/2208.06968, figure S8 | Baselines for all states. Tests other rules in Ohio (0.25 seats) and Alabama. |
| McCartan and others, *Simulated Redistricting Plans for the Analysis and Evaluation of Redistricting in the United States*, Scientific Data, 2022 | arxiv.org/abs/2206.10763 | Public baselines for all states, with the neighbour list stored in each file. |
| Agarwal, Alusi, Hsu, Syraj, Veomett, *States of Disarray: Cleaning Data for Gerrymandering Analysis*, 2025 | arxiv.org/abs/2503.13521 | Shows the hand work behind neighbour lists: short shared borders are changed to corner contacts. |
| Duchin, Tenner, *Discrete Geometry for Electoral Geography*, 2018; Political Geography, 2024 | arxiv.org/abs/1808.05860, section 5.2 | Building the list "requires a choice between so-called rook adjacency or queen adjacency". Some states say which one counts. |
| Esmaeili, Chakrabarti, Grape, Brubach, *Implications of Distance over Redistricting Maps: Central and Outlier Maps*, 2022, version of 2024 | arxiv.org/abs/2203.00872 | Defines a central map from the probability that two areas share a district. |
| McCartan, *Projective Averages for Summarizing Redistricting Ensembles*, 2024 | arxiv.org/abs/2401.06381 | Averages district figures back onto places, with control for many tests. |
| Dingus, Zhu, Gonatas, *Untangling the Dueling Expert Witnesses*, 2022 | arxiv.org/abs/2208.12609 | Pennsylvania baselines from two software packages, compared with court testimony. |
| Clark, Glenn, Lee, Villar, *Empirical Power Analysis of a Statistical Test to Quantify Gerrymandering*, 2025 | arxiv.org/abs/2501.05761 | How often one such test misses a biased map. |
| US Census Bureau, *Cartographic Boundary File* | census.gov/programs-surveys/geography/technical-documentation/naming-convention/cartographic-boundary-file.html | The files are clipped to a simplified outline of the country and should not be used for "geographic analysis including area or perimeter calculation". |

## Data

| Data | Address | Licence |
| --- | --- | --- |
| Block-group borders, cartographic file, 2020 | www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_bg_500k.zip | US government work, public domain |
| Block-group borders, TIGER/Line, 2020, one file per state | www2.census.gov/geo/tiger/TIGER2020/BG/ | US government work, public domain |
| Centres of population, 2020 | www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/CenPop2020_Mean_BG.txt | US government work, public domain |
| Votes per block group, official districts | `site/data/<ST>.json` in this repository | Votes CC BY-SA 4.0 (ALARM, Dave's Redistricting) and CC BY 4.0 (VEST), see each file's `meta` |

## Not opened, so nothing here rests on them

- E. Najt's doctoral thesis (University of Wisconsin). The library's address is blocked here. A search result suggests
  that it treats the same question.
- The journals' own pages on scope (Statistics and Public Policy, Harvard Data Science Review) are blocked here. The
  venue suggestions rest on what those journals have published.
- Court records and expert reports were not searched. They may contain such comparisons for single states.

## How the search was done

arXiv, Crossref, OpenAlex, a paper index and general web search, with these ideas: sensitivity of baselines to the
neighbour list, rook and queen, water contiguity, choice of building blocks, triangulated or centre-based neighbours,
sensitivity to rules, consensus and central maps. The papers citing the first two sources were also listed.
