# Redistricting Constitution

**Version**: 2.0.0  
**Ratification Date**: 2026-12-12  
**Last Amended**: 2026-12-24  
**Status**: Ratified

---

## Purpose

Redistricting builds fair-lines toys: equal-population, contiguous, compact districts from Census block groups, shipped as a static site in `site/` plus a Python solver package.

---

## Principle I — Fairness Is Defined and Party-Blind

The solver MUST optimize equal population, contiguity, compactness and county respect only. No party, race or incumbent data MAY enter the solver. Voting Rights Act compliance and communities of interest are out of scope and MUST be stated so.

Race data MAY be used to measure finished plans. It MUST NOT influence which plan is drawn, refined or chosen. Every such measurement MUST name its data source and vintage, and MUST NOT be presented as a finding on Voting Rights Act compliance.

**Rationale**: README "What fair means here" fixes this definition. Measuring a finished plan shows an effect of the party-blind and race-blind method; it does not change the method.

---

## Principle II — Data Provenance Is Documented

Every data source MUST be listed with its vintage and provenance in the toy's `SOURCES.md`. Known limits (block-group resolution, election-data vintage, single-seed results) MUST be recorded in `STATUS.md` and MUST NOT be hidden in headline claims.

**Rationale**: Claims about fairness are only as good as their data, and STATUS.md tracks the limits.

---

## Principle III — Static, Framework-Free, Embeddable Site

`site/` MUST stay self-contained and copyable as a unit under any subpath, with data read from `window.REDISTRICTING_DATA_BASE`, then `../data/`. The address of a page MUST NOT be able to change where its data comes from. No build step is required to run it. Data files MUST stay under GitHub's 50 MB warning size; larger files stay out of git.

**Rationale**: The README and `embed/README.md` promise drop-in embedding.

---

## Principle IV — Tests and Site Verification Pass

`pytest tests` MUST pass for the solver and STAPLE analysis. `python scripts/verify_site.py` MUST pass (zero console errors and zero 404s) before site changes land.

**Rationale**: These are the repo's documented checks.

---

## Principle V — This Repository Is the Source

The solver package, the toy pages and the site data MUST be edited here. Nothing MAY copy over them from SegmentAnyMesh. `site/SYNC.json` records the commit of the last copy and MUST stay as it is.

The scripts that build the site data (`build_*.py`) are still in SegmentAnyMesh. Until they move here, new output from them MUST arrive as a reviewed change that keeps the fixes made here.

**Rationale**: Fixes land here. A copy from the old source would overwrite them without a warning.

---

## Principle VI — Report Negative Results

Negative results MUST be recorded in `STATUS.md` (for example, density-adapted meshing did not help). Claims MUST NOT outrun the evidence.

**Rationale**: The repo is research-backed; omitted failures mislead.

---

## Governance

### Amendment Procedure

1. The repo owner approves every amendment.
2. Update `Last Amended` and bump `Version` in the same change.
3. Run `/speckit-constitution` to propagate the change to dependent templates.

### Versioning Policy

- **MAJOR**: a principle is removed or redefined incompatibly.
- **MINOR**: a principle is added or materially expanded.
- **PATCH**: clarification or wording only.

### Compliance Review

Review each change against these principles before merge. Where this file and `AGENTS.md` conflict on an operational detail, `AGENTS.md` wins.
