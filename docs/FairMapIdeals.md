# Fourteen ideals compete to define fair maps

> Research and brainstorm for this repo, written 2026-12-10 from web searches of state law, election-commission sites and the literature. Items marked † or "(unverified)" come from background knowledge and need checking before citing. Companion to `docs/LiteratureReview.md`.

## In short (for people)

- There is no single "fair map". Law and theory name about fourteen separate goals, and several of them provably cannot all be met at once. A fair map is always a choice about which goals win when they clash, and who makes that choice.
- Every democracy agrees on a small core: districts of nearly equal population, drawn in one piece, mostly following existing county or town lines, by people who are not choosing their own voters. Almost all US states require contiguity (49 of 50) and most respect counties and towns (44) and compactness (39).
- Outside the US, fairness is mostly about who draws and how, not about the result. Independent commissions draw without looking at votes. Countries that want fair party outcomes get them from proportional voting systems, which make district lines matter much less.
- Explicit party-fairness rules are rare even in the US. Only about 19 states ban drawing to favor a party, 7 ban using partisan data, 5 mention competitiveness and 3 set an outcome test (Michigan, Missouri, Ohio). Where they exist they usually rank last.
- For this repo, the seven keep-whole ensembles already cover the "territory" family (equal population, contiguity, administrative lines, geography, community). The missing families are partisan outcome, competitiveness, minority opportunity, continuity and stability. Those are better used as filters and report-card measures than as inputs to the consensus, because the strongest international norm is that the map is drawn blind to politics.
- A consensus across ideals is a value choice, not a discovery. The fused map should come with its weights stated, a majority-vote baseline, and a report card showing where it sits on each ideal.

The question "what is the platonic fair map?" has a clear answer from the evidence: there is no one map, but there is a stable set of ideals, and they sort into five families. **Equality** (equal weight of votes) is the only ideal every system treats as nearly absolute, and even it is a band, from near zero for US congressional seats to ±25% in Canada. **Territory** (contiguity, administrative integrity, natural geography, community, compactness) is the consensus core of written law. **Political outcome** (partisan neutrality, partisan fairness, competitiveness, minority representation) is contested, rarely codified and subject to formal impossibility results. **Time** (continuity, stability) is minor but universal. **Process** (an independent drawer, transparency and participation) is the one ideal every democracy studied has converged on. The fifty US states mostly legislate territory, the other democracies mostly legislate process, and normative theory mostly argues about outcomes. Because these ideals conflict (compactness against the efficiency gap, compactness against minority districts, neutral process against proportional outcome), any single fair map is a weighted compromise. This matters for a repo that fuses neutral maps. Its ensembles already encode the territory family, and the fused map is best read as "the typical map a politically blind drawer following these rules would make", which by political geography alone can still be partisan-biased. The rest of this report sets out the evidence state by state and country by country, distills the ideals with their measures and conflicts, and proposes which ideals should become ensembles, which should become filters, and how a consensus should weight them.

## Part 1. The fifty states write geometry into law and leave politics out

### Who draws, what is required, what is banned

The federal floor applies everywhere. Congressional districts must be as nearly equal in population as practicable (near-zero deviation) and state legislative districts "substantially equal", roughly under 10% total deviation, and all maps must comply with Section 2 of the Voting Rights Act (Reynolds v. Sims, Wesberry v. Sanders and Karcher v. Daggett, case cites from background knowledge, unverified). Everything else comes from state constitutions, statutes and adopted guidelines. The table below compresses the 2020-cycle criteria from NCSL's tables ([NCSL](https://www.ncsl.org/elections-and-campaigns/redistricting-criteria)), Loyola's "All About Redistricting" state pages ([LLS](https://redistricting.lls.edu/redistricting-101/who-draws-the-lines/)) and NCSL's mid-decade tracker ([NCSL tracker](https://www.ncsl.org/redistricting-and-census/changing-the-maps-tracking-mid-decade-redistricting)). NCSL counts "must consider" as required, so its tallies are approximate.

Codes: **Ct** contiguous, **Cp** compact, **S** political subdivisions, **COI** communities of interest, **Core** preserve cores of prior districts, **Inc** incumbent residence considered (usually to avoid pairing), **N** nesting, **G** natural or geographic features, **Min** state-law minority protection beyond federal VRA. "Leg" = state legislature as an ordinary bill. "At-large" = one congressional seat, no map. **†** = from the researchers' background knowledge, not re-verified (treat as a lead).

| State | Congress drawn by | Legislature drawn by | Key criteria | Ranked? | Partisan rules |
|---|---|---|---|---|---|
| AL | Leg | Leg | Ct, Cp, S, COI, Core (S/COI/Core subordinate); Inc allowed | Partly | None. 2023 map restored June 2026 after Callais |
| AK | At-large | Redistricting Board (independent) | Cp, Ct, COI (socio-economic area), S allowed; N 2:1†; drainage features† | No | None in text; 2022 court struck a senate pairing as a partisan gerrymander |
| AZ | Independent commission | Same | Pop, VRA, Cp, Ct, COI, S / visible features / tracts, competitiveness | Yes (ordered list†) | No party data in initial grid; incumbent homes not identified; competitiveness |
| AR | Leg | Board of Apportionment (governor, SoS, AG) | Leg: Ct, Cp, S, COI, Core; Inc allowed. Cong: none | No | Board may not favor party, incumbent or person |
| CA | Leg (Prop 50, 2026-2030); normally the commission | Citizens Redistricting Commission | Ct, COI, S (geographic integrity), Cp; N if possible† | Yes | No favoring party or incumbent; incumbent homes not considered; partisan data barred |
| CO | Independent commission | Independent commission | Ct, Cp, S, COI, competitiveness (last†) | Yes† | No favoring; maximize competitive seats after other criteria |
| CT | Leg 2/3, then backup commission, then court | Same | Leg: Ct, S (towns). Cong: none | No | None. 2022 court drew a "least change" map† |
| DE | At-large | Leg | Ct; prisoners counted at home† | No | No unduly favoring party or person |
| FL | Leg (bill, veto) | Leg (joint resolution, court review) | Tier 1: Ct, minority non-diminishment. Tier 2: Pop, Cp, S/G | Two tiers | Tier 1 bans intent to favor party or incumbent. New Cong map May 2026 |
| GA | Leg | Leg | Cp, Ct, S, COI; Inc allowed | No | None. VRA remedy vacated 2026 |
| HI | Reapportionment Commission (appointee) | Same | Cp, Ct, COI, S; island units, permanent features† | No | No unduly favoring party or person |
| ID | Commission (independent per LLS) | Same | Cp, Ct, S (minimize county splits), COI | No | No favoring party or incumbent |
| IL | Leg | Leg; backup commission with tiebreak by lot† | Leg: Cp, Ct, N 2:1†; Illinois VRA (Min)†. Cong: none | No | None |
| IN | Leg; backup commission | Leg | Leg: Ct. Cong: none | No | None. Mid-decade redraw failed Dec 2025 |
| IA | Nonpartisan staff (LSA) draws, Leg votes | Same | Cp (statutory tests†), Ct, S (whole counties for Cong), N† | No | No favoring; no incumbent addresses, party registration or past results |
| KS | Leg | Leg (court review†) | Leg: Cp, Ct, S, COI, avoid pairing. Cong: Ct, S, COI, Core | No | None (Rivera v. Schwab 2022) |
| KY | Leg | Leg | Ct, S (counties); ±5%† | No | None |
| LA | Leg | Leg | Ct, S, Core | No | None. Map struck in Callais; new map May 29, 2026 |
| ME | Leg 2/3 on advisory commission plan; court backup | Same | Cp, Ct, S; COI (Leg) | No | None |
| MD | Leg | Governor proposes, Leg may substitute | Leg: Cp, Ct, S, natural boundaries, N 3 delegates†. Cong: none (Question 3, 2026) | No | None. 2022 court struck Cong map† |
| MA | Leg | Leg | Leg: Ct, S. Cong: none | No | None |
| MI | Independent Citizens Commission (13 random citizens) | Same | Pop, VRA, Ct, COI, fairness, incumbent neutrality, S, Cp | Yes | No disproportionate party advantage by accepted fairness measures |
| MN | Leg (court panel after impasse 2002, 2012, 2022†) | Same | Cp, Ct, S, COI, N 2:1 | No | No favoring incumbent, person or party |
| MS | Leg | Leg (joint resolution; backup commission) | Cp, Ct, S | No | None. VRA order reversed May 2026 |
| MO | Leg | Two bipartisan commissions; judges as backup | Leg: Pop ±1%, VRA, Ct + Cp ("square, rectangular, or hexagonal"), COI and counties, fairness then competitiveness. Cong: Cp, Ct | Yes (Leg) | Leg: wasted-vote gap ≤15%, also under 1-5% swings. 2025 Cong map repealed by referendum Nov 2026 |
| MT | Districting and Apportionment Commission (5) | Same | Leg: Cp, Ct, N 2:1, S; COI and competitiveness allowed | Yes | No favoring, no partisan data (commission criteria only; statutory bans struck in Wheat v. Brown 2004) |
| NE | Leg | Leg | Cp, Ct, S, COI, Core | No | No favoring; no partisan data; no demographics beyond population |
| NV | Leg (court drew 2011†) | Leg | None listed; N by practice† | No | None |
| NH | Leg (court "least change" 2022†) | Leg | Leg: Ct, S (towns, floterial districts). Cong: none | No | None (claims nonjusticiable 2023†) |
| NJ | Bipartisan commission + court-named tiebreaker† | Bipartisan commission + tiebreaker† | Leg: Cp, Ct, S, N (1 senator + 2 Assembly)†. Cong: none | No | None; tiebreaker alternation by decade† |
| NM | Leg, after Citizen Redistricting Committee drafts | Same | Pop, VRA, no precinct splits, Min, Ct, Cp, COI; S/G, Core, Inc allowed | No | No partisan data except for VRA |
| NY | Independent Redistricting Commission drafts; Leg votes (2/3 rule) | Same | Pop, Min, Ct, Cp, Core, S, COI (must consider) | No | No favoring; no discouraging competition |
| NC | Leg (no veto†) | Leg | Leg: Cp, Ct, S (Whole County Provision), COI. Cong: Cp, Ct, S | No | Partisan data allowed; racial data barred. 2025 Cong redraw |
| ND | At-large | Leg | Cp, Ct; N (1 senator + 2 reps)† | No | None |
| OH | Leg by 3/5 bipartisan, else commission, else majority map for 4 years | Ohio Redistricting Commission (7) | Cong: Ct, Cp, county split caps. Leg: ±5%, Ct, county/city rules, N 3:1, Cp | Split order | Leg: proportionality ("correspond closely"); no favoring. Bipartisan Cong map Oct 2025 |
| OK | Leg | Leg; backup commission† | Cp, Ct, S, COI; Inc, Core allowed | No | None |
| OR | Leg (judges as backup†) | Leg (SoS as backup†) | Ct, S/G, COI; transport links, N 2:1† | No | No favoring party, incumbent or person |
| PA | Leg + governor (courts drew 2018, 2022†) | Legislative Reapportionment Commission (5)† | Cp, Ct, S (applied to Cong by court, 2018) | No | Free and Equal Elections Clause (LWV 2018) |
| RI | Leg with advisory commission | Same | Cp, Ct, S | No | None |
| SC | Leg | Leg | Cp, Ct, S, COI, Core, Inc | No | None (partisan claim dismissed Sept 2025) |
| SD | At-large | Leg | Cp, Ct, S, COI | No | None |
| TN | Leg | Leg | Leg: Ct, S. Cong: none | No | None. Post-Callais Cong redraw May 2026 |
| TX | Leg | Leg; Legislative Redistricting Board backup† | Leg: Ct, S (county-line rule). Cong: none | No | None. 2025 Cong map in use for 2026 |
| UT | Leg, advised by independent commission (Prop 4 restored 2025) | Same | S, Cp, Ct + transport, COI, G, N (in that order) | Yes | No favoring; no partisan data; partisan-symmetry tests (unverified). Court-imposed Cong map for 2026 |
| VT | At-large | Leg with advisory board† | Cp, Ct, S, COI, Inc | No | None |
| VA | Virginia Redistricting Commission (8 legislators + 8 citizens); Supreme Court drew 2021 | Same | Pop (Leg ±5%), Min (no packing or cracking), Ct, Cp (numerical score), COI (party is not a COI) | Yes (NCSL) | Plan may not unduly favor a party. 2026 amendment voided May 8, 2026 |
| WA | State Redistricting Commission (4 voting + chair) | Same | Ct, Cp, "convenient", S, G, COI, N | No | No favoring party or group; "encourage electoral competition" |
| WV | Leg | Leg | Leg: Cp, Ct, S; Core, COI allowed. Cong: Cp, Ct | No | None |
| WI | Leg (courts drew 2022†) | Leg | Leg: Cp, Ct, S, N 3:1†. Cong: none | No | None |
| WY | At-large | Leg | Cp, Ct, S, COI; N disputed (practice vs mandatory) | No | None |

### Counting the criteria

Combining the two halves of the NCSL tables (either map type, legislative or congressional) gives the tallies below ([NCSL](https://www.ncsl.org/elections-and-campaigns/redistricting-criteria)). Six states (AK, DE, ND, SD, VT, WY) have one congressional seat, so 44 states draw congressional maps.

| Criterion | States (of 50) | Notes |
|---|---|---|
| Contiguity | 49 | All but Nevada, which lists no criteria |
| Political subdivisions | 44 | 43 required + Alaska allowed. Absent DE, IL, IN, NV, ND, VA |
| Compactness | 39 | Absent CT, DE, IN, KY, LA, MA, NV, NH, OR, TN, TX |
| Communities of interest | 27 required, 29 with "allowed" | Mostly undefined. Virginia excludes party, California and Michigan exclude parties and incumbents |
| Ban on favoring a party, incumbent or person | 19 | Intent standard |
| Nesting | 19 per NCSL ([NCSL 2020 PDF](https://documents.ncsl.org/wwwncsl/Redistricting-Census/Redistricting-Law-2020_NCSL%20FINAL.pdf)) | Confirmed in notes: MN, MT, OH (3:1), UT, WA; others† |
| Preserve cores | 7 required, 10 with "allowed" | AL, AR, KS, LA, NE, NY, SC; allowed NM, OK, WV |
| Natural or geographic features | about 10 | AZ, CA, FL, MD, OR, UT, WA, NM (allowed), AK† and HI† |
| State minority protection beyond federal VRA | about 9 | CA, CO, FL, IL†, MI, MO, NY, NM, VA (OR†) |
| Explicit ranking | 9 to 11 | AZ, CA, CO, FL, MI, MO, MT, UT, VA, plus partial orders in AL and OH |
| Incumbent residence considered | 9 | Mostly "allowed", to avoid pairing; required in KS (Leg), SC, VT |
| Ban on partisan data | 7 | AZ (initial grid), CA, IA, MT, NE, NM (except VRA), UT |
| Competitiveness | 5 required, 1 allowed | AZ, CO, MO (Leg), NY (negative form), WA; MT allowed |
| Partisan outcome standard | 3 | MI (fairness measures), MO Leg (wasted-vote gap ≤15%), OH Leg (proportionality). Utah's symmetry tests unverified |

The tallies tell one story. **Shape and boundary rules are the consensus core, and outcome rules are rare and ranked last.** Contiguity, subdivisions and compactness each appear in 39 or more states. Rules about political effects appear in a minority, and the states that rank criteria (Colorado, Missouri, Michigan in part) put competitiveness and fairness after population, VRA, shape and boundaries. Congressional maps are far less regulated than legislative ones. Connecticut, Illinois, Indiana, Massachusetts, Arkansas, Nevada, New Hampshire, New Jersey, Tennessee, Texas and Wisconsin set no state criteria for Congress, and Maryland's Question 3 (approved November 3, 2026) now exempts its congressional map from state criteria ([NCSL tracker](https://www.ncsl.org/redistricting-and-census/changing-the-maps-tracking-mid-decade-redistricting)).

### Patterns behind the table

Who draws falls into three models. In about a dozen states a commission has the final say. Some are independent (Arizona, California, Colorado, Idaho, Michigan, Alaska's legislature) and some are bipartisan or politician bodies (Arkansas, Hawaii, Missouri, Montana, New Jersey, Ohio, Pennsylvania, Virginia, Washington). Another group uses advisory bodies that the legislature can override or must vote up or down (Iowa, Maine, New Mexico, New York, Rhode Island, Utah, Vermont). The rest, roughly half, leave both maps to the legislature ([LLS](https://redistricting.lls.edu/redistricting-101/who-draws-the-lines/)). **The richest fairness rule sets (ranked criteria, anti-favoritism, COI definitions that exclude parties) came from citizen initiatives** in Arizona, California, Colorado and Michigan.

Partisan fairness comes in four legal flavors. Intent bans ("not drawn to favor a party") are the most common. Effect standards ("unduly favor") appear in Virginia and Ohio's majority-only congressional maps. Input bans forbid partisan data. Outcome targets are found only in Ohio (proportionality), Missouri (a wasted-vote test) and Michigan (accepted fairness measures). Competitiveness is a fifth, appearing positively in Arizona, Colorado and Washington and negatively in New York ("no discouraging competition") ([LLS-NY](https://redistricting.lls.edu/state/new-york/); [LLS-WA](https://redistricting.lls.edu/state/washington/)). Text drives outcomes in court. Where fairness is written as an enforceable standard (Ohio art. XI §6, Utah's Prop 4, New York art. III, Pennsylvania's Free and Equal Elections Clause), state courts have struck maps. Ohio's court rejected commission legislative plans five times in 2022 ([LLS-OH](https://redistricting.lls.edu/state/ohio/)). Where no such text exists (North Carolina since 2023, South Carolina, New Hampshire, Kansas), courts decline ([Ballotpedia News](https://news.ballotpedia.org/2026/05/28/a-new-congressional-map-is-blocked-in-alabama-coming-soon-in-louisiana-and-dead-in-south-carolina/)). Ohio and Utah also show that criteria without an independent drawer can be evaded, and Montana shows the reverse, where a commission's constitutional authority overrode statutory partisan bans ([LLS-MT](https://redistricting.lls.edu/state/montana/)).

The few definitions in law are revealing. California defines compactness as "nearby areas of population are not bypassed for more distant population" (from background knowledge, unverified). Missouri defines it as "square, rectangular, or hexagonal in shape" and sets a wasted-vote ceiling of 15% that must hold under simulated swings of 1-5%, using an index of recent statewide races ([Mo. Const. art. III §3](https://revisor.mo.gov/main/OneSection.aspx?section=III+++++3)). Ohio caps county splits for Congress (65 counties whole, 18 split once, 5 split twice) and forbids two districts sharing the same two counties ([LLS-OH](https://redistricting.lls.edu/state/ohio/)). Utah's ranked list puts subdivision splits first and nesting last ([LLS-UT](https://redistricting.lls.edu/state/utah/)). Vermont's COI wording ("recognized patterns of geography, social interaction, trade, political ties") is the closest any statute comes to a social-network definition (unverified).

### 2025-2026: the mid-decade wave and Callais

The biggest change since 2020 is that congressional maps became political weapons between censuses. Ten states changed congressional maps after summer 2025 ([PolicyMap](https://www.policymap.com/blog/redistricting-tracker); [Voting Rights Lab](https://votingrightslab.org/2026/02/27/an-emerging-trend-mid-decade-redistricting/)). Texas redrew to add up to five Republican seats, and the Supreme Court stayed a lower-court order on December 4, 2025, so the new map is used in 2026 ([NBC News](https://www.nbcnews.com/politics/supreme-court/supreme-court-allows-texas-use-new-congressional-district-map-drawn-fa-rcna244696)). California answered with Prop 50 (November 4, 2025, about 64%), which suspends its commission's congressional map until 2031 ([Ballotpedia News](https://news.ballotpedia.org/2025/11/05/california-voters-approve-new-congressional-map-for-use-through-2030/)). North Carolina redrew one district, and a federal panel allowed it ([PBS](https://www.pbs.org/newshour/politics/judges-allow-north-carolina-to-use-a-map-drawn-in-bid-to-give-republicans-another-u-s-house-seat)). Ohio's commission adopted a 7-0 bipartisan map (12R-3D on paper) on October 31, 2025 ([Ballotpedia News](https://news.ballotpedia.org/2025/11/03/ohio-redistricting-commission-approves-new-congressional-map-in-the-only-state-required-by-law-to-redistrict-before-2026/)). Missouri passed a map in September 2025, and voters repealed it by referendum in November 2026 after the state supreme court reinstated the 2022 map. Indiana's Senate rejected a redraw on December 11, 2025. Florida enacted a new map on May 4, 2026 ([NCSL tracker](https://www.ncsl.org/redistricting-and-census/changing-the-maps-tracking-mid-decade-redistricting)). Virginia voters approved a counter-redraw amendment (51.7%), but the state supreme court voided it 4-3 on May 8, 2026 ([Ballotpedia News](https://news.ballotpedia.org/2026/05/08/virginia-supreme-court-voids-election-results-for-virginia-redistricting-referendum-blocking-implementation-of-a-map-that-would-have-shifted-four-congressional-seats-towards-democrats/)). Utah went the other way. A court restored the Prop 4 commission and criteria in August 2025 and imposed a plaintiffs' map for 2026 after finding the legislature's map an extreme partisan gerrymander ([LLS-UT](https://redistricting.lls.edu/state/utah/); [Deseret News](https://www.deseret.com/politics/2025/11/11/judge-throws-out-utah-legislatures-congressional-map/)).

*Louisiana v. Callais* (decided April 29, 2026, 6-3) struck Louisiana's second majority-Black district and set a stricter framework for VRA Section 2 claims without striking the provision down ([Constitution Center](https://constitutioncenter.org/blog/the-supreme-courts-callais-decision-sets-new-framework-for-racial-gerrymandering); [NCSL](https://www.ncsl.org/resources/details/Callais-Stands-Out-in-a-Blockbuster-Supreme-Court-Term)). One note gives "May 2026" for the decision; the two notes with direct sources agree on April 29. Commentators differ on how much of Section 2 survives ([Bloomberg Law](https://news.bloomberglaw.com/us-law-week/justices-leave-little-of-voting-rights-act-left-after-new-ruling)). It was used within weeks to undo VRA remedies in Alabama (reverted to its 2023 map on June 2, 2026), Georgia and Mississippi, and Tennessee redrew to split the Memphis Democratic seat ([NCSL tracker](https://www.ncsl.org/redistricting-and-census/changing-the-maps-tracking-mid-decade-redistricting); [Tennessee Lookout](https://tennesseelookout.com/2026/05/07/repub/killing-our-vote-gop-states-rush-to-break-up-black-districts-after-us-supreme-court-case/)). The Supreme Court also halted a New York order to redraw NY-11 on March 2, 2026 ([NPR](https://www.npr.org/2026/03/02/g-s1-112253/supreme-court-new-york-redistricting)). Two lessons follow for anyone defining ideals. First, **stability is now a live ideal in the US**, not just a European norm. Most states have no bar on mid-decade congressional redraws, and only Ohio's and New York's constitutions limit them. Second, **minority-opportunity language in state law (New York, Virginia, New Mexico, Michigan, California) now carries more weight than federal Section 2**, though Florida's supreme court narrowed its own non-diminishment clause in July 2025 ([Florida Phoenix](https://floridaphoenix.com/2025/07/17/florida-supreme-court-upholds-congressional-district-maps/)).

## Part 2. Other democracies treat fairness as a property of the drawer

### Comparison across sixteen systems

| Country | Electoral system | Who drafts / final say | Population band | Boundaries respected | Group seats | Partisan data |
|---|---|---|---|---|---|---|
| UK | 650 SMD, plurality | 4 Boundary Commissions / Order in Council (no vote since 2020, unverified) | ±5% of UK quota; 5 island seats exempt; 13,000 km² cap | Wards as building blocks; local government, existing seats, local ties "may" | None | Not collected or considered |
| Canada | 343 SMD (unverified) | 10 provincial commissions, judge chair / proclamation | ±25% of provincial quotient, more if "extraordinary" | Community of interest or identity, history, manageable size | Territories 1 seat; provincial floors (unverified) | Not used in practice (unverified) |
| Australia | SMD, preferential | 4 officials + augmented commission / no parliamentary vote (unverified) | ±10% now and ±3.5% projected (≈3.5 years ahead) | Community of interests > travel > physical features > existing boundaries | Tasmania minimum 5 (unverified) | Not a criterion (unverified) |
| New Zealand | MMP; 71 electorates (2026) | Representation Commission, judge chair, party nominees / final | ±5% | Existing boundaries, community, communications, topography (unverified wording) | 7 Māori electorates, number set by the Māori roll | Not a criterion |
| Ireland | STV, 3-5 seats | Electoral Commission / Oireachtas enacts | 1 TD per 20,000-30,000 | Counties breached as little as practicable; continuity | None | Not used (unverified) |
| India | SMD | Delimitation Commission / orders have force of law | Equal within states; seats among states frozen on 1971 census | Compact, administrative units, assembly seats nested in parliamentary seats | SC/ST reserved seats; women's third pending | No provision (unverified) |
| Germany | MMP, fully compensatory; 299 districts, 630 seats | Wahlkreiskommission / Bundestag statute | Target ±10%, must redraw above 15% (since 2026) | Land lines mandatory; municipalities where possible | None | Not a criterion |
| France | 577 SMD, two-round | Interior Ministry + advisory Art. 25 commission / Parliament | ±20% of département average | Within départements, cantons | Overseas and abroad seats | Not a criterion; 2010 map called *charcutage* |
| Japan | 289 SMD + 176 PR (parallel) | Cabinet expert council / Diet | Max/min under 2:1; Adams apportionment | Prefectures fixed | None | Not a criterion |
| Mexico | 300 SMD + 200 PR (parallel) | INE / INE | ±15% | States fixed; municipal integrity in objective | Indigenous districts as hard constraint | Not a criterion (unverified) |
| South Korea | 253 SMD + 47 PR | Independent commission (no party members) / Assembly up or down, no amendments | Under 2:1 since 2014 | Administrative districts, living zones (unverified) | None | Partisans barred from commission |
| Italy | 3/8 SMD + 5/8 PR, not compensatory | Istat-chaired experts / government decree | ±20% of circoscrizione mean | Municipalities, homogeneous areas (unverified) | Linguistic minorities (unverified) | Not a criterion |
| Spain, Portugal | List PR by province or district | Fixed in law; seats reapportioned | n/a; Spain's 2-seat floor per province (unverified) | Province = constituency | n/a | n/a |
| Netherlands, Israel | Nationwide list PR | None needed | n/a | n/a | n/a | n/a |
| Nordic | Regional lists + levelling seats (unverified) | Seats reapportioned by formula | n/a | Counties or regions | n/a | n/a |
| Venice Commission | Norm | Committee with independent majority | Within 10%, never beyond 15% except for concentrated minorities or sparse areas | Administrative, geographic, "possibly even historical" | "Without detriment to national minorities" | Must be impartial |

Sources for the table: UK ([Parliamentary Constituencies Act 1986, Sch. 2](https://www.legislation.gov.uk/ukpga/1986/56/schedule/2); [BCE 2023 Review](https://boundarycommissionforengland.independent.gov.uk/2023-review/2023-review-volume-one-report/page/2)), Canada ([Elections Canada](https://www.elections.ca/content.aspx?section=res&dir=cir/red/over&document=index&lang=e); [EBRA](https://laws-lois.justice.gc.ca/PDF/E-3.pdf)), Australia ([AEC SA 2025](https://aec.gov.au/redistributions/2025/sa/committee.html)), New Zealand ([Elections NZ 2025 review](https://elections.nz/democracy-in-nz/historical-events/boundary-review-2025)), Ireland ([Electoral Commission](https://www.electoralcommission.ie/constituency-reviews/)), India ([Delimitation Act 2002 s.9](https://www.advocatekhoj.com/library/bareacts/delimitation/9.php); [Carnegie](https://carnegieendowment.org/research/2026/05/india-parliament-lok-sabha-representation-reapportionment-vote-women-elections)), Germany ([§3 BWahlG](https://www.gesetze-im-internet.de/bwahlg/__3.html)), France ([Sénat report](https://www.senat.fr/rap/l10-551/l10-5512.html)), Japan ([ISVD](https://isvd.or.jp/en/columns/electoral-disparity-reset-cycle)), Mexico ([Interfaces 2019](https://ideas.repec.org/a/inm/orinte/v49y2019i3p189-200.html)), South Korea ([NEC](https://m.nec.go.kr/site/eng/01/10103040000002020070611.jsp)), Italy ([Istat hearing](https://www.istat.it/it/files/2020/12/Audizione_3dicembre-2020.pdf)), Venice Commission ([CDL-AD(2002)023rev2](https://www.venice.coe.int/webforms/documents/default.aspx?pdffile=CDL-AD(2002)023rev2-cor-e)). The Spain, Portugal, Netherlands, Israel and Nordic rows were not re-verified.

**Correction to earlier assumptions.** Germany's tolerance is now a 10% target with a mandatory redraw above 15%. The old 15% / 25% rule applied up to the 2025 election ([§3 BWahlG](https://www.gesetze-im-internet.de/bwahlg/__3.html); [Bundeswahlleiterin](https://bundeswahlleiterin.de/service/glossar/w/wahlkreise.html)). The exact effective date (1 January 2026 per a change log) is unverified.

### What these countries treat as fair

**Independence from incumbents is the one universal ideal.** Every country studied has moved drawing from ministers and parliaments to judges, statisticians and officials. The strongest forms cut politicians out of the last word. Australia's and New Zealand's commissions decide without a parliamentary vote, and South Korea's Assembly can only reject its commission's plan, once, for breaking the law, and cannot amend it ([NEC](https://m.nec.go.kr/site/eng/01/10103040000002020070611.jsp)). History shows what this guards against. Ireland's 1974 "Tullymander" (unverified) and France's 2010 *charcutage*, which moved seats toward centre-right areas, were drawn by ministers ([Wikipedia, 2010 French redistricting](https://en.wikipedia.org/wiki/2010_redistricting_of_French_legislative_constituencies)).

**Partisan blindness is the default meaning of fairness.** The Boundary Commission for England states that it neither considers nor collects voting patterns ([BCE vol. 1](https://boundarycommissionforengland.independent.gov.uk/2023-review/2023-review-volume-one-report/page/2)). No country studied uses a partisan-symmetry or efficiency-gap test, and the Venice Commission asks only for impartiality ([Venice Commission](https://www.venice.coe.int/webforms/documents/default.aspx?pdffile=CDL-AD(2002)023rev2-cor-e)). This is the sharpest contrast with US reform debates, which measure outcomes because they cannot trust the drawer.

**Equality is a band, and the width of the band encodes how much a country values community and geography.** The UK and New Zealand allow ±5%, Australia ±10% now and ±3.5% projected, Mexico ±15%, France and Italy ±20%, Canada ±25%, and Japan and Korea a 2:1 ratio. Canada's Supreme Court explicitly rejected US-style one person, one vote in favor of "effective representation" (*Carter*, 1991), upholding deviations of 15-25% ([Canadian Encyclopedia](https://thecanadianencyclopedia.ca/en/article/saskatchewan-electoral-boundaries-reference)). Australia's High Court found no constitutional "one vote, one value" (*McGinty*, 1996) ([Wikipedia](https://en.wikipedia.org/wiki/McGinty_v_Western_Australia)). Australia adds a distinctive ideal, **equality over the life of the seat**, by testing projected enrolment about three and a half years ahead ([AEC](https://aec.gov.au/redistributions/2025/sa/committee.html)). Japan shows why. Its 2022 plan hit a 1.999× gap, and drift pushed 16 districts past 2× by January 2026 ([ISVD](https://isvd.or.jp/en/columns/electoral-disparity-reset-cycle)).

**Community is defined through administrative units and travel.** Wards and councils (UK), counties (Ireland), Länder and municipalities (Germany), départements (France), prefectures (Japan), administrative units (India), "means of communication and travel" (Australia), "community of interest or identity" (Canada), and travel times between municipalities (Mexico) all stand in for "people who belong together". The UK's 2023 English plan split only 50 wards, each justified as exceptional ([BCE vol. 1](https://boundarycommissionforengland.independent.gov.uk/2023-review/2023-review-volume-one-report/page/2)).

**Group representation takes two forms.** New Zealand lets Māori voters choose a separate roll, and the number of Māori electorates follows the roll ([ACE Project](https://aceproject.org/main/english/bd/bdy_nz.htm)). India reserves seats for Scheduled Castes and Tribes where their population share is high ([Delimitation Act s.9](https://www.advocatekhoj.com/library/bareacts/delimitation/9.php)). Mexico groups indigenous municipalities into indigenous districts as a hard constraint (40% threshold unverified) ([Interfaces](https://ideas.repec.org/a/inm/orinte/v49y2019i3p189-200.html)). Federal bargains can override equality entirely. India froze interstate seat shares on the 1971 census, and a government package to unfreeze and expand the Lok Sabha was defeated in April 2026, leaving about 8% of seats misallocated ([Carnegie](https://carnegieendowment.org/research/2026/05/india-parliament-lok-sabha-representation-reapportionment-vote-women-elections)).

**Mexico is the closest precedent to this repo.** INE draws districts by optimisation, using simulated annealing and an artificial bee colony algorithm with population equality traded against compactness in the objective and contiguity, travel time and indigenous population as hard constraints ([Interfaces 49(3)](https://ideas.repec.org/a/inm/orinte/v49y2019i3p189-200.html)). Parties may submit alternative scenarios, and INE is reported to adopt one only if it scores better on the same public cost function, a "beat the algorithm" rule (unverified in a primary source).

**Stability and timing are written into international norms.** The Venice Commission asks for review at least every ten years, outside election periods, and no changes within one year of an election ([Venice Commission](https://www.venice.coe.int/webforms/documents/default.aspx?pdffile=CDL-AD(2002)023rev2-cor-e)). Courts elsewhere check rules rather than optimality. France's Conseil constitutionnel said in 2010 that its job is not to find "the fairest possible" map, only to check that the criteria were respected ([Maire-info](https://maire-info.com/la-loi-portant-repartition-des-sieges-et-delimitation-des-circonscriptions-pour-lelection-des-deputes-est-validee-par-le-conseil-constitutionnel-article2-12284)).

### Proportional representation changes the question

When seats are allocated proportionally in large multi-member constituencies, or topped up nationally, district lines barely affect party seat shares. The Venice Commission says so directly. In multi-member systems "electoral geometry can easily be avoided by regularly allocating seats to the constituencies", which should follow administrative units, and "redistribution is undesirable" ([Venice Commission](https://www.venice.coe.int/webforms/documents/default.aspx?pdffile=CDL-AD(2002)023rev2-cor-e)). Germany fixes each party's total by its second vote, so constituency lines decide only who sits. Since the 2023 reform they also decide whether a weak constituency winner sits at all, and the Constitutional Court upheld that rule in July 2024 ([BVerfG](https://www.bundesverfassungsgericht.de/SharedDocs/Pressemitteilungen/DE/2024/bvg24-064.html)). The fairness questions then move to seat apportionment among fixed units, district magnitude, thresholds and the local link. Ireland shows magnitude as the remaining lever. Its 2023 map added more 3-seat constituencies, which commentators said "squeezed" small parties ([Irish Times](https://www.irishtimes.com/politics/2023/08/31/boundary-review-will-lead-to-larger-dail-with-14-more-tds)). Mixed systems that do not compensate (Italy, Japan, Korea, Mexico) inherit the whole single-member problem. Two strategies emerge. One is to make lines matter less through compensation or larger districts. The other is to keep single-member districts and hard-code an impartial procedure, as Korea and Mexico do. A US repo cannot change the electoral system, so it lives in the second strategy, which is why procedure and transparency should sit beside the geometric ideals.

## Part 3. Fourteen operational ideals reduce to six irreducible values

The ideals below are the ones law and theory actually use. Several are instrumental, meaning they are valued as proxies for something deeper. Compactness mostly proxies for "no hidden intent" and "representable territory". Subdivision respect proxies for community and for limiting the drawer's discretion. Underneath sit six values that cannot be reduced further: **equal political standing of each voter, representation of real territorial communities, fair treatment of parties, fair opportunity for minorities, accountability through elections, and a legitimate, impartial procedure.** Bruce Cain's long-standing view, which later work supports, is that districting is a trade-off among these with no neutral point (Cain, *The Reapportionment Puzzle*, 1984, unverified). The formal results below make that precise.

### Equality

**1. Equal weight of votes.** Each district holds about the same population, so each vote counts about the same. It is the anchor of political-equality theory and the only ideal US courts treat as near-absolute. It is used by all 50 states (federal requirement) and by every country studied, as a band from about ±1% (Missouri's legislative rule) to ±25% (Canada). Measures are maximum and total deviation from the ideal. The population base is itself a choice: total population (allowed by *Evenwel v. Abbott*, unverified), citizens (Germany, Japan), registered electors (UK, Australia) or projected enrolment (Australia). It conflicts with community and administrative integrity (tight bands force splits, which is why the UK's ±5% rule is said to have subordinated community, unverified) and with geography (remote islands and huge northern ridings get exemptions). Alexeev and Mixon use it as one of three axioms in their impossibility theorem ([arXiv 1710.04193](https://arxiv.org/abs/1710.04193)).

### Territory

**2. Contiguity.** A district is one connected piece of territory. It follows from territorial representation itself and is the least contested ideal, used by 49 states, Germany, Ireland, France and Mexico (hard constraint). It is a yes/no test on the units' adjacency graph, with water crossings and point contacts as edge cases (Missouri rules out touching only at corners). It conflicts with communities defined by social ties, which are often non-contiguous ([Bailey et al., NBER WP 26029](https://www.nber.org/papers/w26029.pdf)).

**3. Administrative integrity (subdivisions and nesting).** Keep counties, towns, wards and higher units whole, and nest lower-chamber districts inside upper-chamber ones. Existing governments are ready-made communities, voters know them, elections are easier to run, and following them limits the drawer's discretion. Used by 44 states (nesting in 19), and in every country studied, from Germany's mandatory Land lines to India's rule that each assembly seat lies wholly inside one parliamentary seat. Measures are units split, pieces created, split entropy and Ohio-style caps. It conflicts with equal population and with communities that cross county lines. Nesting constrains the upper and lower maps together.

**4. Natural geography and access.** Follow rivers, ridges and coastlines, keep districts travelable, and keep sparse districts a manageable size. A representative must be able to reach constituents, and physical features often mark real community edges. Used by about 10 states (Utah, Washington, Oregon, Arizona, Maryland and others), Australia (physical features, communication and travel), Canada (manageable size), New Zealand (topography), India, Korea (living zones, unverified) and Mexico (travel time as a hard constraint). Measures include crossings of watershed or ridge lines, travel time within a district, area caps (UK 13,000 km²) and road connectivity. It conflicts with equal population in sparse areas and sometimes with administrative lines.

**5. Communities of interest.** Keep together people who share social, economic and cultural interests and see themselves as one place. Stephanopoulos argues that matching districts to such "territorial communities" would reduce bias and raise responsiveness and turnout, while conceding the test "does not directly address partisan motives or outcomes" ([Stephanopoulos, 160 U. Pa. L. Rev. 1379](https://scholarship.law.upenn.edu/penn_law_review/vol160/iss5/3)). Used by 27-29 states, Canada (community of interest or identity), Australia, New Zealand, the UK (local ties) and Italy. It is mostly undefined in law, and the measures are therefore the weakest. Options are public COI submissions, shared-boundary overlap, commuting flows, and social connectedness. The Social Connectedness Index counts friendship links between counties and ZIP codes ([Bailey et al., NBER WP 23608](https://www.nber.org/papers/w23608)), and Mooers finds voters know more about their representative when more of their friends share their district ([Mooers](https://vmooers.github.io/assets/pdf/NetworksVoterInformation.pdf)). No peer-reviewed paper uses SCI as a legal COI standard. It conflicts with contiguity (social communities are not contiguous) and, by its own author's admission, does not secure partisan fairness.

**6. Compactness.** Districts should be tight shapes, not tendrils. Bizarre shapes signal intent and cause "expressive harms" (Pildes and Niemi, 1993, unverified), and compact districts are easier to represent. Used by 39 states, India, and Mexico's objective function. There are more than thirty measures (Polsby-Popper, Reock, convex hull, cut edges), and they can be gamed by projection and data resolution ([Duchin, *Political Geometry*](https://econpapers.repec.org/RePEc:spr:sprchp:978-3-319-69161-9_1); [Barnes & Solomon, arXiv 1803.02857](https://arxiv.org/abs/1803.02857)). Duchin calls it "over-emphasized as a cure for gerrymandering". It conflicts with the efficiency gap and with equal population (Alexeev and Mixon's impossibility theorem, [arXiv 1710.04193](https://arxiv.org/abs/1710.04193)) and with minority districts, since compact majority-minority districts "almost never exist" ([Alexeev & Mixon, arXiv 2408.05832](https://arxiv.org/abs/2408.05832)).

### Political outcome

**7. Partisan neutrality of intent and inputs.** The drawer must not aim at any party or incumbent, and in stronger forms must not even see partisan data. This is the dominant meaning of fairness outside the US and the most common political rule inside it (19 states ban favoring, 7 ban partisan data, and the BCE does not collect it). It is measured indirectly, by checking inputs, or by comparing the map with a neutral ensemble, which is how courts in Pennsylvania, North Carolina and Ohio have read intent. Its key weakness is that neutral procedures can still produce biased outcomes because one party's voters are concentrated in cities (Chen and Rodden, 2013, unverified). In Massachusetts, Republicans with about a third of the vote could not win any congressional seat under any plan (Duchin et al., *Election Law Journal* 2019, unverified). It therefore conflicts with outcome fairness.

**8. Partisan fairness of outcome.** The map should treat the parties alike in how votes become seats. It has at least three non-equivalent forms. *Proportionality* asks that seat share match vote share. Ohio's legislative rule requires it ([LLS-OH](https://redistricting.lls.edu/state/ohio/)), Guinier argues single-member districts cannot deliver it (Guinier 1994, unverified), and the US Supreme Court has said the Constitution does not require it, a view repeated in Justice Thomas's *Callais* concurrence ([Constitution Center](https://constitutioncenter.org/blog/the-supreme-courts-callais-decision-sets-new-framework-for-racial-gerrymandering)). *Symmetry* asks that if party A gets x% of seats with v% of votes, party B would too. It allows non-proportional results if both parties are treated alike, and Katz, King and Rosenblatt call it the most widely accepted standard ([APSR 2020](https://www.cambridge.org/core/product/identifier/S000305541900056X/type/journal_article); [Grofman & King 2007](https://dash.harvard.edu/entities/publication/73120378-8ca4-6bd4-e053-0100007fdf3b)). Its measures are partisan bias at 50%, the mean-median gap and the seats-votes curve. *Efficiency* asks that both parties waste equal votes ([Stephanopoulos & McGhee 2015](https://www.brennancenter.org/sites/default/files/events/Efficiency_Gap_Stephanopoulos_McGhee_2015.pdf)), and Missouri's 15% cap uses a version of it. Michigan requires "accepted measures of partisan fairness". These forms disagree with each other. A zero efficiency gap implies a seat margin about twice the vote margin, which is not proportional (derivation unverified), and the gap behaves badly away from a 50-50 vote ([Bernstein & Duchin](https://arxiv.org/abs/1705.10812)). Symmetry can be met by plans with extreme outcomes. In Utah a good symmetry score could only be reached by a plan that secured a Republican advantage ([DeFord, Dhamankar, Duchin, Gupta, McPike, Schoenbach & Sim, *Political Analysis* 2023](https://www.cambridge.org/core/journals/political-analysis/article/implementing-partisan-symmetry-problems-and-paradoxes/82797EC1610275845990DB3248076B63)). Katz, King and Rosenblatt reply that statistical inference fixes this ([response](https://www.cambridge.org/core/journals/political-analysis/article/abs/essential-role-of-statistical-inference-in-evaluating-electoral-systems-a-response-to-deford-et-al/66603AFD550FD766FF2A126F61BFF9D0)). McGhee notes that courts want a standard while political scientists want description, and the metrics serve the second better ([Annual Review 2020](https://annualreviews.org/doi/full/10.1146/annurev-polisci-060118-045351)).

**9. Responsiveness and competitiveness.** Seats should change hands when votes shift, and enough districts should be close that voters can remove representatives. Issacharoff treats incumbent districting as a cartel locking out competition ([HLR Forum citing Issacharoff 2002](https://harvardlawreview.org/forum/vol-126/daja-vu-all-over-again-courts-corporate-law-and-election-law/)). King found bipartisan redistricting reduces responsiveness dramatically ([King](https://gking.harvard.edu/files/repstoch.pdf)). Used by 5 states (Arizona and Colorado ranked last, Missouri after fairness, New York's negative form, Washington's "encourage"). Measured by the slope of the seats-votes curve and by the number of districts within a margin band (for example 45-55%). It conflicts with representation of the most voters. Brunell argues packing like-minded voters maximizes the number whose candidate wins and that competitive districts maximize the number left unhappy ([Brunell, Routledge 2008](https://www.routledge.com/Redistricting-and-Representation-Why-Competitive-Elections-are-Bad-for-America/Brunell/p/book/9780415964531)). It also conflicts with community and with continuity.

**10. Minority representation.** Racial and language minorities should have a fair opportunity to elect candidates of their choice and should not be cracked or packed. It rests on the VRA's anti-dilution principle in the US and on Venice Commission, New Zealand, Indian and Mexican group guarantees abroad. About 9 states add their own protections. It is measured by counts of opportunity or majority-minority districts and by ecological-inference estimates of cohesive voting. It conflicts with compactness ([arXiv 2408.05832](https://arxiv.org/abs/2408.05832)) and, after *Callais*, with the legal colour-blindness constraint, since extra majority-minority districts now need a stricter Section 2 showing first. Guinier argues majority-minority districts are a weak tool compared with proportional methods.

### Time

**11. Continuity.** Keep the cores of prior districts so constituents keep their representative. It comes in two opposed forms. *Core retention* (7-10 states; Karcher listed it as legitimate; Australia, the UK and Ireland treat existing boundaries as a secondary factor; Connecticut and New Hampshire courts drew "least change" maps) values the constituent-representative link. *Incumbency neutrality* (California, Florida, Michigan, Iowa) forbids considering incumbents at all. Persily defends incumbent protection ([Stanford Law](https://law.stanford.edu/publications/in-defense-of-foxes-guarding-henhouses-the-case-for-judicial-acquiescence-to-incumbent-protecting-gerrymanders)) and Issacharoff opposes it. Measures are the share of population kept with its prior district and the number of incumbent pairings. Core retention conflicts with correcting an unfair status quo, since it carries forward whatever the last map got wrong.

**12. Stability and regularity.** Redraw on a fixed cycle, outside election periods, not mid-decade, and keep districts equal through their life. Justified by legal certainty and by denying a temporary majority the chance to lock in. Used by the Venice Commission (one-year rule), Australia (projected ±3.5% and automatic triggers, unverified), Germany (mandatory redraw above 15%), and in the US by Ohio, New York and North Carolina's legislative bar (unverified). Measured by projected deviation at mid-cycle and by time since the last redraw. It conflicts with equality (drift between censuses, as Japan shows) and with remedying an unlawful map quickly.

### Process

**13. Independence of the drawer.** The people who draw should not be choosing their own voters. Thompson grounds this in not letting incumbents set the rules of their own elections (Thompson, *Just Elections*, 2002, unverified), and Issacharoff would strike incumbent districting per se. Universal abroad and found in about a dozen US states with commissions that have the final say. Measured structurally by the composition, appointment and veto rules (Korea bars recent party members, Michigan picks citizens at random, Korea forbids amendment). Independence does not guarantee any outcome, since King found bipartisan bodies trade responsiveness for safety.

**14. Transparency and participation.** Publish criteria and drafts, take public objections, and explain the result. This is treated everywhere as a legitimacy requirement. The English 2023 review drew 34,441, 11,509 and 18,890 responses across three statutory stages ([BCE vol. 1](https://boundarycommissionforengland.independent.gov.uk/2023-review/2023-review-volume-one-report/page/2)), Canada requires hearings, and Mexico's public cost function lets parties compete only on stated criteria (unverified). Procedural alternatives push this further. Random selection of constituents (Rehfeld's random national constituencies, [Cambridge](https://www.cambridge.org/core/books/concept-of-constituency/random-constituencies/3978BB9421C572D77E79E32A81C1D096)), fair-division games between parties ([Landau, Reid & Yershov 2009](https://doi.org/10.1007/s00355-008-0336-6); [Pegden, Procaccia & Yu, "A Partisan Districting Protocol with Provably Nonpartisan Outcomes"](https://arxiv.org/abs/1710.08781)) and neutral ensembles all locate fairness in how the map is chosen. Their guarantees are partial. I-cut-you-freeze gives the first mover an advantage when there are few districts and produces uncompetitive maps ([arXiv 1811.05705](https://arxiv.org/abs/1811.05705)). Note that the correct Pegden-Procaccia-Yu title ends "Provably *Nonpartisan* Outcomes", not "Balanced".

### Where the ideals collide

| Pair | Evidence |
|---|---|
| Equal population + compactness + zero efficiency gap | Cannot always hold together (Alexeev & Mixon, [arXiv 1710.04193](https://arxiv.org/abs/1710.04193)) |
| Compactness vs minority districts | Compact majority-minority districts almost never exist ([arXiv 2408.05832](https://arxiv.org/abs/2408.05832)) |
| Symmetry vs extreme outcomes | Plans can pass every symmetry score and still be extreme ([Political Analysis 2023](https://www.cambridge.org/core/journals/political-analysis/article/implementing-partisan-symmetry-problems-and-paradoxes/82797EC1610275845990DB3248076B63)) |
| Efficiency gap vs proportionality | Zero gap means seat margin ≈ 2× vote margin (unverified derivation); poor away from 50-50 ([Bernstein & Duchin](https://arxiv.org/abs/1705.10812)) |
| Competitiveness vs voters represented | Brunell's packing argument ([Routledge](https://www.routledge.com/Redistricting-and-Representation-Why-Competitive-Elections-are-Bad-for-America/Brunell/p/book/9780415964531)) |
| Continuity vs incumbency neutrality | Persily vs Issacharoff ([Stanford Law](https://law.stanford.edu/publications/in-defense-of-foxes-guarding-henhouses-the-case-for-judicial-acquiescence-to-incumbent-protecting-gerrymanders)) |
| Social communities vs contiguity | Social-tie clusters are non-contiguous ([NBER WP 26029](https://www.nber.org/papers/w26029.pdf)) |
| Neutral procedure vs fair outcome | Political geography biases blind maps (Chen & Rodden 2013, unverified; Massachusetts baseline, unverified) |
| Fair-division protocols vs competitiveness | First-mover advantage, uncompetitive maps ([arXiv 1811.05705](https://arxiv.org/abs/1811.05705)) |
| Equal population vs stability | Drift breaks Japan's 2:1 ceiling within years ([ISVD](https://isvd.or.jp/en/columns/electoral-disparity-reset-cycle)) |

Optimal districting under almost any of these objectives is also computationally hard (Altman 1997, and Kueng, Mixon and Villar, "Fair redistricting is hard", 2019, both unverified). The practical consequence is that a "platonic" map can only be defined in one of three ways: a weighted trade-off (Cain), a lexical order of criteria (Michigan, California, Utah, Florida's tiers), or a procedure that gives up on optimizing outcomes directly (commission, ensemble, lottery, protocol).

### Process fairness versus outcome fairness

The two families answer different questions. Process ideals (7, 13, 14, and ensembles) answer "was this map drawn without intent to advantage anyone?" Outcome ideals (8, 9, 10) answer "does this map treat parties and groups fairly in effect?" The international consensus is process. US reformers turned to outcomes because their drawers are partisan. Political geography means a perfect process can still yield a lopsided outcome, and an outcome target forces the drawer to use partisan data, which breaks the process ideal. Neither family can be reduced to the other. The honest position is to use process to generate maps and outcomes to audit them, and to report both. Courts largely work this way already. They use neutral ensembles as evidence of intent, and check rules, not optimality.

### Summary of the ideals

| # | Ideal | Family | US states | Countries | Main measure | Main conflicts |
|---|---|---|---|---|---|---|
| 1 | Equal weight of votes | Equality | 50 (federal) | All | Max/total deviation | 3, 4, 5 |
| 2 | Contiguity | Territory | 49 | DE, FR, IE, MX | Connected on adjacency graph | 5 (social ties) |
| 3 | Administrative integrity, nesting | Territory | 44 (nesting 19) | All | Splits, pieces, split entropy | 1, 5 |
| 4 | Natural geography and access | Territory | ~10 | AU, CA, NZ, IN, MX, KR, UK | Feature crossings, travel time, area | 1 |
| 5 | Communities of interest | Territory | 27-29 | CA, AU, NZ, UK, IT | COI overlap, SCI, commuting | 2, 8 |
| 6 | Compactness | Territory | 39 | IN, MX | Polsby-Popper, Reock, cut edges | 8, 10 |
| 7 | Partisan neutrality (intent, inputs) | Political | 19 bans, 7 data bans | Default everywhere | Inputs; ensemble outlier test | 8 |
| 8 | Partisan fairness (proportionality, symmetry, efficiency) | Political | 3 | None | Seat share, bias, mean-median, EG | 6, 7, internal |
| 9 | Responsiveness, competitiveness | Political | 5 | None explicit | Seats-votes slope, close seats | 5, 11, voter satisfaction |
| 10 | Minority representation | Political | Federal VRA + ~9 | NZ, IN, MX, Venice | Opportunity districts | 6, colour-blindness |
| 11 | Continuity (cores) vs incumbency neutrality | Time | 7-10 cores, 9 incumbents | UK, AU, IE, NZ | Retained population, pairings | 8, 9, each other |
| 12 | Stability, regularity | Time | Few (OH, NY) | Venice, AU, DE, JP | Projected deviation | 1 |
| 13 | Independence of drawer | Process | ~12 commissions | All | Composition and veto rules | None directly |
| 14 | Transparency, participation | Process | Varies | All | Stages, submissions, public scoring | Speed |

## Part 4. Brainstorm for this repo: territory is covered, politics and time are not

### What the seven variants already represent

The repo samples neutral ReCom ensembles under seven keep-whole variants and has social-connectedness districts and a STAPLE consensus with per-unit agreement. Mapped onto the ideals, the coverage is lopsided toward territory.

| Ideal | Covered now? | Where | Gap |
|---|---|---|---|
| 1 Equal population | Yes, hard constraint | All ensembles (population tolerance) | Base is total population; no projected population |
| 2 Contiguity | Yes, hard constraint | ReCom on the adjacency graph; consensus repair | Water crossings policy should be stated |
| 3 Administrative integrity | Yes | Counties, towns variants; nesting for 2:1 and 3:1 states | Ohio-style split caps not modelled |
| 4 Natural geography | Partly | Watersheds, natural features variants | No travel time or road access |
| 5 Communities of interest | Partly | School districts, ZIP areas, SCI districts | SCI is untested as a COI proxy |
| 6 Compactness | Implicitly | ReCom's spanning-tree prior leans compact; plain variant | No explicit compactness ensemble in the seven |
| 7 Partisan neutrality | Yes, by construction | Ensembles use no partisan data | Should be stated as the repo's core ideal |
| 8 Partisan fairness | No (evaluation only) | Seats and vote-share reporting | No symmetry, EG or proportionality filter |
| 9 Competitiveness | No | | |
| 10 Minority representation | No | | Post-Callais legal uncertainty |
| 11 Continuity | No | | No core-retention measure against enacted maps |
| 12 Stability | No | | No projected-population check |
| 13 Independence | Yes, structurally | An algorithm with published rules is an independent drawer | |
| 14 Transparency | Partly | Open code, per-unit agreement map | No public cost function or submission path |

The seven variants are not seven independent ideals. Counties, towns and school districts often share lines, and watersheds and natural features overlap. They are mostly different operationalisations of ideals 3, 4 and 5. That matters for any consensus, because correlated inputs inflate agreement and let one family dominate.

### Which ideals could become ensembles, constraints or filters

Ideals fall into three roles, and the role decides whether they belong in the consensus.

**Generators (new ensembles that feed the consensus).** These are partisan-blind ideals that change where lines go. An explicit **compactness ensemble**, either ReCom tilted toward fewer cut edges or the existing Fair Lines solver, would separate compactness from ReCom's implicit prior. A **travel-time ensemble** would weight graph edges by road travel time between unit centroids, following Australia's "means of communication and travel" and Mexico's travel-time constraint. A **core-retention ensemble** would start from the enacted map and penalise moved population, echoing Connecticut's and New Hampshire's court "least change" maps. It is partisan-blind but anchors to a possibly partisan status quo, so label it clearly. A **stability ensemble** would run under projected population (for example 5 years ahead) and keep only plans within tolerance at both dates, following Australia's dual test. **SCI** stays a generator but needs the validation the earlier review proposed.

**Filters (applied to a neutral ensemble before or after fusion).** These ideals need partisan or racial data, which breaks the blindness that is the dominant international norm. They should screen maps rather than steer the sampler. A **symmetry-screened** set keeps plans whose partisan bias and mean-median gap fall within the middle of the neutral distribution, or within a fixed threshold. An **efficiency-gap screen** could use Missouri's 15% cap with its 1-5% swing test, which is the only fully specified outcome rule in US law ([Mo. Const. art. III §3](https://revisor.mo.gov/main/OneSection.aspx?section=III+++++3)). A **competitiveness screen** keeps plans with at least the ensemble median number of districts in a 45-55% band. A **VRA-aware screen** counts opportunity districts and keeps plans at or above the ensemble's distribution in covered states, with a caveat that after *Callais* drawing extra majority-minority districts needs a stricter showing. Screens can also be lexical, mirroring the states that rank criteria. Keep the top half by tier-1 criteria, then filter by tier 2.

**Report-card measures (never inputs).** Seats, proportionality, symmetry, efficiency gap, responsiveness, competitiveness, opportunity districts, core retention and incumbent pairings should be reported for every fused map against the neutral distribution. This follows the procedure-generates, outcome-audits split from Part 3.

### Process versus outcome in the consensus

The repo's consensus is a process ideal. It answers "what does the typical map look like when a blind drawer follows these rules?" It does not answer "what is the fair outcome?" Political geography means the consensus will inherit whatever partisan tilt the neutral ensembles carry, as Chen and Rodden and the Massachusetts study predict (both unverified). That is a defensible position, and it is also the position of every independent commission in Part 2, but the documentation should say it plainly. Offering two products keeps both families honest. One is a **blind consensus** fused only from partisan-blind generators. The other is an **outcome-screened consensus** fused from the same generators after symmetry, competitiveness and VRA screens. The difference between the two maps, per unit, shows exactly where outcome fairness moves lines.

### How a consensus across ideals should weight them

STAPLE assumes one true map seen by noisy raters. Maps drawn to different ideals are deliberately different answers, so STAPLE's reliability weights measure agreement with the majority structure and down-weight whichever ideal is most distinctive. The earlier literature review covered that critique. Here the question is which weighting expresses a defensible value choice. Five options exist.

| Method | What it expresses | Strength | Weakness |
|---|---|---|---|
| STAPLE | Ideals as noisy views of one truth | Per-unit confidence, already built | Penalises distinctive ideals; poor fit for deliberately different answers |
| Majority vote (equal weights) | Each ideal one vote | Transparent, strong baseline | Correlated variants (counties, towns, schools) vote as a bloc |
| User-set or law-set weights | Explicit value choice (Cain) | Honest; can follow a state's own criteria | Weights are arbitrary unless anchored |
| Lexical order | Ranked criteria (MI, CA, UT, FL tiers) | Matches how ranked states write law | Lower tiers rarely matter |
| Pareto set | No weighting; show all non-dominated plans | No value imposed | Many plans; no single answer |

The most defensible default combines them. Use each state's own law to set weights, so a state that requires compactness, subdivisions and COI gets those generators and a state that ranks criteria gets a lexical order. Group correlated variants into families (administrative, natural, social, shape) and give each family, not each variant, equal prior weight, so three overlapping administrative layers do not outvote one natural layer. Report the Pareto front of the ensemble across the ideals and mark where the fused map sits on it. If the fused map is dominated (another legal plan is better on every ideal), say so. A fused map that is Pareto-efficient and near the centre of the front is a strong claim. A dominated one is not.

### Concrete next experiments

1. **Measure how distinct the ideals are.** Compute pairwise plan distances (label-invariant, population-weighted) between the variant ensembles and cluster them. If counties, towns and school districts are nearly indistinguishable, merge them into one family before fusion.
2. **Law-weighted consensus per state.** Encode each state's criteria from the Part 1 table as weights or a lexical order over the generators and compare the result with the equal-weight consensus. Report units and population that change.
3. **Outcome report card for every fused map.** Seats, mean-median, partisan bias, efficiency gap, competitive seats, opportunity districts and core retention, each as a percentile of the neutral ensemble.
4. **Blind versus outcome-screened consensus.** Fuse both and publish the per-unit difference map, which shows where partisan-fairness screens move lines.
5. **Missouri test as a ready-made outcome rule.** Apply its 15% wasted-vote cap under 1-5% swings to ensembles in every state and report the pass rate. It is the only fully specified outcome standard in US law.
6. **Core-retention and least-change ensemble.** Start chains at the enacted map, penalise moved population, and measure how much status-quo anchoring shifts the consensus.
7. **Stability under projected population.** Rerun with mid-decade population estimates and report how many fused districts leave tolerance, Australia-style.
8. **Travel-time generator.** Weight edges by drive time and compare against the watershed and natural-feature variants.
9. **Pareto front.** For each state, compute the front over (splits, compactness, COI or SCI cohesion, core retention) and place the consensus and the enacted map on it.
10. **Lottery among screened plans.** Sample from the neutral ensemble, keep plans that pass all screens, and pick one at random as a procedural alternative to fusion. Compare its scores with the fused map. No paper proposing exactly this was found.
11. **Public cost function.** Publish the scoring function behind the consensus so anyone can submit a plan that "beats" it, following Mexico's reported practice (unverified).

## Open questions

Whether SCI is a valid proxy for communities of interest remains untested. No court or statute has accepted it, and the one supporting study measures voter information, not community. How much of *Callais* survives as a results test for Section 2 is disputed, which makes any VRA-aware screen legally uncertain. Whether partisan-fairness screens should use one election, a composite (Missouri's three-race index) or modelled vote shares changes results and is unsettled. The literature has no accepted way to weight ideals across families, so any weighting is a value claim. It is unknown how citizen-commission maps (California, Michigan) score against neutral ensembles on outcome metrics, which would show whether process ideals deliver outcome fairness in practice. Several national details (Australia's triggers, New Zealand's section 35 wording, India's commission and the Art. 329 bar, Mexico's cost function weights and "beat the score" rule) could not be checked in primary sources.

## References

US states
- NCSL, Redistricting Criteria (2020-cycle tables): https://www.ncsl.org/elections-and-campaigns/redistricting-criteria
- NCSL, Redistricting Law 2020 (nesting count): https://documents.ncsl.org/wwwncsl/Redistricting-Census/Redistricting-Law-2020_NCSL%20FINAL.pdf
- NCSL, mid-decade redistricting tracker (updated Nov 17, 2026): https://www.ncsl.org/redistricting-and-census/changing-the-maps-tracking-mid-decade-redistricting
- Loyola Law School, Who draws the lines: https://redistricting.lls.edu/redistricting-101/who-draws-the-lines/ ; state pages https://redistricting.lls.edu/state/<state>/ (MT, NM, NY, OH, UT, VA, WA used)
- Brennan Center, Who draws the maps: https://www.brennancenter.org/our-work/research-reports/who-draws-maps-legislative-and-congressional-redistricting
- Missouri Constitution art. III §3: https://revisor.mo.gov/main/OneSection.aspx?section=III+++++3
- Ballotpedia, Missouri Amendment 3 (2020): https://ballotpedia.org/Missouri_Lobbying,_Campaign_Finance,_and_Redistricting_Amendment_(2020)
- Ballotpedia News on California Prop 50: https://news.ballotpedia.org/2025/11/05/california-voters-approve-new-congressional-map-for-use-through-2030/
- Ballotpedia News on Ohio 2025 map: https://news.ballotpedia.org/2025/11/03/ohio-redistricting-commission-approves-new-congressional-map-in-the-only-state-required-by-law-to-redistrict-before-2026/
- Ballotpedia News on Virginia referendum voided: https://news.ballotpedia.org/2026/05/08/virginia-supreme-court-voids-election-results-for-virginia-redistricting-referendum-blocking-implementation-of-a-map-that-would-have-shifted-four-congressional-seats-towards-democrats/
- Ballotpedia News on AL, LA, SC (May 2026): https://news.ballotpedia.org/2026/05/28/a-new-congressional-map-is-blocked-in-alabama-coming-soon-in-louisiana-and-dead-in-south-carolina/
- Ballotpedia News on FL and TN maps: https://news.ballotpedia.org/2026/05/11/new-congressional-maps-in-florida-tennessee-aim-to-shift-five-more-districts-to-republicans-ahead-of-2026-midterms/
- NBC News on Texas stay: https://www.nbcnews.com/politics/supreme-court/supreme-court-allows-texas-use-new-congressional-district-map-drawn-fa-rcna244696
- PBS on North Carolina 2025 map: https://www.pbs.org/newshour/politics/judges-allow-north-carolina-to-use-a-map-drawn-in-bid-to-give-republicans-another-u-s-house-seat
- Deseret News on Utah ruling: https://www.deseret.com/politics/2025/11/11/judge-throws-out-utah-legislatures-congressional-map/
- NPR on NY-11: https://www.npr.org/2026/03/02/g-s1-112253/supreme-court-new-york-redistricting
- Florida Phoenix on Black Voters Matter v. Byrd: https://floridaphoenix.com/2025/07/17/florida-supreme-court-upholds-congressional-district-maps/
- Tennessee Lookout: https://tennesseelookout.com/2026/05/07/repub/killing-our-vote-gop-states-rush-to-break-up-black-districts-after-us-supreme-court-case/
- PolicyMap redistricting tracker: https://www.policymap.com/blog/redistricting-tracker
- Voting Rights Lab: https://votingrightslab.org/2026/02/27/an-emerging-trend-mid-decade-redistricting/
- Constitution Center on Callais: https://constitutioncenter.org/blog/the-supreme-courts-callais-decision-sets-new-framework-for-racial-gerrymandering
- NCSL on Callais: https://www.ncsl.org/resources/details/Callais-Stands-Out-in-a-Blockbuster-Supreme-Court-Term
- Bloomberg Law on Callais: https://news.bloomberglaw.com/us-law-week/justices-leave-little-of-voting-rights-act-left-after-new-ruling

Other democracies and norms
- UK Parliamentary Constituencies Act 1986, Sch. 2: https://www.legislation.gov.uk/ukpga/1986/56/schedule/2
- Boundary Commission for England, 2023 Review vol. 1: https://boundarycommissionforengland.independent.gov.uk/2023-review/2023-review-volume-one-report/page/2
- Elections Canada, redistribution overview: https://www.elections.ca/content.aspx?section=res&dir=cir/red/over&document=index&lang=e
- Electoral Boundaries Readjustment Act: https://laws-lois.justice.gc.ca/PDF/E-3.pdf
- Canadian Encyclopedia on Carter (1991): https://thecanadianencyclopedia.ca/en/article/saskatchewan-electoral-boundaries-reference
- AEC, SA 2025 redistribution: https://aec.gov.au/redistributions/2025/sa/committee.html
- McGinty v Western Australia (secondary): https://en.wikipedia.org/wiki/McGinty_v_Western_Australia
- Elections NZ, Boundary Review 2025: https://elections.nz/democracy-in-nz/historical-events/boundary-review-2025
- ACE Project, New Zealand: https://aceproject.org/main/english/bd/bdy_nz.htm
- Electoral Commission (Ireland), constituency reviews: https://www.electoralcommission.ie/constituency-reviews/
- Irish Times on 2023 review: https://www.irishtimes.com/politics/2023/08/31/boundary-review-will-lead-to-larger-dail-with-14-more-tds
- Delimitation Act 2002 s.9 (India): https://www.advocatekhoj.com/library/bareacts/delimitation/9.php
- Carnegie Endowment on Lok Sabha reapportionment (May 2026): https://carnegieendowment.org/research/2026/05/india-parliament-lok-sabha-representation-reapportionment-vote-women-elections
- §3 BWahlG (Germany): https://www.gesetze-im-internet.de/bwahlg/__3.html
- Bundeswahlleiterin glossary "Wahlkreise": https://bundeswahlleiterin.de/service/glossar/w/wahlkreise.html
- BVerfG press release 64/2024: https://www.bundesverfassungsgericht.de/SharedDocs/Pressemitteilungen/DE/2024/bvg24-064.html
- Sénat report l10-551 (France): https://www.senat.fr/rap/l10-551/l10-5512.html
- 2010 French redistricting (secondary): https://en.wikipedia.org/wiki/2010_redistricting_of_French_legislative_constituencies
- Maire-info on CC 2010-602 DC: https://maire-info.com/la-loi-portant-repartition-des-sieges-et-delimitation-des-circonscriptions-pour-lelection-des-deputes-est-validee-par-le-conseil-constitutionnel-article2-12284
- ISVD on Japan's disparity cycle: https://isvd.or.jp/en/columns/electoral-disparity-reset-cycle
- Interfaces 49(3):189-200 (Mexico's federal redistricting): https://ideas.repec.org/a/inm/orinte/v49y2019i3p189-200.html
- NEC, South Korea NAEBDC: https://m.nec.go.kr/site/eng/01/10103040000002020070611.jsp
- Istat hearing 3 Dec 2020 (Italy): https://www.istat.it/it/files/2020/12/Audizione_3dicembre-2020.pdf
- Venice Commission, Code of Good Practice in Electoral Matters CDL-AD(2002)023rev2: https://www.venice.coe.int/webforms/documents/default.aspx?pdffile=CDL-AD(2002)023rev2-cor-e
- Venice Commission, Report on Constituency Delimitation CDL-AD(2017)034 (located, content unverified): https://www.math.uni-augsburg.de/htdocs/emeriti/pukelsheim/bazi/CDL-AD(2017)034-en.pdf
- IFES delimitation manual (located, content unverified): https://ifes.org/sites/default/files/migrate/delimitations_manual_full.pdf

Theory and formal results
- Alexeev & Mixon, An Impossibility Theorem for Gerrymandering: https://arxiv.org/abs/1710.04193 (Amer. Math. Monthly venue unverified)
- Alexeev & Mixon, Compact majority-minority districts almost never exist: https://arxiv.org/abs/2408.05832
- DeFord, Dhamankar, Duchin, Gupta, McPike, Schoenbach & Sim, Implementing Partisan Symmetry, Political Analysis 31(3) 2023: https://www.cambridge.org/core/journals/political-analysis/article/implementing-partisan-symmetry-problems-and-paradoxes/82797EC1610275845990DB3248076B63
- Katz, King & Rosenblatt, APSR 114(1) 2020: https://www.cambridge.org/core/product/identifier/S000305541900056X/type/journal_article
- Grofman & King, Election Law Journal 6(1) 2007: https://dash.harvard.edu/entities/publication/73120378-8ca4-6bd4-e053-0100007fdf3b
- Stephanopoulos & McGhee, efficiency gap: https://www.brennancenter.org/sites/default/files/events/Efficiency_Gap_Stephanopoulos_McGhee_2015.pdf
- Bernstein & Duchin, A formula goes to court: https://arxiv.org/abs/1705.10812
- Veomett, efficiency gap and turnout: https://arxiv.org/abs/1801.05301
- McGhee, Annual Review of Political Science 2020: https://annualreviews.org/doi/full/10.1146/annurev-polisci-060118-045351
- Stephanopoulos, Redistricting and the Territorial Community: https://scholarship.law.upenn.edu/penn_law_review/vol160/iss5/3
- Duchin, compactness explainer in Political Geometry: https://econpapers.repec.org/RePEc:spr:sprchp:978-3-319-69161-9_1
- Barnes & Solomon, Gerrymandering and Compactness: https://arxiv.org/abs/1803.02857
- Bailey et al., Measuring Social Connectedness: https://www.nber.org/papers/w23608
- Bailey et al., Social Connectedness in Urban Areas: https://www.nber.org/papers/w26029.pdf
- Mooers, Social Networks and Voter Information: https://vmooers.github.io/assets/pdf/NetworksVoterInformation.pdf
- Issacharoff 2002, cited in HLR Forum: https://harvardlawreview.org/forum/vol-126/daja-vu-all-over-again-courts-corporate-law-and-election-law/
- Persily, In Defense of Foxes Guarding Henhouses: https://law.stanford.edu/publications/in-defense-of-foxes-guarding-henhouses-the-case-for-judicial-acquiescence-to-incumbent-protecting-gerrymanders
- Brunell, Redistricting and Representation: https://www.routledge.com/Redistricting-and-Representation-Why-Competitive-Elections-are-Bad-for-America/Brunell/p/book/9780415964531
- King, Representation through Legislative Redistricting: https://gking.harvard.edu/files/repstoch.pdf
- Rehfeld, Random Constituencies: https://www.cambridge.org/core/books/concept-of-constituency/random-constituencies/3978BB9421C572D77E79E32A81C1D096
- Landau, Reid & Yershov 2009: https://doi.org/10.1007/s00355-008-0336-6
- Pegden, Procaccia & Yu, A Partisan Districting Protocol with Provably Nonpartisan Outcomes: https://arxiv.org/abs/1710.08781
- Analysis of a fair-division protocol: https://arxiv.org/abs/1811.05705
- Unverified (from background knowledge, not fetched): Cain, *The Reapportionment Puzzle* (1984); Thompson, *Just Elections* (2002); Guinier, *The Tyranny of the Majority* (1994); Beitz, *Political Equality* (1989); Gardner, 80 N.C. L. Rev. 1237 (2002); Pildes & Niemi, 92 Mich. L. Rev. 483 (1993); Chen & Rodden, QJPS 8 (2013); Duchin et al., Massachusetts baseline, ELJ (2019); Altman & McDonald, 5 Duke J. Const. L. & Pub. Pol'y 69 (2010); Kueng, Mixon & Villar, "Fair redistricting is hard" (2019); Gelman & King, AJPS 38(2) (1994).

## For AI agents (detailed)

**Source notes.** All in `C:/Users/austi/.cache/redistricting/litreview/research_notes/Ideals of fair districting maps/`:
- `states_A_to_M.md`: per-state blocks AL-MO, tallies, 2018-2026 reforms. Uses "[bg]" for background-knowledge items.
- `states_M_to_W.md`: per-state blocks MT-WY, rulings since 2018, tally table split by legislative and congressional maps. Uses "(unverified)".
- `westminster_democracies.md`: UK, Canada, Australia, NZ, Ireland, India, with comparison table and implied ideals.
- `other_democracies.md`: Germany, France, Japan, Mexico, South Korea, Italy, list-PR systems, Venice Commission. Uses [V]/[U].
- `normative_theory.md`: ideals A-Q with justifications and measures, impossibility results, process vs outcome.
- Context only (not repeated): `../Redistricting map fusion literature/` and `../../reports/Redistricting map fusion literature.md`, which cover ReCom, STAPLE vs majority vote, SCI precedent, nesting, and repo file pointers (`redistricting_addons/ensemble.py`, `consensus.py` with `SCHEMES` and `--vote`, `sci*.py`, `redistricting/solver.py` Fair Lines, `legislative.py` `NESTED_SPLIT`, `nested_house.py`, `audit_maps.py`, `compare_official.py`). Those paths come from that report and were not re-checked here.

**How the tallies were built.** Combined the two notes' NCSL-based counts, either map type. Contiguity 25 + 24, subdivisions 22 + 22, compactness 19 + 20, COI 14 (incl. MO) + 13 required, +2 allowed (MT, WV), favoring bans 11 + 8, data bans 3 + 4, cores 4 + 3 required (+3 allowed), incumbents 4 + 5, competitiveness 3 + 2 (+MT allowed), outcome standards MI, MO, OH. NCSL counts "must consider" as required. The nesting count of 19 is NCSL's figure from the 2020 law PDF, cited in the earlier report, not recounted. Natural features (~10) and state minority protections (~9) are this report's own counts from the notes and are approximate.

**Corrections recorded in the notes.**
- Germany: ±10% target, mandatory redraw above 15% (the old ±15/25% applied through the 2025 election). Effective date 1 Jan 2026 and the amending act unverified.
- Pegden, Procaccia & Yu title ends "Provably Nonpartisan Outcomes", not "Balanced".
- The symmetry-paradox paper is by DeFord, Dhamankar, Duchin, Gupta, McPike, Schoenbach and Sim, not DeFord-Duchin-Solomon.
- Ohio legislative nesting (each Senate district = 3 House districts) is current per Loyola's Ohio page, which supports the repo's citation of art. XI §4 over the Caldera et al. footnote saying it was repealed in 2021.
- *Callais* date: April 29, 2026 (two notes with sources). One note says "May 2026".
- Montana's statutory bans on partisan data and favoritism were held to exceed the legislature's power over the commission (Wheat v. Brown, 2004). They bind only as commission-adopted criteria.
- California's congressional map is legislature-drawn for 2026-2030 under Prop 50. Missouri's 2018 demographer was repealed in 2020. Utah's Prop 4 was restored in 2025 and cores dropped from its criteria.

**Items to re-verify before citing.**
- Every † entry in the 50-row table, especially commission compositions (AZ, CO, ID, HI, MI, NJ, PA), nesting in NJ, ND, OR, WI, NV, WY, IL, IA, MD, and court holdings in *Szeliga*, *Rivera*, *Agee*, *Graham v. Adams*, Harper v. Hall, Clarke v. WEC, Carter v. Chapman, Norelli, Brown v. Secretary of State.
- Utah Prop 4's partisan-symmetry test wording and SB 1011 standards.
- Texas: one outlet (KATU) reported a later summary reversal, undated and unconfirmed.
- Missouri: the NCSL tracker says the petition was rejected on Aug 4, 2026 and qualified on Sept 3, 2026. Both are reported as stated.
- Exact text of *Callais* and its Section 2 test.
- UK 2020 Act automatic implementation; Canada's provincial floors and 343-seat total; Australia's redistribution triggers and s.77 bar; NZ s.35 and s.45 wording; India's commission composition and Art. 329 bar; Ireland's Dáil submission stage and the Tullymander history.
- Mexico: INE ±15% (snippet only), cost-function weights, the 40% indigenous threshold and 28 districts, and the "beat the algorithm" rule (Trelles, Altman & McDonald).
- France Art. 25 commission wording and CC 2008-573 DC holding. Japan's secondary criteria and earlier "state of unconstitutionality" ratios. Germany's 2025 unseated constituency winners (reported as 23).
- All list-PR figures (Netherlands, Israel, Nordic levelling seats, Spain, Portugal).
- Theory items marked unverified, especially Chen & Rodden 2013, the Massachusetts ELJ 2019 paper, the efficiency-gap "twice the vote margin" derivation, and the Alexeev & Mixon 2018 venue.
- Handley & Grofman, *Redistricting in Comparative Perspective* (OUP 2008), was not accessed. Comparative claims here are synthesized from primary sources.

**Suggested first implementation steps.** (1) Compute pairwise distances between the seven variant ensembles to decide family groupings. (2) Add a report card (seats, mean-median, bias, EG, competitive seats, core retention, opportunity districts) as percentiles against each state's neutral ensemble. (3) Add a Missouri-rule screen and a symmetry screen as filters, kept separate from the blind consensus. (4) Encode a per-state weight profile from the Part 1 table and compare law-weighted with equal-weight fusion. (5) Place every fused map on a Pareto front and flag dominated results.
