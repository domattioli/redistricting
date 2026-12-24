# Swarm working notes, 2026-12-23 (work in progress)

Working notes of the test and review round on `development` d6d7249. They are not a published review, and nothing here was posted to a pull request. Short note style; the reports are kept as the agents wrote them.

## Reports

| File | Content |
|---|---|
| `reports/pr3.md` | Review of the neutral baselines pull request (#3) at bdd43e6 |
| `reports/pr5.md` | Review of the research plan pull request (#5) at 3394506, by one reviewer |
| `reports/pipeline.md`, `solver.md`, `site.md`, `reviewer.md` | What each author changed, with before and after runs |
| `reports/xcheck-*.md` | Checks of those branches by an agent that did not write them |

The consensus maps pull request (#4) was not reviewed, and the `mapstaple` package got no new tests.

## Corrections to `reports/pr3.md`, found by the second check

- Texas: a neutral median of 18 seats holds in 3 of the 4 graph and county variants. The plain Census graph gives 19, the number in the picture.
- "Well below every neutral version" has no interval, but the direction holds: 221 seats or fewer came up in only 0.1 to 1.4 % of summed random draws, with states drawn independently.
- The note that the Voting Rights Act is out of scope is present in `README.md` and `docs/METHOD.md`. Its absence from the panel and `HIGHLIGHTS.md` is a suggestion, not a proven breach of the constitution.

## Correction to `reports/solver.md`

`fix/no-empty-districts` removes empty districts but does not fix balance. With the default start on the shipped data, Alaska is still 90.6 % off at 8 districts, 88.2 % at 10 and 57.7 % at 20.

## Branches that still need a change

- `fix/reread-changed-population`: hangs when `--cenpop` is a named pipe. Use modification time and size only for regular files.
- `fix/fresh-start-empty-district`: after 8 bad starts the last map is kept. Keep the best of the 8.
- `fix/stop-keeps-scorecard`: Stop before the first frame of a seat change scores old labels with the new seat count. Seen with scripted clicks only.
- `fix/embed-docs-match-site`: "has no House district" for DC should read "no voting House seat".
- `fix/sync-check-first`: a source without a commit, or an export inside another repository, is accepted. A tried change that refused both, with 52 of 52 sync tests passing:

```python
top = git(src, "rev-parse", "--show-toplevel")
commit = git(src, "rev-parse", "--verify", "HEAD") if top and Path(top).resolve() == src else ""
```

## Scripts

One-off check scripts, kept so that the numbers can be recomputed. They are not tests and are not maintained. Several expect paths of the container they ran in, or a checkout of a pull request as first argument. Read a script before running it: the `mut*.py` files edit source files on purpose.
