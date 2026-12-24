# Pilot result: fail

**An ordinary choice of neighbour list moved the seat count enough to matter in 2 of 10 states. The plan asked for 3.**
By the limits set beforehand ([pilot-plan.md](pilot-plan.md)), the question is not worth a paper of its own for
congressional maps.

**It is a narrow fail.** The plan fixed the 2020 votes for president as the test. The same rules applied afterwards to
the 2016 votes give three states (Wisconsin, Maryland and North Carolina), which would have been a pass. Washington
would then be left out, because its runs with the county rule do not agree well enough on those votes. Applied to the
2024 votes they give one. The result stays a fail, because choosing the election afterwards is what the plan was
written to prevent.

All checks passed, so no state was left out. In the two states where it did matter, Wisconsin and Maryland, the cause
was the choice of Census file. Counting corner contacts as neighbours mattered nowhere.

## The numbers

Each number is the distance between the seat counts of a list and those of the reference list: 0 means the same, 1 means
no overlap. **Bold** means that it matters: at least 0.10, and too large for chance after correction for all comparisons.

| State | Group | `again` (same list, new random numbers) | `tiger` | `corner` | `centres` | `county` (known large effect) | Change in average Democratic seats with `tiger` (95% interval) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MI | water | 0.01 | 0.02 | 0.01 | 0.05 | **0.13** | +0.03 (-0.04 to +0.10) |
| NC | water | 0.01 | 0.07 | 0.03 | 0.05 | 0.03 | -0.17 (-0.26 to -0.08) |
| WA | water | 0.02 | 0.02 | 0.02 | 0.01 | 0.03 | 0.00 (-0.03 to +0.03) |
| WI | water | 0.01 | **0.11** | 0.04 | 0.05 | **0.26** | +0.17 (+0.11 to +0.23) |
| OR | reported | 0.01 | 0.03 | 0.04 | **0.14** | 0.07 | -0.038 (-0.074 to -0.002) |
| NJ | reported | 0.01 | 0.03 | 0.02 | 0.06 | **0.24** | -0.02 (-0.09 to +0.05) |
| MD | reported | 0.01 | **0.11** | 0.02 | 0.14 | 0.06 | +0.15 (+0.07 to +0.24) |
| CO | inland | 0.02 | 0.03 | 0.05 | 0.02 | **0.26** | +0.04 (-0.05 to +0.13) |
| MO | inland | 0.01 | 0.01 | 0.07 | 0.03 | **0.28** | -0.01 (-0.07 to +0.06) |
| TN | inland | 0.00 | 0.00 | 0.02 | 0.01 | 0.09 | 0.00 (-0.02 to +0.02) |

All counts are in [pilot/results.json](pilot/results.json). A test works the decision out again from them.

## What else came out

- **Official maps.** No list of neighbours changed whether an official map looks unusual, in any state or any of the
  three elections. The county rule changed one verdict (New Jersey, 2024 votes).
- **Size.** The largest change from an ordinary choice was 0.17 seats on average. In 11 of 20 comparisons a change of
  more than 0.10 seats is ruled out. In the other nine it is not. The direction differs from state to state.
- **Other votes**, not part of pass or fail. With the 2016 votes, `tiger` gives a distance of 0.32 in Maryland, 0.12 in
  Wisconsin and 0.10 in North Carolina. With the 2024 votes it gives 0.13 in Wisconsin and less than 0.10 elsewhere.
  Corner contacts stay below 0.10 with every set of votes.
- **Districts in one piece.** Plans drawn on one list are often in several pieces on another. On the reference list
  (Census borders with water links) this holds for 86 to 100% of the plans drawn with corner contacts, and for 42 to
  100% of the `tiger` plans in the seven states with island links. Inland it holds for under 2% of the `tiger` plans.
  Few people are cut off with corner contacts (0.2% at most in the median plan), more with `tiger` (up to 6.6%, in
  Washington).
- **The co-worker's finding** (GitHub: Meme-Bo22, pull request #3). This was a second look with more runs and without a
  county rule. In Oregon the site's `centres` list does move the baseline. In Maryland the shift points the same way,
  but the test cannot tell it from chance after correction. In New Jersey no safe difference was found.
- **Same baseline, two programs.** The reference runs and the co-worker's own baseline, made with other code, differ by
  0.04 or less in all ten states (total variation distance, 2020 votes). The reference lists are identical, link for link.

## Were the expectations right?

- `corner` changes nothing: right.
- `tiger` changes the water states and leaves inland states alone: half right. Inland nothing moved, but only two of the
  seven states with island links passed the limit.
- `centres` changes the water states most: wrong. Only Oregon passed the limit.

## How safe is the "fail"?

- It is not a lack of power everywhere: the county rule was found to matter in five states, with the same number of runs.
  Maryland is weaker, because its runs differ more from each other.
- It does not hang on the correction for many comparisons. Without it, the same two states pass the limit.
- It does hang on the election, as said above.
- It does hang on the limit of 0.10. Wisconsin and Maryland are just above it, at 0.11. With a limit of 0.07 and no
  correction, North Carolina and Missouri would join them. The limit was fixed first and stays.

## What this does not show

- It does not show that neighbour lists never matter. It shows two states out of ten hand-picked ones, which is not a
  share of the country.
- State legislatures have smaller districts. The published Alaska study found large effects there. This pilot says
  nothing about them.
- One method, block groups only, votes estimated for block groups. No statement about whether a map is lawful, and
  nothing on race or the Voting Rights Act.
- The Census Bureau does not recommend its cartographic files for geographic analysis, so the reference is not the truth.

## What was done differently from the plan

The states, lists, seeds, limits and calculations did not change after the plan was pushed. In the script only its
description changed: it named an output file that the script does not write.

- The run was stopped halfway, between two runs, and continued on one processor core to free the machine. Finished runs
  were kept. Two runs repeated from scratch, one from each half, came out identical.
- One test was made stricter and one more source was added while the pilot ran.
- The rules were applied to the 2016 and 2024 votes only after the result was known. The plan had asked for those votes
  to be reported, not tested.

## Repeat it

About 85 minutes on one processor core. The seeds are fixed.

```
python3 docs/publication/pilot/run_pilot.py graphs
python3 docs/publication/pilot/run_pilot.py run --jobs 2
python3 docs/publication/pilot/run_pilot.py report
```
