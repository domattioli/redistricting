# Pilot plan: does the list of neighbours move a neutral baseline?

Written on 2026-12-24 and pushed before any map was drawn for the ten states below. The code that will run is in
[pilot/](pilot/) and is part of the same commit.

## The question

Take one neutral map-drawing method and change only the list of which block groups count as neighbours. Does the
spread of seats move by more than chance, and by enough to matter?

## The lists

| Name | Which block groups are neighbours |
| --- | --- |
| `border` (reference) | They share a stretch of border in the Census cartographic boundary file, which stops at the shore. Islands get the fewest links that join them up. |
| `tiger` | They share a stretch of border in the Census TIGER/Line file, which runs out into the water. |
| `corner` | The reference, plus pairs that touch only at a corner. |
| `centres` | The triangulation of centre points this site uses. |

`tiger` and `corner` are the **ordinary choices**: a careful analyst could make either. `centres` is a shortcut.

Two more runs check the method. `again` is the reference with the units renumbered and new random numbers, so it must
show nothing. `county` favours links inside a county 20 to 1, a change that published work found to matter, so it shows
how large a known effect looks here.

The reference is a point of comparison, not the truth. The Census Bureau says that its cartographic files are not meant
for geographic analysis.

## The states, and why these

All have 6 to 14 seats, to keep the computing small.

- **Water** (MI, NC, WA, WI): the most island links in the reference list among states with 8 to 14 seats.
- **Reported** (OR, NJ, MD): the largest changes in the co-worker's table (pull request #3) in this size range. This is a
  second look at that finding with more runs.
- **Inland** (CO, MO, TN): no island links at all, 8 or 9 seats. Arizona also fits and is left out to save time.

This is not a random sample, so a count of states here is not a share of the country.

## The method

- ReCom (DeFord, Duchin and Solomon 2019): merge two neighbouring districts, split them again at random. Population
  within 1%. No county rule, except in `county`.
- 8 separate runs per state and list, each from its own random start. 12,000 moves, the first 2,000 dropped, every 10th
  plan kept: 8,000 plans per state and list.
- The method never sees votes, party, race or incumbents. The 2020 vote for president is counted on the finished plans.
- All random numbers come from fixed seeds.

## The test

For each state and list, compare the number of seats won by the Democratic candidate with the reference. Counting
Republican seats instead gives the same test. The distance is Kolmogorov-Smirnov: the widest gap between the two
cumulative shares, from 0 to 1. Chance is measured by swapping whole runs between the two lists in all 12,870 ways. The
p values are adjusted (Holm) for all 30 comparisons of `tiger`, `corner` and `centres` with the reference.

A list **matters** in a state when the distance is at least 0.10 **and** the adjusted p value is below 0.05. Tapp and
others (2025) use 0.1 as the point where a difference becomes visible to the eye.

**Checks first.** A state is left out if `again` differs from the reference (distance 0.05 or more, or adjusted p below
0.05), or if any list has a split R-hat above 1.05. If more than two states are left out, the pilot is **not valid**.

**Pass:** an ordinary choice (`tiger` or `corner`) matters in 3 or more of the ten states. The question is worth a paper.

**Fail:** it matters in 0, 1 or 2 states. Then the question is not worth a paper of its own, at least for congress.
An effect of `centres` alone does not count as a pass, because it says something about this site, not about the field.

## Also reported, but not part of pass or fail

- The change in average seats with a 95% interval. A change is **ruled out** when the interval lies within 0.10 seats of
  zero. Otherwise it is not ruled out.
- The same for the 2016 and 2024 votes, and for the vote share in close districts.
- Whether the official map's verdict changes: unusual when at most 5% of plans have as many seats or more, or as many or
  fewer.
- How many plans drawn on each list are in separate pieces on the reference list, and how many people that cuts off.
- A comparison of the reference runs with the co-worker's own baseline for the same states (total variation distance,
  expected below 0.10 in at least nine of ten states).

## What we expect

`corner` changes nothing, because its many extra links are all local. `tiger` changes water states and leaves inland
states alone, although it adds far fewer links. `centres` changes water states most.

## What was known when this was written

- The co-worker's published table of changes between `centres` and `border`, which used a county rule and two runs each.
- The number of links in each list for the ten states. In MI, for example, `tiger` adds 389 and `corner` adds 4,800 to
  22,084. In CO `tiger` adds 2.
- A trial of the code on Indiana, which is not in the pilot: speed, and two sets of runs on the same list (distance
  0.012).

## What it cannot show

It uses block groups, one method, one map size and congress only. The votes are estimates for block groups, not counts.
It says nothing about whether any map is lawful, and it does not look at race or the Voting Rights Act.
