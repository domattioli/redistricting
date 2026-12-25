# Mesh size for redistricting: the result

Can a mesh help to draw districts, and what should set the size of its blocks? The plan was written and reviewed
before the final run, and the run was done once, on 32 states that were not used for tuning.

![Pennsylvania as a mesh of 512 blocks, as a first map of 17 districts, and as a finished map](mesh-to-map.png)

*How it works, in Pennsylvania (one of the five tuning states). A block is a group of Census block groups.*

## 1. What should set the mesh size?

**None of the choices we tested in the final run changed the finished maps by an amount that matters.** They do shape
the mesh:

| Input | Use it? | Why |
| --- | --- | --- |
| Number of people | Yes | Blocks with equal people can be joined to districts with equal people. With one block per district this alone fixes the size. |
| Length of real borders | Yes | Blocks that ignore it make borders about 10 percent longer. Known from the tuning states, and it held. |
| County lines | Yes, as lines no block crosses | Borders can be about 4 to 6 percent shorter. This is a test on blocks, not on finished districts. |
| Limit on how fast the size changes, pull of a cell, direction of county lines | No | No difference that matters in finished maps. |
| Town and city limits, roads, rivers, lakes, commuting zones, ridges, watersheds, school districts, ZIP areas | No | Looked at on the tuning states, on simplified blocks only, or rejected by argument. Not in the final run. |
| Race, party, votes, incumbents, present districts | Never | The rules of this project forbid them in a solver. |

With county lines kept, blocks with equal people and blocks with equal area plus a limit on people come out about the
same. Without county lines the two rules are unclear, with 30 and with 100 blocks per district. As a raw start, before
the search, equal people was better with 100 blocks, and with 30 blocks plus county lines.

[theory.md](theory.md) has the reason and the evidence for every input.

## 2. How can the mesh make districts?

Two ways work, and both give valid maps after the finishing steps:

1. **Blocks.** Make about 30 blocks per district with equal people, none across a county line. Join them to districts.
   Then let a local search improve the borders.
2. **Cells around centres.** Place one centre per district, give each centre equal people, move the centres, repeat.
   Then the same search.

**On average the finished maps were no better than those that start from METIS, a standard graph-cutting program.** The
difference in our cost score (border length plus a price for split counties) was about 0 to 0.5 percent, and less than
2 percent either way counts as too small to matter. It was not faster either.

![Four comparisons of the finished maps, all near zero](finished-maps.png)

| Finished maps | Mean [95% interval] | Median | Better in |
| --- | --- | --- | --- |
| Blocks against METIS | +0.0% [-0.9, +1.0] | -0.3% | 17 of 32 states |
| Blocks against the start of the State solver page | -0.6% [-2.1, +1.2] | -1.4% | 22 of 31 states |
| Cells against METIS | +0.5% [-0.7, +1.6] | +0.5% | 15 of 32 states |
| Cells against the start of the State solver page | +0.0% [-1.0, +1.0] | +0.0% | 14 of 31 states |

Negative means the mesh is better. Blocks against our own page came out **unclear**: a gain of 2 percent is not ruled out.

## Limits

- The mesh was tested as a starting point only, not inside the search.
- These are averages. Single states differ by up to about 16 percent either way.
- Whether any start ends equally well was **not tested**. The crude start broke the limit on people in California and
  New York, so the plan dropped it. Looked at afterwards, it came out worse than METIS.
- By the same rule one state is missing where a method broke the limit: California for the page, New York for two others.
- District numbers per block group were not stored, so the maps of the final run cannot be counted again. A reviewer
  recomputed every main comparison from the raw results with separate code, and all agreed.
- Not a finding about law, fairness or any party. No votes were used.

## Where things are

Plan: `research/mesh_size/plan.md`. Raw results and the analysis as printed: `research/mesh_size/results/`. Figures:
`python -m research.mesh_size.figures`. Data sources: [sources.md](sources.md).
