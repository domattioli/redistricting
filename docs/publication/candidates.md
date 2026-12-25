# Is there a paper in this repository?

This folder looks for one publishable question and tests it on a small scale. Nothing here has been submitted, accepted
or peer reviewed. Who the authors would be is for the repository owner and the co-worker (GitHub: Meme-Bo22) to settle.

**Short answer: not yet.** Three questions were considered. The one that looked most open was tested on ten states and
failed, narrowly, the limits set beforehand: see [pilot-result.md](pilot-result.md).

Files: this page, [pilot-plan.md](pilot-plan.md) (written and pushed before the pilot ran),
[pilot-result.md](pilot-result.md), [sources.md](sources.md) (every source, and what it says).

"Neutral baseline" below means a large set of computer-drawn maps that use only population, districts in one piece,
compactness and sometimes counties. "In one piece" always depends on a list of neighbours, so these pages name the list
each time: Census borders with water links, or the triangulation of centre points. An official map is
called unusual when few maps in that set give the same number of seats.

## What is left, in one line each

Nobody is working on these. The owner decides whether one of them is started.

| Candidate | What would have to be true |
| --- | --- |
| Neutral rules decide which official maps look unusual (question 1, the co-worker's) | The verdict changes in clearly more than the 10 of 132 cases seen so far, and still does with at least four runs per baseline. |
| Neighbour lists decide the baseline for state legislatures (question 2, on smaller districts) | An ordinary choice of list matters in at least 3 of 10 states that the first pilot did not use, by a plan written beforehand. |
| Agreement between neutral maps is claimed with too much certainty (question 3) | The gap between claimed and real agreement stays when the methods that are put in are exchanged. |

## Question 1. Does the choice of neutral rules decide which maps look unusual?

This is Paper 1 of the co-worker's research plan (pull request #5). The data exist: seven rule sets in 44 states, all by
the co-worker (pull request #3).

- **Already published.** Tapp, Proebsting and Ramsay (2025) ran 315 baselines in 7 states and three chambers. They found
  that county rules move seat counts, in no consistent direction. Kenny and others (2023) redid Ohio and Alabama under
  other rules, and Ohio moved by 0.25 seats. So the general point is known.
- **What would still be new.** All 44 states, rule sets built on rivers, watersheds, towns, school districts and ZIP
  areas, and the verdict on the official map instead of the average number of seats.
- **What would sink it.** Few verdicts change. In a recount of the co-worker's data, the verdict differs between rule
  sets in 10 of 132 cases (44 states, 3 elections). Some of those could be chance: each baseline has only two runs.
- **Needs.** At least four runs per baseline, precinct-level votes, and far more computing than the pilot here.
- **Venue.** Statistics and Public Policy, or Election Law Journal.
- **The co-worker's part.** The question, the baselines and the plan.

## Question 2. Does the list of neighbours decide the baseline?

Every such study first turns a map into a list of which areas touch. There are several ordinary ways to do it, and
papers rarely say which one they used. Two official Census files give different lists, because one runs out into the
water and the other stops at the shore. Areas that meet only at a corner may count or not. This site uses a third way,
a triangulation of centre points.

- **Already published.** Najt, DeFord and Solomon (2019) showed on artificial grids that the list can change the result,
  and wrote that no comprehensive analysis had been done. Their follow-up paper shows that the size of the building
  blocks moves district lines on real maps of New Hampshire and Kansas, without counting seats. DeFord, Duchin and
  Solomon (2019) list the question as future work. Caldera and others (2020) compared three lists for Alaska: the share
  of State House plans with a fourth majority-Native district was 46% with the loosest rule on water and under 2% with
  the stricter ones. Anderson and others (2026) describe these lists across the country but do not draw maps with them.
- **What would be new.** A test on congressional maps in many states that keeps the ordinary choices apart (which file,
  corners or not) and repeats every run often enough to tell an effect from chance. We searched and did not find one.
  That means "not found", not "first".
- **What would sink it.** The ordinary choices make no difference larger than chance.
- **Needs.** Public Census files, and about an hour on two processor cores for ten states. All 44 states take longer,
  because the largest ones are slow. That was not measured.
- **Venue.** Statistics and Public Policy, which published the Alaska study.
- **The co-worker's part.** The finding that started it: 24% of this site's neighbour links are not shared borders, and
  the baseline seemed to move in some states (pull request #3). Also the true-border list used here as the reference.
  The co-worker also first reported what it does to finished maps. The maps this site stored until 2026-12-24 were all
  in one piece on the triangulation of centre points. On Census borders with water links, 149 of their 429 districts
  were in several pieces, in 29 of the 44 states with more than one seat. An independent count
  ([../../tests/recount.py](../../tests/recount.py)) gave the same numbers. Those maps have since been solved again on
  Census borders with water links, and the same count now finds every district in one piece.

## Question 3. When neutral maps agree about a place, how sure is that?

- **Already published.** Esmaeili and others (2024 version) define a central map of a set of plans, built on the
  probability that two areas share a district. McCartan (2024) averages district figures back onto places.
- **What would be new.** Checking whether that agreement is honest. [../STAPLE.md](../STAPLE.md) found that the STAPLE
  method claims to be certain about 98 to 99% of people, while maps from a method it has not seen agree with it only
  about 65 to 70% of the time.
- **What would sink it.** The answer depends on which methods are put in. That is likely, because there is no true map
  to compare with. The co-worker's consensus maps also need a repair that moves 8% of people in the median state.
- **Needs.** Four or more independent kinds of map per state, and a repair step that moves far fewer people.
- **Venue.** ACM EAAMO, as the co-worker's plan suggests.
- **The co-worker's part.** The consensus maps and most of the input maps. The honesty check is this repository's.

## The choice: question 2

Two published papers name it as open. It can be settled with public files and little computing. It does not lean on the
parts of this repository that are still disputed, such as the consensus repair. And it can fail.

## After the pilot

Question 2 failed, so by the limits set beforehand it is not worth a paper of its own for congressional maps. The fail
was narrow, and it depends on which election is counted. Anyone who wants to go on should write a new plan first, with
states and elections that this pilot has not seen. Two other things are left:

- **Question 1 is the next best**, but most of it is published, and it needs far more computing. In the pilot, a county
  rule mattered in 5 of 10 states. That agrees with the published work and adds nothing new to it.
- **State legislatures** are where the Alaska study found that neighbour lists matter. This repository has no such maps.
  It would be a new project, not a write-up of this one.

The pilot can still serve as a short methods note inside other work: which neighbour list was used, and that in eight of
ten states an ordinary choice did not change the seat count enough to matter.
