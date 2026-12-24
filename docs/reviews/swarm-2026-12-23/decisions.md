# Owner decisions, 2026-12-24

| Question | Decision | Where it is carried out |
| --- | --- | --- |
| Where do the solver package, the toy pages and the site data live? | In this repository. The rule to edit them in SegmentAnyMesh and the sync script are retired. The scripts that build the site data move here later. | `refactor/retire-research-sync` |
| When is the consensus code tested and the consensus maps pull request (#4) reviewed? | Tests now. The review waits until its author says it is finished. | `test/consensus-map-math`, `fix/consensus-one-sided-input`, `docs/consensus-claims-match-results` |
| Are the three points under "Decided" in the research plan pull request (#5) agreed? | Yes, all three: race data is measured only, the owner is a full co-author, the scope is Congress and state legislatures. | `docs/allow-measuring-race` amends the constitution |
| How much data does the neutral baselines pull request (#3) add? | Only what the pages load, about 51 MiB instead of 92 MiB. | Not started. The author has to change the pull request. |

## Correction to the data question

The question said that the highlights document shows "a few small" pictures. It shows 18, and they are 12 MiB together. With all of them the pull request adds about 63 MiB, not 51.

## Draft comment for the neutral baselines pull request (#3), not posted

> The owner decided how much data this pull request should add: what the pages load, about 51 MiB. It now adds about 92 MiB, and git history keeps that after a merge.
>
> - Please remove the pictures in `docs/samples/` and `docs/sci_states/` (41 MiB). No page loads them.
> - `docs/HIGHLIGHTS.md` shows 16 of them (about 12 MiB), and `docs/SCI_STATES.md` and `docs/SCI_GROW.md` show the nine in `docs/sci_states/`. Please keep only small versions, about 1 MiB in all, or link to the page instead.
> - The terrain, social-ties and neutral-map data under `site/data/` can stay.
> - This has to be merged as a squash, because the earlier commits still contain the pictures.
